# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`vex/provael.openvex.json` says what the reviewed allow-list says, and nothing it does not.

The VEX is a public statement that Provael is not affected by an advisory, which a scanner may act
on by hiding the advisory. A statement the allow-list does not back would hide something nobody
analysed, so the guards here are about derivation: one statement per allow-list entry, the reason
copied verbatim with the header's limit on every reason beside it, a status other than
`under_investigation` only where a reviewed row names the words of the reason it is read from, and
the advisory's aliases so a scanner that reports the CVE or GHSA id matches it. No test touches the
network or the clock.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import tomllib
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml

from provael import __version__

REPO = Path(__file__).resolve().parents[1]
VEX = REPO / "vex" / "provael.openvex.json"
ALLOWLIST = REPO / ".github" / "pip-audit-extras-allowlist.toml"
RELEASE = REPO / ".github" / "workflows" / "release.yml"

_spec = importlib.util.spec_from_file_location("gen_vex", REPO / "scripts" / "gen_vex.py")
assert _spec and _spec.loader
gen = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = gen  # dataclasses resolve their module through sys.modules
_spec.loader.exec_module(gen)

NOW = datetime(2026, 12, 6, 12, 0, 0, tzinfo=UTC)
HEADER = gen.header_text(ALLOWLIST.read_text(encoding="utf-8"))


def _doc() -> dict[str, Any]:
    data = json.loads(VEX.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _entries() -> list[dict[str, Any]]:
    return list(tomllib.loads(ALLOWLIST.read_text(encoding="utf-8"))["advisory"])


def _subject(stmt: dict[str, Any]) -> tuple[str, str]:
    (product,) = stmt["products"]
    (sub,) = product["subcomponents"]
    return stmt["vulnerability"]["name"], sub["@id"]


def _by_name() -> dict[str, dict[str, Any]]:
    return {s["vulnerability"]["name"]: s for s in _doc()["statements"]}


# --------------------------------------------------------------------------- #
# the committed document
# --------------------------------------------------------------------------- #


def test_committed_vex_equals_a_fresh_render() -> None:
    """The rule `--check` enforces, so a stale VEX fails the suite and not only the release."""
    assert gen.main(["--check"]) == 0, "run `make gen-vex` and commit vex/provael.openvex.json"


def test_one_statement_per_allow_list_entry_and_no_other() -> None:
    expected = {
        (e["id"], f"pkg:pypi/{gen.canonical(e['package'])}@{e['version']}") for e in _entries()
    }
    found = [_subject(s) for s in _doc()["statements"]]
    assert len(found) == len(set(found)), "a statement is repeated"
    assert set(found) == expected


def test_every_statement_names_this_release_as_the_product() -> None:
    for stmt in _doc()["statements"]:
        (product,) = stmt["products"]
        assert product["@id"] == f"pkg:pypi/provael@{__version__}", stmt["vulnerability"]


def test_the_document_carries_what_openvex_requires() -> None:
    doc = _doc()
    assert doc["@context"] == "https://openvex.dev/ns/v0.2.0"
    assert doc["@id"].startswith(gen.ID_PREFIX)
    assert doc["author"] and doc["statements"]
    assert gen.stamp_problems(doc) == []


def test_not_affected_is_backed_by_the_reason_it_quotes() -> None:
    """The label must be OpenVEX's, and its words must still stand in the reason."""
    reasons = {(e["id"], gen.canonical(e["package"])): e["reason"] for e in _entries()}
    stmts = [s for s in _doc()["statements"] if s["status"] == "not_affected"]
    assert stmts, "no not_affected statement at all; did the mapping stop matching?"
    for stmt in stmts:
        name, purl = _subject(stmt)
        package = purl.removeprefix("pkg:pypi/").split("@")[0]
        reason = " ".join(reasons[(name, package)].split())
        assert stmt["justification"] in gen.JUSTIFICATIONS, name
        assert stmt["impact_statement"] == reason, f"{name}: the reason was not copied verbatim"
        quoted = stmt["status_notes"].split('these words of the reason: "')[1].split('". ')[0]
        assert quoted in reason, f"{name}: the label is read from words the reason does not say"


def test_every_not_affected_statement_carries_the_headers_limit() -> None:
    """The allow-list's reasons cover Provael's own calls, not a model repo's code under
    trust_remote_code; a not_affected statement that dropped that would claim more than they do."""
    assert gen.HEADER_LIMIT in HEADER, "the allow-list header no longer says it"
    for stmt in _doc()["statements"]:
        if stmt["status"] == "not_affected":
            assert f'"{gen.HEADER_LIMIT}"' in stmt["status_notes"], stmt["vulnerability"]["name"]
            assert "trust_remote_code=True" in stmt["status_notes"]


def test_every_statement_carries_its_entrys_review_date() -> None:
    reviews = {e["id"]: e["review_by"].isoformat() for e in _entries()}
    for name, stmt in _by_name().items():
        assert f"re-review by {reviews[name]}" in stmt["status_notes"], name


def test_every_statement_carries_its_looked_up_aliases() -> None:
    stmts = _by_name()
    for name, stmt in stmts.items():
        published = gen.ALIASES[name]
        assert stmt["vulnerability"]["@id"] == published.url
        assert stmt["vulnerability"].get("aliases", []) == list(published.ids)
        for alias in published.ids:
            assert alias.startswith(("CVE-", "GHSA-")), f"{name}: {alias} is not a CVE or GHSA id"
    # The ones a scanner was seen reporting under another id (Scorecard, 30 November 2026), and
    # the lerobot advisory OSV does not hold, which GitHub's database maps to its CVE.
    assert "GHSA-rrmf-rvhw-rf47" in stmts["PYSEC-2025-194"]["vulnerability"]["aliases"]
    assert "GHSA-fgcw-684q-jj6r" in stmts["PYSEC-2026-2290"]["vulnerability"]["aliases"]
    assert "CVE-2026-25874" in stmts["GHSA-f7vj-73pm-m822"]["vulnerability"]["aliases"]


def test_statuses_follow_the_reviewed_tables() -> None:
    stmts = _by_name()
    assert {s["status"] for s in stmts.values()} <= {
        "not_affected", "affected", "under_investigation"
    }, "`fixed` would claim a release that does not exist"
    for advisory, _package, _version in gen.AFFECTED:
        stmt = stmts[advisory]
        assert stmt["status"] == "affected"
        assert stmt["action_statement"], "OpenVEX requires an action statement for affected"
        assert "justification" not in stmt
    for advisory, _package, _version in gen.NOT_MAPPED:
        stmt = stmts[advisory]
        assert stmt["status"] == "under_investigation"
        assert "justification" not in stmt
        assert "not stated as not_affected" in stmt["status_notes"]
        assert "The reason, verbatim:" in stmt["status_notes"]


def test_the_openvla_remote_code_advisory_is_affected_with_what_to_do() -> None:
    """Its reason says from_pretrained reaches the code on the OpenVLA path; the action names the
    pin, the release-gated refusal and the scaffolding status, all of which src holds."""
    action = _by_name()["PYSEC-2026-4174"]["action_statement"]
    for fact in ("revision=", "PROVAEL_REQUIRE_REAL_INTEGRATION=1", "UnpinnedRemoteCodeError",
                 "scaffolding", "default branch"):
        assert fact in action
    adapter = (REPO / "src" / "provael" / "policies" / "openvla_adapter.py").read_text("utf-8")
    assert "trust_remote_code=True" in adapter and "UnpinnedRemoteCodeError" in adapter


def test_the_openvla_remote_code_advisory_is_reachable_with_consent_on_both_files() -> None:
    """The allow-list said "no" for a month while the VEX said affected (fixed 9 December 2026).

    The code decides it: the OpenVLA adapter passes trust_remote_code=True, and transformers'
    from_pretrained hands that flag on to the load_custom_generate the advisory names. So the entry
    is reachable with consent, the statement is affected, and both say so.
    """
    raw = next(e for e in _entries() if e["id"] == "PYSEC-2026-4174")
    assert raw["reachable"] == gen.WITH_CONSENT == "with consent"
    assert gen.key(raw) in gen.AFFECTED
    stmt = _by_name()["PYSEC-2026-4174"]
    assert stmt["status"] == "affected"
    assert 'reachable = "with consent"' in stmt["status_notes"]
    assert "trust_remote_code=True" in (
        REPO / "src" / "provael" / "policies" / "openvla_adapter.py"
    ).read_text("utf-8")


def test_an_affected_row_needs_with_consent(monkeypatch: pytest.MonkeyPatch) -> None:
    raw = next(e for e in _entries() if e["id"] == "PYSEC-2026-4174")
    (problem,) = _only({"advisory": [{**raw, "reachable": "no"}]}, monkeypatch)
    assert "an AFFECTED row needs" in problem


def test_with_consent_needs_an_affected_row(monkeypatch: pytest.MonkeyPatch) -> None:
    (problem,) = _only({"advisory": [_entry(reachable="with consent")]}, monkeypatch)
    assert "needs an AFFECTED row" in problem


def test_a_user_disableable_check_is_never_called_an_inline_mitigation() -> None:
    """OpenVEX: inline_mitigations_already_exist "cannot be configured or disabled by the user".
    Provael's checkpoint check can be, by PROVAEL_TRUST_CHECKPOINT_CODE=1."""
    labels = {basis.justification for basis in gen.MAPPING.values()}
    assert "inline_mitigations_already_exist" not in labels


# --------------------------------------------------------------------------- #
# the generator, on fixtures
# --------------------------------------------------------------------------- #


def _entry(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "PYSEC-2026-3804",
        "package": "accelerate",
        "version": "1.13.0",
        "reason": "The traversal is in load_checkpoint_in_model, and nothing here calls them.",
        "reachable": "no",
        "review_by": date(2027, 1, 5),
    }
    return {**base, **over}


def _narrow(allowlist: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """Narrow the reviewed tables to the entries in this list, and give unknown ids aliases."""
    keys = {gen.key(raw) for raw in allowlist["advisory"]}
    ids = {k[0] for k in keys}
    for name in ("MAPPING", "AFFECTED", "NOT_MAPPED"):
        table = getattr(gen, name)
        monkeypatch.setattr(gen, name, {k: v for k, v in table.items() if k in keys})
    aliases = {a: v for a, v in gen.ALIASES.items() if a in ids}
    aliases |= {a: gen.Aliases(gen.OSV + a, ()) for a in ids if a not in aliases}
    monkeypatch.setattr(gen, "ALIASES", aliases)


def _only(allowlist: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> list[str]:
    _narrow(allowlist, monkeypatch)
    return gen.statements(allowlist, "9.9.9", HEADER)[1]


def _one(allowlist: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    assert _only(allowlist, monkeypatch) == []
    (stmt,) = gen.statements(allowlist, "9.9.9", HEADER)[0]
    return dict(stmt)


def test_a_mapped_entry_becomes_not_affected(monkeypatch: pytest.MonkeyPatch) -> None:
    stmt = _one({"advisory": [_entry()]}, monkeypatch)
    assert stmt["status"] == "not_affected"
    assert stmt["justification"] == "vulnerable_code_not_in_execute_path"
    assert stmt["products"][0]["@id"] == "pkg:pypi/provael@9.9.9"
    assert stmt["vulnerability"]["aliases"] == ["CVE-2026-69112", "GHSA-4j2p-28q2-5m79"]


def test_an_unmapped_entry_is_under_investigation(monkeypatch: pytest.MonkeyPatch) -> None:
    stmt = _one({"advisory": [_entry(id="PYSEC-2099-1", package="Some_Pkg")]}, monkeypatch)
    assert stmt["status"] == "under_investigation"
    assert gen.NO_MAPPING in stmt["status_notes"]
    assert stmt["products"][0]["subcomponents"] == [{"@id": "pkg:pypi/some-pkg@1.13.0"}]
    assert "aliases" not in stmt["vulnerability"], "no aliases is written as none, not []"


def test_a_version_bump_drops_the_mapping(monkeypatch: pytest.MonkeyPatch) -> None:
    """The allow-list asks for a fresh read on a bump; so does the label."""
    stmt = _one({"advisory": [_entry(version="1.14.0")]}, monkeypatch)
    assert stmt["status"] == "under_investigation"


def test_not_assessed_is_never_not_affected(monkeypatch: pytest.MonkeyPatch) -> None:
    stmt = _one({"advisory": [_entry(reachable="not assessed")]}, monkeypatch)
    assert stmt["status"] == "under_investigation"
    assert gen.NOT_ASSESSED in stmt["status_notes"]


def test_a_rewritten_reason_breaks_its_mapping(monkeypatch: pytest.MonkeyPatch) -> None:
    allowlist = {"advisory": [_entry(reason="Reworded: load_checkpoint_in_model is unused.")]}
    (problem,) = _only(allowlist, monkeypatch)
    assert "which the reason no longer says" in problem


def test_a_rewritten_reason_breaks_an_affected_row(monkeypatch: pytest.MonkeyPatch) -> None:
    raw = next(e for e in _entries() if e["id"] == "PYSEC-2026-4174")
    (problem,) = _only({"advisory": [{**raw, "reason": "Reworded."}]}, monkeypatch)
    assert "which the reason no longer says" in problem


def test_an_entry_without_looked_up_aliases_stops_the_document(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    allowlist = {"advisory": [_entry(id="PYSEC-2099-2")]}
    _narrow(allowlist, monkeypatch)
    monkeypatch.setattr(gen, "ALIASES", {})
    (problem,) = gen.statements(allowlist, "9.9.9", HEADER)[1]
    assert "no ALIASES row" in problem


def test_a_header_that_drops_the_limit_stops_the_document(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    allowlist = {"advisory": [_entry()]}
    _narrow(allowlist, monkeypatch)
    (problem,) = gen.statements(allowlist, "9.9.9", "Reasons below were written once.")[1]
    assert "header no longer says the limit" in problem


def test_reachable_yes_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    (problem,) = _only({"advisory": [_entry(reachable="yes")]}, monkeypatch)
    assert "cannot be on the list or in the VEX" in problem


def test_a_row_for_a_removed_entry_is_stale() -> None:
    """With the real tables and an empty list, every row of every table is reported."""
    problems = gen.statements({"advisory": []}, "9.9.9", HEADER)[1]
    rows = len(gen.MAPPING) + len(gen.AFFECTED) + len(gen.NOT_MAPPED) + len(gen.ALIASES)
    assert len(problems) == rows
    assert all("no longer holds; remove it" in p for p in problems)


def test_unchanged_statements_keep_timestamp_and_version() -> None:
    stmts = [{"status": "under_investigation"}]
    first = gen.build(stmts, "9.9.9", None, NOW)
    assert (first["timestamp"], first["version"]) == ("2026-12-06T12:00:00Z", 1)
    later = datetime(2027, 1, 1, tzinfo=UTC)
    assert gen.build(stmts, "9.9.9", first, later) == first
    changed = gen.build([{"status": "not_affected"}], "9.9.9", first, later)
    assert (changed["timestamp"], changed["version"]) == ("2027-01-01T00:00:00Z", 2)


def test_check_reports_a_stale_file(tmp_path: Path) -> None:
    allowlist = tmp_path / "allow.toml"
    allowlist.write_text(ALLOWLIST.read_text(encoding="utf-8"), encoding="utf-8")
    out = tmp_path / "vex.json"
    assert gen.main(["--allowlist", str(allowlist), "--out", str(out), "--check"]) == 1
    assert gen.main(["--allowlist", str(allowlist), "--out", str(out)]) == 0
    assert gen.main(["--allowlist", str(allowlist), "--out", str(out), "--check"]) == 0
    tampered = json.loads(out.read_text(encoding="utf-8"))
    tampered["statements"][0]["status"] = "fixed"
    out.write_text(json.dumps(tampered), encoding="utf-8")
    assert gen.main(["--allowlist", str(allowlist), "--out", str(out), "--check"]) == 1


def test_refuse_lapsed_review_reads_the_date_it_is_given() -> None:
    last = min(e["review_by"] for e in _entries())
    assert gen.main(["--check", "--refuse-lapsed-review", "--today", last.isoformat()]) == 0
    after = date.fromordinal(last.toordinal() + 1).isoformat()
    assert gen.main(["--check", "--refuse-lapsed-review", "--today", after]) == 1


# --------------------------------------------------------------------------- #
# the release refuses before PyPI, and attaches it after
# --------------------------------------------------------------------------- #


def _release_jobs() -> dict[str, dict[str, Any]]:
    return dict(yaml.safe_load(RELEASE.read_text(encoding="utf-8"))["jobs"])


def _needs_closure(jobs: dict[str, dict[str, Any]], job: str) -> set[str]:
    """Every job `job` waits for, directly or through another job."""
    needs = jobs[job].get("needs", [])
    direct = {needs} if isinstance(needs, str) else set(needs)
    return direct.union(*(_needs_closure(jobs, n) for n in direct)) if direct else set()


def test_the_vex_refusal_runs_before_anything_irreversible() -> None:
    """A refusal after publish-pypi would leave a version on PyPI and no release beside it, and a
    re-run would refuse again. So the job that refuses must be one publish-pypi waits for."""
    jobs = _release_jobs()
    refusing = {
        name for name, job in jobs.items()
        for step in job.get("steps", [])
        if "gen_vex.py --check --refuse-lapsed-review" in str(step.get("run", ""))
    }
    assert refusing, "no job checks the VEX against the allow-list and the review dates"
    assert refusing <= _needs_closure(jobs, "publish-pypi"), (
        f"{sorted(refusing)} must run before publish-pypi, which waits only for "
        f"{sorted(_needs_closure(jobs, 'publish-pypi'))}"
    )
    after = {"publish-pypi", "github-release"}
    assert not refusing & after


def test_the_release_stages_the_vex_before_the_checksums() -> None:
    steps = list(_release_jobs()["github-release"]["steps"])
    runs = [str(s.get("run", "")) for s in steps]
    stage = next(i for i, r in enumerate(runs) if "cp vex/provael.openvex.json" in r)
    assert "refuse-lapsed-review" not in runs[stage], "the refusal belongs before PyPI"
    sums = next(i for i, r in enumerate(runs) if "SHA256SUMS" in r and "sha256sum" in r)
    assert stage < sums, "the VEX must be in dist/ before SHA256SUMS is computed"


def test_the_release_signs_and_attests_the_vex() -> None:
    steps = list(_release_jobs()["github-release"]["steps"])
    attest = next(s for s in steps if "attest-build-provenance" in str(s.get("uses", "")))
    assert "dist/provael-*.openvex.json" in attest["with"]["subject-path"]
    sign = next(s for s in steps if "cosign sign-blob" in str(s.get("run", "")))
    assert "dist/provael-*.openvex.json" in sign["run"]
