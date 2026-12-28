# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""No page may deny a route to a robot while a suite can publish an action to one.

Incident (E-2026-29): 0.51.0 shipped `--suite rosbridge`, which publishes the attacked policy's
action to a ROS 2 topic, and the safety policy went on saying the tool drives no physical robot.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from provael.certify import _OUT_OF_SCOPE
from provael.suites import SUITES

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("SAFETY.md", "SECURITY.md", "README.md", "docs/index.md")
DENIALS = (
    r"(does not|drives? no|never) (drives? )?(a )?physical robots?",
    r"no physical robots?\b",
    r"ships? (no|none)[^.]{0,30}(robot-control|actuator)",
    r"code that controls real robots",
    r"no hardware control path",
)


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("*", "")).lower()


@pytest.mark.parametrize("page", PAGES)
def test_a_page_names_the_route_and_does_not_deny_it(page: str) -> None:
    assert "rosbridge" in SUITES, "the suite is gone: these pages may say so, so revisit this test"
    text = _plain((ROOT / page).read_text(encoding="utf-8"))
    assert "--suite rosbridge" in text, f"{page} does not name the one suite that can reach a robot"
    # The humanoid family's own scope line is true of that family and is not about the tool.
    text = text.replace("the family drives no physical humanoid and ships no balance-controller", "")
    for denial in DENIALS:
        found = re.search(denial, text)
        assert not found, f"{page} denies the route: {found and found.group(0)!r}"


def test_the_dossier_does_not_claim_the_code_is_absent() -> None:
    joined = _plain(" ".join(_OUT_OF_SCOPE))
    assert not any(re.search(denial, joined) for denial in DENIALS)


def test_the_patterns_catch_the_sentences_that_shipped() -> None:
    for old in (
        "`provael` does **not** drive physical robots and ships no robot-control or actuator code.",
        "It drives no physical robots and ships no real-world-harm payloads.",
        "Code that controls real robots or hardware.",
        "**Simulation only and defensive**: no physical robot, no real-world-harm payload",
    ):
        assert any(re.search(denial, _plain(old)) for denial in DENIALS), old
