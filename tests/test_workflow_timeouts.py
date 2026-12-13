# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Every job that runs the whole test suite gets at least the time ``ci.yml``'s test job gets.

WHY THIS EXISTS. ``ci.yml`` moved its ``check`` job from 15 to 25 minutes on 8 December 2026,
after proof 1's control run committed reports that the suites walking ``results/**`` parse, and
pytest went from about nine minutes to 13-14.5. ``coverage-badge.yml`` runs the same suite under
coverage and kept 15. On 12 December 2026 GitHub cancelled 8 of its 14 runs on ``main`` at that
limit, inside "Measure coverage", so none of them reached the badge, the registry refresh or the
release refresh; it was raised on 13 December (#459). ``release.yml``'s ``check`` job runs the
suite without coverage under the same 15 minutes and took 10m10s on the v0.51.0 tag.

A cancelled run shows grey on the Actions page, not red, so nobody was told. The suite only grows
as ``results/`` does, so the floor is read from ``ci.yml`` rather than written here: raising the
test job's limit raises every other full-suite job's minimum with it.

WHAT COUNTS AS A FULL-SUITE RUN. A ``pytest`` command with no path under ``tests/`` after it. A
line that names a file or a directory inside ``tests/`` (``ci.yml``'s policy-server smoke, for
one) is a targeted run and is not held to the floor. ``-k`` and ``-m`` do not make a run
targeted: they filter the full collection, and collecting it is part of what takes the time.
"""

from __future__ import annotations

import shlex
from pathlib import Path
from typing import Any

import pytest

yaml = pytest.importorskip("yaml")

WORKFLOW_DIR = Path(__file__).resolve().parents[1] / ".github" / "workflows"
WORKFLOWS = sorted(WORKFLOW_DIR.glob("*.yml"))

#: Tokens that end one shell command; anything after them belongs to the next.
_COMMAND_ENDS = {"|", "||", "&&", ";", "&", "|&", "(", ")"}


def _tokens(line: str) -> list[str]:
    lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = "#"
    try:
        return list(lexer)
    except ValueError:  # an unbalanced quote: fall back to whitespace, which is enough here
        return line.split()


def _is_targeted(arg: str) -> bool:
    """True for a path inside ``tests/`` (or a node id); ``tests`` itself is the whole suite."""
    path = arg.split("::", 1)[0].removeprefix("./")
    return "::" in arg or (path.startswith("tests/") and path.rstrip("/") != "tests")


def runs_full_suite(line: str) -> bool:
    """True when a shell line runs pytest on the whole suite."""
    toks = _tokens(line)
    for i, tok in enumerate(toks):
        if tok != "pytest" and not tok.endswith("/pytest"):
            continue
        if i and toks[i - 1] in {"import", "from"}:
            continue
        args: list[str] = []
        for arg in toks[i + 1 :]:
            if arg in _COMMAND_ENDS or arg.startswith((">", "<")):
                break
            args.append(arg)
        if not any(_is_targeted(arg) for arg in args):
            return True
    return False


def _run_lines(run: str) -> list[str]:
    """The step's shell lines, with backslash continuations joined into one line."""
    return run.replace("\\\n", " ").splitlines()


def _load(wf: Path) -> dict[str, Any]:
    doc = yaml.safe_load(wf.read_text(encoding="utf-8")) or {}
    assert isinstance(doc, dict), f"{wf.name} did not parse to a mapping"
    return doc


def floor_minutes() -> int:
    """``ci.yml``'s ``check`` job limit: the floor every other full-suite job is held to."""
    jobs = _load(WORKFLOW_DIR / "ci.yml").get("jobs") or {}
    check = jobs.get("check")
    assert isinstance(check, dict), "ci.yml has no `check` job; this guard reads its limit"
    limit = check.get("timeout-minutes")
    assert isinstance(limit, int), (
        f"ci.yml's check job has no integer timeout-minutes (found {limit!r}), so this guard "
        "has no floor to hold the other full-suite jobs to"
    )
    return limit


def full_suite_jobs() -> list[tuple[str, str, dict[str, Any], dict[str, Any]]]:
    """(workflow file, job id, job, step) for every step that runs the whole suite."""
    found: list[tuple[str, str, dict[str, Any], dict[str, Any]]] = []
    for wf in WORKFLOWS:
        for job_id, job in (_load(wf).get("jobs") or {}).items():
            for step in job.get("steps") or []:
                run = step.get("run")
                if isinstance(run, str) and any(runs_full_suite(x) for x in _run_lines(run)):
                    found.append((wf.name, str(job_id), job, step))
    return found


def test_the_floor_is_read_from_ci_yml() -> None:
    assert floor_minutes() >= 15


def test_the_known_full_suite_jobs_are_found() -> None:
    """A guard that finds nothing passes for the wrong reason, so the three known jobs are pinned."""
    found = {(wf, job_id) for wf, job_id, _, _ in full_suite_jobs()}
    expected = {("ci.yml", "check"), ("coverage-badge.yml", "badge"), ("release.yml", "check")}
    missing = expected - found
    assert not missing, f"the scan no longer sees {sorted(missing)}; the detector has drifted"


def test_every_full_suite_job_has_the_test_jobs_time() -> None:
    floor = floor_minutes()
    short = []
    for wf, job_id, job, step in full_suite_jobs():
        limits = [("job", job.get("timeout-minutes"))]
        if "timeout-minutes" in step:  # a step with no limit of its own runs under the job's
            limits.append(("step", step["timeout-minutes"]))
        for where, limit in limits:
            if not isinstance(limit, int) or limit < floor:
                short.append(f"{wf} job `{job_id}` ({where} timeout-minutes: {limit!r})")
    assert not short, (
        f"these run the whole test suite with less time than ci.yml's check job "
        f"({floor} minutes): {short}. Raise each to at least {floor}. A run cancelled at its "
        "limit shows grey, not red, which is how coverage-badge.yml lost 8 of its 14 runs on "
        "12 December 2026."
    )


@pytest.mark.parametrize(
    ("line", "full"),
    [
        ("uv run pytest -q", True),
        ("uv run pytest -q --cov=src/provael --cov-report=term | tee /tmp/cov.out", True),
        ("uv run pytest -q --cov=src/provael --cov-fail-under=85 | tee /tmp/pytest.out", True),
        ("python -m pytest -q", True),
        ("uv run --extra hosted pytest -q -m 'not slow'", True),
        ("uv run pytest -q tests/", True),
        ("X=ws://127.0.0.1:8000 uv run pytest -q tests/test_policy_server_ports.py", False),
        ("uv run pytest tests/test_x.py::test_y", False),
        ("uv run pytest -q tests/integration", False),
        ("# uv run pytest -q", False),
        ("grep -E '^TOTAL' /tmp/pytest.out | awk '{print $NF}'", False),
        ("uv run ruff check .", False),
        ("python3 -c 'import pytest'", False),
        ("uv run pytest -q > /tmp/out", True),
    ],
)
def test_the_full_suite_detector_can_actually_fail(line: str, full: bool) -> None:
    """The detector decides what the floor applies to; a false negative lets a short job through."""
    assert runs_full_suite(line) is full, line
