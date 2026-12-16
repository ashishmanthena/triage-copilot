-- db/schema.sql - every table the copilot uses.
--
-- Safe to run again and again: "IF NOT EXISTS" skips anything already there.
-- Applied by:  python -m src.db
--
--   incidents ─┬─< logs
--              ├── golden_labels        (your answer key, kept apart from the input)
--              └─< triage_runs ──< approvals
--   runbooks  ──< runbook_chunks        (embedded for RAG)
--   eval_runs

CREATE EXTENSION IF NOT EXISTS vector;

-- One support ticket: what the AI reads.
CREATE TABLE IF NOT EXISTS incidents (
    id               text PRIMARY KEY,                 -- PUB-001 (public) or OWN-001 (yours)
    source           text NOT NULL,                    -- where it came from, for credit
    source_row       integer,                          -- row in the public dataset, if any
    subject          text NOT NULL,
    body             text NOT NULL,
    queue            text,
    dataset_priority text,                             -- the dataset's own label, NOT our severity
    tags             text[] NOT NULL DEFAULT '{}',
    created_at       timestamptz NOT NULL DEFAULT now()
);

-- A log snippet attached to a ticket. One ticket can have several (or none).
CREATE TABLE IF NOT EXISTS logs (
    id          serial PRIMARY KEY,
    incident_id text NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    system      text NOT NULL,                         -- e.g. OpenSSH, Apache, PostgreSQL
    source      text NOT NULL,                         -- Loghub (public) or synthetic
    content     text NOT NULL                          -- the log lines themselves
);
-- Added Day 5: which snippet a row came from (e.g. LOG-APACHE-02). Safe to re-run.
ALTER TABLE logs ADD COLUMN IF NOT EXISTS snippet_id text UNIQUE;

-- YOUR correct answer for a ticket: the golden set the AI is graded against.
CREATE TABLE IF NOT EXISTS golden_labels (
    incident_id    text PRIMARY KEY REFERENCES incidents(id) ON DELETE CASCADE,
    severity       text NOT NULL CHECK (severity IN ('P1', 'P2', 'P3', 'P4')),
    category       text NOT NULL CHECK (category IN ('network', 'database', 'application', 'access', 'other')),
    root_cause     text NOT NULL,
    evidence_lines text[] NOT NULL DEFAULT '{}',       -- log lines that prove the root cause
    runbook_ids    text[] NOT NULL DEFAULT '{}',       -- runbooks that should be retrieved
    labelled_at    timestamptz NOT NULL DEFAULT now()
);

-- A fix guide, written in Markdown.
CREATE TABLE IF NOT EXISTS runbooks (
    id       text PRIMARY KEY,                         -- e.g. RB-DB-CONNECTIONS
    title    text NOT NULL,
    category text NOT NULL CHECK (category IN ('network', 'database', 'application', 'access', 'other')),
    content  text NOT NULL
);

-- A runbook split into pieces, each with an embedding. RAG searches these.
CREATE TABLE IF NOT EXISTS runbook_chunks (
    id          serial PRIMARY KEY,
    runbook_id  text NOT NULL REFERENCES runbooks(id) ON DELETE CASCADE,
    chunk_index integer NOT NULL,
    content     text NOT NULL,
    embedding   vector(384),                           -- all-MiniLM-L6-v2 gives 384 numbers
    UNIQUE (runbook_id, chunk_index)
);

-- One answer from the copilot, with everything needed to judge and compare it.
CREATE TABLE IF NOT EXISTS triage_runs (
    id                serial PRIMARY KEY,
    incident_id       text NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    model             text NOT NULL,
    prompt_version    text NOT NULL,                   -- e.g. v1
    use_rag           boolean NOT NULL,
    severity          text CHECK (severity IN ('P1', 'P2', 'P3', 'P4')),
    category          text CHECK (category IN ('network', 'database', 'application', 'access', 'other')),
    root_cause        text,
    evidence          jsonb,                           -- log lines the model quoted
    runbook_ids       text[] NOT NULL DEFAULT '{}',    -- runbooks it was given / chose
    fix_steps         jsonb,
    raw_output        text,                            -- exactly what the model returned
    prompt_tokens     integer,
    completion_tokens integer,
    cost_usd          numeric(12, 8),
    latency_s         real,
    created_at        timestamptz NOT NULL DEFAULT now()
);

-- An engineer's decision on a copilot answer. The AI never acts on its own.
CREATE TABLE IF NOT EXISTS approvals (
    id             serial PRIMARY KEY,
    triage_run_id  integer NOT NULL REFERENCES triage_runs(id) ON DELETE CASCADE,
    decision       text NOT NULL CHECK (decision IN ('approved', 'rejected')),
    reviewer       text NOT NULL,
    note           text,
    decided_at     timestamptz NOT NULL DEFAULT now()
);

-- One evaluation: how a model + prompt scored on the golden set.
CREATE TABLE IF NOT EXISTS eval_runs (
    id             serial PRIMARY KEY,
    model          text NOT NULL,
    prompt_version text NOT NULL,
    use_rag        boolean NOT NULL,
    n_incidents    integer NOT NULL,
    metrics        jsonb NOT NULL,                     -- accuracy, hallucination rate, cost, latency...
    created_at     timestamptz NOT NULL DEFAULT now()
);

-- Speed-ups for the lookups we do most.
CREATE INDEX IF NOT EXISTS logs_incident_idx ON logs (incident_id);
CREATE INDEX IF NOT EXISTS triage_runs_incident_idx ON triage_runs (incident_id);
CREATE INDEX IF NOT EXISTS approvals_run_idx ON approvals (triage_run_id);

-- Added later: the model's short "why this severity" note, kept apart from root_cause,
-- and how many cited log lines were real (the hallucination check).
ALTER TABLE triage_runs ADD COLUMN IF NOT EXISTS reasoning text;
ALTER TABLE triage_runs ADD COLUMN IF NOT EXISTS evidence_found integer;
ALTER TABLE triage_runs ADD COLUMN IF NOT EXISTS evidence_total integer;

-- Added later: what the search offered (RAG) and any runbook IDs the model made up.
ALTER TABLE triage_runs ADD COLUMN IF NOT EXISTS retrieved_ids text[];
ALTER TABLE triage_runs ADD COLUMN IF NOT EXISTS invalid_runbook_ids text[];

-- Added later: a name for one full run (e.g. v1-nemotron-rag), so it can be resumed and
-- evaluated as one set.
ALTER TABLE triage_runs ADD COLUMN IF NOT EXISTS run_label text;
CREATE INDEX IF NOT EXISTS triage_runs_label_idx ON triage_runs (run_label);
