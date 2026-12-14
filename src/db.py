"""
src/db.py - the ONE place in this project that opens a database connection.

Like src/llm.py does for models, every other file imports from here:

    from src.db import connect
    with connect() as conn:
        rows = conn.execute("SELECT id, subject FROM incidents").fetchall()

Create (or update) the tables:   python -m src.db
"""

from __future__ import annotations

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from pgvector.psycopg import register_vector

load_dotenv()

SCHEMA_FILE = Path(__file__).resolve().parent.parent / "db" / "schema.sql"


def connect() -> psycopg.Connection:
    """
    Open a connection to Postgres.

    Use it in a `with` block: the changes are saved (committed) when the
    block ends normally, and undone (rolled back) if an error happens inside.
    """
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is missing. Copy it from .env.example into .env")
    try:
        conn = psycopg.connect(url)
    except psycopg.OperationalError as e:
        raise RuntimeError(
            "Could not reach the database. Is Docker running? Try: docker compose up -d"
        ) from e
    register_vector(conn)  # lets us pass numpy arrays as pgvector vectors
    return conn


def init_db() -> list[str]:
    """Run db/schema.sql (safe to repeat) and return the names of the tables."""
    with connect() as conn:
        conn.execute(SCHEMA_FILE.read_text())
        rows = conn.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' ORDER BY table_name"
        ).fetchall()
    return [r[0] for r in rows]


if __name__ == "__main__":
    tables = init_db()
    print(f"Database ready: {len(tables)} tables")
    for name in tables:
        print("  -", name)
