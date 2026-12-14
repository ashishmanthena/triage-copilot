"""
src/rag.py - Retrieval: find the runbooks that best match an incident.

Three jobs:
  1. chunk   - split each runbook into its sections (Symptoms, Log signs, ...)
  2. embed   - turn text into 384 numbers with all-MiniLM-L6-v2 (runs locally)
  3. search  - find the closest chunks in pgvector, then rank whole runbooks

Commands:
  python -m src.rag index                      embed all runbooks into runbook_chunks
  python -m src.rag search "too many clients"  top 3 runbooks for a piece of text
  python -m src.rag incident OWN-004           top 3 runbooks for a ticket + its logs

Note: MiniLM reads at most 256 tokens (roughly 1,000 characters) per text and
ignores the rest. That is why runbooks are split into sections, and why an
incident is searched as several queries (its text, and each of its logs)
instead of one long string.
"""

from __future__ import annotations

import re
import sys
from functools import lru_cache

import numpy as np

from src.db import connect

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def get_model():
    """Load the embedding model once (about 2 s from the local cache)."""
    from sentence_transformers import SentenceTransformer  # slow import, so done lazily

    try:  # use the cached copy without contacting Hugging Face
        return SentenceTransformer(MODEL_NAME, local_files_only=True)
    except OSError:  # first run on a new machine: download it (~90 MB)
        return SentenceTransformer(MODEL_NAME)


def embed(texts: list[str]) -> np.ndarray:
    """Text -> unit-length vectors, so cosine similarity is a plain dot product."""
    return get_model().encode(texts, normalize_embeddings=True, show_progress_bar=False)


# ---------- 1. chunking ----------

def chunk_runbook(title: str, content: str) -> list[str]:
    """
    One chunk per "## Section". Each chunk starts with the runbook title and the
    section name, so it still makes sense on its own.
    """
    parts = re.split(r"^## ", content, flags=re.MULTILINE)[1:]  # [0] is the "# Heading"
    chunks = []
    for part in parts:
        section, _, body = part.partition("\n")
        chunks.append(f"{title}. {section.strip()}:\n{body.strip()}")
    return chunks


def index_runbooks() -> int:
    """Re-embed every runbook into runbook_chunks. Returns the number of chunks."""
    with connect() as conn:
        runbooks = conn.execute("SELECT id, title, content FROM runbooks ORDER BY id").fetchall()
        rows = [
            (rb_id, i, chunk)
            for rb_id, title, content in runbooks
            for i, chunk in enumerate(chunk_runbook(title, content))
        ]
        vectors = embed([chunk for _, _, chunk in rows])

        conn.execute("DELETE FROM runbook_chunks")  # start fresh: runbooks may have changed
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO runbook_chunks (runbook_id, chunk_index, content, embedding) "
                "VALUES (%s, %s, %s, %s)",
                [(rb_id, i, chunk, vec) for (rb_id, i, chunk), vec in zip(rows, vectors)],
            )
    return len(rows)


# ---------- 2. search ----------

def search(queries: str | list[str], k: int = 3, chunks_per_query: int = 20) -> list[dict]:
    """
    Top-k runbooks for one or more query texts.

    For every query we fetch the closest chunks (cosine distance, `<=>`), then
    score each runbook by its single best-matching chunk across all queries.
    """
    if isinstance(queries, str):
        queries = [queries]
    best: dict[str, dict] = {}
    with connect() as conn:
        for query, vec in zip(queries, embed(queries)):
            rows = conn.execute(
                """
                SELECT c.runbook_id, r.title, c.content, 1 - (c.embedding <=> %s) AS similarity
                FROM runbook_chunks c JOIN runbooks r ON r.id = c.runbook_id
                ORDER BY c.embedding <=> %s
                LIMIT %s
                """,
                (vec, vec, chunks_per_query),
            ).fetchall()
            for rb_id, title, chunk, sim in rows:
                if rb_id not in best or sim > best[rb_id]["similarity"]:
                    section = chunk.split(":\n", 1)[0].removeprefix(f"{title}. ")
                    best[rb_id] = {"runbook_id": rb_id, "title": title,
                                   "similarity": round(float(sim), 3), "matched_section": section}
    return sorted(best.values(), key=lambda r: r["similarity"], reverse=True)[:k]


def incident_queries(incident_id: str) -> list[str]:
    """The texts we search with for a ticket: its subject + body, and each of its logs."""
    with connect() as conn:
        row = conn.execute("SELECT subject, body FROM incidents WHERE id = %s", (incident_id,)).fetchone()
        if row is None:
            raise ValueError(f"No incident {incident_id}")
        logs = [r[0] for r in conn.execute(
            "SELECT content FROM logs WHERE incident_id = %s ORDER BY id", (incident_id,))]
    return [f"{row[0]}\n{row[1]}"] + logs


def search_incident(incident_id: str, k: int = 3) -> list[dict]:
    return search(incident_queries(incident_id), k=k)


# ---------- command line ----------

def _print(results: list[dict]) -> None:
    for n, r in enumerate(results, start=1):
        print(f"  {n}. {r['runbook_id']:<20} similarity {r['similarity']:.3f}  (via {r['matched_section']})")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "index":
        print(f"Embedded {index_runbooks()} chunks into runbook_chunks.")
    elif command == "search" and len(sys.argv) > 2:
        _print(search(" ".join(sys.argv[2:])))
    elif command == "incident" and len(sys.argv) > 2:
        _print(search_incident(sys.argv[2]))
    else:
        print(__doc__)
