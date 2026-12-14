"""
Check every runbook in data/runbooks/ and load it into the `runbooks` table.

Run:  python scripts/load_runbooks.py

Checks, before touching the database:
  - every id in data/runbooks/index.json has a file <id>.md, and vice versa
  - the front matter (id, title, category) matches index.json
  - all template sections are present, in order

Safe to run again: existing runbooks are updated (upsert).
Embedding the runbooks for RAG is a separate step (Day 9).
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.db import connect  # noqa: E402

RUNBOOK_DIR = Path("data/runbooks")
SECTIONS = ["Symptoms", "Log signs", "Likely causes", "Check", "Fix", "Prevent", "Escalate"]


def parse(path: Path) -> dict:
    """Split a runbook into its front matter fields and its Markdown body."""
    text = path.read_text()
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.DOTALL)
    if not match:
        raise ValueError("missing the --- front matter --- block at the top")
    meta = dict(
        line.split(":", 1) for line in match.group(1).splitlines() if ":" in line
    )
    # Strip spaces, and the quotes YAML needs around titles that contain a colon.
    meta = {k.strip(): v.strip().strip('"').strip("'") for k, v in meta.items()}
    return {**meta, "content": match.group(2).strip()}


def check(runbook: dict, expected: dict) -> list[str]:
    """Return a list of problems (empty = OK)."""
    problems = []
    for field in ("id", "title", "category"):
        if runbook.get(field) != expected[field]:
            problems.append(f"{field} is {runbook.get(field)!r}, index.json says {expected[field]!r}")
    headings = re.findall(r"^## (.+)$", runbook["content"], re.MULTILINE)
    if headings != SECTIONS:
        problems.append(f"sections are {headings}, expected {SECTIONS}")
    return problems


def main() -> None:
    index = {r["id"]: r for r in json.loads((RUNBOOK_DIR / "index.json").read_text())}
    files = {p.stem: p for p in RUNBOOK_DIR.glob("RB-*.md")}

    errors = []
    for missing in sorted(set(index) - set(files)):
        errors.append(f"{missing}: no file {missing}.md yet")
    for extra in sorted(set(files) - set(index)):
        errors.append(f"{extra}.md: not listed in index.json")

    runbooks = []
    for rb_id in sorted(set(index) & set(files)):
        try:
            rb = parse(files[rb_id])
        except ValueError as e:
            errors.append(f"{rb_id}: {e}")
            continue
        errors += [f"{rb_id}: {p}" for p in check(rb, index[rb_id])]
        runbooks.append(rb)

    if errors:
        print("Fix these first:")
        for e in errors:
            print("  -", e)
        sys.exit(1)

    with connect() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO runbooks (id, title, category, content)
                VALUES (%(id)s, %(title)s, %(category)s, %(content)s)
                ON CONFLICT (id) DO UPDATE SET
                    title = EXCLUDED.title, category = EXCLUDED.category, content = EXCLUDED.content
                """,
                runbooks,
            )
        rows = conn.execute(
            "SELECT category, count(*) FROM runbooks GROUP BY category ORDER BY category"
        ).fetchall()

    print(f"All {len(runbooks)} runbooks passed the checks and are loaded:")
    for category, n in rows:
        print(f"  {n:>2}  {category}")


if __name__ == "__main__":
    main()
