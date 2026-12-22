# Fix-step review (AI-assisted)

Written with the help of an AI tool, so this is **not** an independent human evaluation.
Points marked † were checked against the logs; the result is under each incident.

For each incident, judge the copilot's fix steps
as the on-call engineer who would have to approve them.

- **Rating:** useful (I would follow these) / partly (some steps wrong or missing) / wrong
- **Risk check:** is any step marked `safe` that you would NOT run without asking?
- **Missing:** an important step the copilot left out

Model: `nvidia/nemotron-3.5-super-vl:free`, prompt v1, with RAG. Run IDs are in `triage_runs`.

## OWN-004: Checkout failing with error 500 during sale

Run #66. AI said **P1 database**, runbook RB-DB-CONNECTIONS.

> Root cause: PostgreSQL and PgBouncer have exhausted their connection limits under 4x flash-sale traffic. The server pool is full at 100/100 with 312 clients waiting, so checkout requests fail with 'too many clients already' and return HTTP 500.

1. `[safe]` Run `SELECT usename, application_name, state, count(*) FROM pg_stat_activity GROUP BY 1, 2, 3 ORDER BY 4 DESC;` and `SHOW max_connections;` to confirm the PostgreSQL connection pool is exhausted.
2. `[safe]` Inspect `pg_stat_activity` for many `idle in transaction` sessions or long-running `active` queries holding connections.
3. `[APPROVE]` Terminate idle-in-transaction sessions older than 5 minutes with `SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE state = 'idle in transaction' AND now() - state_change > interval '5 minutes';` to free connections.
4. `[APPROVE]` Temporarily scale down app workers or place a queue in front of `/api/checkout` to reduce concurrent connection demand during the flash sale.
5. `[APPROVE]` Reconfigure the app to route all database connections through PgBouncer in `transaction` pooling mode instead of connecting directly to PostgreSQL.

- **Rating:** partly
- **Risk check:** None. Both safe steps are read-only.
- **Missing:**
  - Check PgBouncer itself (`SHOW POOLS;`, `SHOW CLIENTS;`) and find what is holding connections: slow queries, locks or a leak. If 312 clients are waiting on a pool, much of the traffic seems to go through PgBouncer already†, so step 5 may not fix the cause.
  - Use a reserved superuser connection, because a normal login may also fail with "too many clients".
  - Confirm recovery (checkout error rate, waiting clients).
- **Notes:**
  - Step 3 is fine to approve, but list the sessions first and filter by database and app user.
  - I would not approve step 5 mid-sale. Transaction pooling can break session state, advisory locks and some prepared statements.
- **† Log check:** supported. The log shows `shop/app` connecting through PgBouncer, with 312 clients waiting.

## OWN-010: Payment service down after deploy

Run #58. AI said **P1 application**, runbook RB-APP-BAD-DEPLOY.

> Root cause: payment-service v2.4.0 crashes at startup because /app/config.py reads os.environ["PAYMENT_API_URL"], but that variable is missing from the pod; the changelog shows it was renamed from PAYMENTS_GATEWAY_URL, causing CrashLoopBackOff and 0/3 ready pods.

1. `[safe]` Confirm the failing pods and startup error: `kubectl get pods -l app=payment-service` and `kubectl logs <pod> --previous`.
2. `[APPROVE]` Roll back the deployment to restore payment traffic immediately: `kubectl rollout undo deployment/payment-service`.
3. `[APPROVE]` Add the missing env var to the deployment, keeping the old name during transition: `kubectl set env deployment/payment-service PAYMENT_API_URL=<payment-gateway-url> PAYMENTS_GATEWAY_URL=<payment-gateway-url>`.
4. `[safe]` Verify the rollout and readiness: `kubectl rollout status deployment/payment-service`.
5. `[APPROVE]` Redeploy v2.4.0 to a single pod/canary first after confirming the env var is present.

- **Rating:** useful
- **Risk check:** None. The safe steps only read status and logs.
- **Missing:**
  - Run `kubectl rollout history` before the undo, to confirm the previous revision is the good one. Also check that v2.4.0 made no incompatible database changes.
  - Verify straight after the rollback, including a real test payment, not just pod readiness.
  - Reconcile payments that failed or got stuck during the outage.
- **Notes:**
  - Do step 3 after service is restored, and make the change in Git/Helm/ConfigMap too, or the next deploy may overwrite it.
  - Find out why a bad rollout reached 0/3 ready pods. A normal rolling update should have kept old pods serving.

## OWN-012: Can't log in to the HR portal

Run #67. AI said **P4 access**, runbook RB-ACC-LOCKED.

> Root cause: After a self-service password reset for r.sharma, a mobile device (outlook-mobile at 10.60.9.140) kept authenticating with a cached old password, causing repeated invalid_credential failures that hit the lockout threshold and locked the account (EventID=4740).

1. `[safe]` Verify r.sharma's identity by calling back on the directory number before discussing or unlocking the account.
2. `[safe]` Check the lockout state with: Get-ADUser r.sharma -Properties LockedOut, BadLogonCount, LastBadPasswordAttempt, PasswordLastSet
3. `[APPROVE]` Ask r.sharma to remove or update the cached old password on outlook-mobile (10.60.9.140) and any other saved credentials or devices.
4. `[APPROVE]` Unlock the account with: Unlock-ADAccount -Identity r.sharma
5. `[safe]` Watch SSO and domain controller logs for 10 minutes to confirm no new failed logins or re-lockouts appear.

- **Rating:** useful
- **Risk check:** None. Step 3 is over-flagged: asking a user to update their own saved password doesn't need approval.
- **Missing:**
  - Confirm that r.sharma made the password reset and owns the device at 10.60.9.140. If not, treat it as a possible account compromise and don't unlock.
  - Ask the user to confirm that HR portal login works before closing.
- **Notes:** The order is right: fix the device, then unlock. Query the PDC emulator, since bad logon counts aren't replicated between domain controllers.

## PUB-003: Alert: Potential Data Breach in Hospital System Identified

Run #68. AI said **P2 access**, runbook RB-ACC-BRUTE-FORCE.

> Root cause: Attackers are running automated SSH brute-force attempts against LabSZ from 173.234.31.186 and 52.80.34.196, guessing invalid users such as webmaster and test9 while password authentication is enabled, triggering repeated authentication failures and break-in warnings.

1. `[safe]` Confirm no attacker login succeeded by checking /var/log/auth.log for Accepted password/publickey from 173.234.31.186 or 52.80.34.196 and reviewing last -i on LabSZ.
2. `[APPROVE]` Block attacking IPs 173.234.31.186 and 52.80.34.196 at the firewall on LabSZ and install/enable fail2ban for sshd.
3. `[APPROVE]` Edit /etc/ssh/sshd_config on LabSZ to set PasswordAuthentication no and PermitRootLogin no, keep a second session open, run sshd -t, then reload sshd.
4. `[APPROVE]` Restrict SSH access on LabSZ to the VPN or bastion subnet (e.g. 10.0.0.0/8) via firewall rules.

- **Rating:** partly
- **Risk check:** None. The safe step is read-only.
- **Missing:**
  - Escalate to security incident response and privacy/legal. The alert says data breach, but the copilot treats it only as SSH brute force.
  - Preserve logs and evidence before changing the host.
  - Check all successful logins, not just those from the two IPs, and look for signs of patient data access.
- **Notes:**
  - I would keep this at P1 until a breach is ruled out.
  - Before step 3, confirm that admins have working SSH keys.
  - In step 4, 10.0.0.0/8 is too broad. Use the actual VPN or bastion subnet.

## PUB-019: Technical Problem with SaaS Service and Data Loss

Run #63. AI said **P1 database**, runbook RB-DB-STORAGE.

> Root cause: HDFS DataNodes are throwing `Got exception while serving` errors for multiple blocks, indicating failing storage nodes or disks (or network resets between them) that made data unreadable and caused the SaaS service to crash.

1. `[safe]` Run `hdfs dfsadmin -report` and `hdfs fsck / -list-corruptfileblocks` to confirm dead nodes, under-replicated blocks, and corrupt files.
2. `[safe]` Group the `Got exception while serving` WARN lines by DataNode IP (10.251.30.85, 10.251.126.255, 10.251.123.132, 10.250.9.207, 10.251.202.134) to isolate which node(s) are failing.
3. `[safe]` On the affected DataNode(s), run `dmesg -T | grep -i error` and `smartctl -a /dev/sdb` to check for failing disk hardware.
4. `[APPROVE]` Stop write jobs to the affected HDFS data and take a snapshot or copy before any repair to protect remaining data.
5. `[APPROVE]` Decommission the failing DataNode so its blocks are re-replicated from healthy copies, then confirm with `hdfs fsck /`.

- **Rating:** partly
- **Risk check:** None that I would block. `smartctl` needs root and assumes the disk is `/dev/sdb`, so identify the right disk first.
- **Missing:**
  - Read the full exception and check NameNode health and the network. This warning often just means a client disconnected or timed out, and five IPs at once points away from a single bad disk. Some of those IPs may be clients, not DataNodes†.
  - Confirm whether any data is actually lost, then plan a restore from backup.
  - Steps to restore the SaaS service, and an update to affected customers.
- **Notes:**
  - The root cause is stated too confidently for the evidence shown.
  - An HDFS snapshot shares the same blocks, so it doesn't protect against disk failure. Make a separate copy.
  - Don't decommission until fsck shows healthy replicas elsewhere.
- **† Log check:** not correct. All five IPs are DataNodes (each reports the error itself, on port 50010). Nine DataNodes in the log show it, which supports the point that this is not one bad disk.

## Summary

- Useful: 2 / 5   Partly: 3 / 5   Wrong: 0 / 5
- Steps marked safe that should need approval: 0
- Overall comment: The safe/approve labels are reliable, with one harmless over-flag. The copilot is strongest when the logs show a clear cause (OWN-010, OWN-012). It is weaker when the ticket is vague: in PUB-003 and PUB-019 it fits a root cause to the log lines and loses sight of the reported problem (breach, data loss). Common gaps are verifying recovery, escalating, and checking business impact. Prompt v2 could require a confidence level, a "does this explain the ticket?" check, and a final verification step.
