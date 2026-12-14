---
id: RB-APP-WEB-ERRORS
title: Web server errors (502/503, upstream down, worker errors)
category: application
---

# Web server errors (502/503)

## Symptoms
- Users get `502 Bad Gateway` or `503 Service Unavailable` on the API or site.
- Static pages served directly by the web server still load; dynamic pages fail.
- Errors start suddenly, often after the app process crashes or is killed.

## Log signs
- nginx: `connect() failed (111: Connection refused) while connecting to upstream`
- nginx: `no live upstreams while connecting to upstream`
- systemd: `<app-service>.service: Main process exited, code=killed, status=9/KILL`
- systemd: `Start request repeated too quickly. Refusing to restart.`
- Apache: `mod_jk child workerEnv in error state 6`, `jk2_init() Can't find child 1566 in scoreboard`
- OpenStack nova: `WARNING nova.virt.libvirt.imagecache ... Unknown base file`, API lines with `status: 404` (usually harmless noise, not the cause)
- Other common forms: `upstream timed out (110: Connection timed out)`, `upstream prematurely closed connection`, `502 Bad Gateway`, `[CRITICAL] WORKER TIMEOUT` (gunicorn)

## Likely causes
1. The app server behind the web server crashed or was killed (often by the OOM killer: `status=9/KILL`).
2. systemd gave up restarting it after too many fast failures.
3. Wrong upstream address or port after a config change.
4. Workers stuck or timed out, so the proxy sees no healthy backend.
5. Apache/mod_jk connector to Tomcat broken or misconfigured.

## Check
1. Is the app process running and listening?
   ```bash
   systemctl status <app-service>
   sudo ss -ltnp | grep 8080
   curl -sS -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8080/health
   ```
2. Why it stopped: `journalctl -u <app-service> --since "30 min ago"` and `sudo dmesg -T | grep -i "killed process"`
3. Web server errors: `sudo tail -n 100 /var/log/nginx/error.log` (or `/var/log/httpd/error_log`).
4. Validate config: `sudo nginx -t` or `sudo apachectl configtest`.

## Fix
1. **Restart the backend** after clearing systemd's failure counter:
   ```bash
   sudo systemctl reset-failed <app-service>
   sudo systemctl restart <app-service>
   ```
2. If it was killed for memory (`status=9/KILL`), see **RB-APP-OOM**; if it crashes on startup after a release, see **RB-APP-BAD-DEPLOY**.
3. Fix the upstream address or port if wrong, test with `nginx -t`, then `sudo systemctl reload nginx` (reload, not restart).
4. For Apache/mod_jk errors, check `workers2.properties` and that Tomcat is up, then `sudo apachectl graceful`.
5. If traffic is the cause (workers saturated), see **RB-APP-OVERLOAD**.
6. **Warning:** a full web server restart drops all open connections; prefer reload or graceful.

## Prevent
- Add health checks and alert on 5xx rate, not just on process up/down.
- Run at least two backends behind the proxy so one crash is not an outage.
- Set sane `Restart=on-failure`, `RestartSec=5` and `StartLimitBurst` in the systemd unit.

## Escalate
Page on-call if 5xx errors exceed 5% of requests for more than 5 minutes, or if the backend will not stay up after a restart.
