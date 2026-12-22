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
- **AI-assisted review of 5 incidents** (`docs/fix_step_review.md`): 2 useful, 3 partly, 0 wrong;
  no `safe` step needed approval, one step was over-flagged. Common gaps: confirming recovery,
  escalating, and checking business impact. Vague tickets do worst (PUB-003, PUB-019).
  Written with an AI tool, so it is not an independent human evaluation.
- **Severity disagreement:** the review would hold PUB-003 at P1 until a breach is ruled out;
  the golden label is P2 (attempted, not confirmed). The label is unchanged.

## Full run: frozen v1, Nemotron (free), RAG, all 50 (2026-12-22, `v1-nemotron-rag`)

| | All 50 | Own (15) | Public (35) | Always guessing the most common |
|---|---|---|---|---|
| Severity exact | 31 (62%) | 9 | 22 | 20 (40%) |
| Severity within one level | 49 (98%) | 15 | 34 | |
| Category | 42 (84%) | 14 | 28 | 20 (40%) |
| First runbook pick is golden | 43 (86%) | 15 | 28 | |
| Search alone, top 1 | 34 (68%) | 15 | 19 | |
| Cited lines found in the log | 109/110 | 64/65 | 45/45 | |

Macro F1: severity 0.61, category 0.84. On the 40 incidents not used while building the
prompt: severity 26/40, category 33/40, first pick 33/40.

- **The model is too calm about P1.** It called only 3 of the 10 P1s P1; the other 7 came back
  P2 (OWN-001, OWN-011, PUB-009, PUB-014, PUB-018, PUB-019, PUB-030). It never called anything
  P1 that was not. Of the 19 severity misses, 14 are too low and 5 too high. This is the main
  target for prompt v2.
- **The one miss of two levels:** PUB-022 (golden P2, model P4).
- **Category misses** (8) are mostly in tickets without logs (6 of 8). Three are database
  incidents called "application" (PUB-015, PUB-016, PUB-020).
- **Reading beats search alone:** the model fixed search's first choice 9 times and never
  replaced a correct one. In 5 of its 7 misses search never offered the golden runbook, so the
  model could not pick it (for PUB-008 it rightly picked none). It overlooked it only twice
  (PUB-002, PUB-016). Better search would help more than a better prompt here.
- **Logs help:** with logs, category 28/30 and first pick 28/30; without, 14/20 and 15/20.
  Different tickets, so this is a comparison, not proof.
- **Honest when there are no logs:** all 20 no-log answers start with "Likely:" and cite nothing.
- **The one line not found** (OWN-011) is a real log line with the service name dropped, not an
  invented event. One more was a real line with the wrong number (PUB-004).
- 231 fix steps (114 `safe`, 117 `needs-approval`); 8 not tied to a picked runbook, mostly
  "confirm it works again" or "ask for more details".
- Latency ~80 s on average (median 76, slowest 151); ~5,650 input and ~4,650 output tokens.
- **Complete answers on the first try: 46/50.** Two ran out of tokens while thinking (PUB-016,
  PUB-022), one was broken JSON (OWN-010), one was cut off mid-sentence (OWN-002). All four
  worked on the next try. The table uses the retried answers.

## Engineering lessons

- **Valid JSON is not a complete answer.** OWN-002 stopped halfway through the root cause but
  still parsed, so it was saved as valid with no evidence, runbook or fix steps. The checker now
  rejects answers without a root cause or fix steps, and a test covers it.

- **Reasoning models need room to think.** With a 4,000-token limit, 3 of 10 answers came
  back empty or cut off once runbooks were added; 8,000 fixed it. The longest answer so far
  used 7,620 tokens, and 2 of 50 in the full run still hit the limit.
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

- The fix-step review was AI-assisted; no independent human engineer has judged the steps.
- One labeller (the author): no inter-annotator agreement.
- Only 50 incidents; 15 of them synthetic and easier than real tickets.
- The 10-incident sample was used while building the prompt, so results on it are not an
  independent test. The full 50 run is the real measure.
- Evidence agreement compares exact lines; a different but equally good line counts as a miss.
- Risk tagging is a keyword list, not an understanding of the command.

## Still to do

- [x] Full run of frozen v1 on all 50 (`--label v1-nemotron-rag`)
- [x] Fix-step review (AI-assisted)
- [ ] Prompt v2: call P1 when a whole service is down. Ideas from the review: a confidence level, a "does this explain the
  ticket?" check, and a final step that confirms recovery
- [ ] Week 5: proper metrics (accuracy, F1, off-by-one severity), 3 models, RAG vs no RAG
