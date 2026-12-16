"""Checks on the triage code that need no model call (free and fast)."""

import pytest

from src.triage import build_user_message, check_answer, check_evidence, load_prompt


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


def test_check_answer_accepts_and_normalises():
    out = check_answer({"severity": "p2", "category": " Database ", "reasoning": "pool full",
                        "root_cause": "Pool exhausted.", "evidence": []})
    assert out == {"severity": "P2", "category": "database", "reasoning": "pool full",
                   "root_cause": "Pool exhausted.", "evidence": []}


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
