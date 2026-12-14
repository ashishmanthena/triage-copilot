"""
Load all log snippets into the `logs` table.

Reads:  data/logs/loghub_snippets.json  (public Loghub snippets, from cut_log_snippets.py)
        data/logs/attachments.json      (which Loghub snippet goes with which public ticket)
        data/logs/own_logs.json         (synthetic logs for your own tickets, from
                                         make_own_logs.py; each names its own ticket)

Run:  python scripts/load_logs.py

Safe to run again: it first removes the rows it loaded last time, then loads the
current files. So after editing any of them, just re-run.
Everything happens in one transaction: if anything fails, nothing changes.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.db import connect, init_db  # noqa: E402

LOGHUB_SNIPPETS = Path("data/logs/loghub_snippets.json")
ATTACHMENTS = Path("data/logs/attachments.json")
OWN_LOGS = Path("data/logs/own_logs.json")
LOGHUB_SOURCE = "Loghub (logpai/loghub), research use"


def collect_rows() -> list[dict]:
    """Every log row to load: {incident_id, system, source, content, snippet_id}."""
    rows = []

    # 1. Public Loghub snippets, paired with tickets in attachments.json
    snippets = {s["id"]: s for s in json.loads(LOGHUB_SNIPPETS.read_text())}
    for a in json.loads(ATTACHMENTS.read_text())["attachments"]:
        if a["log_id"] not in snippets:
            sys.exit(f"Unknown log id in {ATTACHMENTS}: {a['log_id']}")
        s = snippets[a["log_id"]]
        rows.append({"incident_id": a["incident_id"], "system": s["system"],
                     "source": LOGHUB_SOURCE, "content": s["content"], "snippet_id": s["id"]})

    # 2. Synthetic logs for your own tickets (each already names its ticket)
    if OWN_LOGS.exists():
        for s in json.loads(OWN_LOGS.read_text()):
            rows.append({"incident_id": s["incident_id"], "system": s["system"],
                         "source": s["source"], "content": s["content"], "snippet_id": s["id"]})
    return rows


def main() -> None:
    rows = collect_rows()
    init_db()  # makes sure the snippet_id column exists

    with connect() as conn:
        known_ids = {r[0] for r in conn.execute("SELECT id FROM incidents")}
        missing = sorted({r["incident_id"] for r in rows} - known_ids)
        if missing:
            sys.exit(f"These tickets are not in the database yet: {missing}\n"
                     "Run: python scripts/load_tickets.py")

        sources = sorted({r["source"] for r in rows} | {LOGHUB_SOURCE})
        conn.execute("DELETE FROM logs WHERE source = ANY(%s)", (sources,))
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO logs (incident_id, system, source, content, snippet_id) "
                "VALUES (%(incident_id)s, %(system)s, %(source)s, %(content)s, %(snippet_id)s)",
                rows,
            )

        print(f"Loaded {len(rows)} log snippets:")
        for source, n in conn.execute(
            "SELECT source, count(*) FROM logs GROUP BY source ORDER BY source"
        ):
            print(f"  {n:>3}  {source}")
        n_logs, n_tickets = conn.execute(
            "SELECT count(*), count(DISTINCT incident_id) FROM logs"
        ).fetchone()
    print(f"\nlogs table now holds {n_logs} snippets, attached to {n_tickets} tickets.")


if __name__ == "__main__":
    main()
