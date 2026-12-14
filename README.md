# AI Incident Triage Copilot

An AI assistant that helps IT support engineers diagnose and fix software
incidents faster, and only gets updated when tests prove a new version is better.

Given a support ticket plus logs, the copilot:
1. Classifies severity (P1–P4) and category (network, database, application, access, other)
2. Summarizes the logs into a likely root cause, citing key log lines
3. Retrieves the most relevant runbooks (fix guides) using RAG
4. Suggests fix steps. An engineer approves them; the AI never acts on its own.

All data is public or synthetic. No company data is used.

## Setup (macOS, Python 3.12)

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then paste your OpenRouter key into .env
python scripts/day1_test.py # should print JSON triage and "PASS"
```

### Database (Docker)

Needs [Docker Desktop](https://www.docker.com/products/docker-desktop/) running.

```bash
docker compose up -d               # start Postgres 17 + pgvector
docker compose ps                  # wait for "(healthy)"
python scripts/day3_db_check.py    # should print "PASS"
python -m src.db                   # create the tables (safe to repeat)
python scripts/load_tickets.py     # load data/tickets/*.json into "incidents"
docker compose down                # stop it (data is kept)
```

## Project layout

| Folder | What's in it |
|---|---|
| `docker-compose.yml`, `db/` | Postgres + pgvector database (Docker) and its setup SQL |
| `data/tickets`, `data/logs`, `data/runbooks` | Public + synthetic incidents, log snippets and fix guides |
| `src/` | Copilot code; `src/llm.py` holds the single `chat()` helper for all model calls, `src/db.py` the single database connection |
| `eval/` | `evaluate.py` (scoring) and `promote.py` (promotion gate) |
| `app/` | Streamlit demo |
| `results/` | Evaluation outputs (CSV) |
| `notebooks/` | Exploration |
| `scripts/` | Small one-off scripts (e.g. the Day 1 smoke test) |

## Data sources

- **Tickets** (`data/tickets/public_tickets.json`, 35 incidents): adapted from
  ["Customer Support Tickets"](https://huggingface.co/datasets/Tobi-Bueck/customer-support-tickets)
  by Tobias Bueck (Softoft), **CC BY-NC 4.0**. Synthetic (generated) tickets; used
  here for non-commercial research only. Selected with `scripts/day2_pick_tickets.py`.

## Status

- [x] Week 1 Day 1: setup + first JSON triage call
- [x] Week 1 Day 2: 35 varied public incident tickets selected
- [x] Week 1 Day 3: Postgres + pgvector running in Docker, reachable from Python
- [x] Week 1 Day 4: 8-table schema (`db/schema.sql`); 35 tickets loaded into Postgres

## Database tables

| Table | One row is |
|---|---|
| `incidents` | a support ticket (what the AI reads) |
| `logs` | a log snippet attached to a ticket |
| `golden_labels` | the correct answer for a ticket, kept apart from the input |
| `runbooks` / `runbook_chunks` | a fix guide / a piece of it with its embedding (RAG) |
| `triage_runs` | one copilot answer, with model, prompt version, tokens, cost and latency |
| `approvals` | an engineer's approve/reject decision on a copilot answer |
| `eval_runs` | one evaluation of a model + prompt on the golden set |
