---
id: RB-DB-DEADLOCK
title: Deadlocks and lock contention
category: database
---

# Deadlocks and lock contention

## Symptoms
- Some writes fail at random (e.g. "could not save order"), while most succeed.
- Failures cluster at busy times, when two jobs or users touch the same rows.
- Pages that save data hang for seconds, then fail or time out.

## Log signs
- PostgreSQL: `ERROR: deadlock detected`
- PostgreSQL: `DETAIL: Process <pid> waits for ShareLock on transaction <xid>; blocked by process <pid>.`
- PostgreSQL: `CONTEXT: while updating tuple (40,12) in relation "orders"`, with `HINT: See server log for query details.`
- App: `could not save order ...: deadlock detected (retry 0/0)` (no retry configured)
- Lock waits: `LOG: process 1234 still waiting for ShareLock on transaction ... after 1000.000 ms`
- `ERROR: canceling statement due to lock timeout`; MySQL: `Deadlock found when trying to get lock; try restarting transaction`

## Likely causes
1. Two code paths update the same tables in **opposite order** (e.g. checkout updates `orders` then `stock`, a stock job updates `stock` then `orders`).
2. Long transactions hold row locks while doing slow work (API calls, big loops).
3. The app does not retry transactions that fail with a deadlock (SQLSTATE `40P01`).
4. A bulk update or migration locks many rows during business hours.

## Check
1. Read the full `DETAIL` lines in the Postgres log: they name both processes and both statements.
2. See who is blocking whom right now:
   ```sql
   SELECT pid, pg_blocking_pids(pid) AS blocked_by, state,
          now() - xact_start AS xact_age, left(query, 80) AS query
   FROM pg_stat_activity WHERE cardinality(pg_blocking_pids(pid)) > 0;
   ```
3. Count deadlocks so far: `SELECT datname, deadlocks FROM pg_stat_database;`
4. Check which jobs or deploys started around the first error (cron jobs, stock sync, imports).

## Fix
1. **Make the app retry** a transaction that fails with SQLSTATE `40P01` (deadlock) or `40001` (serialization), 3 times with a short random back-off. This is safe and stops user-facing failures.
2. Pause or reschedule the conflicting batch job (e.g. the stock sync) until the code is fixed.
3. **Fix the root cause:** make every code path lock tables and rows in the same order (e.g. always `stock` before `orders`, rows sorted by id), or lock up front with `SELECT ... FOR UPDATE`.
4. Keep transactions short: move API calls and slow work outside the transaction.
5. If one session is blocking everyone, cancel its query first: `SELECT pg_cancel_backend(<pid>);`
6. **Last resort:** `SELECT pg_terminate_backend(<pid>);` ends the session and rolls back its uncommitted work. Check what it is doing first.

## Prevent
- Set `lock_timeout` (e.g. `5s`) and `log_lock_waits = on` so waits show up in logs.
- Alert when `pg_stat_database.deadlocks` increases.
- Code review rule: shared tables are always updated in a fixed, documented order.

## Escalate
Page the on-call DBA if deadlocks continue after the batch job is paused, if orders or payments are being lost, or if a blocking session cannot be cancelled. For slow queries holding locks, see **RB-DB-SLOW-QUERY**.
