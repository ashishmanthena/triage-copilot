---
id: RB-DB-REPLICATION
title: Replica lag and stale reads
category: database
---

# Replica lag and stale reads

## Symptoms
- Customers see old data (e.g. an order missing or a status not updated), but the admin panel shows it correctly.
- Data "appears" a while after it was saved.
- Monitoring shows replica lag rising for hours instead of staying near zero.

## Log signs
- Monitor: `WARN replica-1 replay_lag=01:12:44 (threshold 00:00:30)`
- Primary: `maintenance: VACUUM FULL orders finished (wal generated: 38 GB)`, or other bulk jobs producing lots of WAL
- Replica: `recovery is replaying WAL slowly: disk write latency 180 ms (iowait 92%)`
- App: `read queries routed to replica-1 (read_replica=true)`
- PostgreSQL: `ERROR: canceling statement due to conflict with recovery`
- PostgreSQL: `FATAL: could not receive data from WAL stream`, `requested WAL segment ... has already been removed`

## Likely causes
1. A big maintenance job (`VACUUM FULL`, `REINDEX`, bulk update, data import) wrote far more WAL than the replica can replay.
2. The replica's disk is slower than the primary's, or is busy (high iowait).
3. Long queries on the replica pause replay (`max_standby_streaming_delay`).
4. Network problems between primary and replica.

## Check
1. On the primary, see lag per replica:
   ```sql
   SELECT application_name, state, write_lag, flush_lag, replay_lag
   FROM pg_stat_replication;
   ```
2. On the replica: `SELECT now() - pg_last_xact_replay_timestamp() AS lag;`
3. Check replica disk: `iostat -x 5` (look at `%util`, `await`, `iowait`).
4. Check for maintenance jobs or large writes on the primary around when lag started.

## Fix
1. **Stop the stale reads first:** route reads that must be current (orders, account pages) to the primary, or remove the lagging replica from the read pool.
2. Pause or reschedule other heavy maintenance on the primary until the replica catches up.
3. Reduce load on the replica (move reports elsewhere) so its disk can focus on replay.
4. If the disk is the bottleneck, move the replica to faster storage (higher IOPS).
5. If the replica cannot catch up (missing WAL segments), rebuild it from a fresh base backup:
   ```bash
   pg_basebackup -h primary.db.example.com -U replicator -D /var/lib/postgresql/data -X stream -R -P
   ```
   **Warning:** this wipes the replica's data directory; make sure it is out of the read pool first.

## Prevent
- Alert on `replay_lag` above 30 seconds, and make the app stop reading from a replica that lags.
- Avoid `VACUUM FULL` on big tables; use `pg_repack` or plain `VACUUM`, and run maintenance off-peak.
- Give replicas the same disk class as the primary.

## Escalate
Page the on-call DBA if lag keeps growing after maintenance stops, if the replica reports missing WAL, or if customers saw wrong data for money-related records. For storage failures, see **RB-DB-STORAGE**.
