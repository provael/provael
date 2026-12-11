# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`osv-scanner.toml` ignores exactly what the reviewed allow-list holds, until the same dates.

WHY. OpenSSF Scorecard's Vulnerabilities check runs osv-scanner over the repository and scores 10
minus the advisories it finds, floored at 0. Its documented way to discount an advisory is an
`osv-scanner.toml` beside the manifest, so the root one carries the entries of
`.github/pip-audit-extras-allowlist.toml`, where the reasons and reachability findings live. Two
lists of ignored advisories drift: an id dropped from the allow-list but left here would hide from
Scorecard an advisory nobody is reviewing any more, and a review date moved on one side only would
let one file expire while the other still vouched for it. These tests hold the two to one set of
ids and one date per id, and fail with a message that names both files. Only an advisory the
allow-list reviews as `reachable = "no"` is mirrored: one it marks "with consent" or "not assessed"
is a risk the project states (OpenVEX calls the first affected), so hiding it from Scorecard is
refused rather than required.

osv-scanner reads a config only for manifests in its own directory, so a second `osv-scanner.toml`
anywhere else would ignore advisories this test never sees; one is refused.

No test touches the network or the clock.
"""

from __future__ import annotations

import subprocess
import tomllib
from datetime import date, datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
CONFIG = REPO / "osv-scanner.toml"
ALLOWLIST = REPO / ".github" / "pip-audit-extras-allowlist.toml"
POINTER = ".github/pip-audit-extras-allowlist.toml"
BOTH = "update .github/pip-audit-extras-allowlist.toml and osv-scanner.toml together"

#: The keys osv-scanner v2 reads in an [[IgnoredVulns]] table (internal/config/ignores.go).
#: `ignoreUntil` is its deprecated spelling of `effectiveUntil` and logs a warning, so it is refused.
KEYS = {"id", "effectiveUntil", "reason"}


def _ignores(config: dict[str, Any]) -> list[dict[str, Any]]:
    return list(config.get("IgnoredVulns", []))


def _advisories(allowlist: dict[str, Any]) -> list[dict[str, Any]]:
    return list(allowlist.get("advisory", []))


def problems(config: dict[str, Any], allowlist: dict[str, Any]) -> list[str]:
    """Every way the two files disagree, one line each. Empty means they agree."""
    found: list[str] = []
    ignores = _ignores(config)
    ids = [str(entry.get("id")) for entry in ignores]
    found += [f"{i}: listed more than once in osv-scanner.toml (osv-scanner uses only the first)"
              for i in sorted(set(ids)) if ids.count(i) > 1]
    reviewed = {str(raw["id"]): raw for raw in _advisories(allowlist)}
    unreachable = {i for i, raw in reviewed.items() if raw.get("reachable") == "no"}
    found += [f"{i}: ignored in osv-scanner.toml but not on the allow-list; {BOTH}"
              for i in sorted(set(ids) - set(reviewed))]
    found += [f"{i}: ignored in osv-scanner.toml, but the allow-list reviews it as reachable "
              f"{reviewed[i].get('reachable')!r}; only an advisory reviewed as not reachable is "
              "hidden from Scorecard, so remove the ignore"
              for i in sorted((set(ids) & set(reviewed)) - unreachable)]
    found += [f"{i}: on the allow-list as not reachable but not ignored in osv-scanner.toml; {BOTH}"
              for i in sorted(unreachable - set(ids))]
    for entry in ignores:
        advisory = str(entry.get("id"))
        extra = sorted(set(entry) - KEYS)
        if extra:
            found.append(f"{advisory}: osv-scanner.toml uses {extra}; the keys are {sorted(KEYS)}")
        until = entry.get("effectiveUntil")
        if type(until) is not date:
            found.append(f"{advisory}: effectiveUntil must be a TOML date, not {until!r}")
        raw = reviewed.get(advisory)
        if raw is None:
            continue
        if until != raw["review_by"]:
            found.append(f"{advisory}: osv-scanner.toml ignores it until {until}, the allow-list "
                         f"reviews it by {raw['review_by']}; {BOTH}")
        reason = str(entry.get("reason", ""))
        named = f"{raw['package']} {raw['version']},"
        if not reason.startswith(named):
            found.append(f"{advisory}: the reason should start {named!r}, the package and version "
                         f"the allow-list's reason was written against; {BOTH}")
        if POINTER not in reason:
            found.append(f"{advisory}: the reason should point at {POINTER}")
    return found


def _load(path: Path) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- #
# the committed files
# --------------------------------------------------------------------------- #


def test_osv_scanner_toml_matches_the_allow_list() -> None:
    found = problems(_load(CONFIG), _load(ALLOWLIST))
    assert found == [], "\n".join(found)


def test_osv_scanner_toml_ignores_something() -> None:
    """An empty file would pass the comparison against an empty list and discount nothing."""
    assert _ignores(_load(CONFIG)), "osv-scanner.toml has no [[IgnoredVulns]] table"


def test_osv_scanner_toml_sits_beside_uv_lock_and_nowhere_else() -> None:
    """osv-scanner reads a config only for manifests in its own directory."""
    assert (REPO / "uv.lock").is_file() and CONFIG.is_file()
    tracked = subprocess.run(
        ["git", "ls-files", "-z"], cwd=REPO, capture_output=True, text=True, check=True
    ).stdout.split("\0")
    elsewhere = [name for name in tracked
                 if Path(name).name == "osv-scanner.toml" and name != "osv-scanner.toml"]
    assert elsewhere == [], (
        f"{elsewhere}: an osv-scanner.toml outside the repository root ignores advisories that "
        "no allow-list entry reviews; put the entry on .github/pip-audit-extras-allowlist.toml "
        "and in the root osv-scanner.toml instead"
    )


# --------------------------------------------------------------------------- #
# the comparison, on fixtures
# --------------------------------------------------------------------------- #


def _advisory(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "PYSEC-2099-1", "package": "torch", "version": "2.10.0",
        "reason": "Fixture.", "reachable": "no", "review_by": date(2027, 1, 5),
    }
    return {**base, **over}


def _ignore(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "PYSEC-2099-1", "effectiveUntil": date(2027, 1, 5),
        "reason": f"torch 2.10.0, fixture. Full reason: {POINTER}",
    }
    return {**base, **over}


def _check(ignores: list[dict[str, Any]], advisories: list[dict[str, Any]]) -> list[str]:
    return problems({"IgnoredVulns": ignores}, {"advisory": advisories})


def test_matching_fixtures_pass() -> None:
    assert _check([_ignore()], [_advisory()]) == []


def test_an_id_on_one_side_only_fails_and_names_both_files() -> None:
    (only_here,) = _check([_ignore(), _ignore(id="PYSEC-2099-2")], [_advisory()])
    assert "not on the allow-list" in only_here and BOTH in only_here
    (only_there,) = _check([], [_advisory()])
    assert "not ignored in osv-scanner.toml" in only_there and BOTH in only_there


def test_an_advisory_not_reviewed_as_unreachable_is_never_ignored() -> None:
    for reachable in ("with consent", "not assessed"):
        (hidden,) = _check([_ignore()], [_advisory(reachable=reachable)])
        assert repr(reachable) in hidden and "remove the ignore" in hidden
        assert _check([], [_advisory(reachable=reachable)]) == []


def test_a_date_moved_on_one_side_fails() -> None:
    (moved,) = _check([_ignore(effectiveUntil=date(2027, 2, 1))], [_advisory()])
    assert "2027-02-01" in moved and "2027-01-05" in moved and BOTH in moved


def test_the_deprecated_key_and_a_datetime_are_refused() -> None:
    old = _ignore()
    old["ignoreUntil"] = old.pop("effectiveUntil")
    found = _check([old], [_advisory()])
    assert any("ignoreUntil" in p for p in found)
    stamped = _check([_ignore(effectiveUntil=datetime(2027, 1, 5))], [_advisory()])
    assert any("must be a TOML date" in p for p in stamped)


def test_a_version_bump_on_the_allow_list_asks_for_a_new_reason() -> None:
    (stale,) = _check([_ignore()], [_advisory(version="2.13.0")])
    assert "'torch 2.13.0,'" in stale


def test_a_reason_without_the_pointer_fails() -> None:
    (bare,) = _check([_ignore(reason="torch 2.10.0, fixture.")], [_advisory()])
    assert POINTER in bare


def test_a_repeated_id_fails() -> None:
    found = _check([_ignore(), _ignore()], [_advisory()])
    assert any("more than once" in p for p in found)
