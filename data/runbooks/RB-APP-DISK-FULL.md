---
id: RB-APP-DISK-FULL
title: Disk full (No space left on device)
category: application
---

# Disk full

## Symptoms
- Uploads, saves or exports fail, while pages that only read data still work.
- The app, database or logger stops writing; new log lines are missing.
- Services fail to start or crash with write errors; monitoring shows a disk at 100%.

## Log signs
- App (Python): `[Errno 28] No space left on device`
- Disk check: `/dev/sda1 mounted on / use=100% avail=0`
- A single huge file, e.g. `/var/log/portal/debug.log 30.7G (log rotation disabled ...)`
- rsyslog: `action 'action-0-builtin:omfile' suspended (module 'builtin:omfile')`
- logrotate: `logrotate: ALERT exited abnormally with [1]`
- Other common forms: `ENOSPC: no space left on device` (Node.js), `java.io.IOException: No space left on device`, PostgreSQL `could not extend file ... No space left on device`, Docker `no space left on device` on image pull

## Likely causes
1. Log rotation disabled or failing, so one log (often a debug log) grows without limit.
2. Debug or verbose logging left on in production.
3. Temp files, old uploads, core dumps or old Docker images never cleaned up.
4. Inodes used up by millions of small files (`df -h` shows space free, `df -i` shows 100%).
5. A deleted file still held open by a process, so the space is not freed.

## Check
1. Which filesystem is full, by space and by inodes:
   ```bash
   df -h
   df -i
   ```
2. Find the biggest directories and files on that filesystem:
   ```bash
   sudo du -xh / --max-depth=2 2>/dev/null | sort -rh | head -20
   sudo find /var/log -xdev -type f -size +1G -exec ls -lh {} \;
   ```
3. Look for deleted-but-open files: `sudo lsof +L1`
4. Check log rotation: `sudo logrotate -d /etc/logrotate.conf` (dry run) and the app's file in `/etc/logrotate.d/`.

## Fix
1. **Free space safely first:** truncate (do not delete) the runaway log, so the process keeps a valid file handle:
   ```bash
   sudo truncate -s 0 /var/log/portal/debug.log
   ```
2. Clean caches and old files: `sudo journalctl --vacuum-size=500M`, `sudo apt-get clean`, `docker system prune` (removes stopped containers and unused images).
3. If `lsof +L1` shows deleted files held open, restart that service to release the space.
4. Turn debug logging off and re-enable rotation (e.g. `daily`, `rotate 7`, `compress`, `maxsize 500M`), then run `sudo logrotate -f /etc/logrotate.d/portal`.
5. Restart rsyslog if its actions stay suspended: `sudo systemctl restart rsyslog`.
6. If the disk is genuinely too small, grow the volume or move uploads to object storage.
7. **Warning:** only `rm` files you are sure are not needed (never database data files); deleted data cannot be recovered.

## Prevent
- Alert at 80% and 90% disk and inode usage on every host.
- Keep logrotate (or the logging library's own rotation) enabled and alert on `logrotate: ALERT`.
- Ship logs to a central store and keep only a few days locally.

## Escalate
Page on-call if a database disk is full (see **RB-DB-STORAGE**), if space cannot be freed within 15 minutes, or if data may have been lost while writes were failing.
