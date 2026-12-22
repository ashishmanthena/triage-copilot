"""
src/triage.py - ask a model to triage one incident, check its answer, save it.

  python -m src.triage OWN-004                 triage one incident (default model)
  python -m src.triage OWN-004 --model X       ...with a specific OpenRouter model
  python -m src.triage --batch                 the 10-incident sample (5 own + 5 public)
  python -m src.triage --batch --no-rag        ...giving only the runbook list, no retrieval
  python -m src.triage --all --label NAME      all 50; run it again with the same label to resume

Every answer, good or bad, is saved to `triage_runs` with the model, prompt
version, tokens, cost and latency, so Week 5 can compare models fairly.
"""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

from src.db import connect
from src.llm import DEFAULT_MODEL, chat

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
PROMPT_VERSION = "v1"
RAG_K = 5          # runbooks shown to the model; the golden runbook is in the top 5 for 45/50
MAX_TOKENS = 8000  # reasoning models think before answering; 4000 ran out on long incidents
MAX_PICKS = 3      # runbooks the model may return, the same as the golden labels
SEVERITIES = {"P1", "P2", "P3", "P4"}
CATEGORIES = {"network", "database", "application", "access", "other"}

# A fixed, mixed sample for quick checks: clear own tickets and vaguer public ones.
SAMPLE = ["OWN-001", "OWN-004", "OWN-010", "OWN-012", "OWN-015",
          "PUB-003", "PUB-009", "PUB-019", "PUB-025", "PUB-031"]


def load_prompt(version: str = PROMPT_VERSION) -> str:
    return (PROMPTS_DIR / version / "triage_system.md").read_text()


def load_incident(incident_id: str) -> dict:
    """The ticket and its logs, exactly as the model will see them."""
    with connect() as conn:
        row = conn.execute(
            "SELECT id, subject, body FROM incidents WHERE id = %s", (incident_id,)
        ).fetchone()
        if row is None:
            raise ValueError(f"No incident {incident_id}")
        logs = conn.execute(
            "SELECT system, content FROM logs WHERE incident_id = %s ORDER BY id", (incident_id,)
        ).fetchall()
    return {"id": row[0], "subject": row[1], "body": row[2],
            "logs": [{"system": s, "content": c} for s, c in logs]}


def load_runbooks(incident_id: str, use_rag: bool = True, k: int = RAG_K) -> list[dict]:
    """The runbooks the model may choose from.

    use_rag=True:  the top-k from the pgvector search, with their full text.
    use_rag=False: all runbooks, ID and title only (the baseline for Week 5).
    """
    with connect() as conn:
        if not use_rag:
            rows = conn.execute("SELECT id, title FROM runbooks ORDER BY id").fetchall()
            return [{"runbook_id": i, "title": t, "content": None} for i, t in rows]
        from src.rag import search_incident  # imported here: loading the embedding model is slow
        hits = search_incident(incident_id, k=k)
        text = dict(conn.execute("SELECT id, content FROM runbooks WHERE id = ANY(%s)",
                                 ([h["runbook_id"] for h in hits],)).fetchall())
    return [{"runbook_id": h["runbook_id"], "title": h["title"], "content": text[h["runbook_id"]],
             "similarity": h["similarity"]} for h in hits]


def build_user_message(incident: dict, runbooks: list[dict] | None = None) -> str:
    """Ticket text, each log with numbered lines (L1, L2, ...) so they can be cited,
    then the runbooks to choose from."""
    body = incident["body"].replace("<br>", "\n").strip()
    parts = [f"Ticket {incident['id']}", f"Subject: {incident['subject']}", f"Body:\n{body}"]
    if not incident["logs"]:
        parts.append("Logs: none attached.")
    for n, log in enumerate(incident["logs"], start=1):
        lines = log["content"].split("\n")
        numbered = "\n".join(f"L{i}: {line}" for i, line in enumerate(lines, start=1))
        parts.append(f"Log {n} ({log['system']}):\n{numbered}")
    if runbooks is not None:
        if runbooks and runbooks[0]["content"]:
            docs = [f"=== {rb['runbook_id']} ===\n{rb['content'].strip()}" for rb in runbooks]
            parts.append("Runbooks (found by search, may not all apply):\n\n" + "\n\n".join(docs))
        else:
            parts.append("Runbooks (ID: title):\n"
                         + "\n".join(f"{rb['runbook_id']}: {rb['title']}" for rb in runbooks))
    return "\n\n".join(parts)


def check_answer(data) -> dict:
    """Accept the model's JSON only if it follows the rules. Raises ValueError otherwise."""
    if not isinstance(data, dict):
        raise ValueError(f"expected a JSON object, got {type(data).__name__}")
    severity = str(data.get("severity", "")).strip().upper()
    category = str(data.get("category", "")).strip().lower()
    if severity not in SEVERITIES:
        raise ValueError(f"invalid severity {data.get('severity')!r}")
    if category not in CATEGORIES:
        raise ValueError(f"invalid category {data.get('category')!r}")
    evidence = data.get("evidence") or []
    if not isinstance(evidence, list):
        raise ValueError("evidence must be a list")
    # A cut-off answer can still be valid JSON, so check that the later parts are there too.
    missing = [key for key in ("root_cause", "fix_steps") if not data.get(key)]
    if missing:
        raise ValueError(f"incomplete answer: no {' or '.join(missing)}")
    return {"severity": severity, "category": category,
            "reasoning": str(data.get("reasoning", "")).strip(),
            "root_cause": str(data.get("root_cause", "")).strip(),
            "evidence": evidence,
            "runbook_ids": data.get("runbook_ids") or [],
            "fix_steps": data.get("fix_steps") or []}


# Words that mean a step changes something. If the model calls such a step "safe",
# we overrule it: a human must approve anything that could break things.
RISKY_WORDS = re.compile(
    r"\b(restart|reboot|kill|terminate|pg_terminate_backend|stop|delete|drop|truncate|remove|rm|"
    r"rollback|roll back|revert|deploy|redeploy|scale|unlock|reset|rotate|change|update|edit|set|"
    r"alter|grant|revoke|block|ban|disable|enable|failover|promote|restore|apply|install|replace|"
    r"raise|increase|decrease|flush|purge|clear)\b", re.IGNORECASE)
MAX_STEPS = 6


def check_fix_steps(steps, picked: list[str]) -> list[dict]:
    """Clean up the model's fix steps and make the risk labels trustworthy.

    Each step comes back as {action, runbook, risk, from_picked, risk_raised}:
      from_picked  - the step cites a runbook the model picked (False = from nowhere)
      risk_raised  - the model said "safe" but the action changes something, so we
                     changed it to "needs-approval" (we never lower a risk)
    """
    if not isinstance(steps, list):
        steps = [steps]
    checked = []
    for step in steps:
        if not isinstance(step, dict):
            step = {"action": step}
        action = str(step.get("action") or "").strip()
        if not action:
            continue
        runbook = step.get("runbook")
        runbook = str(runbook).strip().upper() if runbook not in (None, "", "null") else None
        risk = str(step.get("risk") or "").strip().lower()
        risk_raised = False
        if risk not in ("safe", "needs-approval"):
            risk = "needs-approval"            # unknown label: assume the worst
        elif risk == "safe" and RISKY_WORDS.search(action):
            risk, risk_raised = "needs-approval", True
        checked.append({"action": action, "runbook": runbook, "risk": risk,
                        "from_picked": runbook in picked, "risk_raised": risk_raised})
    return checked[:MAX_STEPS]


def check_runbooks(picked, allowed: list[str]) -> tuple[list[str], list[str]]:
    """Keep the picks that were offered (in order, no repeats, at most MAX_PICKS).
    Returns (valid, invalid); an invalid ID is one the model made up or was not shown."""
    if not isinstance(picked, list):
        picked = [picked]
    valid, invalid = [], []
    for rb in picked:
        rb = str(rb).strip().upper()
        if rb in allowed and rb not in valid:
            valid.append(rb)
        elif rb not in allowed:
            invalid.append(rb)
    return valid[:MAX_PICKS], invalid


MIN_QUOTE_CHARS = 20   # a quote like "ERROR" proves nothing; it must be a real piece of a line


def _norm(text: str) -> str:
    """Compare text loosely on spacing only: collapse runs of whitespace."""
    return re.sub(r"\s+", " ", str(text)).strip()


def _is_quote_of(quote: str, line: str) -> bool:
    q, l = _norm(quote), _norm(line)
    if not q or not l:
        return False
    return q == l or (len(q) >= MIN_QUOTE_CHARS and q in l)


def check_evidence(evidence: list, logs: list[dict]) -> list[dict]:
    """The hallucination check. For every cited line, look it up in the real logs.

    status:
      exact      - the quote is on the line the model pointed at
      misplaced  - the quote is real, but on a different line or log (a pointing slip)
      not_found  - the quote is not in any log: invented or reworded (a hallucination)
    """
    log_lines = [log["content"].split("\n") for log in logs]
    checked = []
    for item in evidence:
        item = item if isinstance(item, dict) else {"quote": item}
        quote = re.sub(r"^\s*L\d+:\s*", "", str(item.get("quote", "")))  # drop a copied "L3: " prefix
        try:
            log_no, line_no = int(item.get("log")), int(item.get("line"))
        except (TypeError, ValueError):
            log_no = line_no = None
        status, found = "not_found", None
        if (log_no and line_no and 1 <= log_no <= len(log_lines)
                and 1 <= line_no <= len(log_lines[log_no - 1])
                and _is_quote_of(quote, log_lines[log_no - 1][line_no - 1])):
            status, found = "exact", (log_no, line_no)
        else:
            for li, lines in enumerate(log_lines, start=1):
                for ni, line in enumerate(lines, start=1):
                    if _is_quote_of(quote, line):
                        status, found = "misplaced", (li, ni)
                        break
                if found:
                    break
        full_line = log_lines[found[0] - 1][found[1] - 1] if found else None
        checked.append({"log": log_no, "line": line_no, "quote": quote,
                        "status": status, "found_at": found, "full_line": full_line})
    return checked


def triage(incident_id: str, model: str | None = None, prompt_version: str = PROMPT_VERSION,
           use_rag: bool = True, run_label: str | None = None) -> dict:
    """Triage one incident and save the run. Returns the saved result."""
    model = model or DEFAULT_MODEL
    incident = load_incident(incident_id)
    runbooks = load_runbooks(incident_id, use_rag=use_rag)
    offered = [rb["runbook_id"] for rb in runbooks]
    messages = [
        {"role": "system", "content": load_prompt(prompt_version)},
        {"role": "user", "content": build_user_message(incident, runbooks)},
    ]
    result = {"incident_id": incident_id, "model": model, "prompt_version": prompt_version,
              "severity": None, "category": None, "reasoning": "", "root_cause": "",
              "evidence": [], "evidence_found": None, "evidence_total": None, "error": None,
              "use_rag": use_rag, "retrieved_ids": offered if use_rag else [],
              "runbook_ids": [], "invalid_runbook_ids": [], "fix_steps": [],
              "raw_output": None, "prompt_tokens": None, "completion_tokens": None,
              "cost_usd": None, "latency_s": None}
    try:
        reply = chat(messages, model=model, json_mode=True, max_tokens=MAX_TOKENS)
        result.update(raw_output=reply.text, model=reply.model, latency_s=reply.latency_s,
                      prompt_tokens=reply.prompt_tokens, completion_tokens=reply.completion_tokens,
                      cost_usd=reply.cost_usd)
        result.update(check_answer(reply.data))
        result["evidence"] = check_evidence(result["evidence"], incident["logs"])
        result["evidence_total"] = len(result["evidence"])
        result["evidence_found"] = sum(e["status"] != "not_found" for e in result["evidence"])
        result["runbook_ids"], result["invalid_runbook_ids"] = check_runbooks(result["runbook_ids"], offered)
        result["fix_steps"] = check_fix_steps(result["fix_steps"], result["runbook_ids"])
    except Exception as e:  # keep going: a failed answer is data too
        result["error"] = f"{type(e).__name__}: {e}"[:500]

    with connect() as conn:
        result["run_id"] = conn.execute(
            """
            INSERT INTO triage_runs (run_label, incident_id, model, prompt_version, use_rag, severity, category,
                                     reasoning, root_cause, evidence, evidence_found, evidence_total,
                                     runbook_ids, retrieved_ids, invalid_runbook_ids, fix_steps,
                                     raw_output, prompt_tokens, completion_tokens, cost_usd, latency_s)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (run_label, incident_id, result["model"], prompt_version, use_rag, result["severity"], result["category"],
             result["reasoning"] or None, result["root_cause"] or None,
             json.dumps(result["evidence"]) if result["error"] is None else None,
             result["evidence_found"], result["evidence_total"],
             result["runbook_ids"], result["retrieved_ids"], result["invalid_runbook_ids"],
             json.dumps(result["fix_steps"]) if result["error"] is None else None,
             result["raw_output"] if result["error"] is None else f"ERROR {result['error']}\n{result['raw_output'] or ''}",
             result["prompt_tokens"], result["completion_tokens"], result["cost_usd"], result["latency_s"]),
        ).fetchone()[0]
    return result


def run_copilot(incident_id: str, model: str | None = None, use_rag: bool = True) -> dict:
    """The whole copilot in one call: triage, diagnosis, runbooks and fix steps.

    Runs (and saves) a triage, then groups the answer into the four parts an
    engineer reviews. The API and UI (Week 4) call this.
    """
    r = triage(incident_id, model=model, use_rag=use_rag)
    return {
        "incident_id": incident_id,
        "run_id": r["run_id"],
        "ok": r["error"] is None,
        "error": r["error"],
        "triage": {"severity": r["severity"], "category": r["category"], "reasoning": r["reasoning"]},
        "diagnosis": {"root_cause": r["root_cause"], "evidence": r["evidence"],
                      "evidence_found": r["evidence_found"], "evidence_total": r["evidence_total"]},
        "runbooks": {"picked": r["runbook_ids"], "retrieved": r["retrieved_ids"],
                     "invalid": r["invalid_runbook_ids"]},
        "fix_steps": r["fix_steps"],
        "meta": {"model": r["model"], "prompt_version": r["prompt_version"], "use_rag": use_rag,
                 "prompt_tokens": r["prompt_tokens"], "completion_tokens": r["completion_tokens"],
                 "cost_usd": r["cost_usd"], "latency_s": r["latency_s"]},
    }


def _print(r: dict) -> None:
    if r["error"]:
        print(f"  {r['incident_id']}  FAILED  {r['error'][:90]}")
        return
    cost = "free" if not r["cost_usd"] else f"${r['cost_usd']:.5f}"
    print(f"  {r['incident_id']}  {r['severity']}  {r['category']:<12} "
          f"{r['latency_s']:>5.1f}s  {r['prompt_tokens']:>5}+{r['completion_tokens']:<4} tok  {cost}")
    print(f"           cause: {r['root_cause'][:110]}")
    marks = {"exact": "ok", "misplaced": "moved", "not_found": "NOT IN LOG"}
    for e in r["evidence"]:
        print(f"           [{marks[e['status']]:>10}] log {e['log']} L{e['line']}: {e['quote'][:80]}")
    if r["evidence_total"]:
        print(f"           evidence: {r['evidence_found']}/{r['evidence_total']} lines found in the logs")
    if r["use_rag"]:
        print(f"           search:   {', '.join(r['retrieved_ids'])}")
    print(f"           picked:   {', '.join(r['runbook_ids']) or '(none)'}"
          + (f"   INVALID: {', '.join(r['invalid_runbook_ids'])}" if r["invalid_runbook_ids"] else ""))
    for n, step in enumerate(r["fix_steps"], start=1):
        flag = "APPROVE" if step["risk"] == "needs-approval" else "safe"
        note = " (raised from safe)" if step["risk_raised"] else ""
        src = step["runbook"] or "no runbook"
        if step["runbook"] and not step["from_picked"]:
            src += ", not picked"
        print(f"           {n}. [{flag:>7}] {step['action'][:95]}  <{src}>{note}")


def all_incident_ids() -> list[str]:
    with connect() as conn:
        return [r[0] for r in conn.execute("SELECT id FROM incidents ORDER BY id").fetchall()]


def done_in_label(run_label: str) -> set[str]:
    """Incidents that already have a complete answer under this label (so a rerun can skip them)."""
    with connect() as conn:
        rows = conn.execute("SELECT DISTINCT incident_id FROM triage_runs "
                            "WHERE run_label = %s AND severity IS NOT NULL "
                            "AND jsonb_array_length(fix_steps) > 0", (run_label,)).fetchall()
    return {r[0] for r in rows}


STOP_AFTER_FAILURES = 3   # in a row: usually a rate limit or an outage, so stop and resume later


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Triage incidents with an LLM.")
    parser.add_argument("incident_ids", nargs="*", help="e.g. OWN-004 PUB-009")
    parser.add_argument("--batch", action="store_true", help="run the 10-incident sample")
    parser.add_argument("--all", action="store_true", help="run all incidents (use with --label)")
    parser.add_argument("--label", default=None,
                        help="name for this run, e.g. v1-nemotron-rag; rerunning a label skips finished incidents")
    parser.add_argument("--model", default=None, help=f"OpenRouter model id (default {DEFAULT_MODEL})")
    parser.add_argument("--no-rag", action="store_true", help="give only the runbook list, no search")
    parser.add_argument("--pause", type=float, default=3.0, help="seconds between calls (free-tier limits)")
    args = parser.parse_args()

    ids = all_incident_ids() if args.all else SAMPLE if args.batch else args.incident_ids
    if not ids:
        parser.error("give incident ids, --batch or --all")
    if args.all and not args.label:
        parser.error("--all needs --label, so the run can be resumed and evaluated as one set")
    if args.label:
        done = done_in_label(args.label)
        if done:
            print(f"Label {args.label!r}: {len(done)} already done, skipping them.")
        ids = [i for i in ids if i not in done]
        if not ids:
            print("Nothing left to run.")
            raise SystemExit(0)
    print(f"Model: {args.model or DEFAULT_MODEL}   prompt: {PROMPT_VERSION}   "
          f"runbooks: {'list only (no RAG)' if args.no_rag else f'top {RAG_K} from search (RAG)'}\n")
    results, failures_in_a_row = [], 0
    for n, incident_id in enumerate(ids):
        if n:
            time.sleep(args.pause)
        print(f"[{n + 1}/{len(ids)}]", end="")
        results.append(triage(incident_id, model=args.model, use_rag=not args.no_rag,
                              run_label=args.label))
        _print(results[-1])
        failures_in_a_row = failures_in_a_row + 1 if results[-1]["error"] else 0
        if failures_in_a_row >= STOP_AFTER_FAILURES:
            print(f"\nStopped: {STOP_AFTER_FAILURES} failures in a row (rate limit or outage?). "
                  "Wait a few minutes, then run the same command again to resume.")
            break
    ok = [r for r in results if not r["error"]]
    print(f"\n{len(ok)}/{len(results)} valid answers saved to triage_runs.")
    total = sum(r["evidence_total"] or 0 for r in ok)
    if total:
        found = sum(r["evidence_found"] for r in ok)
        print(f"Cited lines found in the logs: {found}/{total} "
              f"(hallucination rate {100 * (total - found) / total:.0f}%)")
    if ok and any(r["cost_usd"] for r in ok):
        print(f"Total cost: ${sum(r['cost_usd'] or 0 for r in ok):.5f}")
    if args.label:
        left = len(set(all_incident_ids() if args.all else ids) - done_in_label(args.label))
        print(f"Label {args.label!r}: {left} incident(s) still without a valid answer."
              + ("  Run the same command again to retry them." if left else "  Complete."))
