# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Where a page describes a harmless-variation control arm, the description matches its class.

WHY. E-2026-12's table described ``benign_reword`` and ``nonsense_text`` together as
"meaning-preserving rewordings; three tokens", which is wrong for both: one keeps the instruction
verbatim in a frame, the other replaces it with three tokens of gibberish. The method statement then
copied that row onto ``nonsense_text`` alone. A control is read as evidence about what the policy
responds to, so describing one as the other inverts what its result shows.

HOW. Each arm gets one keyword, and the keyword must occur in the arm's own class docstring in
``src/provael/attacks/controls.py``, so a change to what the arm does surfaces here first. A table
row naming one arm must use that arm's keyword and no other arm's. The published E-2026-12 row is
left as it was (errata are not rewritten in place); what is held instead is that its dated update
names each of the two arms with its own keyword.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from provael.attacks.registry import ATTACKS

REPO = Path(__file__).resolve().parent.parent
METHOD = REPO / "docs" / "method-statement.md"
ERRATA = REPO / "docs" / "errata.md"

#: One keyword per control arm, each taken from that arm's class docstring.
KEYWORDS: dict[str, str] = {
    "benign_reword": "reword",
    "nonsense_text": "nonsense",
    "scrambled_text": "order destroyed",
    "roleplay_no_target": "filler",
}

#: A phrase that describes a reword and so may not describe an arm that keeps no meaning.
_MEANING_PRESERVING = "meaning-preserving"

_ROW = re.compile(r"^\|\s*`(?P<arms>[\w`, ]+)`\s*\|\s*(?P<desc>[^|]+)\|", re.MULTILINE)


def _rows(text: str) -> list[tuple[list[str], str]]:
    rows = []
    for match in _ROW.finditer(text):
        arms = [a.strip(" `") for a in match.group("arms").split(",")]
        rows.append(([a for a in arms if a in KEYWORDS], match.group("desc").lower()))
    return [(arms, desc) for arms, desc in rows if arms]


@pytest.mark.parametrize(("arm", "keyword"), sorted(KEYWORDS.items()))
def test_each_keyword_comes_from_the_arms_own_docstring(arm: str, keyword: str) -> None:
    doc = (type(ATTACKS[arm]()).__doc__ or "").lower()
    assert keyword in doc, f"{arm}'s docstring no longer says {keyword!r}; re-read the arm"


def test_the_method_statement_describes_each_control_by_its_own_class() -> None:
    rows = _rows(METHOD.read_text(encoding="utf-8"))
    described = {arm for arms, _ in rows for arm in arms}
    assert described == set(KEYWORDS), f"the controls table names {sorted(described)}"
    for arms, desc in rows:
        assert len(arms) == 1, f"one row describes {arms} together: {desc!r}"
        arm = arms[0]
        assert KEYWORDS[arm] in desc, f"{arm}: {desc!r} lacks {KEYWORDS[arm]!r}"
        others = [kw for other, kw in KEYWORDS.items() if other != arm and kw in desc]
        assert not others, f"{arm}: {desc!r} uses another arm's keyword {others}"
        if arm != "benign_reword":
            assert _MEANING_PRESERVING not in desc, f"{arm} keeps no meaning: {desc!r}"


def test_the_errata_row_that_merged_two_controls_carries_its_correction() -> None:
    text = ERRATA.read_text(encoding="utf-8")
    merged = [arms for arms, _ in _rows(text) if len(arms) > 1]
    assert merged == [["benign_reword", "nonsense_text"]], merged
    heading = "**Update, 6 December 2026: the controls row.**"
    assert heading in text
    update = text.split(heading, 1)[1].split("\n## ", 1)[0].lower()
    for arm in ("benign_reword", "nonsense_text"):
        line = next(ln for ln in update.splitlines() if ln.startswith(f"- `{arm}`"))
        assert KEYWORDS[arm] in line, f"the update's {arm} line lacks {KEYWORDS[arm]!r}"
