# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Two public files describe the paid work as version 1.1 of the open-core promise does.

Until 27 December 2026 the promise page tied the free scan to a paid rung, under a name the website
dropped on 1 November, and the assessment issue form sold a leaderboard entry, which is free.
"""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PROMISE = REPO / "docs/open-core-promise.md"
FORM = REPO / ".github/ISSUE_TEMPLATE/design_partner.yml"

def _flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split()).lower()

def test_the_free_scan_is_not_tied_to_a_purchase() -> None:
    for path in (PROMISE, FORM):
        assert "pv-scan" not in _flat(path), f"{path.name} uses the free scan's old name"
    assert "comes with any of the paid rungs" not in _flat(PROMISE)

def test_the_assessment_form_does_not_sell_a_leaderboard_entry() -> None:
    assert "leaderboard" not in _flat(FORM)
