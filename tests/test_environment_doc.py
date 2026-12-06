# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`docs/environment.md` lists exactly the environment variables Provael reads.

An agent or a CI author learns what a variable does from that page. A variable the code reads and
the page omits is a control nobody can find (the safety overrides most of all); a variable the page
lists and the code no longer reads is advice that does nothing.
"""

from __future__ import annotations

import re
from pathlib import Path

from provael.execution import ENV_ALLOWLIST

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / "docs" / "environment.md").read_text(encoding="utf-8")
SOURCES = sorted((ROOT / "src" / "provael").rglob("*.py"))

_NAME = re.compile(r"\bPROVAEL_[A-Z][A-Z_]*[A-Z]\b")
_READ = re.compile(r"environ(?:\.get)?[\(\[]\"([A-Z][A-Z0-9_]+)\"")
_ROW = re.compile(r"^\| (`[A-Z0-9_]+`(?:, `[A-Z0-9_]+`)*) \| .+ \| (yes|no) \|$", re.M)


def _rows() -> dict[str, str]:
    out: dict[str, str] = {}
    for names, recorded in _ROW.findall(PAGE):
        for name in re.findall(r"`([A-Z0-9_]+)`", names):
            out[name] = recorded
    return out


def _named_in_code() -> set[str]:
    return {m for path in SOURCES for m in _NAME.findall(path.read_text(encoding="utf-8"))}


def test_every_provael_variable_the_code_names_is_documented_and_no_other() -> None:
    documented = {name for name in _rows() if name.startswith("PROVAEL_")}
    named = _named_in_code()
    assert named, "the scan found no PROVAEL_ variable; the pattern is stale"
    assert named - documented == set(), "read by the code, missing from docs/environment.md"
    assert documented - named == set(), "on docs/environment.md, named nowhere in src/provael"


def test_every_other_variable_the_code_reads_is_documented() -> None:
    read = {m for path in SOURCES for m in _READ.findall(path.read_text(encoding="utf-8"))}
    missing = {name for name in read if not name.startswith("PROVAEL_")} - set(_rows())
    assert missing == set()


def test_the_recorded_column_matches_the_manifest_allowlist() -> None:
    rows = _rows()
    for name, recorded in rows.items():
        assert (recorded == "yes") is (name in ENV_ALLOWLIST), name
    assert set(ENV_ALLOWLIST) <= set(rows), "an allow-listed variable is missing from the page"
