# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`docs/exit-codes.md` and `provael.exit_codes` against the CLI.

A script or an agent branches on the exit status, so a code the page does not list, or a table row
naming a command that does not exist, is a broken interface. The page is hand-written (each row
needs a sentence a generator cannot write); these tests hold it to the code.
"""

from __future__ import annotations

import re
from pathlib import Path

from typer.main import get_command

from provael import exit_codes
from provael.cli import app

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / "docs" / "exit-codes.md").read_text(encoding="utf-8")
CLI = sorted((ROOT / "src" / "provael" / "cli").glob("*.py"))

_EXPLICIT = re.compile(r"(?:code=|typer\.Exit\()(\d+)")


def _section(title: str) -> str:
    start = PAGE.index(f"## {title}")
    end = PAGE.find("\n## ", start + 1)
    return PAGE[start : end if end != -1 else None]


def test_every_code_the_cli_exits_with_on_purpose_is_documented() -> None:
    used = {int(m) for path in CLI for m in _EXPLICIT.findall(path.read_text(encoding="utf-8"))}
    assert used, "the scan found no explicit exit code; the pattern is stale"
    assert used <= exit_codes.DOCUMENTED, f"undocumented exit codes: {sorted(used - exit_codes.DOCUMENTED)}"


def test_the_failure_helper_defaults_to_the_usage_code() -> None:
    shared = (ROOT / "src" / "provael" / "cli" / "_shared.py").read_text(encoding="utf-8")
    assert f"def _fail(message: str, code: int = {exit_codes.USAGE}) -> None:" in shared


def test_the_attest_table_matches_the_codes() -> None:
    rows = dict(re.findall(r"^\| (\d+) \| (.+?) \|$", _section("`attest --verify`"), re.M))
    assert {int(k) for k in rows} == set(exit_codes.ATTEST_VERIFY)
    for code, meaning in exit_codes.ATTEST_VERIFY.items():
        assert rows[str(code)].lower() == meaning.lower(), code


def test_every_command_the_page_names_exists() -> None:
    root = get_command(app)
    names = re.findall(r"^\| `provael ([a-z-]+)(?: ([a-z-]+))?", _section("By command"), re.M)
    assert names
    for command, sub in names:
        cmd = root.commands.get(command)  # type: ignore[attr-defined]
        assert cmd is not None, f"`provael {command}` does not exist"
        if sub and not sub.startswith("-") and hasattr(cmd, "commands"):
            assert sub in cmd.commands, f"`provael {command} {sub}` does not exist"


def test_every_flag_the_page_names_exists() -> None:
    root = get_command(app)
    rows = re.findall(r"^\| `provael ([a-z-]+) (--[a-z-]+)", _section("By command"), re.M)
    assert rows
    for command, flag in rows:
        opts = {o for p in root.commands[command].params for o in (*p.opts, *p.secondary_opts)}  # type: ignore[attr-defined]
        assert flag in opts, f"`provael {command}` has no {flag}"
