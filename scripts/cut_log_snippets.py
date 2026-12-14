"""
Cut the Loghub sample logs into short snippets, each showing one kind of problem.

Input:  data/raw/loghub/<System>_2k.log   (downloaded, git-ignored)
Output: data/logs/loghub_snippets.json    (small, committed)

Run:  python scripts/cut_log_snippets.py

How it works:
  1. For each system we list "scenarios": a pattern for a problem line
     (e.g. "Failed password") and the category it hints at.
  2. For each scenario we find matching lines in different parts of the file
     and cut a window around each: a few lines BEFORE the problem (context)
     and the rest after it, like an engineer would paste into a ticket.
  3. Windows never overlap, so no two snippets repeat the same lines.

Source: Loghub, https://github.com/logpai/loghub (free for research and
academic work; cite the Loghub paper). Logs are not anonymised by Loghub.
"""

import json
import re
from pathlib import Path

RAW = Path("data/raw/loghub")
OUT = Path("data/logs/loghub_snippets.json")
BEFORE, LENGTH = 3, 15  # 3 lines of context, 15 lines per snippet

# system -> list of (scenario name, regex for the problem line, category hint, how many)
SCENARIOS = {
    "OpenSSH": [
        ("ssh_brute_force", r"Failed password for", "access", 2),
        ("ssh_auth_methods_exhausted", r"No more user authentication methods", "access", 1),
        ("ssh_reverse_dns_failed", r"reverse mapping checking getaddrinfo .* failed", "network", 1),
    ],
    "Linux": [
        ("linux_auth_failure", r"sshd\(pam_unix\).*authentication failure", "access", 2),
        ("kerberos_auth_failed", r"Kerberos authentication failed", "access", 1),
        ("logrotate_crashed", r"logrotate: ALERT exited abnormally", "application", 1),
    ],
    "Apache": [
        ("apache_worker_error_state", r"workerEnv in error state", "application", 2),
        ("apache_directory_forbidden", r"Directory index forbidden", "access", 1),
        ("apache_child_missing", r"Can't find child .* in scoreboard", "application", 1),
    ],
    "HDFS": [
        ("hdfs_block_serving_exception", r"Got exception while serving", "database", 2),
    ],
    "OpenStack": [
        ("openstack_unknown_base_file", r"Unknown base file", "application", 1),
        ("openstack_api_404", r"status: 404", "application", 1),
    ],
    "Proxifier": [
        ("proxy_connect_failed", r"Could not connect (to|through) proxy", "network", 2),
        ("proxy_request_cancelled", r"connection request was canceled", "network", 1),
    ],
    "Zookeeper": [
        ("zk_election_channel_failed", r"Cannot open channel to .* at election address", "network", 1),
        ("zk_connection_broken", r"Connection broken for id", "network", 1),
        ("zk_old_client_rejected", r"Connection request from old client", "application", 1),
    ],
}


def read_lines(path: Path) -> list[str]:
    """Read a log file, fixing Windows/old-Mac line endings (\\r\\n and \\r)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n").rstrip("\n").split("\n")


def main() -> None:
    snippets = []
    for system, scenarios in SCENARIOS.items():
        lines = read_lines(RAW / f"{system}_2k.log")
        used: set[int] = set()  # line numbers already inside a snippet
        for name, pattern, category, count in scenarios:
            hits = [i for i, line in enumerate(lines) if re.search(pattern, line)]
            if not hits:
                print(f"  ! no match for {name} in {system}")
                continue
            # Look for hits spread over the file: start, middle, ...
            targets = [len(lines) * k // count for k in range(count)]
            for target in targets:
                for i in (h for h in hits if h >= target):
                    start = max(0, i - BEFORE)
                    window = range(start, min(len(lines), start + LENGTH))
                    if used.isdisjoint(window):
                        break
                else:
                    continue  # no free window found for this target
                used.update(window)
                n = sum(s["system"] == system for s in snippets) + 1
                snippets.append({
                    "id": f"LOG-{system.upper()}-{n:02d}",
                    "system": system,
                    "scenario": name,
                    "category_hint": category,
                    "source": "Loghub (logpai/loghub), research use",
                    "start_line": start + 1,  # 1-based, as in an editor
                    "content": "\n".join(lines[j] for j in window),
                })

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(snippets, indent=2, ensure_ascii=False))
    print(f"Saved {len(snippets)} snippets to {OUT}\n")
    for s in snippets:
        print(f"  {s['id']:<18} {s['category_hint']:<12} {s['scenario']}")


if __name__ == "__main__":
    main()
