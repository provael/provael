# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Rendered ``--help`` keeps every bracketed extra name its source was written with.

WHY THIS EXISTS. Typer renders help through Rich, and Rich reads ``[lerobot]`` as a style tag and
drops it. Four help texts shipped that way (found 6 Dec 2026): ``attack --video-dir`` told users the
video libraries "both ship with provael", the opposite of the truth, and ``compose-video``,
``doctor`` and ``offline-study`` printed "the `` extra". ``_fail`` already escaped its messages;
help text had no such guard. The source writes ``\\[lerobot]``; this test renders every command's
help and fails if any extra named in the source is missing from what a user actually sees.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

import pytest
from typer.main import get_command
from typer.testing import CliRunner

from provael.cli import app

ROOT = Path(__file__).resolve().parents[1]
EXTRAS: tuple[str, ...] = tuple(
    tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "optional-dependencies"
    ]
)
RUNNER = CliRunner()
WIDE = {"COLUMNS": "400", "NO_COLOR": "1", "TERM": "dumb"}


def _leaves() -> list[tuple[tuple[str, ...], Any]]:
    root: Any = get_command(app)
    ctx = root.make_context("provael", [], resilient_parsing=True)
    out: list[tuple[tuple[str, ...], Any]] = []

    def walk(path: tuple[str, ...], cmd: Any, parent: Any) -> None:
        if callable(getattr(cmd, "list_commands", None)):
            sub_ctx = type(parent)(cmd, info_name=path[-1] if path else "provael", parent=parent)
            for name in cmd.list_commands(sub_ctx):
                walk((*path, name), cmd.get_command(sub_ctx, name), sub_ctx)
        else:
            out.append((path, cmd))

    walk((), root, ctx)
    return out


def _raw_help(cmd: Any) -> str:
    parts = [cmd.help or ""] + [getattr(p, "help", None) or "" for p in cmd.params]
    return "\n".join(parts).replace("\\[", "[")


CASES = [
    (path, [e for e in EXTRAS if f"[{e}]" in _raw_help(cmd)])
    for path, cmd in _leaves()
]
NAMED = [(path, extras) for path, extras in CASES if extras]


def test_some_help_text_names_an_extra() -> None:
    # Guards the guard: if nothing names an extra, the test below checks nothing.
    assert NAMED, "no command help names a [extra]; the render test would be vacuous"


@pytest.mark.parametrize(("path", "extras"), NAMED, ids=[" ".join(p) for p, _ in NAMED])
def test_rendered_help_keeps_extra_names(path: tuple[str, ...], extras: list[str]) -> None:
    result = RUNNER.invoke(app, [*path, "--help"], env=WIDE)
    assert result.exit_code == 0, result.output
    for extra in extras:
        assert f"[{extra}]" in result.output, (
            f"`provael {' '.join(path)} --help` dropped [{extra}]: escape it as \\\\[{extra}]"
        )


@pytest.mark.parametrize(("path", "extras"), CASES, ids=[" ".join(p) for p, _ in CASES])
def test_rendered_help_has_no_emptied_brackets(path: tuple[str, ...], extras: list[str]) -> None:
    del extras
    out = RUNNER.invoke(app, [*path, "--help"], env=WIDE).output
    assert "`` extra" not in out and " the  extra" not in out, out
