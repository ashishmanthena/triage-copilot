"""
src/triage.py - ask a model to triage one incident, check its answer, save it.

  python -m src.triage OWN-004                 triage one incident (default model)
  python -m src.triage OWN-004 --model X       ...with a specific OpenRouter model
  python -m src.triage --batch                 the 10-incident sample (5 own + 5 public)

Every answer, good or bad, is saved to `triage_runs` with the model, prompt
version, tokens, cost and latency, so Week 5 can compare models fairly.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from src.db import connect
from src.llm import DEFAULT_MODEL, chat

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
PROMPT_VERSION = "v1"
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


def build_user_message(incident: dict) -> str:
    """Ticket text, then each log with numbered lines (L1, L2, ...) so they can be cited."""
    body = incident["body"].replace("<br>", "\n").strip()
    parts = [f"Ticket {incident['id']}", f"Subject: {incident['subject']}", f"Body:\n{body}"]
    if not incident["logs"]:
        parts.append("Logs: none attached.")
    for n, log in enumerate(incident["logs"], start=1):
        lines = log["content"].split("\n")
        numbered = "\n".join(f"L{i}: {line}" for i, line in enumerate(lines, start=1))
        parts.append(f"Log {n} ({log['system']}):\n{numbered}")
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
    return {"severity": severity, "category": category,
            "reasoning": str(data.get("reasoning", "")).strip()}


def triage(incident_id: str, model: str | None = None, prompt_version: str = PROMPT_VERSION) -> dict:
    """Triage one incident and save the run. Returns the saved result."""
    model = model or DEFAULT_MODEL
    incident = load_incident(incident_id)
    messages = [
        {"role": "system", "content": load_prompt(prompt_version)},
        {"role": "user", "content": build_user_message(incident)},
    ]
    result = {"incident_id": incident_id, "model": model, "prompt_version": prompt_version,
              "severity": None, "category": None, "reasoning": "", "error": None,
              "raw_output": None, "prompt_tokens": None, "completion_tokens": None,
              "cost_usd": None, "latency_s": None}
    try:
        reply = chat(messages, model=model, json_mode=True)
        result.update(raw_output=reply.text, model=reply.model, latency_s=reply.latency_s,
                      prompt_tokens=reply.prompt_tokens, completion_tokens=reply.completion_tokens,
                      cost_usd=reply.cost_usd)
        result.update(check_answer(reply.data))
    except Exception as e:  # keep going: a failed answer is data too
        result["error"] = f"{type(e).__name__}: {e}"[:500]

    with connect() as conn:
        result["run_id"] = conn.execute(
            """
            INSERT INTO triage_runs (incident_id, model, prompt_version, use_rag, severity, category,
                                     root_cause, raw_output, prompt_tokens, completion_tokens,
                                     cost_usd, latency_s)
            VALUES (%s, %s, %s, false, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (incident_id, result["model"], prompt_version, result["severity"], result["category"],
             result["reasoning"] or None,
             result["raw_output"] if result["error"] is None else f"ERROR {result['error']}\n{result['raw_output'] or ''}",
             result["prompt_tokens"], result["completion_tokens"], result["cost_usd"], result["latency_s"]),
        ).fetchone()[0]
    return result


def _print(r: dict) -> None:
    if r["error"]:
        print(f"  {r['incident_id']}  FAILED  {r['error'][:90]}")
        return
    cost = "free" if not r["cost_usd"] else f"${r['cost_usd']:.5f}"
    print(f"  {r['incident_id']}  {r['severity']}  {r['category']:<12} "
          f"{r['latency_s']:>5.1f}s  {r['prompt_tokens']:>5}+{r['completion_tokens']:<4} tok  {cost}")
    print(f"           {r['reasoning'][:110]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Triage incidents with an LLM.")
    parser.add_argument("incident_ids", nargs="*", help="e.g. OWN-004 PUB-009")
    parser.add_argument("--batch", action="store_true", help="run the 10-incident sample")
    parser.add_argument("--model", default=None, help=f"OpenRouter model id (default {DEFAULT_MODEL})")
    parser.add_argument("--pause", type=float, default=3.0, help="seconds between calls (free-tier limits)")
    args = parser.parse_args()

    ids = SAMPLE if args.batch else args.incident_ids
    if not ids:
        parser.error("give incident ids, or --batch")
    print(f"Model: {args.model or DEFAULT_MODEL}   prompt: {PROMPT_VERSION}\n")
    results = []
    for n, incident_id in enumerate(ids):
        if n:
            time.sleep(args.pause)
        results.append(triage(incident_id, model=args.model))
        _print(results[-1])
    ok = [r for r in results if not r["error"]]
    print(f"\n{len(ok)}/{len(results)} valid answers saved to triage_runs.")
    if ok and any(r["cost_usd"] for r in ok):
        print(f"Total cost: ${sum(r['cost_usd'] or 0 for r in ok):.5f}")
