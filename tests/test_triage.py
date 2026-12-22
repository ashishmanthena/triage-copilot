"""Checks on the triage code that need no model call (free and fast)."""

import pytest

from src.triage import (build_user_message, check_answer, check_evidence, check_fix_steps,
                        check_runbooks, load_prompt)


def test_prompt_v1_has_the_rules_and_output_format():
    prompt = load_prompt("v1")
    for word in ["P1", "P4", "network", "database", "application", "access", "other", "JSON"]:
        assert word in prompt


def test_user_message_numbers_log_lines():
    msg = build_user_message({
        "id": "X-1", "subject": "Checkout 500", "body": "Pay fails.<br>Since 18:05.",
        "logs": [{"system": "Postgres", "content": "first line\nFATAL: too many clients"}],
    })
    assert "Subject: Checkout 500" in msg
    assert "Pay fails.\nSince 18:05." in msg          # <br> turned into a newline
    assert "L1: first line" in msg and "L2: FATAL: too many clients" in msg


def test_user_message_says_when_there_are_no_logs():
    msg = build_user_message({"id": "X-2", "subject": "s", "body": "b", "logs": []})
    assert "Logs: none attached." in msg


STEP = {"action": "Check the pool", "runbook": None, "risk": "safe"}


def test_check_answer_accepts_and_normalises():
    out = check_answer({"severity": "p2", "category": " Database ", "reasoning": "pool full",
                        "root_cause": "Pool exhausted.", "evidence": [], "runbook_ids": [], "fix_steps": [STEP]})
    assert out == {"severity": "P2", "category": "database", "reasoning": "pool full",
                   "root_cause": "Pool exhausted.", "evidence": [], "runbook_ids": [], "fix_steps": [STEP]}


@pytest.mark.parametrize("cut_off", [
    {"root_cause": "The VPN gateway lost carrier ("},      # stopped before the fix steps (seen on OWN-002)
    {"root_cause": "", "fix_steps": [STEP]},
])
def test_check_answer_rejects_a_cut_off_answer(cut_off):
    with pytest.raises(ValueError, match="incomplete answer"):
        check_answer({"severity": "P2", "category": "network", **cut_off})


@pytest.mark.parametrize("bad", [
    {"severity": "P5", "category": "network"},
    {"severity": "high", "category": "network"},
    {"severity": "P1", "category": "hardware"},
    {"category": "network"},
    ["P1", "network"],
])
def test_check_answer_rejects_invalid_output(bad):
    with pytest.raises(ValueError):
        check_answer(bad)


LOGS = [
    {"system": "app", "content": "10:00 INFO start\n10:01 FATAL:  sorry, too many clients already\n10:02 ERROR checkout 500"},
    {"system": "pgbouncer", "content": "10:01 LOG pool size 100/100, 312 clients waiting"},
]


def statuses(evidence):
    return [e["status"] for e in check_evidence(evidence, LOGS)]


def test_evidence_exact_line_is_found():
    # extra spaces in the quote are fine; a copied "L2: " prefix is ignored
    assert statuses([{"log": 1, "line": 2, "quote": "L2: 10:01 FATAL: sorry, too many clients already"}]) == ["exact"]


def test_evidence_part_of_a_line_is_enough_if_long():
    assert statuses([{"log": 2, "line": 1, "quote": "pool size 100/100, 312 clients waiting"}]) == ["exact"]


def test_evidence_real_line_with_wrong_number_is_misplaced():
    check = check_evidence([{"log": 1, "line": 3, "quote": "pool size 100/100, 312 clients waiting"}], LOGS)
    assert check[0]["status"] == "misplaced" and check[0]["found_at"] == (2, 1)


@pytest.mark.parametrize("item", [
    {"log": 1, "line": 2, "quote": "FATAL: connection pool exhausted"},       # invented
    {"log": 1, "line": 2, "quote": "too many clients"},                         # too short to prove anything
    {"log": 9, "line": 99, "quote": "a line from a log that does not exist"},  # bad pointers
    {"quote": "10:02 ERROR checkout 500 and the database crashed"},             # reworded / extended
])
def test_evidence_not_in_the_log_is_a_hallucination(item):
    assert statuses([item]) == ["not_found"]


INCIDENT = {"id": "X-3", "subject": "s", "body": "b", "logs": []}


def test_user_message_includes_full_runbooks_with_rag():
    msg = build_user_message(INCIDENT, [{"runbook_id": "RB-DB-CONNECTIONS", "title": "DB limit",
                                         "content": "# DB limit\n## Fix\nRaise the pool."}])
    assert "=== RB-DB-CONNECTIONS ===" in msg and "Raise the pool." in msg


def test_user_message_lists_runbooks_without_rag():
    msg = build_user_message(INCIDENT, [{"runbook_id": "RB-NET-DNS", "title": "DNS failures", "content": None}])
    assert "RB-NET-DNS: DNS failures" in msg and "===" not in msg


def test_check_runbooks_keeps_only_offered_ids():
    valid, invalid = check_runbooks(["rb-net-dns", "RB-NET-DNS", "RB-MADE-UP", "RB-NET-VPN", "RB-NET-TLS", "RB-NET-PROXY"],
                                    ["RB-NET-DNS", "RB-NET-VPN", "RB-NET-TLS", "RB-NET-PROXY"])
    assert valid == ["RB-NET-DNS", "RB-NET-VPN", "RB-NET-TLS"]   # normalised, no repeats, max 3
    assert invalid == ["RB-MADE-UP"]


@pytest.mark.db
def test_triage_end_to_end_with_a_fake_model(conn, monkeypatch):
    """Runs the whole triage() path (load, message, checks, save) without calling a real model."""
    import json
    import src.triage as triage_mod
    from src.llm import LLMResult

    answer = {"severity": "P1", "category": "database", "reasoning": "r", "root_cause": "Pool full.",
              "evidence": [{"log": 1, "line": 3, "quote": "FATAL:  sorry, too many clients already"}],
              "runbook_ids": ["RB-DB-CONNECTIONS", "RB-MADE-UP"],
              "fix_steps": [{"action": "Run SHOW POOLS; and check cl_waiting", "runbook": "RB-DB-CONNECTIONS", "risk": "safe"},
                            {"action": "Terminate idle-in-transaction sessions", "runbook": "RB-DB-CONNECTIONS", "risk": "safe"}]}
    fake = LLMResult(text=json.dumps(answer), model="fake/model", latency_s=0.1,
                     prompt_tokens=10, completion_tokens=5, cost_usd=0.0, data=answer)
    monkeypatch.setattr(triage_mod, "chat", lambda *a, **k: fake)

    result = triage_mod.triage("OWN-004", model="fake/model", use_rag=False)
    try:
        assert result["error"] is None
        assert result["evidence_found"] == 1
        assert result["runbook_ids"] == ["RB-DB-CONNECTIONS"]
        assert result["invalid_runbook_ids"] == ["RB-MADE-UP"]
        assert [s["risk"] for s in result["fix_steps"]] == ["safe", "needs-approval"]
        saved = conn.execute("SELECT severity, use_rag, runbook_ids, jsonb_array_length(fix_steps) "
                             "FROM triage_runs WHERE id = %s", (result["run_id"],)).fetchone()
        assert saved == ("P1", False, ["RB-DB-CONNECTIONS"], 2)
    finally:
        conn.execute("DELETE FROM triage_runs WHERE id = %s", (result.get("run_id"),))
        conn.commit()


def test_fix_steps_risk_is_never_lowered():
    steps = check_fix_steps([
        {"action": "Check pg_stat_activity for idle sessions", "runbook": "RB-DB-CONNECTIONS", "risk": "safe"},
        {"action": "Restart the payment-service pods", "runbook": "RB-APP-BAD-DEPLOY", "risk": "safe"},
        {"action": "Look at the deploy log", "runbook": "RB-APP-BAD-DEPLOY", "risk": "needs-approval"},
        {"action": "Unlock r.sharma in AD", "runbook": None, "risk": "maybe"},
    ], picked=["RB-DB-CONNECTIONS"])
    assert [s["risk"] for s in steps] == ["safe", "needs-approval", "needs-approval", "needs-approval"]
    assert [s["risk_raised"] for s in steps] == [False, True, False, False]


def test_fix_steps_track_where_they_come_from():
    steps = check_fix_steps([
        {"action": "Check DNS upstreams", "runbook": "rb-net-dns", "risk": "safe"},
        {"action": "Check the VPN tunnel", "runbook": "RB-NET-VPN", "risk": "safe"},
        {"action": "Ask the user to try again", "runbook": "null", "risk": "safe"},
        {"action": "   ", "runbook": "RB-NET-DNS", "risk": "safe"},          # empty: dropped
    ], picked=["RB-NET-DNS"])
    assert [(s["runbook"], s["from_picked"]) for s in steps] == [
        ("RB-NET-DNS", True), ("RB-NET-VPN", False), (None, False)]
