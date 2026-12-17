# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The repository secrets the maintainers' page lists are exactly the ones the workflows read.

WHY. Any workflow that runs in this repository can read a repository secret, including one pushed
to a new branch by an account with write access. On 14 December 2026 workflows pushed that way to
throwaway branches dumped the secrets of nine Redis repositories into their job logs. A credential
no job reads should not sit in the repository, and the maintainer can only see one that does when
there is a list to compare the live secrets against. Until 17 December 2026 there was none, and
``docker-publish.yml`` said the Docker Hub mirror's two secrets had never been set; the secrets API
showed both set on 6 September 2026, still there, and read by nothing since the mirror's removal.

The list is the "## Repository secrets" table in ``docs/maintainers/github-security-settings.md``.
This test holds its names to every ``secrets.NAME`` in ``.github/workflows/*.yml`` and
``action.yml`` (``GITHUB_TOKEN`` left out: GitHub mints it per job), its "read by" column to the
workflow and job each read sits in, and every workflow to reading secrets by name, since
``toJSON(secrets)``, ``secrets[...]`` or ``secrets: inherit`` would hand a job secrets no name scan
can see. It cannot see the secrets themselves: that half is the ``gh api`` command in the page and in
every failure message below.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
ACTION = ROOT / "action.yml"
SOURCES = [*WORKFLOWS, ACTION]
PAGE = ROOT / "docs" / "maintainers" / "github-security-settings.md"
SECTION = "## Repository secrets"
LIVE_LIST = "gh api repos/provael/provael/actions/secrets --jq '.secrets[].name'"

_READ = re.compile(r"\bsecrets\.([A-Za-z_][A-Za-z0-9_]*)")
_UNNAMED = re.compile(r"toJSON\(\s*secrets\s*\)|\bsecrets\s*\[|\bsecrets:\s*inherit\b")
_ENTRY = re.compile(r"`([^`]+\.yml)`(?:\s*\(([^)]*)\))?")
_MINTED = {"GITHUB_TOKEN"}


def _names(text: str) -> set[str]:
    return {n.upper() for n in _READ.findall(text)} - _MINTED


def _read_in_files() -> dict[str, set[str]]:
    """Every secret name a workflow or the Action reads, raw text as ``grep`` sees it."""
    found: dict[str, set[str]] = {}
    for path in SOURCES:
        for name in _names(path.read_text(encoding="utf-8")):
            found.setdefault(name, set()).add(path.name)
    return found


def _read_by_job() -> dict[str, set[str]]:
    """Secret name → ``file:job`` for each workflow job that reads it (``file`` alone outside a job)."""
    where: dict[str, set[str]] = {}

    def note(text: str, label: str) -> None:
        for name in _names(text):
            where.setdefault(name, set()).add(label)

    for path in SOURCES:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        jobs = doc.pop("jobs", None) if path in WORKFLOWS else None
        for job_id, job in (jobs or {}).items():
            note(yaml.safe_dump(job), f"{path.name}:{job_id}")
        note(yaml.safe_dump(doc), path.name)
    return where


def _table() -> dict[str, set[str]]:
    """The page's table: secret name → the ``file:job`` entries its "read by" cell names."""
    lines = PAGE.read_text(encoding="utf-8").splitlines()
    assert SECTION in lines, (
        f"{PAGE.relative_to(ROOT)} has no `{SECTION}` section, so the secrets the workflows read "
        "are listed nowhere; restore the section and its table"
    )
    body: list[str] = []
    for line in lines[lines.index(SECTION) + 1 :]:
        if line.startswith("## "):
            break
        body.append(line)
    rows = [line for line in body if line.startswith("|")]
    assert len(rows) > 2 and rows[0].replace(" ", "") == "|secret|readby|", (
        f"`{SECTION}` in {PAGE.relative_to(ROOT)} has no `| secret | read by |` table with rows; "
        "the guard will not pass on an empty list"
    )
    table: dict[str, set[str]] = {}
    for row in rows[2:]:
        cells = [c.strip() for c in row.strip().strip("|").split("|")]
        assert len(cells) == 2, f"malformed row in `{SECTION}`: {row!r}"
        name = cells[0].strip("`").upper()
        assert name not in table, f"`{name}` is listed twice in `{SECTION}`"
        table[name] = set(_entries(cells[1]))
    return table


def _entries(cell: str) -> Iterator[str]:
    for match in _ENTRY.finditer(cell):
        jobs = re.findall(r"`([^`]+)`", match.group(2) or "")
        if jobs:
            yield from (f"{match.group(1)}:{job}" for job in jobs)
        else:
            yield match.group(1)


def test_the_table_lists_every_secret_a_workflow_reads_and_no_other() -> None:
    read = _read_in_files()
    listed = set(_table())
    unlisted = sorted(set(read) - listed)
    unread = sorted(listed - set(read))
    assert not unlisted and not unread, "\n".join(
        [
            f"The `{SECTION}` table in {PAGE.relative_to(ROOT)} and the workflows disagree.",
            *(f"  read but not listed: {n} (in {', '.join(sorted(read[n]))})" for n in unlisted),
            *(f"  listed but read by nothing: {n}" for n in unread),
            f"Fix the table in {PAGE.relative_to(ROOT)}: add a row for a secret a workflow now "
            "reads; drop the row of one nothing reads, and delete that secret from the repository "
            f"(`gh secret delete NAME -R provael/provael`). Then re-read the live list: {LIVE_LIST}",
        ]
    )


def test_each_row_names_the_jobs_that_read_its_secret() -> None:
    actual = _read_by_job()
    wrong = {
        name: (cell, actual.get(name, set()))
        for name, cell in _table().items()
        if cell != actual.get(name, set())
    }
    assert not wrong, "\n".join(
        [
            f"These rows of `{SECTION}` in {PAGE.relative_to(ROOT)} name the wrong readers:",
            *(
                f"  {name}: the row says {sorted(cell)}, the workflows say {sorted(seen)}"
                for name, (cell, seen) in sorted(wrong.items())
            ),
            "Write each reader as `file.yml` (`job-id`), comma-separated, as the other rows do.",
        ]
    )


def test_no_workflow_reads_secrets_without_naming_them() -> None:
    offenders = [
        f"{path.name}:{number}: {line.strip()}"
        for path in SOURCES
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if not line.lstrip().startswith("#") and _UNNAMED.search(line)
    ]
    assert not offenders, (
        "These lines hand a job secrets without naming them, which no list can be checked "
        "against; read each secret as `secrets.NAME` and list it in "
        f"{PAGE.relative_to(ROOT)}:\n  " + "\n  ".join(offenders)
    )


def test_the_suite_actually_walked_the_workflows() -> None:
    assert len(WORKFLOWS) >= 10 and ACTION.is_file(), (
        "the workflow glob found almost nothing, or action.yml is missing; is the checkout complete?"
    )
    assert _read_in_files(), "the scan found no secret read at all; this repository's workflows read six"
