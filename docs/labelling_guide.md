# Labelling guide

How to write the **golden labels**: the correct answer for each incident. Every
evaluation is graded against these, so they must be consistent. When unsure, use
the rules below rather than gut feeling, and write the reason in the root cause.

The same rules go into the copilot's prompt later. The AI is graded against the
rules it was given.

## Severity

Pick the **highest** level that matches.

| Level | Meaning | Typical signs |
|---|---|---|
| **P1: Critical** | A core service is down for most users, money is being lost right now, or there is an active security breach. | "nothing works", checkout/payments down, site unreachable, data being stolen |
| **P2: High** | A major feature is broken or badly degraded for many users, with no good workaround. | one important feature down, many users affected, staff blocked |
| **P3: Medium** | Partly broken, slow, or intermittent; a workaround exists, or only one team or feature is affected. | slow pages, occasional errors, retry works, one report broken |
| **P4: Low** | One user, or a minor or cosmetic problem; not blocking work. | single user can't log in but has a workaround, "not urgent" |

Tie-breakers:
- **Who** is affected: everyone > many > one team > one person.
- **Is there a workaround?** If yes, go down one level.
- **Money or security at risk right now?** Go up one level (at most P1).
- Judge the **impact described**, not how angry the writer sounds.

## Category

What is actually broken (the **root cause**), not where the symptom shows up.
An error on the checkout page caused by the database is **database**.

| Category | The root cause is in... | Examples |
|---|---|---|
| **network** | connectivity between machines | DNS, VPN, proxy, firewall, TLS/SSL certificates, packet loss |
| **database** | the database or data storage | connection limits, deadlocks, slow queries, replication, storage errors |
| **application** | the app or the server it runs on | crashes, bad deploys, missing config, out of memory, disk full, web server errors |
| **access** | who is allowed in | login failures, locked or expired accounts, permissions, brute-force attempts |
| **other** | anything else | hardware, backups or jobs failing for non-technical reasons, unclear tickets |

## Root cause

One or two sentences: **what failed and why**, as specific as the evidence allows.

- Good: "Postgres hit its connection limit (pgbouncer pool 100/100) during the sale
  traffic spike, so checkout requests fail."
- Too vague: "Database problem."
- If the ticket has **no logs**, write the most likely cause from the text, starting
  with "Likely:", e.g. "Likely: expired SSO session after the password change."

## Evidence lines

Tick the log lines that **prove** the root cause: usually 1–4 lines. Don't tick
noise lines. Tickets without logs have no evidence lines.

## Runbooks

Pick the 1–2 runbooks an engineer should open first (list in `data/runbooks/index.json`).
Leave it empty only if no runbook fits.
