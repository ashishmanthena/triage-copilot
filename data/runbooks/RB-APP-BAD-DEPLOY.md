---
id: RB-APP-BAD-DEPLOY
title: "Crash loop after a deploy: missing config, rollback"
category: application
---

# Crash loop after a deploy

## Symptoms
- A service goes down right after a new version is released.
- New pods never become ready; the old version worked fine.
- Restarting the pods does not help; they crash within seconds every time.

## Log signs
- Python: `KeyError: '<ENV_VAR>'` raised from `os.environ["<ENV_VAR>"]` at startup
- Kubelet: `Container <service> exited with code 1`
- Kubelet: `Back-off restarting failed container`, pod `status=CrashLoopBackOff`
- Readiness: `0/3 pods ready`
- Changelog hint: `renamed env <OLD_NAME> -> <ENV_VAR>`
- Other common forms: `CreateContainerConfigError: secret "..." not found`, `configmap "..." not found`, `ImagePullBackOff`, `ModuleNotFoundError`, `Error: Cannot find module`, database migration errors at startup

## Likely causes
1. The new version expects an environment variable, secret or config key that was renamed or never added.
2. A required secret or ConfigMap is missing in this environment (it existed only in staging).
3. A wrong or missing image tag, or a dependency not included in the image.
4. A database migration or schema change the new code depends on did not run.

## Check
1. Which pods are failing and why:
   ```bash
   kubectl get pods -l app=<service>
   kubectl describe pod <pod>
   kubectl logs <pod> --previous
   ```
2. What changed: `kubectl rollout history deployment/<service>` and the release notes or diff.
3. Compare the env the code expects with what the pod gets:
   ```bash
   kubectl get deployment <service> -o jsonpath='{.spec.template.spec.containers[0].env}'
   ```

## Fix
1. **Roll back first** to restore service, then debug:
   ```bash
   kubectl rollout undo deployment/<service>
   kubectl rollout status deployment/<service>
   ```
2. Add the missing or renamed setting (keep the old name too during the transition):
   ```bash
   kubectl set env deployment/<service> <ENV_VAR>=<value>
   ```
   For secrets, update the Secret object instead of putting values in plain env.
3. Redeploy the new version once config is in place, ideally to one pod or a canary first.
4. If a database migration is involved, check it before rolling forward; rolling back code past a migration can break things.
5. **Warning:** do not delete the deployment or force-push config to production without review; a rollback is safer and reversible.

## Prevent
- Validate all required config at startup with a clear error message, and check it in CI against each environment.
- Use readiness probes and rolling updates (`maxUnavailable: 0`) so a bad version never replaces all healthy pods.
- Document env var renames in the release notes and support both names for one release.

## Escalate
Page the service owner if rollback fails, if the previous version also crashes, or if payments or checkout are down for more than 10 minutes.
