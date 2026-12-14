---
id: RB-NET-PROXY
title: Connection drops, proxy failures and high latency
category: network
---

# Connection drops, proxy failures and high latency

## Symptoms
- Some apps or websites fail to load while others work fine.
- Connections drop mid-session, or pages load very slowly and time out.
- Problems only happen on the office network or only through the corporate proxy.

## Log signs
- Proxifier: `Could not connect to proxy proxy.example.com:5070 - connection attempt failed with error 10061`
- Proxifier: `Could not connect through proxy proxy.example.com:5070 - Proxy server cannot establish a connection with the target, status code 403`
- Proxifier: `Could not connect through proxy ... - Proxy closed the connection unexpectedly.`
- Proxifier: `A connection request was canceled before the completion.`
- Squid: `TCP_DENIED/403`, `TCP_MISS/503`, `ERR_CONNECT_FAIL`
- Clients: `Connection reset by peer`, `Connection timed out`, `502 Bad Gateway`, `407 Proxy Authentication Required`, `ERR_PROXY_CONNECTION_FAILED`

## Likely causes
1. The proxy server is down, overloaded or unreachable (error 10061 = connection refused).
2. Proxy policy blocks the destination host or port (status code 403).
3. The client or app timed out or cancelled first (slow proxy, slow upstream, user closed the app).
4. Network problems: packet loss, a saturated link, or an MTU mismatch causing drops.
5. Proxy authentication expired (407), or the destination name does not resolve (see RB-NET-DNS).

## Check
1. Is the proxy up and listening?
   ```bash
   nc -vz proxy.example.com 5070
   curl -x http://proxy.example.com:5070 -I https://www.example.com
   ```
2. Same request without the proxy (from a host allowed direct access) to tell proxy vs. target problems apart.
3. Packet loss and latency along the path: `mtr -rwc 50 proxy.example.com`
4. On the proxy: CPU, memory, open connections (`ss -s`) and the access log for `TCP_DENIED` lines for the target.
5. Is it one app, one user, or everyone? Check the time pattern in the logs.

## Fix
1. For a single user: restart the app/proxy client, check proxy settings and credentials.
2. If the target is blocked (403) and it is a legitimate business site, request an allow-list change through the normal approval process.
3. If the proxy is overloaded, add capacity or move traffic to a second proxy; raise client timeouts slightly if requests are just slow.
4. If there is packet loss or link saturation, find the top talkers and involve the network team; fix MTU if large packets fail (`ping -M do -s 1472 <host>`).
5. Last resort: restart the proxy service. **Warning:** this drops every active session for every user.

## Prevent
- Monitor proxy health, connection counts and error rate; run two proxies behind a load balancer.
- Track latency and packet loss on key links.
- Document the allow-list request process for users.

## Escalate
Page the network on-call if the proxy is unreachable for many users, or if packet loss above 5% lasts more than 10 minutes.
