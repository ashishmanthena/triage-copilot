"""
Load data/golden/golden.json into the `golden_labels` table.

The labelling tool saves to both places. This script is for a fresh setup
(new machine, or after `docker compose down -v`), where the database is empty
but the labels are safe in git.

Run:  python scripts/load_golden.py      (after load_tickets.py)
Safe to run again: labels are upserted.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.db import connect  # noqa: E402

GOLDEN = Path("data/golden/golden.json")


def main() -> None:
    labels = json.loads(GOLDEN.read_text())
    with connect() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO golden_labels (incident_id, severity, category, root_cause, evidence_lines, runbook_ids)
                VALUES (%(incident_id)s, %(severity)s, %(category)s, %(root_cause)s,
                        %(evidence_lines)s, %(runbook_ids)s)
                ON CONFLICT (incident_id) DO UPDATE SET
                    severity = EXCLUDED.severity, category = EXCLUDED.category,
                    root_cause = EXCLUDED.root_cause, evidence_lines = EXCLUDED.evidence_lines,
                    runbook_ids = EXCLUDED.runbook_ids
                """,
                labels,
            )
        total = conn.execute("SELECT count(*) FROM golden_labels").fetchone()[0]
    print(f"Loaded {len(labels)} golden labels; golden_labels table holds {total}.")


if __name__ == "__main__":
    main()
