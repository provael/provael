# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""``docs/protocol.md`` names the report schema this version of Provael actually writes.

Assessors read the protocol page as the statement of method, and it fell behind once already: it
said "Reports are schema 8 today" after 0.48.0 shipped schema 9, and listed schema 9 under v2's
planned changes. The schema a run writes is a fact of the code, so the page's sentence is held to a
real (stub) run rather than to a constant someone has to remember to bump.
"""

from __future__ import annotations

import re
from pathlib import Path

from provael.config import RunConfig
from provael.runner import run

PAGE = Path(__file__).resolve().parent.parent / "docs" / "protocol.md"

_WRITES = re.compile(r"This version of Provael writes report\s+schema (\d+)")


def test_the_protocol_page_names_the_schema_a_run_writes() -> None:
    text = PAGE.read_text(encoding="utf-8")
    found = _WRITES.findall(text)
    assert len(found) == 1, "docs/protocol.md must say once which report schema this version writes"
    report = run(RunConfig(policy="stub", suite="stub", attacks=["none"], episodes=1))
    assert int(found[0]) == report.schema_version, (
        f"docs/protocol.md says report schema {found[0]}; a run writes {report.schema_version}"
    )


def test_the_protocol_page_does_not_list_a_shipped_schema_as_planned() -> None:
    planned = PAGE.read_text(encoding="utf-8").split("## v2, planned", 1)[1]
    report = run(RunConfig(policy="stub", suite="stub", attacks=["none"], episodes=1))
    for bullet in re.findall(r"^- .*$", planned, re.MULTILINE):
        assert f"Report schema {report.schema_version}" not in bullet, bullet
