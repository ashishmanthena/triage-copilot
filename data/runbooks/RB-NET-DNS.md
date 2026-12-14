---
id: RB-NET-DNS
title: DNS resolution failures (SERVFAIL, cannot resolve host)
category: network
---

# DNS resolution failures

## Symptoms
- Apps cannot reach internal services by name, but reaching them by IP still works.
- Many services fail at the same moment, often right after a DNS or network config change.
- Some names resolve (public ones, cached ones) while internal names fail, or lookups take ~4–5 seconds and then fail.

## Log signs
- CoreDNS: `plugin/forward: no healthy upstreams`
- CoreDNS: `SERVFAIL qr,rd` in the query log, with a duration of ~4s (upstream timeout)
- CoreDNS: `forward upstream <upstream-dns-ip>:53 unreachable: dial udp <upstream-dns-ip>:53: i/o timeout`
- Node.js: `Error: getaddrinfo EAI_AGAIN <host>`; also `getaddrinfo ENOTFOUND <host>`
- Python/curl: `Temporary failure in name resolution`, `Name or service not known`, `Could not resolve host`
- dig/nslookup: `status: SERVFAIL`, `status: NXDOMAIN`, `connection timed out; no servers could be reached`
- OpenSSH: `reverse mapping checking getaddrinfo for <name> [<ip>] failed - POSSIBLE BREAK-IN ATTEMPT!` (the client IP has no matching reverse/forward DNS; usually harmless, but see RB-ACC-BRUTE-FORCE if it comes with many failed logins)

## Likely causes
1. A config change (Corefile, `/etc/resolv.conf`, DHCP options) points to the wrong or unreachable upstream resolvers.
2. The upstream DNS servers are down, or a firewall now blocks UDP/TCP port 53 to them.
3. An internal zone or record was deleted or not yet propagated (NXDOMAIN rather than SERVFAIL).
4. DNS pods/servers are overloaded or crash-looping (see RB-APP-OOM).
5. For the SSH message: the client IP has no PTR record, or PTR and A records do not match.

## Check
1. Query the internal resolver directly, then the upstream:
   ```bash
   dig @10.20.0.10 <service>.internal.example.com +short
   dig @<upstream-dns-ip> <service>.internal.example.com
   ```
2. Can the DNS server reach its upstreams on port 53?
   ```bash
   nc -vzu <upstream-dns-ip> 53; nc -vz <upstream-dns-ip> 53
   ```
3. What changed recently: `kubectl -n kube-system get configmap coredns -o yaml`, or `git log` on the DNS config repo.
4. CoreDNS health: `kubectl -n kube-system get pods -l k8s-app=kube-dns` and `kubectl -n kube-system logs -l k8s-app=kube-dns --tail=50`.
5. On a client: `cat /etc/resolv.conf` and `resolvectl status`.

## Fix
1. **Quick relief:** for one or two critical hosts, add a temporary `/etc/hosts` entry on the affected servers (remember to remove it later).
2. If a recent config change caused it, roll the Corefile/resolver config back to the last known good version and reload:
   ```bash
   kubectl -n kube-system rollout restart deployment coredns
   ```
3. If the upstreams are down, point `forward . ` at working resolvers (e.g. the secondary DNS pair) and open port 53 in the firewall if it was blocked.
4. Recreate any missing internal records in the zone, then flush caches (`resolvectl flush-caches`).
5. For SSH reverse-mapping noise only: add the PTR record, or set `UseDNS no` in `/etc/ssh/sshd_config`. **Warning:** check first that the source is not a brute-force attack.

## Prevent
- Review and test DNS config changes in staging; keep the Corefile in git.
- Alert on SERVFAIL rate and on `no healthy upstreams` in CoreDNS logs.
- Always configure at least two upstream resolvers in different locations.

## Escalate
Page the network on-call if internal names fail across many services for more than 5 minutes, or if rolling back the config does not restore resolution.
