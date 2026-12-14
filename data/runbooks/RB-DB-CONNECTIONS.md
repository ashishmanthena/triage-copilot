---
id: RB-DB-CONNECTIONS
title: Database connection limit reached (too many clients, pool exhausted)
category: database
---

# Database connection limit reached

## Symptoms
- Requests that touch the database fail with HTTP 500, while cached or static pages still work.
- Errors get worse as traffic rises, e.g. during a sale or a batch job.
- Restarting an app server helps for a minute or two, then the errors come back.

## Log signs
- PostgreSQL: `FATAL: sorry, too many clients already`
- PostgreSQL: `FATAL: remaining connection slots are reserved for non-replication superuser connections`
- PgBouncer: `no more connections allowed (max_client_conn)`, or a pool shown as full (`100/100`) with clients waiting
- App: `OperationalError: connection failed`, or `QueuePool limit ... overflow ... reached` (SQLAlchemy)

## Likely causes
1. A traffic spike: more app workers each open their own connections.
2. A connection leak: code opens connections and never returns them to the pool.
3. Slow queries hold connections for a long time, so the pool never frees up.
4. A new deploy raised the number of workers or the pool size per worker.

## Check
1. How many connections are in use, and by whom:
   ```sql
   SELECT usename, application_name, state, count(*)
   FROM pg_stat_activity GROUP BY 1, 2, 3 ORDER BY 4 DESC;
   ```
2. Compare with the limit: `SHOW max_connections;`
3. Look for many `idle in transaction` sessions (a sign of a leak), or many long-running `active` queries (slow queries).
4. In PgBouncer: `SHOW POOLS;` and check the `cl_waiting` count.

## Fix
1. **Stop the bleeding:** end idle-in-transaction sessions older than 5 minutes:
   ```sql
   SELECT pg_terminate_backend(pid) FROM pg_stat_activity
   WHERE state = 'idle in transaction' AND now() - state_change > interval '5 minutes';
   ```
2. If traffic is the cause, temporarily scale **down** the app workers, or put a queue in front of checkout. More workers make it worse.
3. Route all apps through PgBouncer in `transaction` pooling mode instead of connecting to Postgres directly.
4. If slow queries are holding connections, see **RB-DB-SLOW-QUERY**.
5. Only raise `max_connections` as a last resort: each connection uses memory, and it needs a restart.

## Prevent
- Alert when connections exceed 80% of `max_connections`.
- Set `idle_in_transaction_session_timeout` (e.g. `60s`).
- Load-test before big sales with realistic traffic.

## Escalate
Page the on-call DBA if checkout is down for more than 10 minutes, or if terminating sessions does not free connections.
