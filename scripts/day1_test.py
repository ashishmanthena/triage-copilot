"""
Day 1 smoke test: send ONE sample ticket to the model and get JSON triage back.

Run from the project folder (with the venv active):
    python scripts/day1_test.py
    python scripts/day1_test.py --model meta-llama/llama-3.1-8b-instruct
"""

import argparse
import json
import sys
from pathlib import Path

# Let this script import from src/ when run as `python scripts/day1_test.py`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.llm import DEFAULT_MODEL, chat  # noqa: E402

SAMPLE_TICKET = """\
Title: Checkout page returning 500 errors since 09:10
Reported by: L1 support, 24x7 desk
Description: Multiple customers report "Something went wrong" when paying.
Started around 09:10 UTC. Roughly 40% of checkout attempts failing.

Logs:
2026-12-08 09:10:02 ERROR [payment-api] psycopg2.OperationalError: FATAL: sorry, too many clients already
2026-12-08 09:10:02 ERROR [payment-api] POST /api/checkout 500 (1204 ms)
2026-12-08 09:10:05 WARN  [pgbouncer] pool 'payments' full: 100/100 connections in use
2026-12-08 09:10:07 ERROR [payment-api] POST /api/checkout 500 (1311 ms)
2026-12-08 09:10:09 INFO  [payment-api] GET /health 200 (3 ms)
"""

SYSTEM_PROMPT = """\
You are an IT incident triage assistant for a 24x7 software support team.
Read the ticket and logs, then reply with ONLY a JSON object with these keys:
  "severity":   one of "P1", "P2", "P3", "P4"
                (P1 = outage / major customer impact, P4 = minor / cosmetic)
  "category":   one of "network", "database", "application", "access", "other"
  "root_cause": one or two sentences on the most likely cause
  "evidence":   list of the exact log lines that support your root cause
  "next_steps": list of 2-4 short, safe diagnostic or fix steps for an engineer
Do not invent log lines. If unsure, say so in root_cause.
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()

    print(f"Sending sample ticket to {args.model} ...\n")
    result = chat(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": SAMPLE_TICKET},
        ],
        model=args.model,
        json_mode=True,
    )

    print(json.dumps(result.data, indent=2))
    cost = f"${result.cost_usd:.6f}" if result.cost_usd is not None else "n/a"
    print(
        f"\nmodel={result.model}  latency={result.latency_s}s  "
        f"tokens in/out={result.prompt_tokens}/{result.completion_tokens}  cost={cost}"
    )

    # Simple checks so you can see at a glance that it worked.
    required = {"severity", "category", "root_cause", "evidence", "next_steps"}
    missing = required - set(result.data)
    if missing:
        print(f"\nFAIL: missing keys {sorted(missing)}")
        sys.exit(1)
    print("\nPASS: got valid JSON triage with all required keys.")


if __name__ == "__main__":
    main()
