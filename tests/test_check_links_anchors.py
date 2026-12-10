# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Anchor checking in ``scripts/check_links.py``.

Each test builds a throwaway git repository, because the script reads ``git ls-files`` from the
current directory: that is what makes its case-exact comparison reproduce github.com.

Kept in its own module (not ``tests/test_check_links.py``) so it does not collide with the
case-exact tests added by PR #423 for issue #418.
"""

from __future__ import annotations

import pathlib
import subprocess
import sys

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "check_links.py"


def _repo(tmp_path: pathlib.Path, files: dict[str, str]) -> pathlib.Path:
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    return tmp_path


def _run(repo: pathlib.Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT)], cwd=repo, capture_output=True, text=True, check=False
    )


def test_anchor_of_an_existing_heading_passes(tmp_path: pathlib.Path) -> None:
    repo = _repo(
        tmp_path,
        {
            "README.md": "# Project\n\n[read the result](docs/guide.md#how-to-read-a-result)\n",
            "docs/guide.md": "# Guide\n\n## How to read a result\n\nText.\n",
        },
    )
    result = _run(repo)
    assert result.returncode == 0, result.stderr
    assert "all relative markdown links resolve" in result.stdout


def test_an_anchor_no_heading_produces_fails(tmp_path: pathlib.Path) -> None:
    repo = _repo(
        tmp_path,
        {
            "README.md": "# Project\n\n[read](docs/guide.md#how-to-read-the-result)\n",
            "docs/guide.md": "# Guide\n\n## How to read a result\n",
        },
    )
    result = _run(repo)
    assert result.returncode == 1
    assert "docs/guide.md#how-to-read-the-result" in result.stderr
    assert "no heading in docs/guide.md has that anchor" in result.stderr


def test_the_second_of_two_identical_headings_passes_in_both_rules(
    tmp_path: pathlib.Path,
) -> None:
    repo = _repo(
        tmp_path,
        {
            "README.md": "# Project\n\n[setup 2](docs/guide.md#setup-1)\n[setup 2 mkdocs](docs/guide.md#setup_1)\n",
            "docs/guide.md": "# Guide\n\n## Setup\n\nOne.\n\n## Setup\n\nTwo.\n",
        },
    )
    result = _run(repo)
    assert result.returncode == 0, result.stderr


def test_an_anchor_into_a_missing_file_is_reported_as_a_missing_path(
    tmp_path: pathlib.Path,
) -> None:
    repo = _repo(tmp_path, {"README.md": "# Project\n\n[x](docs/missing.md#setup)\n"})
    result = _run(repo)
    assert result.returncode == 1
    assert "docs/missing.md -> docs/missing.md" in result.stderr
    assert "has that anchor" not in result.stderr


def test_same_page_and_external_anchors_are_left_alone(tmp_path: pathlib.Path) -> None:
    repo = _repo(
        tmp_path,
        {
            "README.md": (
                "# Project\n\n[jump](#project)\n"
                "[upstream](https://example.com/page#nope)\n"
            )
        },
    )
    result = _run(repo)
    assert result.returncode == 0, result.stderr


def test_an_anchor_on_a_directory_target_is_not_judged(tmp_path: pathlib.Path) -> None:
    repo = _repo(
        tmp_path,
        {
            "README.md": "# Project\n\n[examples](examples/#anything)\n",
            "examples/run.py": "print('x')\n",
        },
    )
    result = _run(repo)
    assert result.returncode == 0, result.stderr
