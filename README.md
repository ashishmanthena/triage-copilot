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

Needs [Docker Desktop](https://www.docker.com/products/docker-desktop/) running. The database is on
port **5433** of your machine, so it can run next to another Postgres on 5432. If you change
`DATABASE_URL` in `.env`, open a new terminal: an old one may keep the old value.

```bash
docker compose up -d               # start Postgres 17 + pgvector
docker compose ps                  # wait for "(healthy)"
python scripts/day3_db_check.py    # should print "PASS"
python -m src.db                   # create the tables (safe to repeat)
python scripts/load_tickets.py     # load data/tickets/*.json into "incidents"
python scripts/load_logs.py        # attach log snippets to tickets ("logs" table)
python scripts/load_runbooks.py    # check + load data/runbooks/RB-*.md ("runbooks" table)
python scripts/load_golden.py      # load the 50 golden labels from data/golden/golden.json
python -m src.rag index            # embed runbook sections into pgvector (all-MiniLM-L6-v2, local)
python -m src.rag search "too many clients"   # top 3 runbooks for any text
python -m src.rag incident OWN-004            # top 3 runbooks for a ticket + its logs
streamlit run app/label_tool.py    # label the golden set (saves to DB + data/golden/golden.json)
docker compose down                # stop it (data is kept)
```

### Triage

```bash
python -m src.triage OWN-004 --model nvidia/nemotron-3.5-super-vl:free   # one incident
python -m src.triage --batch --model nvidia/nemotron-3.5-super-vl:free   # fixed 10-incident sample
python -m src.triage --batch --no-rag --model ...                         # runbook list only, no search
python -m src.triage --all --label v1-nemotron-rag --model nvidia/nemotron-3.5-super-vl:free   # all 50 (~1 hour)
```

A labelled run can be stopped and resumed: the same command skips finished incidents and
retries failed ones. An answer that is cut off (no root cause or no fix steps) counts as failed.

Prompts are versioned files in `prompts/<version>/`. Every answer, valid or not, is saved to
`triage_runs` with its model, prompt version, tokens, cost and latency.

The model also writes a root cause and cites log lines as `{log, line, quote}`. Each quote is
checked against the real log: `exact` (right line), `misplaced` (real line, wrong number) or
`not_found` (invented or reworded, counted as a hallucination).

With RAG (the default) the model also gets the top 5 runbooks from the pgvector search, in full,
and picks 1 to 3. With `--no-rag` it gets only the 22 runbook IDs and titles. Picks it was not
shown are dropped and saved as `invalid_runbook_ids`; what search offered is saved as `retrieved_ids`.

Finally the model writes 3 to 6 fix steps (check first, then fix), each tagged with the runbook
it comes from and a risk: `safe` (only looks) or `needs-approval` (changes something). The code
never trusts the model's own risk label: a "safe" step whose action restarts, kills, rolls back,
unlocks, deletes (and so on) is raised to `needs-approval`. Risk is only ever raised, never lowered.
`run_copilot(incident_id)` in `src/triage.py` returns all four parts in one call.

### Tests

```bash
python -m pytest                   # 48 tests, ~10 s
```

`tests/test_data.py` checks the data files and needs nothing else. `tests/test_db.py`
and `tests/test_rag.py` need the database; they skip themselves if Docker isn't running.
Use `python -m pytest`, not bare `pytest`, so the `.venv` Python runs the tests.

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
- **Own tickets** (`data/tickets/own_tickets.json`, 15 incidents) and their logs
  (`data/logs/own_logs.json`, written in `scripts/make_own_logs.py`): synthetic
  incidents covering DNS, VPN, TLS, database, disk, memory, deploy, Nginx, access and
  backup failures. Drafted with AI assistance and reviewed by the author. Each ticket
  describes only the symptom; the root cause can be found only in its log. All
  hostnames and IPs are made up (`example.com`, private and documentation ranges).
- **Logs** (`data/logs/loghub_snippets.json`, 22 snippets of 15 lines): cut from the
  2k-line samples of [Loghub](https://github.com/logpai/loghub) (OpenSSH, Linux, Apache,
  HDFS, OpenStack, Proxifier, Zookeeper), which is free for research and academic work.
  Cut with `scripts/cut_log_snippets.py`; the raw files are not committed. Loghub
  publishes the logs as collected, without anonymising them, so they may contain IP
  addresses or usernames. The logs come from systems unrelated to the tickets.
  `data/logs/attachments.json` pairs 15 tickets with a plausible snippet; the other
  tickets have no logs.

  > Jieming Zhu, Shilin He, Pinjia He, Jinyang Liu, Michael R. Lyu. *Loghub: A Large
  > Collection of System Log Datasets for AI-driven Log Analytics.* IEEE ISSRE, 2023.
- **Runbooks** (`data/runbooks/RB-*.md`, 22 fix guides; list in `index.json`): written
  for this project with AI assistance and reviewed by the author. Each follows one
  template (Symptoms, Log signs, Likely causes, Check, Fix, Prevent, Escalate). To
  avoid leakage into the evaluation, they are generic: they list common error
  patterns, but no hostnames, usernames, variable names or numbers from the test
  incidents.

## Status

- [x] Week 1 Day 1: setup + first JSON triage call
- [x] Week 1 Day 2: 35 varied public incident tickets selected
- [x] Week 1 Day 3: Postgres + pgvector running in Docker, reachable from Python
- [x] Week 1 Day 4: 8-table schema (`db/schema.sql`); 35 tickets loaded into Postgres
- [x] Week 1 Day 5: 22 Loghub log snippets; 15 attached to tickets in the `logs` table
- [x] Week 2 Day 6: 15 own tickets with synthetic logs; 50 incidents, 30 with logs
- [x] Week 2 Day 7: golden labels for all 50 incidents, written by the author (rules in
      `docs/labelling_guide.md`, 22 runbook IDs in `data/runbooks/index.json`, tool in
      `app/label_tool.py`). Severity: P1 10, P2 13, P3 20, P4 7
- [x] Week 2 Day 8: 22 generic runbooks written, checked and loaded into Postgres
- [x] Week 2 Day 9: runbooks split into 154 section chunks and embedded in pgvector
      (`src/rag.py`). First check on 25 labelled incidents: correct runbook in the
      top 3 for 23/25 (15/15 own tickets, 8/10 public tickets)
- [x] Week 2 Day 10: pytest suite (22 tests: data integrity, golden set, schema rules,
      retrieval sanity); golden labels loadable from git (`scripts/load_golden.py`)
- [x] Week 3 Day 11: triage prompt v1 (severity + category, `prompts/v1/`), `src/triage.py`.
      First sample of 10 with Nemotron (free): 10/10 valid JSON, category 9/10, severity
      6/10 (3 of the 4 misses are one level off), ~11 s per incident
- [x] Week 3 Day 12: root cause + cited log lines, with a hallucination check on every quote.
      Same sample: 36/36 cited lines found in the logs (0% hallucination), 28 of 34 golden
      evidence lines cited; ~27 s per incident
- [x] Week 3 Day 13: RAG in the prompt (top 5 runbooks from search, model picks 1 to 3;
      `--no-rag` baseline). Search has the golden runbook in its top 5 for 45/50 incidents.
      Sample of 10: model's first pick golden 10/10 (search alone 9/10), 0 invented IDs;
      ~5,600 input tokens and ~25 s per incident. Token limit raised to 8,000 for reasoning models
- [x] Week 3 Day 14: fix steps with risk tags and `run_copilot()`. Sample of 10: 45 steps
      (23 safe, 22 need approval), 0 from a runbook the model did not pick, 0% hallucination;
      ~40 s per incident, longest answer 7,058 tokens. AI-assisted review of 5
      incidents' fix steps (`docs/fix_step_review.md`): 2 useful, 3 partly, 0 wrong
- [x] Week 3 Day 15: prompt v1 frozen and run on all 50 incidents with Nemotron (free).
      Severity 31/50 (49/50 within one level), category 42/50, first runbook pick golden 43/50
      (search alone 34/50), 109/110 cited lines found in the logs. 46/50 complete answers on
      the first try, 50/50 after retries; ~80 s per incident, $0. Details in `docs/notes.md`

## How retrieval works

1. Each runbook is split into its 7 sections, and each chunk is prefixed with the runbook title.
2. Each chunk is embedded locally with `all-MiniLM-L6-v2` (384 numbers) and stored in `runbook_chunks`.
3. An incident is searched as several queries (its text, and each of its logs), because
   MiniLM only reads the first 256 tokens of a text.
4. pgvector returns the closest chunks by cosine distance. Each runbook is scored by its
   single best chunk, and the top 3 runbooks are returned.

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
