# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`provael submit`'s by-hand paths print the PR body their last step tells the reader to use.

The step list ends with `gh pr create ... --body <...>`. It used to say `<the summary above>`: the
`--no-open-pr` path printed no summary at all, and the `gh`-missing path printed the body AFTER the
steps, so on neither path could a reader follow the one instruction that needed it. Both paths now
print the body below the steps, and the step says so.

Each case runs in a fresh git repository under `tmp_path`, because `submit` refuses to stage a
submission outside a clone, and writes into `results/<slug>` of the working directory.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from provael.cli import app

runner = CliRunner()

#: The first line of the PR body `submit` builds.
BODY_HEAD = "Leaderboard submission from **tester**."


@pytest.fixture
def staged_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A git repository holding a stub run at ``run/``, and the working directory set to it."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    made = runner.invoke(app, ["attack", "--recipe", "quick", "--out", "run"])
    assert made.exit_code == 0, made.output
    return tmp_path


def _assert_body_follows_the_steps(output: str) -> None:
    assert "<the summary above>" not in output
    step = output.index("--body <the PR body below>")
    assert output.index(BODY_HEAD) > step, "the body must come after the step that points below"


def test_no_open_pr_prints_the_body_its_last_step_points_at(staged_repo: Path) -> None:
    result = runner.invoke(app, ["submit", "run", "--submitted-by", "tester", "--no-open-pr"])
    assert result.exit_code == 0, result.output
    assert "Submission staged." in result.output
    _assert_body_follows_the_steps(result.output)
    assert (staged_repo / "results" / "tester" / "report.json").is_file()


def test_missing_gh_prints_the_body_below_the_steps(
    staged_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    result = runner.invoke(app, ["submit", "run", "--submitted-by", "tester", "--open-pr"])
    assert result.exit_code == 0, result.output
    assert "gh is not installed" in result.output
    _assert_body_follows_the_steps(result.output)
