# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The compliance pages do not say more than Regulation (EU) 2023/1230 says.

Incident (E-2026-31, second part): the website's wrong sentences about EU law were corrected on
28 December 2026, and three pages in this repository still carried sentences of the same kind.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGES = sorted((ROOT / "docs" / "compliance").glob("*.md"))
OVERSTATED = (
    r"is, under the new eu regime, a safety-related component",
    r"machinery reg[^|]{0,20}prefer signed",
    r"this clause made operational",
    r"in the regulation's own words",
    r"is squarely here",
    # True until 30 December 2026. Implementing Decision (EU) 2026/2813 is the list.
    r"no (> )?harmonised standard has yet been cited under this regulation",
)

def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("*", "")).lower()

@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.name)
def test_a_compliance_page_does_not_overstate_the_regulation(page: Path) -> None:
    text = _plain(page.read_text(encoding="utf-8"))
    found = [pattern for pattern in OVERSTATED if re.search(pattern, text)]
    assert not found, f"{page.name} is back to a sentence that was corrected: {found}"

def test_the_patterns_catch_the_sentences_that_shipped() -> None:
    shipped = (
        "a robot's actions is, under the new EU regime, a **safety-related\ncomponent of machinery**.",
        'Machinery Reg \u2014 "prefer signed/attested weights"',
        "the whole measurement is this clause made operational: for each",
        "this is the keep-out predicate in the Regulation's own words: an episode",
        "A vision-language-action\npolicy driving a robot is squarely here.",
        "No\n> harmonised standard has yet been cited under this Regulation.",
    )
    for old, pattern in zip(shipped, OVERSTATED, strict=True):
        assert re.search(pattern, _plain(old)), old
