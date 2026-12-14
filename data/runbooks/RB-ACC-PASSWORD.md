---
id: RB-ACC-PASSWORD
title: Expired or reset passwords, login rejected
category: access
---

# Expired or reset passwords

## Symptoms
- A user cannot log in to VPN or a system, but other users can.
- Apps with an existing session (e.g. webmail) still work, which hides the problem.
- The user says the password is correct; it worked last week.

## Log signs
- RADIUS: `Login incorrect (mschap: MS-CHAP2-Response is incorrect): [<user>]`
- RADIUS: `mschap: ERROR: E=648 R=0 C=... V=3 M=Password expired` (E=648 = password expired, E=691 = wrong password)
- LDAP: `pwdLastSet=<date>, maxPwdAge=90d -> password expired <date>`
- Linux PAM: `sshd(pam_unix)[...]: authentication failure; logname= uid=0 euid=0 tty=NODEVssh ruser= rhost=...`
- Kerberos: `klogind[...]: Kerberos authentication failed`, `Authentication failed from ...: Permission denied in replay cache code`
- Kerberos KDC: `KDC_ERR_KEY_EXPIRED` (password expired), `KDC_ERR_PREAUTH_FAILED` (wrong password)
- Windows: `EventID=4771` / `4625` with status `0xC0000071` (password expired) or `0xC0000224` (must change password)

## Likely causes
1. The password reached `maxPwdAge` and expired; VPN/RADIUS cannot show a "change password" prompt.
2. The password was reset (by admin or self-service) and the user is still using the old one.
3. The user must change the password at next logon ("pwdLastSet = 0").
4. Kerberos: clock skew over 5 minutes, or a replay-cache problem on the server.

## Check
1. **Security first:** verify the user's identity before any reset (call back on the directory number, or the help-desk ID check).
2. Check password age and state:
   ```powershell
   Get-ADUser <user> -Properties PasswordLastSet, PasswordExpired, msDS-UserPasswordExpiryTimeComputed |
     Select-Object Name, PasswordLastSet, PasswordExpired,
       @{n='Expires';e={[datetime]::FromFileTime($_.'msDS-UserPasswordExpiryTimeComputed')}}
   ```
3. Linux: `chage -l <user>` shows the expiry date; `faillock --user <user>` shows recent failures.
4. Kerberos: compare time on client and KDC (`timedatectl`); clock skew over 5 minutes breaks login.
5. Many failures from unknown IPs are an attack, not a password problem: see **RB-ACC-BRUTE-FORCE**.

## Fix
1. Ask the user to change the expired password themselves on the self-service portal or a domain PC, then retry the VPN.
2. If they cannot, issue a one-time temporary password (given by phone after the identity check) that must be changed at next logon:
   ```powershell
   Set-ADAccountPassword <user> -Reset -NewPassword (Read-Host -AsSecureString "Temp password")
   Set-ADUser <user> -ChangePasswordAtLogon $true
   ```
3. Linux local accounts: `sudo passwd <user>` then `sudo chage -d 0 <user>` to force a change.
4. Kerberos: fix time sync (`chronyc makestep`), then `kinit <user>` to get a fresh ticket.
5. If repeated bad attempts locked the account, see **RB-ACC-LOCKED**.

Never ask for, or send, a password over chat, email or a ticket.

## Prevent
- Email users 14 and 3 days before their password expires.
- Let VPN users change an expired password (MS-CHAPv2 password change, or SSO portal).

## Escalate
Escalate to the identity team if self-service reset fails, many users fail at once (directory or RADIUS problem), or a privileged account is affected.
