---
id: RB-ACC-BRUTE-FORCE
title: Brute-force logins and suspected security breach
category: access
---

# Brute-force logins and suspected breach

## Symptoms
- Many failed SSH or web logins from one or a few IPs, often for `root`, `admin` or made-up user names.
- Auth logs grow fast; CPU spikes from sshd; accounts get locked.
- Possible breach signs: an unexpected successful login, new users or SSH keys, odd processes or outbound traffic.

## Log signs
- OpenSSH: `Failed password for root from 203.0.113.45 port 31473 ssh2`
- OpenSSH: `Failed password for invalid user admin from 203.0.113.45 port 55177 ssh2`
- OpenSSH: `Invalid user test9 from 198.51.100.23`
- OpenSSH: `pam_unix(sshd:auth): authentication failure; ... rhost=... user=root`
- OpenSSH: `Received disconnect from ...: 14: No more user authentication methods available. [preauth]`
- OpenSSH: `reverse mapping checking getaddrinfo for ... failed - POSSIBLE BREAK-IN ATTEMPT!`
- Linux (older): `sshd(pam_unix)[19939]: authentication failure; logname= uid=0 euid=0 tty=NODEVssh ruser= rhost=... user=root`
- **Danger sign:** `Accepted password for root from ...` or `Accepted publickey for ...` from an unknown IP

## Likely causes
1. Automated internet scanning against SSH exposed on port 22 with password login enabled.
2. Credential stuffing against a web login using leaked passwords.
3. Weak or default passwords on an account (a successful login means a likely breach).

## Check
1. **First, did any login succeed from an attacker IP?**
   ```bash
   sudo grep -E "Accepted (password|publickey)" /var/log/auth.log
   last -i | head -30
   ```
2. Top attacking IPs: `sudo grep "Failed password" /var/log/auth.log | awk '{print $(NF-3)}' | sort | uniq -c | sort -rn | head`
3. Is password login enabled? `sudo sshd -T | grep -E "passwordauthentication|permitrootlogin"`
4. If a login succeeded: look for new users (`/etc/passwd`), new keys (`~/.ssh/authorized_keys`), cron jobs and unknown processes.

## Fix
1. **If any login succeeded: contain first.** Isolate the host from the network (security group / firewall), but do **not** power it off or wipe it; preserve logs and disk for investigation.
2. Block the attacking IPs and install fail2ban:
   ```bash
   sudo ufw deny from 203.0.113.45
   sudo apt-get install fail2ban && sudo systemctl enable --now fail2ban
   sudo fail2ban-client status sshd
   ```
3. Disable password and root login in `/etc/ssh/sshd_config` (`PasswordAuthentication no`, `PermitRootLogin no`), keep a second session open, then `sudo sshd -t && sudo systemctl reload sshd`.
4. Restrict SSH to the VPN or a bastion host (e.g. only `10.0.0.0/8`).
5. Rotate passwords, SSH keys and API keys for any account that was targeted or could have been exposed.
6. **Warning:** rebuilding a compromised host from a clean image is the safe end state, but only after the security team has taken copies of evidence.

## Prevent
- Key-only SSH, no root login, MFA on bastion and web logins.
- fail2ban or equivalent rate limiting on every internet-facing login.
- Alert on bursts of failed logins and on any successful login from a new country or IP.

## Escalate
Page the security team **immediately** if any login from a suspicious IP succeeded, or if you see new accounts, keys or unknown processes. For a user simply locked out by the attack, see **RB-ACC-LOCKED**.
