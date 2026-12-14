"""
Checks on the data files. No database or model needed, so these run anywhere
(including GitHub Actions later).
"""

import sys

from tests.conftest import ROOT

SEVERITIES = {"P1", "P2", "P3", "P4"}
CATEGORIES = {"network", "database", "application", "access", "other"}


def test_fifty_tickets_with_unique_ids(tickets):
    assert len(tickets) == 50
    assert sum(i.startswith("PUB-") for i in tickets) == 35
    assert sum(i.startswith("OWN-") for i in tickets) == 15


def test_every_ticket_has_subject_and_body(tickets):
    for t in tickets.values():
        assert t["subject"].strip(), t["id"]
        assert len(t["body"]) > 50, t["id"]


def test_logs_belong_to_real_tickets(tickets, logs_by_incident):
    assert set(logs_by_incident) <= set(tickets)
    assert len(logs_by_incident) == 30
    # every own ticket has a log: their root cause is only findable there
    assert all(f"OWN-{n:03d}" in logs_by_incident for n in range(1, 16))


def test_runbook_files_match_index_and_template(runbook_index):
    sys.path.insert(0, str(ROOT / "scripts"))
    from load_runbooks import RUNBOOK_DIR, check, parse

    files = {p.stem: p for p in (ROOT / RUNBOOK_DIR).glob("RB-*.md")}
    assert set(files) == set(runbook_index)
    for rb_id, path in files.items():
        assert check(parse(path), runbook_index[rb_id]) == [], rb_id


def test_runbooks_contain_no_test_specific_names():
    """Guard against leakage: runbooks must not copy names from the test incidents."""
    leaky = ["PAYMENT_API_URL", "payment-service", "r.sharma", "a.verma", "svc-analytics",
             "example-exports", "inventory-api", "shop.example.com", "41022", "api-gunicorn"]
    for path in (ROOT / "data/runbooks").glob("RB-*.md"):
        text = path.read_text()
        found = [w for w in leaky if w in text]
        assert not found, f"{path.name} contains {found}"


# ---------- the golden set ----------

def test_golden_set_is_complete(golden, tickets):
    ids = [g["incident_id"] for g in golden]
    assert len(ids) == len(set(ids)), "duplicate labels"
    assert set(ids) == set(tickets), "every ticket needs exactly one label"


def test_golden_values_are_valid(golden, runbook_index):
    for g in golden:
        assert g["severity"] in SEVERITIES, g["incident_id"]
        assert g["category"] in CATEGORIES, g["incident_id"]
        assert len(g["root_cause"]) >= 15, g["incident_id"]
        assert g["runbook_ids"], f"{g['incident_id']} has no runbook"
        assert set(g["runbook_ids"]) <= set(runbook_index), g["incident_id"]


def test_evidence_lines_really_appear_in_the_logs(golden, logs_by_incident):
    """Every evidence line must be a real line of that incident's logs."""
    for g in golden:
        lines = {line for log in logs_by_incident.get(g["incident_id"], []) for line in log.split("\n")}
        for ev in g["evidence_lines"]:
            assert ev in lines, f"{g['incident_id']}: evidence not in its logs: {ev[:60]}"


def test_tickets_with_logs_have_evidence_and_others_say_likely(golden, logs_by_incident):
    for g in golden:
        if g["incident_id"] in logs_by_incident:
            assert g["evidence_lines"], f"{g['incident_id']} has logs but no evidence ticked"
        else:
            assert not g["evidence_lines"], g["incident_id"]
