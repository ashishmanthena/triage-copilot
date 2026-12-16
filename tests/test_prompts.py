"""Frozen prompts must not change: results saved under a version are only comparable
if the prompt behind them stays exactly the same. Improve a prompt by making a new version."""

import hashlib

import pytest

from tests.conftest import ROOT

PROMPTS = ROOT / "prompts"
FROZEN = sorted(p.parent for p in PROMPTS.glob("*/FROZEN.sha256"))


def test_v1_is_frozen():
    assert PROMPTS / "v1" in FROZEN


@pytest.mark.parametrize("version_dir", FROZEN, ids=lambda p: p.name)
def test_frozen_prompt_is_unchanged(version_dir):
    expected = (version_dir / "FROZEN.sha256").read_text().strip()
    actual = hashlib.sha256((version_dir / "triage_system.md").read_bytes()).hexdigest()
    assert actual == expected, (
        f"prompts/{version_dir.name} is frozen but its prompt changed. Undo the edit and put "
        f"your change in a new version folder instead (see prompts/README.md)."
    )
