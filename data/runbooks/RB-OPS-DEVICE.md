---
id: RB-OPS-DEVICE
title: End-user device, hardware and local software problems
category: other
---

# End-user device, hardware and local software problems

## Symptoms
- One user's laptop or desktop is slow, freezes, or an app "does not run smoothly" on it.
- An app crashes or will not start on one device, while it works for colleagues.
- Peripherals misbehave: audio latency or crackling in meetings, monitor not detected, keyboard/mouse lag through a KVM switch or dock.
- Problems started after an OS update, driver update or new hardware.

## Log signs
- Windows Event Viewer: `Application Error` (Event ID 1000), `Application Hang` (1002), `Kernel-Power` (41), `Display driver nvlddmkm stopped responding`
- macOS: `Application Not Responding`, `kernel_task` high CPU (thermal throttling), crash reports in `~/Library/Logs/DiagnosticReports`
- Linux: `dmesg` lines like `usb 1-2: device descriptor read/64, error -71`, `ALSA: underrun occurred`, `I/O error, dev sda`
- Disk health: `SMART: Reallocated_Sector_Ct` rising, `Disk is about to fail`

## Likely causes
1. Not enough resources: low RAM, nearly full disk, too many startup apps or browser tabs.
2. An outdated, wrong or freshly updated driver (audio, graphics, dock/USB).
3. The app version does not support this OS, or its local cache/profile is corrupted.
4. Faulty hardware: failing disk, overheating, bad cable, or a cheap KVM/USB hub adding latency.
5. Network or account issues that only look like a device problem (see RB-NET-PROXY, RB-ACC-PASSWORD).

## Check
1. Scope: does it happen for other users or on another device? If yes, it is not the device — triage as a service issue.
2. Resource use: Task Manager / Activity Monitor / `top`; free disk space; uptime (when was it last restarted?).
3. Recent changes: OS updates, driver updates, newly installed apps or hardware.
4. For peripherals: connect directly (bypass the KVM/dock/hub), try another cable/port, and check the device in Device Manager / `lsusb`.
5. Disk and battery health: `wmic diskdrive get status`, `smartctl -a /dev/sda`, battery report (`powercfg /batteryreport`).

## Fix
1. Restart the device, close heavy apps, free disk space, and disable unneeded startup items.
2. Update the app to a supported version; clear its cache or reset the user profile for that app.
3. Update or roll back the driver that changed (audio/graphics/dock). For audio latency, use the vendor driver, set a matching sample rate, and turn off audio "enhancements".
4. Replace suspect cables, connect peripherals directly, or swap the KVM/dock for a known good one.
5. If hardware is failing, back up the user's data first, then arrange a repair or replacement device.
6. Last resort: reinstall/reimage the OS. **Warning:** this erases local data; confirm a verified backup of the user's files first (see RB-OPS-BACKUP).

## Prevent
- Keep devices on a managed update schedule and a tested driver baseline.
- Set minimum hardware specs for heavy apps; replace devices on a lifecycle plan.
- Teach users to save work to synced storage, not only the local disk.

## Escalate
Hand over to desktop support / hardware vendor if the device has a hardware fault, if data may be lost, or if several users on the same model see the same problem (possible bad update — treat as a wider incident).
