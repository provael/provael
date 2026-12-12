# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""scripts/dockerfile_tool_pins.py reads the uv version the Dockerfiles pin, or refuses to.

The images of 0.33.0 to 0.50.0 were built with uv 0.9.18, which has three advisories, and no audit
lane could see it: uv is not in uv.lock, and its pin was a digest that named no version. ci.yml now
audits what this script prints, so a pin it misreads is an audit of the wrong thing, and a pin it
silently skips is an audit of nothing. These tests hold both. No network, no Docker.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "dockerfile_tool_pins", REPO / "scripts" / "dockerfile_tool_pins.py"
)
assert _spec and _spec.loader
dtp = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = dtp  # dataclasses resolve their module through sys.modules
_spec.loader.exec_module(dtp)

FIXTURES = REPO / "tests" / "fixtures" / "dockerfile_tool_pins"


def _run(capsys: pytest.CaptureFixture[str], *paths: Path) -> tuple[int, str, str]:
    code = dtp.main([str(p) for p in paths])
    out, err = capsys.readouterr()
    return code, out, err


def test_a_tagged_pin_prints_its_version(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = _run(capsys, FIXTURES / "tagged.Dockerfile")
    assert (code, out, err) == (0, "uv==0.13.13\n", "")


def test_the_digest_only_pin_main_carried_is_refused_by_line(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, out, err = _run(capsys, FIXTURES / "digest-only.Dockerfile")
    assert code == 1
    assert out == "", "nothing may reach the requirements file when a pin cannot be read"
    assert err.splitlines() == [
        "digest-only.Dockerfile:2: `ghcr.io/astral-sh/uv@sha256:"
        "0b074d1ae15f5c3f1861354917d356e5afbd5a4c53c1190e81ad2f2add46e45b` names no uv version "
        "in its tag, so it cannot be audited; pin it as "
        "ghcr.io/astral-sh/uv:<version>@sha256:<index digest>"
    ]


def test_two_files_pinning_two_versions_fail(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = _run(capsys, FIXTURES / "pair-a.Dockerfile", FIXTURES / "pair-b.Dockerfile")
    assert code == 1
    assert out == ""
    assert err.splitlines() == [
        "uv is pinned at 2 versions: 0.13.13 at pair-b.Dockerfile:2; 0.13.14 at pair-a.Dockerfile:3"
    ]


def test_a_copy_from_the_image_counts_as_a_pin(capsys: pytest.CaptureFixture[str]) -> None:
    """`COPY --from=<image>` pulls uv in without a FROM line; it is read like one."""
    code, out, _ = _run(capsys, FIXTURES / "pair-a.Dockerfile")
    assert (code, out) == (0, "uv==0.13.14\n")


def test_a_tag_without_a_digest_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = _run(capsys, FIXTURES / "tag-only.Dockerfile")
    assert code == 1
    assert out == ""
    assert "tag-only.Dockerfile:2: `ghcr.io/astral-sh/uv:0.13.14` is not pinned by a sha256 digest" in err


def test_files_that_pin_no_tool_fail_rather_than_print_nothing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """An empty requirements file audits nothing, and pip-audit passes it."""
    code, out, err = _run(capsys, FIXTURES / "no-uv.Dockerfile")
    assert (code, out) == (1, "")
    assert "no pin of ghcr.io/astral-sh/uv found in no-uv.Dockerfile" in err


def test_a_missing_file_fails(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    code, out, err = _run(capsys, tmp_path / "Dockerfile")
    assert (code, out) == (1, "")
    assert err.startswith("cannot read ")


@pytest.mark.parametrize(
    ("ref", "expected"),
    [
        ("ghcr.io/astral-sh/uv:0.13.14@sha256:" + "a" * 64, ("ghcr.io/astral-sh/uv", "0.13.14")),
        ("ghcr.io/astral-sh/uv@sha256:" + "a" * 64, ("ghcr.io/astral-sh/uv", None)),
        ("localhost:5000/astral-sh/uv", ("localhost:5000/astral-sh/uv", None)),
        ("ghcr.io/astral-sh/uvx:1.0.0", ("ghcr.io/astral-sh/uvx", "1.0.0")),
    ],
)
def test_split_reads_the_name_and_tag_and_not_a_registry_port(ref: str, expected: tuple[str, Any]) -> None:
    name, tag, _ = dtp._split(ref)
    assert (name, tag) == expected


def test_the_real_dockerfiles_print_exactly_one_uv_line(capsys: pytest.CaptureFixture[str]) -> None:
    code = dtp.main([])
    out, err = capsys.readouterr()
    assert (code, err) == (0, "")
    lines = out.splitlines()
    assert len(lines) == 1 and lines[0].startswith("uv=="), out


def test_ci_audits_what_the_script_prints() -> None:
    """The step exists in the gating audit job, refuses an empty file, and audits the one line."""
    workflow = yaml.safe_load((REPO / ".github" / "workflows" / "ci.yml").read_text("utf-8"))
    (step,) = [
        s
        for s in workflow["jobs"]["audit"]["steps"]
        if s.get("name") == "Audit tools the Dockerfiles pin (pip-audit)"
    ]
    assert "continue-on-error" not in step, "the lane gates"
    run_ = step["run"]
    assert "scripts/dockerfile_tool_pins.py > audit-images.txt" in run_
    assert "grep -qE '^uv==' audit-images.txt" in run_, "an empty file must fail, not pass"
    assert "pip-audit==2.10.1 --strict" in run_
    assert "--no-deps --disable-pip" in run_
    assert "-r audit-images.txt" in run_
    assert "|| true" not in run_
