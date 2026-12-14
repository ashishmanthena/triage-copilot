---
id: RB-APP-INTEGRATION
title: Third-party integration and sync failures
category: application
---

# Third-party integration and sync failures

## Symptoms
- Data stops syncing between two tools (e.g. tickets not appearing in JIRA or ClickUp, search results stale in Elasticsearch).
- An integration that worked for months fails suddenly, often after an upgrade or a credential change.
- A sync job shows "running" for hours, or webhooks stop arriving.

## Log signs
- `HTTP 401 Unauthorized`, `invalid_token`, `token expired`, `The access token expired`
- `HTTP 403 Forbidden` (the integration user lost a permission)
- `HTTP 429 Too Many Requests`, `Retry-After: 60`, `rate limit exceeded`
- Webhooks: `delivery failed`, `410 Gone`, `signature verification failed`, `timed out after 10s`
- Elasticsearch: `version_conflict_engine_exception`, `cluster_block_exception`, `illegal_argument_exception` after an upgrade
- Version mismatch: `unsupported API version`, `404 Not Found` on an old endpoint, `deprecated ... removed`

## Likely causes
1. An API token or OAuth refresh token expired, was rotated, or its owner left.
2. Rate limits hit after volume grew or a retry loop started.
3. One side was upgraded and the API or schema changed (removed endpoint, new required field).
4. The webhook URL changed, or the receiving endpoint is down or rejects the signature.
5. A sync job crashed mid-run and its lock was never released.

## Check
1. Call the third-party API by hand with the integration's credentials (keep tokens out of shell history):
   ```bash
   curl -sS -i -H "Authorization: Bearer $TOKEN" https://api.vendor.example.com/v1/me
   ```
2. Read the status code and the `Retry-After` / `X-RateLimit-Remaining` headers.
3. Check the vendor's status page and changelog for outages or breaking changes.
4. Check the sync job: last successful run, current lock, and error count in its log.
5. For webhooks, check the delivery history in the vendor's admin page.

## Fix
1. **Pause the sync** if it is failing in a loop, so it stops burning rate limits or writing bad data.
2. For 401/403: issue a new token for a service account (not a person), store it in the secret manager, and restart the integration.
3. For 429: respect `Retry-After`, add exponential backoff, and lower batch size or concurrency.
4. For version issues: update the client library or connector to a version that supports the new API, or pin to the old API version if the vendor allows it.
5. Clear a stale job lock only after confirming no other run is active, then re-run the sync for the missed time window.
6. **Warning:** a full re-sync or re-index can overwrite newer data or hit rate limits hard; run it off-peak and take a backup first.

## Prevent
- Use service accounts and alert 14 days before token expiry.
- Alert when a sync has not succeeded for 2× its normal interval.
- Test integrations in staging before upgrading either side.

## Escalate
Contact the vendor's support if their API returns 5xx for more than 30 minutes; page the integration owner if business data (orders, tickets) is out of sync for more than an hour.
