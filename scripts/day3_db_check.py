"""
Day 3 check: can Python reach Postgres (running in Docker) and use pgvector?

Start the database first:  docker compose up -d
Run:                       python scripts/day3_db_check.py
"""

import os
import sys

import numpy as np
import psycopg
from dotenv import load_dotenv
from pgvector.psycopg import register_vector

load_dotenv()  # reads DATABASE_URL from .env
url = os.getenv("DATABASE_URL")
if not url:
    sys.exit("DATABASE_URL is missing from .env")

try:
    conn = psycopg.connect(url)
except psycopg.OperationalError as e:
    sys.exit(f"Could not connect. Is Docker running? Try: docker compose up -d\n{e}")

with conn:
    # 1. Which Postgres are we talking to?
    version = conn.execute("SELECT version()").fetchone()[0]
    print("Connected:", version.split(",")[0])

    # 2. Is pgvector switched on?
    ext = conn.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'").fetchone()
    if ext is None:
        sys.exit("pgvector is NOT enabled. Check db/init.sql.")
    print("pgvector version:", ext[0])

    # 3. A tiny vector search, the same idea RAG will use on Day 9.
    #    A temporary table disappears when this script ends.
    register_vector(conn)  # lets us pass numpy arrays as vectors
    conn.execute("CREATE TEMP TABLE demo (name text, embedding vector(3))")
    rows = [
        ("database runbook", np.array([0.9, 0.1, 0.0])),
        ("network runbook", np.array([0.1, 0.9, 0.0])),
        ("access runbook", np.array([0.0, 0.1, 0.9])),
    ]
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO demo VALUES (%s, %s)", rows)

    ticket = np.array([0.8, 0.2, 0.1])  # "pretend" embedding of a DB ticket
    # <=> is cosine distance: smaller = closer in meaning.
    best = conn.execute(
        "SELECT name, round((embedding <=> %s)::numeric, 3) FROM demo ORDER BY embedding <=> %s",
        (ticket, ticket),
    ).fetchall()
    print("Closest to the ticket:")
    for name, dist in best:
        print(f"  {name:<18} distance {dist}")

    assert best[0][0] == "database runbook"
    print("\nPASS: Python can talk to Postgres and pgvector.")
