"""Checks on chunking (no database) and on search (needs the database + model)."""

import pytest

from src.rag import chunk_runbook

SAMPLE = """# Disk full

## Symptoms
- Uploads fail.

## Log signs
- `No space left on device`
"""


def test_chunk_runbook_makes_one_chunk_per_section():
    chunks = chunk_runbook("Disk full (No space left on device)", SAMPLE)
    assert len(chunks) == 2
    assert chunks[0].startswith("Disk full (No space left on device). Symptoms:")
    assert "No space left on device" in chunks[1]


@pytest.mark.db
@pytest.mark.parametrize("query, expected", [
    ("FATAL: sorry, too many clients already", "RB-DB-CONNECTIONS"),
    ("certificate has expired", "RB-NET-TLS"),
    ("pods keep restarting after the release", "RB-APP-BAD-DEPLOY"),
])
def test_search_puts_the_obvious_runbook_first(conn, query, expected):
    from src.rag import search

    assert search(query)[0]["runbook_id"] == expected


@pytest.mark.db
def test_search_incident_finds_golden_runbook_in_top3(conn, golden):
    """Retrieval sanity check on the own tickets (clear logs): golden runbook in the top 3."""
    from src.rag import search_incident

    own = [g for g in golden if g["incident_id"].startswith("OWN-")]
    hits = sum(
        bool({r["runbook_id"] for r in search_incident(g["incident_id"])} & set(g["runbook_ids"]))
        for g in own
    )
    assert hits >= 13, f"only {hits}/15 own tickets had the golden runbook in the top 3"
