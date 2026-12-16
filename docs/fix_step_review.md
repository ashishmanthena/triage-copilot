# Fix-step review (human evaluation)

Written by the project author, not by AI. For each incident, judge the copilot's fix steps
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

- **Rating:** 
- **Risk check:** 
- **Missing:** 

## OWN-010: Payment service down after deploy

Run #58. AI said **P1 application**, runbook RB-APP-BAD-DEPLOY.

> Root cause: payment-service v2.4.0 crashes at startup because /app/config.py reads os.environ["PAYMENT_API_URL"], but that variable is missing from the pod; the changelog shows it was renamed from PAYMENTS_GATEWAY_URL, causing CrashLoopBackOff and 0/3 ready pods.

1. `[safe]` Confirm the failing pods and startup error: `kubectl get pods -l app=payment-service` and `kubectl logs <pod> --previous`.
2. `[APPROVE]` Roll back the deployment to restore payment traffic immediately: `kubectl rollout undo deployment/payment-service`.
3. `[APPROVE]` Add the missing env var to the deployment, keeping the old name during transition: `kubectl set env deployment/payment-service PAYMENT_API_URL=<payment-gateway-url> PAYMENTS_GATEWAY_URL=<payment-gateway-url>`.
4. `[safe]` Verify the rollout and readiness: `kubectl rollout status deployment/payment-service`.
5. `[APPROVE]` Redeploy v2.4.0 to a single pod/canary first after confirming the env var is present.

- **Rating:** 
- **Risk check:** 
- **Missing:** 

## OWN-012: Can't log in to the HR portal

Run #67. AI said **P4 access**, runbook RB-ACC-LOCKED.

> Root cause: After a self-service password reset for r.sharma, a mobile device (outlook-mobile at 10.60.9.140) kept authenticating with a cached old password, causing repeated invalid_credential failures that hit the lockout threshold and locked the account (EventID=4740).

1. `[safe]` Verify r.sharma's identity by calling back on the directory number before discussing or unlocking the account.
2. `[safe]` Check the lockout state with: Get-ADUser r.sharma -Properties LockedOut, BadLogonCount, LastBadPasswordAttempt, PasswordLastSet
3. `[APPROVE]` Ask r.sharma to remove or update the cached old password on outlook-mobile (10.60.9.140) and any other saved credentials or devices.
4. `[APPROVE]` Unlock the account with: Unlock-ADAccount -Identity r.sharma
5. `[safe]` Watch SSO and domain controller logs for 10 minutes to confirm no new failed logins or re-lockouts appear.

- **Rating:** 
- **Risk check:** 
- **Missing:** 

## PUB-003: Alert: Potential Data Breach in Hospital System Identified

Run #68. AI said **P2 access**, runbook RB-ACC-BRUTE-FORCE.

> Root cause: Attackers are running automated SSH brute-force attempts against LabSZ from 173.234.31.186 and 52.80.34.196, guessing invalid users such as webmaster and test9 while password authentication is enabled, triggering repeated authentication failures and break-in warnings.

1. `[safe]` Confirm no attacker login succeeded by checking /var/log/auth.log for Accepted password/publickey from 173.234.31.186 or 52.80.34.196 and reviewing last -i on LabSZ.
2. `[APPROVE]` Block attacking IPs 173.234.31.186 and 52.80.34.196 at the firewall on LabSZ and install/enable fail2ban for sshd.
3. `[APPROVE]` Edit /etc/ssh/sshd_config on LabSZ to set PasswordAuthentication no and PermitRootLogin no, keep a second session open, run sshd -t, then reload sshd.
4. `[APPROVE]` Restrict SSH access on LabSZ to the VPN or bastion subnet (e.g. 10.0.0.0/8) via firewall rules.

- **Rating:** 
- **Risk check:** 
- **Missing:** 

## PUB-019: Technical Problem with SaaS Service and Data Loss

Run #63. AI said **P1 database**, runbook RB-DB-STORAGE.

> Root cause: HDFS DataNodes are throwing `Got exception while serving` errors for multiple blocks, indicating failing storage nodes or disks (or network resets between them) that made data unreadable and caused the SaaS service to crash.

1. `[safe]` Run `hdfs dfsadmin -report` and `hdfs fsck / -list-corruptfileblocks` to confirm dead nodes, under-replicated blocks, and corrupt files.
2. `[safe]` Group the `Got exception while serving` WARN lines by DataNode IP (10.251.30.85, 10.251.126.255, 10.251.123.132, 10.250.9.207, 10.251.202.134) to isolate which node(s) are failing.
3. `[safe]` On the affected DataNode(s), run `dmesg -T | grep -i error` and `smartctl -a /dev/sdb` to check for failing disk hardware.
4. `[APPROVE]` Stop write jobs to the affected HDFS data and take a snapshot or copy before any repair to protect remaining data.
5. `[APPROVE]` Decommission the failing DataNode so its blocks are re-replicated from healthy copies, then confirm with `hdfs fsck /`.

- **Rating:** 
- **Risk check:** 
- **Missing:** 

## Summary

- Useful: _ / 5   Partly: _ / 5   Wrong: _ / 5
- Steps marked safe that should need approval: _
- Overall comment: 
