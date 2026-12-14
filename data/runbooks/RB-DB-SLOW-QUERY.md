---
id: RB-DB-SLOW-QUERY
title: Slow queries and missing indexes
category: database
---

# Slow queries and missing indexes

## Symptoms
- One page or report takes 30+ seconds or times out with HTTP 504, while other pages are fine.
- Database CPU or disk reads are high, even with normal traffic.
- The problem grew slowly as a table got bigger, or started after a code change to a query.

## Log signs
- PostgreSQL: `LOG: duration: <ms> ms statement: SELECT ...` (from `log_min_duration_statement`)
- auto_explain: `Seq Scan on customers` on a large table, with `Filter: (lower(email) = lower('...'))`
- auto_explain: `Rows Removed by Filter: 1219844` (scanned a million rows to find one)
- App/proxy: `504 upstream timed out after 40s`, `upstream timed out (110: Connection timed out) while reading response header from upstream` (nginx)
- `ERROR: canceling statement due to statement timeout`

## Likely causes
1. A missing index, so Postgres reads the whole table (sequential scan).
2. The query wraps the column in a function, e.g. `WHERE lower(email) = ...`: a plain index on `email` cannot be used; it needs an **expression index** on `lower(email)`.
3. Out-of-date table statistics, so the planner picks a bad plan.
4. A new report or feature runs a heavy query on the live database.

## Check
1. Find the slowest queries (needs the `pg_stat_statements` extension):
   ```sql
   SELECT calls, round(mean_exec_time) AS avg_ms, left(query, 100) AS query
   FROM pg_stat_statements ORDER BY mean_exec_time DESC LIMIT 10;
   ```
2. Look at the plan of the slow query: `EXPLAIN (ANALYZE, BUFFERS) <query>;`. A `Seq Scan` with a large `Rows Removed by Filter` means a missing index.
3. List existing indexes: `\d customers` in psql, or `SELECT indexdef FROM pg_indexes WHERE tablename = 'customers';`
4. Check when statistics were last updated: `SELECT relname, last_analyze, last_autoanalyze FROM pg_stat_user_tables;`

## Fix
1. Cancel runaway copies of the slow query so they stop eating CPU: `SELECT pg_cancel_backend(<pid>);`
2. Refresh statistics (safe, quick): `ANALYZE customers;`
3. **Add the missing index without locking writes:**
   ```sql
   CREATE INDEX CONCURRENTLY idx_customers_lower_email ON customers (lower(email));
   ```
   If it fails, drop the leftover `INVALID` index and retry.
4. Re-run `EXPLAIN ANALYZE` and confirm it now shows `Index Scan using idx_customers_lower_email`.
5. Move heavy reports to a read replica or run them off-peak (see **RB-DB-REPLICATION** for replica lag).
6. Avoid plain `CREATE INDEX` (without `CONCURRENTLY`) on a busy table: it blocks all writes until it finishes.

## Prevent
- Keep `log_min_duration_statement` (e.g. `1000` ms) and `auto_explain` on.
- Set a `statement_timeout` for web requests so one query cannot hold a connection forever (see **RB-DB-CONNECTIONS**).
- Review `EXPLAIN` output for new queries on large tables before release.

## Escalate
Page the on-call DBA if index creation fails repeatedly, if CPU stays above 90% after cancelling queries, or if slow queries start exhausting connections.
