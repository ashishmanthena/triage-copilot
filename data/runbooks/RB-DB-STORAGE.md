---
id: RB-DB-STORAGE
title: Storage errors, corrupted or lost data, restoring from backup
category: database
---

# Storage errors and data recovery

## Symptoms
- Reads fail or are slow for some files or tables, while others work.
- Jobs report missing, corrupt or unreadable data.
- Data was deleted or overwritten by mistake and must be restored.

## Log signs
- HDFS DataNode: `WARN dfs.DataNode$DataXceiver: 10.251.30.85:50010:Got exception while serving blk_-2918118818249673980 to /10.251.90.64:`
- HDFS: `java.io.IOException: Connection reset by peer`, `Could not obtain block`, `BlockMissingException`, `checksum error`
- HDFS NameNode: `BLOCK* NameSystem.delete: blk_... is added to invalidSet`, under-replicated or corrupt blocks in `fsck`
- PostgreSQL: `ERROR: could not read block 1234 in file "base/16384/16402": read only 0 of 8192 bytes`
- PostgreSQL: `ERROR: invalid page in block ... of relation ...`, `PANIC: could not write to file "pg_wal/..."`
- Kernel: `I/O error, dev sdb, sector ...`, `EXT4-fs error`, `Buffer I/O error on device`

## Likely causes
1. A failing disk or node: read errors, or a DataNode that drops connections.
2. Network resets between nodes while transferring blocks.
3. Too few replicas, so one bad disk means unreadable data.
4. Human error: a wrong `DELETE`/`DROP`, or a bad script overwrote data.

## Check
1. HDFS health: `hdfs fsck / -list-corruptfileblocks` and `hdfs dfsadmin -report` (dead nodes, under-replicated blocks).
2. Group the `Got exception while serving` lines by DataNode IP: errors on one node point to that node's disk or network.
3. Disk health on the node: `dmesg -T | grep -i error` and `smartctl -a /dev/sdb`.
4. For PostgreSQL, find when the bad change happened (app logs, audit log) and the latest good backup.

## Fix
1. **Protect what is left:** stop the jobs writing to the affected data, and take a copy or snapshot before any repair.
2. HDFS: decommission the bad DataNode so its blocks are re-replicated from healthy copies; confirm with `hdfs fsck /`.
3. Replace the failing disk or node once its data is safe elsewhere.
4. Restore lost database rows into a **separate** database first, check them, then copy them back:
   ```bash
   createdb restore_check
   pg_restore -d restore_check --no-owner /backups/<db>-<date>.dump
   ```
5. For point-in-time recovery, restore a base backup to a new server with `recovery_target_time = '<timestamp>'` set just before the mistake, then compare.
6. **Last resort, irreversible:** `hdfs fsck / -delete` removes corrupt files, and restoring over the live database overwrites newer data. Get sign-off first.

## Prevent
- Keep HDFS replication at 3 and alert on under-replicated or corrupt blocks.
- Test restores regularly; a backup that was never restored is not proven (see **RB-OPS-BACKUP**).
- Enable WAL archiving so point-in-time recovery is possible.

## Escalate
Page the on-call DBA or storage engineer immediately for any confirmed data loss or corruption, more than one failing node, or before any restore onto production.
