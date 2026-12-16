# Prompts

Each folder is one prompt version. `src/triage.py` loads `prompts/<version>/triage_system.md`
and every saved answer in `triage_runs` records which version produced it.

## Rules

- **A frozen version is never edited.** `v1` was frozen on 2026-12-16, after Days 11–14 built
  it up (severity and category, root cause and evidence, runbooks, fix steps).
  `prompts/v1/FROZEN.sha256` holds its fingerprint, and `tests/test_prompts.py` fails if the
  file changes by even one character.
- **To improve the prompt, copy it to a new version** (`prompts/v2/`), change the copy, and run
  both on all 50 incidents. v2 replaces v1 only if it passes the promotion gate (Week 6).
- Why: results are only comparable if the prompt behind them is fixed. Editing v1 in place
  would silently mix old and new answers under the same name.

| Version | Status | What it has |
|---|---|---|
| v1 | frozen | severity, category, reasoning, root cause, cited log lines, 1–3 runbooks, 3–6 fix steps with risk |
