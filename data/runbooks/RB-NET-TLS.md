---
id: RB-NET-TLS
title: Expired or invalid TLS/SSL certificate
category: network
---

# Expired or invalid TLS/SSL certificate

## Symptoms
- Browsers show "Your connection is not private" / `NET::ERR_CERT_DATE_INVALID`.
- Mobile apps and API clients fail to connect, often starting exactly at midnight UTC.
- Plain HTTP works, or the site works with "ignore certificate" turned on.

## Log signs
- nginx: `SSL_do_handshake() failed (SSL: error:0A000415:SSL routines::sslv3 alert certificate expired) while SSL handshaking`
- nginx: `client closed connection while SSL handshaking`
- certbot: `Timeout during connect (likely firewall problem)` on the HTTP-01 challenge; `0 renewed, 1 failed`
- certbot: `Certbot failed to authenticate some domains`, `Challenge failed for domain`
- Go clients: `x509: certificate has expired or is not yet valid`
- Other clients: `certificate verify failed`, `CERT_HAS_EXPIRED`, `unable to get local issuer certificate`, `certificate signed by unknown authority`, `hostname mismatch`

## Likely causes
1. Automatic renewal failed silently: certbot could not complete the HTTP-01 challenge (port 80 blocked, redirect, DNS pointing elsewhere).
2. The cert was renewed on disk, but nginx was never reloaded so it still serves the old one.
3. A manually bought certificate was not tracked and simply ran out.
4. Wrong chain: the intermediate certificate is missing, or the cert does not cover the hostname.

## Check
1. What the server is actually serving:
   ```bash
   echo | openssl s_client -connect <domain>:443 -servername <domain> 2>/dev/null \
     | openssl x509 -noout -subject -issuer -dates
   ```
2. What is on disk: `certbot certificates` (shows expiry per domain).
3. Why renewal failed: `less /var/log/letsencrypt/letsencrypt.log`.
4. Is port 80 reachable from outside for the challenge? `curl -I http://<domain>/.well-known/acme-challenge/test`
5. Is the renewal timer running? `systemctl list-timers | grep certbot`

## Fix
1. Fix whatever blocked the challenge (open port 80 in the firewall/security group, remove a redirect for `/.well-known/acme-challenge/`).
2. Test, then renew:
   ```bash
   certbot renew --dry-run
   certbot renew --cert-name <domain>
   ```
3. Check the nginx config and reload (no downtime): `nginx -t && systemctl reload nginx`.
4. Verify again with the `openssl s_client` command above, and from a mobile client.
5. If HTTP-01 cannot work, switch to the DNS-01 challenge, or install a certificate from another CA.
6. Last resort: `certbot renew --force-renewal`. **Warning:** Let's Encrypt rate limits apply; repeated forced renewals can block you for days.

## Prevent
- Alert 21 and 7 days before any certificate expires (monitor the served cert, not just the file).
- Add a deploy hook so nginx reloads after renewal: `--deploy-hook "systemctl reload nginx"`.
- Keep an inventory of all certificates, including manually bought ones.

## Escalate
Page the on-call web/network engineer immediately if a customer-facing domain is serving an expired certificate and renewal does not succeed within 15 minutes.
