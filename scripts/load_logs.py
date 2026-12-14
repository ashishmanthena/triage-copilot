"""
Load the Loghub snippets you attached to tickets into the `logs` table.

Reads:  data/logs/loghub_snippets.json  (from cut_log_snippets.py)
        data/logs/attachments.json      (which snippet goes with which ticket)

Run:  python scripts/load_logs.py

Safe to run again: it first removes the Loghub rows it loaded last time, then
loads the current attachments. So after editing attachments.json, just re-run.
Everything happens in one transaction: if anything fails, nothing changes.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.db import connect, init_db  # noqa: E402

SNIPPETS = Path("data/logs/loghub_snippets.json")
ATTACHMENTS = Path("data/logs/attachments.json")
SOURCE = "Loghub (logpai/loghub), research use"


def main() -> None:
    snippets = {s["id"]: s for s in json.loads(SNIPPETS.read_text())}
    attachments = json.loads(ATTACHMENTS.read_text())["attachments"]

    # Catch typos before touching the database.
    unknown = [a["log_id"] for a in attachments if a["log_id"] not in snippets]
    if unknown:
        sys.exit(f"Unknown log ids in {ATTACHMENTS}: {unknown}")

    init_db()  # makes sure the snippet_id column exists

    with connect() as conn:
        known_ids = {r[0] for r in conn.execute("SELECT id FROM incidents")}
        missing = [a["incident_id"] for a in attachments if a["incident_id"] not in known_ids]
        if missing:
            sys.exit(f"These tickets are not in the database yet: {missing}\n"
                     "Run: python scripts/load_tickets.py")

        conn.execute("DELETE FROM logs WHERE source = %s", (SOURCE,))
        with conn.cursor() as cur:
            for a in attachments:
                s = snippets[a["log_id"]]
                cur.execute(
                    "INSERT INTO logs (incident_id, system, source, content, snippet_id) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (a["incident_id"], s["system"], SOURCE, s["content"], s["id"]),
                )

        n_logs, n_tickets = conn.execute(
            "SELECT count(*), count(DISTINCT incident_id) FROM logs"
        ).fetchone()
    print(f"Loaded {len(attachments)} Loghub snippets.")
    print(f"logs table now holds {n_logs} snippets, attached to {n_tickets} tickets.")


if __name__ == "__main__":
    main()
