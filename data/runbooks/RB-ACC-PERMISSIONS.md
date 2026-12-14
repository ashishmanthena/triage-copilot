---
id: RB-ACC-PERMISSIONS
title: Permission denied (403, AccessDenied) after policy changes
category: access
---

# Permission denied after policy changes

## Symptoms
- A job, service or user that worked yesterday now fails with "Access Denied" or HTTP 403.
- Other users or services can still reach the same resource.
- It started soon after an IAM, firewall, file permission or web server config change.

## Log signs
- AWS: `An error occurred (AccessDenied) when calling the ListObjectsV2 operation: Access Denied`
- Audit: `action=s3:ListBucket ... result=AccessDenied reason="no identity-based policy allows the s3:ListBucket action"`
- Audit: `action=iam:PutRolePolicy role=... policy=<policy-name> (removed: s3:ListBucket, s3:GetObject ...)`
- AWS: `is not authorized to perform: s3:GetObject ... because no identity-based policy allows ...` or `... with an explicit deny`
- Apache: `[error] [client 192.0.2.10] Directory index forbidden by rule: /var/www/html/`
- Apache/nginx: `AH01630: client denied by server configuration`, `Permission denied` (file owner/mode), HTTP `403 Forbidden`
- Linux: `Permission denied`, `EACCES`

## Likely causes
1. A "least privilege" policy change removed a permission that was still needed (e.g. `s3:ListBucket` on the bucket, `s3:GetObject` on `bucket/*`).
2. An explicit `Deny` in a bucket policy, SCP or permission boundary.
3. The service now runs under a different role or user.
4. Web server: no index file and `Options -Indexes`, a `Require` rule, or wrong file ownership/mode.

## Check
1. Who is the caller really? `aws sts get-caller-identity`
2. What does the role allow now, and what changed? Look up `PutRolePolicy` / `PutBucketPolicy` events in CloudTrail around the start time.
   ```bash
   aws iam get-role-policy --role-name <service-role> --policy-name <policy-name>
   ```
3. Test the exact action:
   ```bash
   aws iam simulate-principal-policy --policy-source-arn arn:aws:iam::111122223333:role/<service-role> \
     --action-names s3:ListBucket --resource-arns arn:aws:s3:::<bucket>
   ```
4. Apache: check `DocumentRoot` has an index file, the `<Directory>` rules, and `ls -l` ownership.

## Fix
1. **Security first:** confirm with the resource owner or security team that the access is really needed before granting it. Never just grant `*`.
2. Add back only the missing actions, scoped to the exact resource: `s3:ListBucket` on `arn:aws:s3:::<bucket>`, and `s3:GetObject` on `arn:aws:s3:::<bucket>/*` (optionally limited by prefix).
3. Apply the fixed policy, re-run the simulation, then re-run the failed job:
   ```bash
   aws iam put-role-policy --role-name <service-role> --policy-name <policy-name> --policy-document file://policy.json
   ```
4. Apache: add an `index.html`, or fix ownership (`chown -R apache: /var/www/html`) and modes (`644` files, `755` dirs). Do not turn on `Options Indexes` just to stop the error.
5. **Only if the business is blocked and security agrees:** roll back to the previous policy version, and record it as a temporary exception.

## Prevent
- Test policy changes against every service that uses the role (IAM Access Analyzer, policy simulator) before applying.
- Announce permission changes to owners of affected services.

## Escalate
Escalate to the security/cloud team if an explicit Deny or SCP blocks access, if you lack rights to change the policy, or if the denial looks like an attack.
