---
id: RB-NET-VPN
title: VPN tunnel down or remote users cannot connect
category: network
---

# VPN tunnel down or remote users cannot connect

## Symptoms
- Remote staff all get disconnected at once and cannot reconnect.
- A site-to-site link drops: one office cannot reach servers in the other.
- The VPN client says "connecting..." forever or "peer not responding".
- Only one user fails: more likely a password or account issue (see RB-ACC-PASSWORD).

## Log signs
- strongSwan: `sending DPD request`, then `retransmit 1 of request with message ID ...`
- strongSwan: `giving up after 5 retransmits`, `peer not responding, deleting IKE_SA`
- strongSwan: `error writing to socket: Network is unreachable`, `unable to initiate IKE_SA: no route to ...`
- strongSwan: `0 IKE_SAs established, N half-open`
- Kernel: `eth1: Link is Down` (the uplink interface lost carrier)
- Other common: `NO_PROPOSAL_CHOSEN`, `AUTHENTICATION_FAILED`, `received TS_UNACCEPTABLE notify`, `IKE_SA_INIT timed out`

## Likely causes
1. The gateway's internet uplink (cable, ISP, switch port) is down.
2. A firewall or NAT change blocks UDP 500/4500 or ESP.
3. Routing broke: the default route via the uplink is gone.
4. A config mismatch after a change: proposals/ciphers, pre-shared key, or certificate on one side.
5. An expired gateway certificate (see RB-NET-TLS) or user passwords expired (see RB-ACC-PASSWORD).

## Check
1. Is the uplink up? `ip link show eth1` and `ethtool eth1 | grep "Link detected"`.
2. Is there a route out? `ip route` and `ping -c 3 198.51.100.1`.
3. Tunnel state:
   ```bash
   swanctl --list-sas        # or: ipsec statusall
   journalctl -u strongswan --since "30 min ago" | grep -E "IKE|NET"
   ```
4. Are IKE packets leaving and coming back?
   ```bash
   tcpdump -ni eth1 udp port 500 or udp port 4500
   ```
5. Ask the ISP or data-centre team whether there is an outage on the line.

## Fix
1. If the link is down, check the cable/port and bring the interface back: `ip link set eth1 up`. Ask the ISP to check the line if carrier stays down.
2. Restore the default route if it is missing: `ip route add default via 198.51.100.1 dev eth1`.
3. Re-open UDP 500/4500 and ESP on the firewall if a recent change blocked them.
4. Reload the config and re-initiate the tunnel:
   ```bash
   swanctl --load-all
   swanctl --initiate --child remote-users
   ```
5. If config was changed, revert to the last working `swanctl.conf`/`ipsec.conf` and compare proposals with the peer.
6. Last resort: `systemctl restart strongswan`. **Warning:** this drops every tunnel and user session on the gateway.

## Prevent
- Monitor uplink state and the number of established IKE_SAs; alert when it drops to 0.
- Use a second uplink or a standby gateway for failover.
- Track gateway certificate expiry and review VPN config changes.

## Escalate
Page the network on-call if all remote users are down for more than 10 minutes, or if the uplink stays down after checking the cable and port (ISP ticket needed).
