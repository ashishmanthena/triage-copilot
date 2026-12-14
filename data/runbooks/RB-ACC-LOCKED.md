---
id: RB-ACC-LOCKED
title: Account locked after failed logins
category: access
---

# Account locked after failed logins

## Symptoms
- A user cannot log in to any app and is told the account is locked.
- It often starts soon after a password change or reset.
- Unlocking helps for a few minutes, then the account locks again.

## Log signs
- SSO: `login failed user=... app=hr-portal reason=invalid_credentials` repeated several times
- SSO: `login failed user=... app=outlook-mobile reason=invalid_credentials ... (cached old password)`
- Windows: `EventID=4740 A user account was locked out.` (shows the `Caller` computer)
- Windows: `EventID=4625 An account failed to log on` (`0xC000006A` bad password, `0xC0000234` account locked)
- SSO: `login failed ... reason=account_locked`
- Windows: `EventID=4724` password reset shortly before the failures

## Likely causes
1. A phone, mail client, mapped drive or saved Wi-Fi profile keeps trying the **old password** after a reset.
2. The user mistyped the new password several times.
3. A script or service is running with the user's old credentials.
4. Someone else is guessing the password (see **RB-ACC-BRUTE-FORCE**).

## Check
1. **Security first:** verify the user's identity (call back on the number in the directory, or the help-desk ID check) before discussing or unlocking the account.
2. See the lockout state:
   ```powershell
   Get-ADUser <user> -Properties LockedOut, BadLogonCount, LastBadPasswordAttempt, PasswordLastSet
   ```
3. Find the source: Event 4740 on the domain controller shows the `Caller` computer; SSO logs show the `app` and `src` IP of the failed attempts.
4. Check whether the failures come from a known device of the user, or from unknown IPs or countries.

## Fix
1. Ask the user to remove or update the old password on every device: phone mail app, tablets, saved credentials, mapped drives.
2. Unlock the account only after step 1, otherwise it locks again:
   ```powershell
   Unlock-ADAccount -Identity <user>
   ```
3. Watch the logs for 10 minutes; if failures return, find the next source from the new `src` IP.
4. If a service or script uses the account, update its stored credential, or move it to a service account.
5. If the attempts come from unknown sources, **do not unlock**: reset the password, revoke sessions and follow **RB-ACC-BRUTE-FORCE**.

Never ask for, or send, a password over chat, email or a ticket. Use the self-service reset portal or a one-time temporary password given by phone after identity check.

## Prevent
- Tell users after a reset to update the password on phones and mail clients.
- Use modern auth / SSO tokens on mobile mail instead of stored passwords.
- Alert on repeated lockouts of the same account.

## Escalate
Escalate to the security team if failures come from unknown IPs, many accounts lock at once, or a privileged/admin account is affected. Password problems without lockout: see **RB-ACC-PASSWORD**.
