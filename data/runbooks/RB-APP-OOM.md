---
id: RB-APP-OOM
title: "Out of memory: processes or containers killed (OOMKilled)"
category: application
---

# Out of memory (OOMKilled)

## Symptoms
- A worker or container restarts again and again, often on the same job.
- Large jobs fail (e.g. a very large PDF report, a big export) while small ones work.
- A queue backs up because workers die before finishing; the host feels slow or swaps.

## Log signs
- Kernel: `Memory cgroup out of memory: Killed process 88213 (python)`
- Kernel: `oom_reaper: reaped process 88213 (python), now anon-rss:0kB`
- Kubelet: `terminated: reason=OOMKilled exitCode=137 (limit memory=1Gi)`
- Kubelet: `Back-off restarting failed container`
- Other common forms: `Out of memory: Killed process` (host-wide OOM), `java.lang.OutOfMemoryError: Java heap space`, Python `MemoryError`, Node.js `JavaScript heap out of memory`, Docker `"OOMKilled": true`

## Likely causes
1. One job is much larger than usual and loads everything into memory at once.
2. The container memory limit is too low for real workloads.
3. A memory leak: usage climbs steadily over hours until the limit is hit.
4. Too many workers or threads per pod/host, each holding its own copy of data.

## Check
1. Confirm it was an OOM kill and see the limit:
   ```bash
   kubectl describe pod <pod> | grep -A5 "Last State"
   kubectl get pod <pod> -o jsonpath='{.spec.containers[*].resources}'
   ```
2. Current memory use: `kubectl top pod -l app=<worker>` (or `free -m`, `ps aux --sort=-rss | head` on a host).
3. On a host, find kernel OOM messages: `sudo dmesg -T | grep -iE "killed process|out of memory"`
4. Find which job was running just before each kill (look for a job id or size in the app log).

## Fix
1. **Stop the crash loop:** move the oversized job aside (dead-letter queue, or mark it skipped) so the other jobs can run.
2. Raise the memory limit to fit real jobs, keeping requests close to limits:
   ```bash
   kubectl set resources deployment/<worker> -c worker --requests=memory=1Gi --limits=memory=2Gi
   ```
3. Reduce workers or concurrency per pod so each job has more headroom.
4. Fix the code: stream or process large jobs in chunks (e.g. render a PDF page by page) instead of loading all at once.
5. If memory grows steadily, treat it as a leak: profile it and restart workers on a schedule (e.g. `max_requests`) as a stopgap.
6. **Warning:** do not disable the OOM killer or remove memory limits; one runaway pod can then take down the whole node.

## Prevent
- Alert when a container uses more than 85% of its limit, and on any `OOMKilled` restart.
- Load-test with the largest realistic jobs, not just average ones.
- Put a size limit or separate "large job" queue with bigger workers.

## Escalate
Page on-call if OOM kills spread to other pods on the node, if the node itself goes `NotReady`, or if the queue backlog threatens a deadline (billing, payroll). If the cause is peak traffic, see **RB-APP-OVERLOAD**.
