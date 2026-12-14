"""
Load every ticket file in data/tickets/ into the `incidents` table.

Run:  python scripts/load_tickets.py

Safe to run again: a ticket that is already there is updated, not duplicated
(that is what "ON CONFLICT ... DO UPDATE" does). So after you edit a JSON file,
just run this again.

Note: `category_guess` from the picker is NOT loaded. It was only a keyword
guess for variety; the real category comes from your golden labels.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so "src" can be imported
from src.db import connect  # noqa: E402

TICKETS_DIR = Path("data/tickets")

UPSERT = """
INSERT INTO incidents (id, source, source_row, subject, body, queue, dataset_priority, tags)
VALUES (%(id)s, %(source)s, %(source_row)s, %(subject)s, %(body)s, %(queue)s,
        %(dataset_priority)s, %(tags)s)
ON CONFLICT (id) DO UPDATE SET
    source = EXCLUDED.source, source_row = EXCLUDED.source_row,
    subject = EXCLUDED.subject, body = EXCLUDED.body, queue = EXCLUDED.queue,
    dataset_priority = EXCLUDED.dataset_priority, tags = EXCLUDED.tags
"""


def normalise(ticket: dict) -> dict:
    """Fill in optional fields, so every ticket file can be loaded the same way."""
    return {
        "id": ticket["id"],
        "source": ticket["source"],
        "source_row": ticket.get("source_row"),
        "subject": ticket["subject"],
        "body": ticket["body"],
        "queue": ticket.get("queue"),
        "dataset_priority": ticket.get("dataset_priority"),
        "tags": ticket.get("tags", []),
    }


def main() -> None:
    files = sorted(TICKETS_DIR.glob("*.json"))
    if not files:
        sys.exit(f"No ticket files found in {TICKETS_DIR}/")

    with connect() as conn:
        for path in files:
            tickets = [normalise(t) for t in json.loads(path.read_text())]
            with conn.cursor() as cur:
                cur.executemany(UPSERT, tickets)
            print(f"{path.name}: {len(tickets)} tickets loaded")

        total = conn.execute("SELECT count(*) FROM incidents").fetchone()[0]
    print(f"\nincidents table now holds {total} tickets")


if __name__ == "__main__":
    main()
