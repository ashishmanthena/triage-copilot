"""Checks on the database. Skipped automatically if Docker isn't running."""

import psycopg
import pytest

pytestmark = pytest.mark.db

TABLES = {"incidents", "logs", "golden_labels", "runbooks", "runbook_chunks",
          "triage_runs", "approvals", "eval_runs"}


def test_all_tables_exist(conn):
    rows = conn.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
    ).fetchall()
    assert TABLES <= {r[0] for r in rows}


def test_pgvector_is_enabled(conn):
    assert conn.execute("SELECT 1 FROM pg_extension WHERE extname = 'vector'").fetchone()


@pytest.mark.parametrize("table, expected", [
    ("incidents", 50), ("logs", 30), ("runbooks", 22), ("golden_labels", 50),
])
def test_data_is_loaded(conn, table, expected):
    assert conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == expected


def test_every_runbook_chunk_has_an_embedding(conn):
    total, embedded, runbooks = conn.execute(
        "SELECT count(*), count(embedding), count(DISTINCT runbook_id) FROM runbook_chunks"
    ).fetchone()
    assert total > 0 and total == embedded and runbooks == 22


def test_database_rejects_an_invalid_severity(conn):
    """The CHECK rule must stop bad labels. Done inside a transaction that is undone."""
    with pytest.raises(psycopg.errors.CheckViolation):
        with conn.transaction():
            conn.execute(
                "INSERT INTO triage_runs (incident_id, model, prompt_version, use_rag, severity) "
                "VALUES ('OWN-001', 'test', 'test', false, 'P9')"
            )
