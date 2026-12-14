"""Checks on the triage code that need no model call (free and fast)."""

import pytest

from src.triage import build_user_message, check_answer, load_prompt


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
    out = check_answer({"severity": "p2", "category": " Database ", "reasoning": "pool full"})
    assert out == {"severity": "P2", "category": "database", "reasoning": "pool full"}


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
