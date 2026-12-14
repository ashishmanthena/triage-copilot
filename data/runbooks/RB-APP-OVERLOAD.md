---
id: RB-APP-OVERLOAD
title: Slowdowns and crashes under peak load (capacity, scaling)
category: application
---

# Slowdowns and crashes under peak load

## Symptoms
- The system is slow or times out during peak hours (Monday morning, month end, a sale), and fine at other times.
- The application crashes or a full outage happens during peak usage.
- Response times climb, then 502/503/504 errors appear; users report "delays during peak hours".

## Log signs
- nginx: `upstream timed out (110: Connection timed out) while reading response header from upstream`, `504 Gateway Time-out`
- gunicorn: `[CRITICAL] WORKER TIMEOUT`; uWSGI: `listen queue of socket ... full`
- `429 Too Many Requests` from your own rate limiter; `503 Service Unavailable`
- Kubernetes: `0/5 nodes are available: insufficient cpu`, HPA at `maxReplicas`
- Host: load average far above CPU count, high `%iowait`, swap in use
- Downstream: `FATAL: sorry, too many clients already` (see **RB-DB-CONNECTIONS**)

## Likely causes
1. Not enough capacity: CPU or memory saturated at peak.
2. Autoscaling missing, too slow, or capped at a low maximum.
3. A shared dependency (database, cache, external API) is the real bottleneck.
4. Expensive requests (reports, searches) not cached or not moved to background jobs.
5. Retries from clients multiply the load (retry storm).

## Check
1. Where is the saturation?
   ```bash
   kubectl top pods -n prod --sort-by=cpu
   kubectl get hpa -n prod
   uptime; vmstat 1 5
   ```
2. Request rate, latency (p95/p99) and error rate on your dashboards, compared with a normal day.
3. Database and cache health: active connections, slow queries (see **RB-DB-SLOW-QUERY**), cache hit rate.
4. Which endpoints are slowest or most called: top URLs in the access log.

## Fix
1. **Shed or delay non-essential load:** pause batch jobs and reports during peak, enable rate limiting on heavy endpoints.
2. Scale out the stateless tier:
   ```bash
   kubectl scale deployment/web -n prod --replicas=10
   kubectl patch hpa web -n prod -p '{"spec":{"maxReplicas":20}}'
   ```
3. Turn on or extend caching for hot, read-heavy pages and API responses.
4. If the database is the bottleneck, do not add app replicas (it makes it worse); add read replicas or fix queries.
5. Make clients back off: exponential backoff with jitter instead of tight retries.
6. **Warning:** scaling up node size or database instance class may cause a restart; plan it for a quiet window.

## Prevent
- Load-test before known peaks with realistic traffic.
- Autoscale on CPU and request latency, with headroom (target 60–70% CPU).
- Alert on p95 latency and saturation, not only on errors.

## Escalate
Page on-call and the service owner if error rate exceeds 5% or p95 latency doubles for more than 10 minutes at peak, or if scaling out does not help.
