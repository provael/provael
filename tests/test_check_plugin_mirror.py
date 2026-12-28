# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The mirror check passes on an exact copy and names each way a copy can be wrong."""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "check_plugin_mirror", ROOT / "scripts" / "check_plugin_mirror.py"
)
assert _spec is not None and _spec.loader is not None
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)


@pytest.fixture
def mirror(tmp_path: Path) -> Path:
    copy = tmp_path / "mirror"
    shutil.copytree(ROOT / "plugins" / "provael", copy)
    shutil.copy(ROOT / "LICENSE", copy / "LICENSE")
    (copy / ".git").mkdir()
    (copy / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    return copy


def test_an_exact_copy_passes(mirror: Path) -> None:
    assert check.differences(ROOT, mirror) == []
    assert check.main(["--mirror", str(mirror)]) == 0


def test_a_changed_skill_fails(mirror: Path, capsys: pytest.CaptureFixture[str]) -> None:
    skill = mirror / "skills" / "provael" / "SKILL.md"
    skill.write_bytes(skill.read_bytes() + b"\n")
    assert check.main(["--mirror", str(mirror)]) == 1
    assert "differs: skills/provael/SKILL.md" in capsys.readouterr().out


def test_a_missing_file_fails(mirror: Path) -> None:
    (mirror / ".claude-plugin" / "icon.png").unlink()
    assert check.differences(ROOT, mirror) == ["missing from the mirror: .claude-plugin/icon.png"]


def test_a_file_only_in_the_mirror_fails(mirror: Path) -> None:
    (mirror / "hooks").mkdir()
    (mirror / "hooks" / "hooks.json").write_text("{}", encoding="utf-8")
    assert check.differences(ROOT, mirror) == ["only in the mirror: hooks/hooks.json"]


def test_a_missing_checkout_is_an_error_and_not_a_pass(tmp_path: Path) -> None:
    assert check.main(["--mirror", str(tmp_path / "absent")]) == 2


def test_an_empty_source_is_not_a_match(tmp_path: Path, mirror: Path) -> None:
    assert check.differences(tmp_path / "nowhere", mirror)
