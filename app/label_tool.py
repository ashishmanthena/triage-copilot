"""
Golden-set labelling tool: write the correct answer for each incident.

Run:   streamlit run app/label_tool.py
Needs: the database running (docker compose up -d) with tickets and logs loaded.

Every save goes to the `golden_labels` table AND is exported to
data/golden/golden.json, so your labels are in git, not only in the database.

There is deliberately NO AI in this tool: the golden set must be your judgment.
"""

import json
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.db import connect  # noqa: E402

RUNBOOKS = json.loads((ROOT / "data/runbooks/index.json").read_text())
GOLDEN_FILE = ROOT / "data/golden/golden.json"
SEVERITIES = ["P1", "P2", "P3", "P4"]
CATEGORIES = ["network", "database", "application", "access", "other"]
SEVERITY_HELP = {
    "P1": "core service down for most users, money lost now, or active breach",
    "P2": "major feature broken for many users, no good workaround",
    "P3": "partly broken / slow / intermittent, workaround exists, or one team",
    "P4": "one user or minor, not blocking",
}

st.set_page_config(page_title="Golden-set labelling", layout="wide")


# ---------- database helpers ----------

def load_incidents() -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT i.id, i.subject, i.body, i.dataset_priority, g.incident_id IS NOT NULL "
            "FROM incidents i LEFT JOIN golden_labels g ON g.incident_id = i.id ORDER BY i.id"
        ).fetchall()
    return [dict(zip(["id", "subject", "body", "dataset_priority", "labelled"], r)) for r in rows]


def load_logs(incident_id: str) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT snippet_id, system, source, content FROM logs WHERE incident_id = %s ORDER BY id",
            (incident_id,),
        ).fetchall()
    return [dict(zip(["snippet_id", "system", "source", "content"], r)) for r in rows]


def load_label(incident_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT severity, category, root_cause, evidence_lines, runbook_ids "
            "FROM golden_labels WHERE incident_id = %s",
            (incident_id,),
        ).fetchone()
    return dict(zip(["severity", "category", "root_cause", "evidence_lines", "runbook_ids"], row)) if row else None


def save_label(incident_id: str, label: dict) -> None:
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO golden_labels (incident_id, severity, category, root_cause, evidence_lines, runbook_ids)
            VALUES (%(id)s, %(severity)s, %(category)s, %(root_cause)s, %(evidence_lines)s, %(runbook_ids)s)
            ON CONFLICT (incident_id) DO UPDATE SET
                severity = EXCLUDED.severity, category = EXCLUDED.category,
                root_cause = EXCLUDED.root_cause, evidence_lines = EXCLUDED.evidence_lines,
                runbook_ids = EXCLUDED.runbook_ids, labelled_at = now()
            """,
            {"id": incident_id, **label},
        )
    export_golden()


def export_golden() -> int:
    """Write every label to data/golden/golden.json (sorted, so git diffs stay small)."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT incident_id, severity, category, root_cause, evidence_lines, runbook_ids "
            "FROM golden_labels ORDER BY incident_id"
        ).fetchall()
    keys = ["incident_id", "severity", "category", "root_cause", "evidence_lines", "runbook_ids"]
    GOLDEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    GOLDEN_FILE.write_text(json.dumps([dict(zip(keys, r)) for r in rows], indent=2, ensure_ascii=False))
    return len(rows)


# ---------- page ----------

incidents = load_incidents()
ids = [i["id"] for i in incidents]
done = sum(i["labelled"] for i in incidents)

with st.sidebar:
    st.header("Golden set")
    st.progress(done / len(incidents), text=f"{done} / {len(incidents)} labelled")
    only_todo = st.toggle("Show only unlabelled", value=False)
    if "go_to" in st.session_state:  # set by "Save and go to next"
        st.session_state.current = st.session_state.pop("go_to")
    choices = [i for i in incidents if not (only_todo and i["labelled"])] or incidents
    if "current" not in st.session_state or st.session_state.current not in ids:
        st.session_state.current = next((i["id"] for i in incidents if not i["labelled"]), ids[0])
    choice_ids = [c["id"] for c in choices]
    if st.session_state.current not in choice_ids:
        st.session_state.current = choice_ids[0]
    st.selectbox(
        "Incident",
        choice_ids,
        key="current",
        format_func=lambda x: ("✅ " if next(i for i in incidents if i["id"] == x)["labelled"] else "⬜ ") + x,
    )
    with st.expander("Labelling rules", expanded=False):
        for level, text in SEVERITY_HELP.items():
            st.markdown(f"**{level}**: {text}")
        st.markdown(
            "**Category** = where the root cause is, not where the symptom shows.\n\n"
            "Full guide: `docs/labelling_guide.md`"
        )

incident = next(i for i in incidents if i["id"] == st.session_state.current)
existing = load_label(incident["id"]) or {}
logs = load_logs(incident["id"])

left, right = st.columns([3, 2], gap="large")

with left:
    st.subheader(f"{incident['id']}: {incident['subject']}")
    st.write(incident["body"].replace("<br>", "\n"))
    if incident["dataset_priority"]:
        st.caption(f"The dataset's own priority: {incident['dataset_priority']} (not our severity; judge for yourself)")

    st.markdown("#### Logs")
    st.caption("Tick the lines that PROVE the root cause (usually 1–4). Skip noise.")
    evidence: list[str] = []
    if not logs:
        st.info("This ticket has no logs. Judge from the text and start the root cause with “Likely:”.")
    for log in logs:
        st.markdown(f"**{log['snippet_id']}**: {log['system']} · _{log['source']}_")
        for n, line in enumerate(log["content"].split("\n"), start=1):
            if st.checkbox(
                f"`{n:>2}  {line}`",
                value=line in existing.get("evidence_lines", []),
                key=f"ev-{incident['id']}-{log['snippet_id']}-{n}",
            ):
                evidence.append(line)

with right:
    st.markdown("#### Your answer")
    severity = st.radio(
        "Severity", SEVERITIES, horizontal=True,
        index=SEVERITIES.index(existing["severity"]) if existing else None,
        key=f"sev-{incident['id']}",
    )
    if severity:
        st.caption(f"{severity}: {SEVERITY_HELP[severity]}")
    category = st.radio(
        "Category (where the root cause is)", CATEGORIES, horizontal=True,
        index=CATEGORIES.index(existing["category"]) if existing else None,
        key=f"cat-{incident['id']}",
    )
    root_cause = st.text_area(
        "Root cause (1–2 sentences: what failed and why)",
        value=existing.get("root_cause", ""), height=110, key=f"rc-{incident['id']}",
    )
    runbook_labels = {r["id"]: f"{r['id']}: {r['title']}" for r in RUNBOOKS}
    runbook_ids = st.multiselect(
        "Runbooks to open first (1–2)",
        list(runbook_labels),
        default=existing.get("runbook_ids", []),
        format_func=runbook_labels.get,
        max_selections=3,
        key=f"rb-{incident['id']}",
    )

    problems = []
    if not severity:
        problems.append("pick a severity")
    if not category:
        problems.append("pick a category")
    if len(root_cause.strip()) < 15:
        problems.append("write a root cause (at least a sentence)")
    if logs and not evidence:
        problems.append("tick at least one evidence line")

    if st.button("Save and go to next", type="primary", disabled=bool(problems), use_container_width=True):
        save_label(incident["id"], {
            "severity": severity, "category": category, "root_cause": root_cause.strip(),
            "evidence_lines": evidence, "runbook_ids": runbook_ids,
        })
        todo = [i["id"] for i in incidents if not i["labelled"] and i["id"] != incident["id"]]
        later = [x for x in todo if x > incident["id"]] or todo
        if later:
            st.session_state.go_to = later[0]
        st.toast(f"Saved {incident['id']}")
        st.rerun()
    if problems:
        st.caption("To save: " + ", ".join(problems) + ".")
    if existing:
        st.success("Already labelled. Saving again updates it.")
