---
id: RB-OPS-BACKUP
title: Backups failing or not running, and alerting on it
category: other
---

# Backups failing or not running

## Symptoms
- The newest file in the backup folder is days old, and nobody was alerted.
- An audit or a restore request finds missing or empty backup files.
- Backup files exist but are suspiciously small (0 bytes or a few KB).

## Log signs
- cron: `CRON[7712]: (backup) END (exit status 1)`
- Script: `backup failed, exit status 1`
- pg_dump: `pg_dump: error: connection to server at "..." port 5432 failed: FATAL:  password authentication failed for user "backup"`
- Alerting: `mail to dba-alerts@example.com failed: sendmail: command not found`
- Other common: `pg_dump: error: query failed: ERROR:  permission denied for table ...`, `No space left on device`, `could not connect to server: Connection refused`, `aborting because of server version mismatch`

## Likely causes
1. Credentials changed (password rotation) but the backup job's `.pgpass` or secret was not updated.
2. The alert path is broken (no mail agent installed), so failures are silent.
3. The backup target disk is full (see RB-APP-DISK-FULL) or the mount is gone.
4. The cron job is disabled, on the wrong host, or the script errors out before running.
5. Permissions changed on the database objects or the backup folder.

## Check
1. Newest backups and their size: `ls -lht /backups/<db> | head`
2. Did cron run it, and with what result?
   ```bash
   grep nightly.sh /var/log/syslog | tail; tail -50 /var/log/backup.log
   crontab -l -u backup
   ```
3. Run the dump step by hand as the backup user to see the real error:
   ```bash
   sudo -u backup pg_dump -h <db-host> -U backup -d <db> -Fc -f /tmp/test.dump
   ```
4. Does alerting work? `which sendmail mail`; send a test alert.
5. Free space on the target: `df -h /backups`

## Fix
1. Update the backup user's credentials in `~backup/.pgpass` (mode `0600`) or the secret store, from the rotation ticket.
2. Fix alerting: install a mail agent (e.g. `apt install msmtp-mta`) or switch to a webhook/monitoring alert; test it.
3. Run the backup now, by hand, and confirm a new, sensibly sized file: `sudo -u backup /opt/backup/nightly.sh`.
4. **Verify** the backup is usable: `pg_restore --list file.dump | head`, then restore into a scratch database and run a few sanity queries.
5. Free space or extend the target if needed; only then delete old backups. **Warning:** never delete old backups until a new one has been verified, and never restore over the production database (see RB-DB-STORAGE).

## Prevent
- Alert on "no successful backup in 26 hours" from monitoring (a dead-man's switch), not only on script errors.
- Add the backup job to the credential-rotation checklist.
- Do a test restore at least monthly and record the result.

## Escalate
Page the on-call DBA if there has been no valid backup for more than 24 hours on a production database, or if the manual run also fails.
