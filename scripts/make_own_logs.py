"""
Write the synthetic log snippet for each of your own tickets (OWN-001 ... OWN-015).

Output: data/logs/own_logs.json
Run:    python scripts/make_own_logs.py

The logs are written by hand below (as Python strings, so they're easy to edit
and review). Each one mixes normal "noise" lines with the lines that prove the
root cause, like a real log does. Hostnames and IPs are made up
(10.x.x.x private ranges, example.com).
"""

import json
from pathlib import Path

OUT = Path("data/logs/own_logs.json")

# (incident_id, system, scenario, category_hint, log text)
LOGS = [
    ("OWN-001", "CoreDNS", "dns_servfail_after_change", "network", """\
2026-12-02T09:08:51Z [INFO] plugin/reload: Running configuration SHA512 = 4f1a...e09c
2026-12-02T09:08:51Z [INFO] Reloading complete
2026-12-02T09:10:02Z [ERROR] plugin/errors: 2 inventory-api.internal.example.com. A: plugin/forward: no healthy upstreams
2026-12-02T09:10:02Z [INFO] 10.20.4.17:51344 - 2231 "A IN inventory-api.internal.example.com. udp 52 false 512" SERVFAIL qr,rd 52 4.002s
2026-12-02T09:10:03Z [ERROR] plugin/errors: 2 orders-db.internal.example.com. A: plugin/forward: no healthy upstreams
2026-12-02T09:10:03Z [INFO] 10.20.4.22:40112 - 881 "A IN orders-db.internal.example.com. udp 47 false 512" SERVFAIL qr,rd 47 4.001s
2026-12-02T09:10:04Z [WARNING] plugin/health: forward upstream 10.20.0.53:53 unreachable: dial udp 10.20.0.53:53: i/o timeout
2026-12-02T09:10:04Z [WARNING] plugin/health: forward upstream 10.20.0.54:53 unreachable: dial udp 10.20.0.54:53: i/o timeout
2026-12-02T09:10:05Z [INFO] 10.20.4.31:60021 - 1290 "A IN www.example.com. udp 33 false 512" NOERROR qr,rd,ra 64 0.012s
2026-12-02T09:10:07Z [ERROR] plugin/errors: 2 admin.internal.example.com. A: plugin/forward: no healthy upstreams
2026-12-02T09:10:07Z [INFO] 10.20.4.40:33811 - 455 "A IN admin.internal.example.com. udp 44 false 512" SERVFAIL qr,rd 44 4.003s
2026-12-02T09:10:09Z [INFO] app inventory-web: Error: getaddrinfo EAI_AGAIN inventory-api.internal.example.com"""),

    ("OWN-002", "strongSwan (VPN gateway)", "vpn_ike_peer_unreachable", "network", """\
Dec 03 13:58:12 vpn-gw-01 charon: 09[IKE] sending DPD request
Dec 03 13:58:12 vpn-gw-01 charon: 09[NET] sending packet: from 203.0.113.10[4500] to 198.51.100.77[4500] (96 bytes)
Dec 03 13:58:22 vpn-gw-01 charon: 11[IKE] retransmit 1 of request with message ID 412
Dec 03 13:58:39 vpn-gw-01 charon: 06[IKE] retransmit 2 of request with message ID 412
Dec 03 13:59:09 vpn-gw-01 charon: 14[IKE] giving up after 5 retransmits
Dec 03 13:59:09 vpn-gw-01 charon: 14[IKE] peer not responding, deleting IKE_SA remote-users[118]
Dec 03 13:59:10 vpn-gw-01 kernel: [881220.114] eth1: Link is Down
Dec 03 14:00:01 vpn-gw-01 charon: 05[NET] error writing to socket: Network is unreachable
Dec 03 14:00:01 vpn-gw-01 charon: 05[IKE] unable to initiate IKE_SA: no route to 198.51.100.1
Dec 03 14:00:14 vpn-gw-01 kernel: [881284.552] eth1: Link is Down
Dec 03 14:01:30 vpn-gw-01 charon: 08[IKE] 0 IKE_SAs established, 37 half-open
Dec 03 14:02:02 vpn-gw-01 charon: 05[NET] error writing to socket: Network is unreachable"""),

    ("OWN-003", "Nginx", "tls_certificate_expired", "network", """\
2026-12-04 00:00:03 [notice] 1182#1182: signal process started
2026-12-04 00:00:05 [info] 1190#1190: *4412 SSL_do_handshake() failed (SSL: error:0A000415:SSL routines::sslv3 alert certificate expired) while SSL handshaking, client: 10.30.1.5, server: 0.0.0.0:443
2026-12-04 00:01:12 [info] 1190#1190: *4420 SSL_do_handshake() failed (SSL: error:0A000415:SSL routines::sslv3 alert certificate expired) while SSL handshaking, client: 10.30.1.9, server: 0.0.0.0:443
2026-12-04 00:02:40 [info] 1191#1191: *4431 client closed connection while SSL handshaking, client: 10.30.1.12, server: 0.0.0.0:443
2026-12-04 06:12:00 [warn] certbot-renew: renewal of shop.example.com skipped: 'Timeout during connect (likely firewall problem)' on HTTP-01 challenge
2026-12-04 06:12:00 [warn] certbot-renew: 0 renewed, 1 failed
2026-12-04 08:15:21 [info] check-cert: shop.example.com notAfter=Dec  3 23:59:59 2026 GMT (EXPIRED 8h15m ago)
2026-12-04 08:15:44 [info] 1190#1190: *9921 SSL_do_handshake() failed (SSL: error:0A000415:SSL routines::sslv3 alert certificate expired) while SSL handshaking, client: 10.30.1.44, server: 0.0.0.0:443
2026-12-04 08:16:02 [info] mobile-api: TLS error from client app: x509: certificate has expired or is not yet valid"""),

    ("OWN-004", "PostgreSQL + app", "db_too_many_connections", "database", """\
2026-12-05 18:04:51 UTC [app] INFO  checkout: POST /api/checkout 200 182ms
2026-12-05 18:05:03 UTC [postgres] LOG:  connection received: host=10.40.2.11 port=50122
2026-12-05 18:05:03 UTC [postgres] FATAL:  sorry, too many clients already
2026-12-05 18:05:03 UTC [app] ERROR checkout: psycopg.OperationalError: connection failed: FATAL:  sorry, too many clients already
2026-12-05 18:05:03 UTC [app] ERROR checkout: POST /api/checkout 500 12ms
2026-12-05 18:05:04 UTC [pgbouncer] WARNING C-0x55d2: shop/app@10.40.2.11:50130 pooler error: no more connections allowed (max_client_conn)
2026-12-05 18:05:04 UTC [pgbouncer] LOG stats: 100 active server conns, pool size 100/100, 312 clients waiting
2026-12-05 18:05:05 UTC [postgres] FATAL:  remaining connection slots are reserved for non-replication superuser connections
2026-12-05 18:05:05 UTC [app] ERROR checkout: POST /api/checkout 500 9ms
2026-12-05 18:05:06 UTC [app] INFO  catalog: GET /api/products 200 31ms (served from cache)
2026-12-05 18:05:08 UTC [app] ERROR checkout: POST /api/checkout 500 11ms"""),

    ("OWN-005", "PostgreSQL", "db_deadlock", "database", """\
2026-12-06 11:42:10 UTC [3121] LOG:  duration: 12.3 ms  statement: UPDATE stock SET qty = qty - 1 WHERE product_id = 8812
2026-12-06 11:42:11 UTC [3140] ERROR:  deadlock detected
2026-12-06 11:42:11 UTC [3140] DETAIL:  Process 3140 waits for ShareLock on transaction 991204; blocked by process 3121.
	Process 3121 waits for ShareLock on transaction 991206; blocked by process 3140.
	Process 3140: UPDATE orders SET status = 'paid' WHERE id = 55120
	Process 3121: UPDATE stock SET qty = qty - 1 WHERE product_id = 8812
2026-12-06 11:42:11 UTC [3140] HINT:  See server log for query details.
2026-12-06 11:42:11 UTC [3140] CONTEXT:  while updating tuple (40,12) in relation "orders"
2026-12-06 11:42:11 UTC [app] ERROR orders: could not save order 55120: deadlock detected (retry 0/0)
2026-12-06 11:42:30 UTC [3122] LOG:  duration: 9.8 ms  statement: UPDATE stock SET qty = 240 WHERE product_id = 8812
2026-12-06 11:47:02 UTC [3155] ERROR:  deadlock detected
2026-12-06 11:47:02 UTC [app] ERROR orders: could not save order 55163: deadlock detected (retry 0/0)"""),

    ("OWN-006", "PostgreSQL", "db_slow_query_missing_index", "database", """\
2026-12-07 10:02:14 UTC [4410] LOG:  duration: 41022.517 ms  statement: SELECT region, sum(total) FROM orders o JOIN customers c ON c.id = o.customer_id WHERE lower(c.email) = lower($1) AND o.created_at >= $2 GROUP BY region
2026-12-07 10:02:14 UTC [4410] LOG:  auto_explain: plan:
	Hash Join  (cost=118220.11..402115.87 rows=1205 width=40) (actual time=31120.4..41018.9 rows=1180 loops=1)
	  ->  Seq Scan on customers c  (cost=0.00..92018.40 rows=6100 width=8) (actual time=0.03..29875.2 rows=1 loops=1)
	        Filter: (lower(email) = lower('a.k@example.com'))
	        Rows Removed by Filter: 1219844
	  ->  Seq Scan on orders o  (cost=0.00..288114.00 rows=410220 width=40)
2026-12-07 10:02:15 UTC [app] WARN  reports: GET /reports/monthly-sales took 41.3s
2026-12-07 10:03:40 UTC [4415] LOG:  duration: 40210.004 ms  statement: SELECT region, sum(total) FROM orders o JOIN customers c ...
2026-12-07 10:03:41 UTC [app] ERROR reports: GET /reports/monthly-sales 504 upstream timed out after 40s
2026-12-07 10:04:02 UTC [4420] LOG:  duration: 38.110 ms  statement: SELECT * FROM products WHERE id = $1"""),

    ("OWN-007", "PostgreSQL replica", "db_replication_lag", "database", """\
2026-12-08 03:00:00 UTC [primary] LOG:  maintenance: VACUUM FULL orders started
2026-12-08 03:41:12 UTC [primary] LOG:  maintenance: VACUUM FULL orders finished (wal generated: 38 GB)
2026-12-08 03:45:00 UTC [replica-1] LOG:  started streaming WAL from primary at 4A/1C000000 on timeline 1
2026-12-08 06:00:00 UTC [monitor] WARN replica-1 replay_lag=00:41:10 (threshold 00:00:30)
2026-12-08 08:00:00 UTC [monitor] WARN replica-1 replay_lag=01:12:44 (threshold 00:00:30)
2026-12-08 08:00:01 UTC [replica-1] LOG:  recovery is replaying WAL slowly: disk write latency 180 ms (iowait 92%)
2026-12-08 09:30:00 UTC [monitor] WARN replica-1 replay_lag=01:35:02 (threshold 00:00:30)
2026-12-08 09:30:05 UTC [app] INFO  customer-site: read queries routed to replica-1 (read_replica=true)
2026-12-08 09:30:07 UTC [app] INFO  admin-panel: queries routed to primary"""),

    ("OWN-008", "Linux + app", "disk_full", "application", """\
Dec 09 15:20:44 portal-01 portal[2210]: INFO upload started id=u-88120 size=2.4MB
Dec 09 15:20:45 portal-01 portal[2210]: ERROR upload u-88120 failed: [Errno 28] No space left on device: '/var/portal/uploads/tmp/u-88120.part'
Dec 09 15:21:02 portal-01 portal[2210]: ERROR upload u-88121 failed: [Errno 28] No space left on device: '/var/portal/uploads/tmp/u-88121.part'
Dec 09 15:21:30 portal-01 rsyslogd[611]: action 'action-0-builtin:omfile' suspended (module 'builtin:omfile'), retry 0. There should be messages before this one giving the reason for suspension.
Dec 09 15:22:00 portal-01 disk-check: /dev/sda1 mounted on / use=100% avail=0 (inodes 41%)
Dec 09 15:22:00 portal-01 disk-check: largest dirs: /var/log/portal 31G, /var/portal/uploads 6.1G
Dec 09 15:22:01 portal-01 disk-check: /var/log/portal/debug.log 30.7G (log rotation disabled since 2026-11-20)
Dec 09 15:22:15 portal-01 portal[2210]: INFO POST /requests 201 (no attachment)"""),

    ("OWN-009", "Kubernetes + kernel", "worker_out_of_memory", "application", """\
Dec 10 09:12:03 node-3 invoice-worker[1]: INFO rendering statement yearly-2026 for customer 44120 (pages=312)
Dec 10 09:12:41 node-3 kernel: [512331.022] Memory cgroup out of memory: Killed process 88213 (python) total-vm:2891220kB, anon-rss:1046320kB
Dec 10 09:12:41 node-3 kernel: [512331.023] oom_reaper: reaped process 88213 (python), now anon-rss:0kB
Dec 10 09:12:42 node-3 kubelet: invoice-worker-7d9f8 container "worker" terminated: reason=OOMKilled exitCode=137 (limit memory=1Gi)
Dec 10 09:12:44 node-3 kubelet: Back-off restarting failed container worker in pod invoice-worker-7d9f8
Dec 10 09:13:20 node-3 invoice-worker[1]: INFO worker started, queue depth=3012
Dec 10 09:13:22 node-3 invoice-worker[1]: INFO rendering statement yearly-2026 for customer 44120 (pages=312)
Dec 10 09:14:01 node-3 kernel: [512411.870] Memory cgroup out of memory: Killed process 88390 (python) total-vm:2890004kB, anon-rss:1046291kB
Dec 10 09:14:02 node-3 kubelet: invoice-worker-7d9f8 container "worker" terminated: reason=OOMKilled exitCode=137 (limit memory=1Gi)"""),

    ("OWN-010", "Kubernetes", "crash_loop_missing_config", "application", """\
2026-12-11T11:30:12Z kubelet: Pulling image "registry.example.com/payment-service:2.4.0"
2026-12-11T11:30:20Z kubelet: Started container payment-service
2026-12-11T11:30:22Z payment-service: Traceback (most recent call last):
2026-12-11T11:30:22Z payment-service:   File "/app/config.py", line 14, in <module>
2026-12-11T11:30:22Z payment-service:     PAYMENT_API_URL = os.environ["PAYMENT_API_URL"]
2026-12-11T11:30:22Z payment-service: KeyError: 'PAYMENT_API_URL'
2026-12-11T11:30:23Z kubelet: Container payment-service exited with code 1
2026-12-11T11:30:40Z kubelet: Back-off restarting failed container payment-service
2026-12-11T11:33:05Z kubelet: payment-service-6c5b9 status=CrashLoopBackOff restarts=6
2026-12-11T11:33:05Z deploy-bot: v2.4.0 changelog: "renamed env PAYMENTS_GATEWAY_URL -> PAYMENT_API_URL"
2026-12-11T11:33:06Z readiness: payment-service 0/3 pods ready"""),

    ("OWN-011", "Nginx", "nginx_502_upstream_down", "application", """\
2026/12/12 10:14:58 [info] 2211#2211: *51220 client 198.51.100.20 GET /v1/orders HTTP/1.1 200
2026/12/12 10:15:03 [error] 2211#2211: *51231 connect() failed (111: Connection refused) while connecting to upstream, client: 198.51.100.20, server: api.example.com, request: "GET /v1/orders HTTP/1.1", upstream: "http://127.0.0.1:8080/v1/orders"
2026/12/12 10:15:03 [error] 2211#2211: *51232 connect() failed (111: Connection refused) while connecting to upstream, client: 198.51.100.31, server: api.example.com, request: "POST /v1/orders HTTP/1.1", upstream: "http://127.0.0.1:8080/v1/orders"
2026/12/12 10:15:04 [info] 2212#2212: *51240 client 10.50.1.8 GET / HTTP/1.1 200 (server: www.example.com, static)
2026/12/12 10:15:05 [error] 2211#2211: *51245 no live upstreams while connecting to upstream, client: 198.51.100.20, server: api.example.com, upstream: "http://api_backend/v1/products"
Dec 12 10:15:01 api-01 systemd[1]: api-gunicorn.service: Main process exited, code=killed, status=9/KILL
Dec 12 10:15:01 api-01 systemd[1]: api-gunicorn.service: Failed with result 'signal'.
Dec 12 10:15:01 api-01 systemd[1]: api-gunicorn.service: Start request repeated too quickly. Refusing to restart."""),

    ("OWN-012", "Active Directory / SSO", "account_locked", "access", """\
2026-12-12 17:55:10 dc-01 Security: EventID=4724 password reset for r.sharma by self-service portal
2026-12-13 08:41:02 sso-01 auth: login failed user=r.sharma app=hr-portal reason=invalid_credentials src=10.60.3.21
2026-12-13 08:41:40 sso-01 auth: login failed user=r.sharma app=hr-portal reason=invalid_credentials src=10.60.3.21
2026-12-13 08:42:15 sso-01 auth: login failed user=r.sharma app=hr-portal reason=invalid_credentials src=10.60.3.21
2026-12-13 08:43:01 sso-01 auth: login failed user=r.sharma app=outlook-mobile reason=invalid_credentials src=10.60.9.140 (cached old password)
2026-12-13 08:43:01 sso-01 auth: login failed user=r.sharma app=outlook-mobile reason=invalid_credentials src=10.60.9.140 (cached old password)
2026-12-13 08:43:01 dc-01 Security: EventID=4740 A user account was locked out. Account=r.sharma Caller=SSO-01 threshold=5 lockout_duration=30m
2026-12-13 08:44:20 sso-01 auth: login failed user=r.sharma app=hr-portal reason=account_locked src=10.60.3.21"""),

    ("OWN-013", "VPN / RADIUS", "password_expired", "access", """\
2026-12-14 09:02:11 radius-01 radiusd: Auth: (812) Login incorrect (mschap: MS-CHAP2-Response is incorrect): [a.verma] (from client vpn-gw-01 port 0 cli 198.51.100.66)
2026-12-14 09:02:11 radius-01 radiusd: (812) ldap: user a.verma: pwdLastSet=2026-09-14, maxPwdAge=90d -> password expired 2026-12-13
2026-12-14 09:02:11 radius-01 radiusd: (812) mschap: ERROR: E=648 R=0 C=... V=3 M=Password expired
2026-12-14 09:02:30 radius-01 radiusd: Auth: (815) Login OK: [p.nair] (from client vpn-gw-01 port 0 cli 198.51.100.81)
2026-12-14 09:05:47 radius-01 radiusd: Auth: (830) Login incorrect: [a.verma] (from client vpn-gw-01 port 0 cli 198.51.100.66)
2026-12-14 09:05:47 radius-01 radiusd: (830) mschap: ERROR: E=648 R=0 C=... V=3 M=Password expired
2026-12-14 09:10:02 owa-01 auth: login ok user=a.verma app=webmail (session cookie from 2026-12-12)"""),

    ("OWN-014", "Cloud storage audit", "permission_denied_bucket", "access", """\
2026-12-12T16:22:10Z audit: principal=sec-admin action=iam:PutRolePolicy role=svc-analytics policy=least-privilege-v2 (removed: s3:ListBucket, s3:GetObject on example-exports)
2026-12-15T01:00:03Z analytics-job[1]: INFO starting nightly-dashboards, reading s3://example-exports/daily/2026-12-14/
2026-12-15T01:00:04Z analytics-job[1]: ERROR botocore.exceptions.ClientError: An error occurred (AccessDenied) when calling the ListObjectsV2 operation: Access Denied
2026-12-15T01:00:04Z audit: principal=svc-analytics action=s3:ListBucket resource=arn:aws:s3:::example-exports result=AccessDenied reason="no identity-based policy allows the s3:ListBucket action"
2026-12-15T01:00:04Z analytics-job[1]: ERROR job failed after 1 attempt, dashboards not refreshed
2026-12-15T01:00:05Z audit: principal=svc-exporter action=s3:PutObject resource=arn:aws:s3:::example-exports/daily/2026-12-15/orders.csv result=Success"""),

    ("OWN-015", "cron / backup script", "backup_silently_failing", "other", """\
Dec 05 11:20:44 orders-db audit: ALTER ROLE backup PASSWORD '***' (credential rotation, ticket SEC-1182)
Dec 06 02:00:01 db-backup-01 CRON[7712]: (backup) CMD (/opt/backup/nightly.sh >> /var/log/backup.log 2>&1)
Dec 06 02:00:02 db-backup-01 nightly.sh: pg_dump: error: connection to server at "orders-db.internal.example.com" (10.40.1.5), port 5432 failed: FATAL:  password authentication failed for user "backup"
Dec 06 02:00:02 db-backup-01 nightly.sh: backup failed, exit status 1
Dec 06 02:00:02 db-backup-01 nightly.sh: notify: mail to dba-alerts@example.com failed: sendmail: command not found
Dec 06 02:00:02 db-backup-01 CRON[7712]: (backup) END (exit status 1)
Dec 14 02:00:01 db-backup-01 CRON[9101]: (backup) CMD (/opt/backup/nightly.sh >> /var/log/backup.log 2>&1)
Dec 14 02:00:02 db-backup-01 nightly.sh: pg_dump: error: connection to server at "orders-db.internal.example.com" (10.40.1.5), port 5432 failed: FATAL:  password authentication failed for user "backup"
Dec 14 02:00:02 db-backup-01 nightly.sh: notify: mail to dba-alerts@example.com failed: sendmail: command not found"""),
]


def main() -> None:
    snippets = [
        {
            "id": f"LOG-OWN-{incident_id[-3:]}",
            "incident_id": incident_id,
            "system": system,
            "scenario": scenario,
            "category_hint": category,
            "source": "synthetic (written for this project)",
            "content": text,
        }
        for incident_id, system, scenario, category, text in LOGS
    ]
    OUT.write_text(json.dumps(snippets, indent=2, ensure_ascii=False))
    print(f"Saved {len(snippets)} synthetic log snippets to {OUT}")
    for s in snippets:
        n = s["content"].count("\n") + 1
        print(f"  {s['id']:<12} {s['incident_id']}  {n:>2} lines  {s['scenario']}")


if __name__ == "__main__":
    main()
