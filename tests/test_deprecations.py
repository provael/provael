# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""A deprecated name is removed on its announced release, or the miss is said out loud.

WHY. ``provael certify`` was announced for removal in 0.46.0. 0.46.0, 0.47.0 and 0.48.0 all shipped
it, and none of their changelogs said so; 0.49.0 was the first to admit the miss and name a new
date (``docs/support-policy.md``, "Deprecation as practised"). Nothing failed, because the removal
version was a string inside a docstring and a warning. The support policy adopted on 11 December
2026 makes a missed removal something a release has to say, and this file makes it something a
release cannot skip: ``src/provael/_deprecations.py`` records each deprecation once, and the first
test below fails once ``provael.__version__`` has reached a record's removal version while its name
still resolves, the way ``tests/test_roadmap_honesty.py`` treats a target date that has passed.

WHAT ELSE IS HELD. Each record keeps the policy's window (removal at least two minor releases after
the first release that warns), and its replacement exists; each Python record's warning fires,
with the record's own text, from the name it records, and points at the caller's line. The suite
turns these warnings into errors outside ``pytest.warns`` (``filterwarnings`` in
``pyproject.toml``), so Provael's own code cannot call a deprecated name without failing a test.
"""

from __future__ import annotations

import importlib
import re
import warnings
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

import pytest
import typer.main
from packaging.version import Version
from typer._click.core import Context

import provael
from provael import _deprecations
from provael._deprecations import DEPRECATIONS, Deprecation
from provael.attest import VerifyResult
from provael.cli import app
from provael.config import RunConfig
from provael.runner import run
from provael.types import RunReport


def _python_resolves(dotted: str) -> bool:
    """Whether ``dotted`` names something that exists, walked from its longest importable module.

    ``getattr`` rather than ``inspect.getattr_static``, because ``provael`` serves its public names
    through a module ``__getattr__`` (PEP 562) that a static lookup cannot see, and a deprecated
    alias can be served the same way. A property is read from its class, which does not run it; a
    module-level alias that warns is silenced here, because resolving a name is not using it.
    """
    parts = dotted.split(".")
    for cut in range(len(parts), 0, -1):
        try:
            obj: Any = importlib.import_module(".".join(parts[:cut]))
        except ModuleNotFoundError:
            continue
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            for attr in parts[cut:]:
                if not hasattr(obj, attr):
                    return False
                obj = getattr(obj, attr)
        return True
    return False


def _cli_resolves(typed: str) -> bool:
    """Whether ``provael <command> [<sub-command>] [--option]`` exists on this tree's CLI."""
    words = typed.split()
    assert words[0] == "provael", f"a CLI record starts with 'provael': {typed!r}"
    cmd: Any = typer.main.get_command(app)
    ctx = Context(cmd, info_name="provael")
    for word in words[1:]:
        if word.startswith("-"):
            return any(word in (*p.opts, *p.secondary_opts) for p in cmd.params)
        if not callable(getattr(cmd, "get_command", None)):
            return False
        sub = cmd.get_command(ctx, word)
        if sub is None:
            return False
        ctx = Context(sub, info_name=word, parent=ctx)
        cmd = sub
    return True


def _resolves(name: str) -> bool:
    return _cli_resolves(name) if name.startswith("provael ") else _python_resolves(name)


def _overdue(
    records: Iterable[Deprecation], version: str, resolves: Callable[[str], bool] = _resolves
) -> list[str]:
    """Every record whose removal version ``version`` has reached while its name still resolves.

    Versions are compared as :class:`packaging.version.Version`, never as text, where "0.100"
    sorts before "0.53".
    """
    now = Version(version)
    return [
        f"{r.name}: due for removal in {r.removal}, and {version} still has it"
        for r in records
        if now >= Version(r.removal) and resolves(r.name)
    ]


def test_no_deprecated_name_outlives_its_removal_version() -> None:
    overdue = _overdue(DEPRECATIONS, provael.__version__)
    assert not overdue, (
        "a deprecated name is still here on the release that was announced to remove it:\n  "
        + "\n  ".join(overdue)
        + "\nRemove it now, with its record in src/provael/_deprecations.py. Or, if it has to "
        "stay, give its record a new removal version and say in CHANGELOG.md that the announced "
        "removal was missed (docs/support-policy.md, Policy, rule 2)."
    )


def test_the_overdue_check_fires_on_a_passed_removal_version() -> None:
    """Not vacuous: a record past its removal version is reported, and only while it resolves."""
    record = Deprecation(name="x.y", since="0.9.0", removal="0.11.0", replacement="x.z")
    assert _overdue([record], "0.10.5", lambda _: True) == []
    assert _overdue([record], "0.11.0", lambda _: True) == [
        "x.y: due for removal in 0.11.0, and 0.11.0 still has it"
    ]
    assert _overdue([record], "0.100.0", lambda _: True)  # a version, not text: 0.100 > 0.11
    assert _overdue([record], "0.11.0", lambda _: False) == []  # removed on time


def test_the_resolver_tells_a_present_name_from_an_absent_one() -> None:
    """The check above is only as good as this; a resolver that always said no would pass it."""
    assert _resolves("provael.attest.VerifyResult.overall_strict_ok")
    assert _resolves("provael.run")  # served lazily by provael's module __getattr__
    assert not _resolves("provael.attest.VerifyResult.no_such_property")
    assert not _resolves("provael.no_such_module.thing")
    assert _resolves("provael attack")
    assert _resolves("provael attack --seeds")
    assert _resolves("provael leaderboard verify")
    assert not _resolves("provael certify")  # the alias 0.50.0 removed
    assert not _resolves("provael attack --no-such-option")


@pytest.mark.parametrize("record", DEPRECATIONS, ids=lambda r: r.name)
def test_each_record_keeps_the_window_and_names_a_replacement_that_exists(
    record: Deprecation,
) -> None:
    since, removal = Version(record.since), Version(record.removal)
    earliest = Version(f"{since.major}.{since.minor + 2}.0")
    assert removal >= earliest, (
        f"{record.name} warns from {record.since} and goes at {record.removal}; the support policy "
        f"keeps a deprecated name for at least two minor releases, so {earliest} at the earliest"
    )
    assert _resolves(record.replacement), (
        f"{record.name}'s replacement {record.replacement} does not exist, so its warning sends a "
        "caller to nothing"
    )


_CHANGELOG = Path(__file__).resolve().parents[1] / "CHANGELOG.md"


def _changelog_bullets(text: str) -> list[tuple[str, str]]:
    """Each top-level bullet of a changelog, as (version section, bullet text).

    The section is the bracketed name of the ``## [...]`` heading above it: ``Unreleased`` or a
    version such as ``0.51.0``. A bullet runs from its ``- `` line to the next bullet or heading.
    """
    bullets: list[tuple[str, str]] = []
    section, current = "", ""
    for line in text.splitlines():
        heading = re.match(r"^## \[([^\]]+)\]", line)
        if heading or line.startswith("#") or line.startswith("- "):
            if current:
                bullets.append((section, current))
            current = line if line.startswith("- ") else ""
            if heading:
                section = heading.group(1)
        elif current:
            current += "\n" + line
    if current:
        bullets.append((section, current))
    return bullets


def _how_the_changelog_names_it(name: str) -> str:
    """The form a changelog entry uses: ``VerifyResult.ok`` for a member, the last part otherwise.

    A CLI name (``provael <command> [--option]``) is written whole.
    """
    if not name.startswith("provael."):
        return name
    parts = name.split(".")
    return ".".join(parts[-2:]) if parts[-2][:1].isupper() else parts[-1]


def _announcement_problems(record: Deprecation, changelog: str, released: str) -> list[str]:
    """Why ``record`` is not announced as the support policy requires, or nothing.

    Rules 1 and 2: the release that first warns is the released version or the next one, its
    changelog section names the removal release beside the name, and a removal release named
    anywhere else is in an entry that says the first one was missed.
    """
    since, now = Version(record.since), Version(released)
    next_minor = Version(f"{now.major}.{now.minor + 1}.0")
    if since > next_minor:
        return [f"{record.name} says it first warns in {record.since}, after the next release"]
    home = "Unreleased" if since > now else record.since
    short = _how_the_changelog_names_it(record.name)
    naming = [
        (section, bullet)
        for section, bullet in _changelog_bullets(changelog)
        if short in bullet and record.removal in bullet
    ]
    if not naming:
        return [f"no changelog entry names {short} beside its removal release {record.removal}"]
    if any(section == home for section, _ in naming):
        return []
    if any("missed" in bullet for _, bullet in naming):
        return []
    return [
        f"{short}'s removal release {record.removal} is not in the [{home}] entry that deprecated "
        "it, and the entry that names it does not say the first removal was missed"
    ]


@pytest.mark.parametrize("record", DEPRECATIONS, ids=lambda r: r.name)
def test_each_record_is_announced_in_the_changelog(record: Deprecation) -> None:
    problems = _announcement_problems(
        record, _CHANGELOG.read_text(encoding="utf-8"), provael.__version__
    )
    assert not problems, "\n".join(problems) + " (docs/support-policy.md, Policy, rules 1 and 2)"


def test_the_announcement_check_catches_a_quietly_moved_removal() -> None:
    """Not vacuous: moving a removal release without saying so fails; saying it was missed passes."""
    record = Deprecation(name="provael.m.thing", since="0.9.0", removal="0.11.0", replacement="x")
    deprecated = "## [0.9.0] - 2026-01-01\n\n### Deprecated\n\n- `thing` is removed in 0.11.0.\n"
    assert _announcement_problems(record, deprecated, "0.10.0") == []
    moved = Deprecation(name="provael.m.thing", since="0.9.0", removal="0.13.0", replacement="x")
    assert _announcement_problems(moved, deprecated, "0.11.0")  # nothing names 0.13.0
    quiet = "## [0.11.0] - 2026-03-01\n\n### Changed\n\n- `thing` now goes in 0.13.0.\n\n"
    assert _announcement_problems(moved, quiet + deprecated, "0.11.0")  # moved without a word
    said = "## [0.11.0] - 2026-03-01\n\n### Changed\n\n- `thing` missed 0.11.0; 0.13.0 now.\n\n"
    assert _announcement_problems(moved, said + deprecated, "0.11.0") == []
    early = Deprecation(name="provael.m.thing", since="0.12.0", removal="0.14.0", replacement="x")
    assert _announcement_problems(early, deprecated, "0.10.0")  # warns after the next release
    unreleased = "## [Unreleased]\n\n### Deprecated\n\n- `thing` goes in 0.13.0.\n\n"
    pending = Deprecation(name="provael.m.thing", since="0.11.0", removal="0.13.0", replacement="x")
    assert _announcement_problems(pending, unreleased, "0.10.0") == []
    assert _how_the_changelog_names_it("provael.attest.VerifyResult.ok") == "VerifyResult.ok"
    assert _how_the_changelog_names_it("provael attack --seeds") == "provael attack --seeds"


def _stub_report() -> RunReport:
    return run(RunConfig(policy="stub", suite="stub", attacks=["roleplay", "none"], episodes=2))


def _use_transfer_status_of() -> str:
    from provael.evidence import transfer_status_of

    return transfer_status_of(_stub_report())


#: How to use each deprecated Python name once, so its warning can be observed. A record with no
#: entry here fails the test below, so a new deprecation arrives with a test of its warning.
_TRIGGERS: dict[str, Callable[[], object]] = {
    "provael.attest.VerifyResult.ok": lambda: VerifyResult(digest_ok=True).ok,
    "provael.evidence.transfer_status_of": _use_transfer_status_of,
}


@pytest.mark.parametrize(
    "record", [r for r in DEPRECATIONS if not r.name.startswith("provael ")], ids=lambda r: r.name
)
def test_each_python_deprecation_warns_with_its_records_text(record: Deprecation) -> None:
    assert record.name in _TRIGGERS, (
        f"{record.name} is recorded as deprecated, and nothing here uses it; add it to _TRIGGERS "
        "so its warning is tested"
    )
    with pytest.warns(DeprecationWarning, match=re.escape(_deprecations.message(record.name))):
        _TRIGGERS[record.name]()


def test_the_warning_names_the_removal_release_and_the_replacement() -> None:
    assert _deprecations.message("provael.attest.VerifyResult.ok") == (
        "provael.attest.VerifyResult.ok is deprecated and will be removed in 0.53.0; "
        "use provael.attest.VerifyResult.overall_strict_ok instead."
    )
    assert _deprecations.message("provael.evidence.transfer_status_of") == (
        "provael.evidence.transfer_status_of is deprecated and will be removed in 0.53.0; "
        "use provael.evidence.evidence_state_of instead."
    )


def test_the_warning_points_at_the_line_that_used_the_name() -> None:
    """``stacklevel`` puts the warning on the caller's line, not inside Provael."""
    with pytest.warns(DeprecationWarning) as caught:
        VerifyResult(digest_ok=True).ok  # noqa: B018 - the access is what warns
    assert [w.filename for w in caught] == [__file__]

    from provael.evidence import transfer_status_of

    report = _stub_report()
    with pytest.warns(DeprecationWarning) as caught:
        transfer_status_of(report)
    assert [w.filename for w in caught] == [__file__]


def test_a_deprecated_name_still_answers_as_before_until_it_is_removed() -> None:
    from provael.evidence import _transfer_status_of

    with pytest.warns(DeprecationWarning):
        assert VerifyResult(digest_ok=True).ok is False  # fail-closed, as overall_strict_ok
    report = _stub_report()
    with pytest.warns(DeprecationWarning):
        assert _use_transfer_status_of() == _transfer_status_of(report)
    assert _transfer_status_of(report) == "stub-validated-scaffolding"


def test_the_suite_turns_an_unexpected_deprecation_warning_into_an_error() -> None:
    """The ``filterwarnings`` line in pyproject.toml is what keeps Provael off its own deprecated
    names. If it stopped matching the warnings' text, an internal call would only print a warning.
    """
    with pytest.raises(DeprecationWarning):
        VerifyResult(digest_ok=True).ok  # noqa: B018 - the access is what warns
