"""Shared test setup: data loaded from the JSON files, and a database connection."""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def load(path: str):
    return json.loads((ROOT / path).read_text())


@pytest.fixture(scope="session")
def tickets() -> dict[str, dict]:
    """All tickets from data/tickets/*.json, by id."""
    out = {}
    for f in sorted((ROOT / "data/tickets").glob("*.json")):
        for t in json.loads(f.read_text()):
            out[t["id"]] = t
    return out


@pytest.fixture(scope="session")
def logs_by_incident() -> dict[str, list[str]]:
    """Log text for each incident, built from the files (same rules as load_logs.py)."""
    snippets = {s["id"]: s for s in load("data/logs/loghub_snippets.json")}
    out: dict[str, list[str]] = {}
    for a in load("data/logs/attachments.json")["attachments"]:
        out.setdefault(a["incident_id"], []).append(snippets[a["log_id"]]["content"])
    for s in load("data/logs/own_logs.json"):
        out.setdefault(s["incident_id"], []).append(s["content"])
    return out


@pytest.fixture(scope="session")
def runbook_index() -> dict[str, dict]:
    return {r["id"]: r for r in load("data/runbooks/index.json")}


@pytest.fixture(scope="session")
def golden() -> list[dict]:
    return load("data/golden/golden.json")


@pytest.fixture(scope="session")
def conn():
    """A database connection, or skip the test if Docker isn't running."""
    from src.db import connect

    try:
        c = connect()
    except RuntimeError as e:
        pytest.skip(str(e))
    yield c
    c.close()
