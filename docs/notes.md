# Working notes for the report

Findings as they happen, with the numbers behind them. The report (Day 33) is written from
these. Numbers marked "sample" come from the fixed 10-incident sample (5 own + 5 public)
and are only a first look; the real results are the full runs on all 50.

## Data

- **50 incidents:** 35 public tickets (CC BY-NC 4.0 dataset) and 15 written for this project.
  30 have logs (15 from Loghub, 15 hand-written); 20 have none.
- **Own tickets are written so the symptom is in the ticket and the cause only in the log.**
  They are cleaner than real tickets, so results on them are an optimistic upper bound.
  Public tickets are the realistic test.
- **Golden labels are the author's own judgment** (labelling rules in `docs/labelling_guide.md`).
  - Severity: P1 10, P2 13, P3 20, P4 7.
  - Category: application 20, database 10, network 8, access 6, other 6.
- **Baselines to beat:** always guessing "application" gets category 40% right; always guessing
  "P3" gets severity 40% right.
- **A labelling-guide ambiguity:** OWN-015 (backups failing because the backup user's
  password was rotated) fits both "other" (backups) and "access" (credentials). Labelled
  "other"; the model says "access". Kept the label as written rather than changing it to
  match the model.
- **Runbooks were made generic to avoid leakage.** The first drafts copied names from the
  test tickets (hosts, users, env vars); 53 were replaced with placeholders, and a test
  now checks that no test-set name appears in a runbook.

## Retrieval (pgvector, all-MiniLM-L6-v2, all 50 incidents)

| Golden runbook found in | All 50 | Own (15) | Public (35) |
|---|---|---|---|
| top 1 | 34 | 15 | 19 |
| top 3 | 41 | 15 | 26 |
| top 5 | 45 | 15 | 30 |

- Retrieval is perfect on own tickets and much weaker on public ones (the optimistic vs
  realistic gap again).
- The model is shown the top 5 (not 3), because the top 3 misses 9 incidents that the
  top 5 only misses 5 of.

## Triage with Nemotron (free), prompt v1 as it was built (sample)

| Day | What was added | Severity | Category | Notes |
|---|---|---|---|---|
| 11 | severity + category | 6/10 | 9/10 | 10/10 valid JSON, ~11 s per incident |
| 12 | root cause + cited log lines | 6/10 | 9/10 | 36/36 cited lines real, ~27 s |
| 13 | runbooks (RAG) | 6/10 | 9/10 | first pick golden 10/10 (search alone 9/10) |
| 14 | fix steps with risk | 5/10 | 9/10 | 45 steps, ~40 s, longest answer 7,058 tokens |

### Severity is the hard part
- Category is nearly always right; severity is right about half to two thirds of the time.
- Most misses are one level off, and most are **under-calls when "everything is down"**
  (OWN-001, PUB-009, PUB-019: golden P1, model P2).
- **Answers are not fully repeatable at temperature 0:** OWN-012 came back P3 in one run
  and P4 in the next, with the same prompt and model. Severity on borderline cases moves
  between runs, which is why one run on 10 incidents proves little.
- **Reading the evidence closely helped once:** PUB-003 went from P1 to the correct P2 after
  the prompt asked for cited log lines (every login attempt failed: attempted, not
  confirmed, breach).

### Evidence and hallucination
- Every cited line is checked against the real log: `exact`, `misplaced` (real line, wrong
  number) or `not_found` (invented or reworded).
- Sample: 0% hallucination on every run so far (36/36, 37/37, 40/40, 12/12 lines found).
- Agreement with the author's evidence lines: the model cited 28 of the 34 golden lines
  (82%), and 28 of its 36 lines were golden (78%). Its "extra" lines were real but less
  central; the lines it missed were mostly the trigger (e.g. a config reload).

### Runbooks (RAG)
- The model's first pick was the golden runbook 10/10; search alone ranked it first 9/10.
- **The model corrected search once:** PUB-009, where search ranked "overload" first but the
  logs show a web-server connector failure; the model picked the golden "web errors" runbook.
- 0 invented runbook IDs.
- **It always picks just one runbook**, even where the golden label has two (OWN-004,
  OWN-012). Precise, not complete.
- RAG makes the input about 4x larger (~1,400 → ~5,600 tokens per incident).

### Fix steps
- Sample: 45 steps for 10 incidents (23 `safe`, 22 `needs-approval`); none came from a
  runbook the model did not pick; steps use real names from the incident (hosts, users,
  services, IPs).
- The code never trusts the model's own risk label: a "safe" step whose action restarts,
  kills, rolls back, unlocks, deletes and so on is raised to `needs-approval`. In the sample
  this raised 2 steps; at least one was a false alarm ("Inspect the recent DNS config
  **change**" only reads). A keyword check errs on the cautious side, which is the right
  side here, but it is crude.
- **Human review of the fix steps: pending** (`docs/fix_step_review.md`).

## Engineering lessons

- **Reasoning models need room to think.** With a 4,000-token limit, 3 of 10 answers came
  back empty or cut off once runbooks were added; 8,000 fixed it. The longest answer so far
  used 7,058 tokens, so the limit is adequate but not generous.
- **Failures are data.** Failed answers are saved too (marked `ERROR`), so "how often does a
  model fail to answer" can be measured per model.
- **A bug that tests did not catch:** a save query had 20 placeholders for 19 values, so
  every run crashed just before saving. Fixed, and an end-to-end test with a fake model now
  covers the whole path (load, message, checks, save) at no cost.
- **Free-tier limits shape the schedule:** about 50 free-model calls per day without bought
  credit. Long runs are labelled and resumable (`--all --label`).
- **Frozen prompts:** v1 was frozen on 2026-12-16 (`prompts/v1/FROZEN.sha256`, checked by a
  test) so every result labelled v1 comes from exactly the same prompt.

## Limitations to state in the report

- One labeller (the author): no inter-annotator agreement.
- Only 50 incidents; 15 of them synthetic and easier than real tickets.
- The 10-incident sample was used while building the prompt, so results on it are not an
  independent test. The full 50 run is the real measure.
- Evidence agreement compares exact lines; a different but equally good line counts as a miss.
- Risk tagging is a keyword list, not an understanding of the command.

## Still to do

- [ ] Full run of frozen v1 on all 50 (`--label v1-nemotron-rag`)
- [ ] Fix-step review by the author
- [ ] Week 5: proper metrics (accuracy, F1, off-by-one severity), 3 models, RAG vs no RAG
