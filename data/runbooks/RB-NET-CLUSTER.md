---
id: RB-NET-CLUSTER
title: Cluster nodes cannot reach each other (quorum, election, broken links)
category: network
---

# Cluster nodes cannot reach each other

## Symptoms
- A cluster service (ZooKeeper, Kafka, etcd, Elasticsearch) becomes read-only or unavailable.
- Leader elections keep happening; clients see frequent disconnects or session expiry.
- One node looks healthy alone, but the cluster reports lost quorum.

## Log signs
- ZooKeeper: `Cannot open channel to 2 at election address /10.10.34.12:3888`
- ZooKeeper: `Connection broken for id <sid>, my id = 1, error =`
- ZooKeeper: `Interrupted while waiting for message on queue`, `Send worker leaving thread`
- ZooKeeper: `Connection request from old client /10.10.34.19:33442; will be dropped if server is in r-o mode`
- ZooKeeper: `caught end of stream exception`, `Notification time out`, `java.net.ConnectException: Connection refused`
- etcd/Elasticsearch: `lost leader`, `failed to reach the peer`, `master not discovered yet`

## Likely causes
1. A node is down, or its process crashed (OOM, full disk; see RB-APP-OOM, RB-APP-DISK-FULL).
2. A firewall or security-group change blocks the peer ports (ZooKeeper: 2888 quorum, 3888 election).
3. Network partition or packet loss between racks or zones.
4. Long GC pauses or overload make a node miss heartbeats.
5. Mismatched config (`server.N` list) or mixed client/server versions after an upgrade ("old client").

## Check
1. Status of every node:
   ```bash
   echo srvr | nc 10.10.34.11 2181      # Mode: leader / follower
   echo ruok | nc 10.10.34.12 2181      # needs 4lw.commands.whitelist
   ```
2. Peer ports open between nodes: `nc -vz 10.10.34.12 2888` and `nc -vz 10.10.34.12 3888`.
3. Packet loss/latency between nodes: `mtr -rwc 50 10.10.34.12`.
4. Process health on the bad node: `systemctl status zookeeper`, `free -m`, `df -h`, GC logs.
5. Compare `server.N=` lines in `zoo.cfg` on all nodes; they must be identical.

## Fix
1. Restart only the failed node's service (`systemctl restart zookeeper`) once its disk/memory issue is fixed; the others keep quorum.
2. Re-open peer ports on the firewall if a change blocked them.
3. Fix network loss with the network team; avoid running cluster nodes across a flaky link.
4. Correct any config mismatch, then do a rolling restart, one node at a time, waiting for each to rejoin.
5. Upgrade or reconfigure "old clients" to a supported client version.
6. Last resort: rebuild a node's data dir from a healthy peer. **Warning:** never wipe data on more than one node, and never on the leader; you can lose the whole dataset.

## Prevent
- Use an odd number of nodes (3 or 5) spread across failure domains.
- Monitor quorum state, leader changes and peer latency.
- Keep firewall rules for cluster ports in code and review changes.

## Escalate
Page the platform on-call if quorum is lost (cluster read-only or down), or if leader elections repeat for more than 5 minutes.
