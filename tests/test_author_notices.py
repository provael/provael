# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Every dated run on somebody else's policy has a row saying when its authors were sent it.

Incident (E-2026-28): the 14-day notice rule was published on 19 August 2026, and thirteen runs on
SmolVLA and pi0.5 were then published without it. Nothing recorded whether a notice had gone out.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "leaderboard-disclosure.md"
RULE_DATE = "2026-08-19"
DATED = re.compile(r"_(\d{4}-\d{2}-\d{2})$")
ROW = re.compile(
    r"^\| `(?P<run>[^`]+)` \| \d{1,2} \w{3} \d{4} "
    r"\| (?P<sent>not sent|\d{1,2} \w{3} \d{4}, .+?) \| (?P<verdict>[^|]+) \|$",
    re.MULTILINE,
)


#: Pages that state the rule. Each one has to say that the project has missed it.
STATES_THE_RULE = ("docs/leaderboard-disclosure.md", "docs/leaderboard.md", "leaderboard/README.md")


def _listed() -> list[str]:
    section = PAGE.read_text(encoding="utf-8").split("## Notices sent", 1)[1].split("\n## ", 1)[0]
    return [m["run"] for m in ROW.finditer(section)]


def _dated_runs() -> set[str]:
    runs = {}
    for path in (ROOT / "results").iterdir():
        match = DATED.search(path.name)
        if path.is_dir() and match:
            runs[path.name] = match[1]
    return {name for name, day in runs.items() if day >= RULE_DATE}


def test_every_dated_run_since_the_rule_has_a_notice_row() -> None:
    runs = _dated_runs()
    assert runs, "no dated run found: the directory naming changed and this guard went blind"
    missing = sorted(runs - set(_listed()))
    assert not missing, f"add a row under 'Notices sent' in {PAGE.name} for: {missing}"


def test_every_notice_row_names_one_committed_run() -> None:
    listed = _listed()
    assert len(listed) == len(set(listed))
    assert set(listed) <= _dated_runs()


def test_a_page_that_states_the_rule_says_it_was_missed() -> None:
    for name in STATES_THE_RULE:
        text = " ".join((ROOT / name).read_text(encoding="utf-8").split())
        assert "14 days before" in text, f"{name} no longer states the rule; update this list"
        assert "E-2026-28" in text, f"{name} states the 14-day rule without saying it was missed"
