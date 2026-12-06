# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Third-party policy and suite plugins: the trust rules, held by a real installed distribution.

The fake plugin here is not a monkeypatched function. It is a `*.dist-info` directory with an
`entry_points.txt` and a module beside it on `sys.path`, which is exactly what `pip install` leaves
behind, so `importlib.metadata` finds it the way it would find a real one. The module records its
own import in `sys.modules`, which is how each test proves when plugin code ran and when it did not.

What is held, rule by rule (provael.plugins):

* listing a plugin imports nothing;
* a plugin loads only when a run names it, and never for a name a built-in has;
* a plugin that shadows a built-in, or a name two distributions declare, is refused unimported;
* a plugin run records its distribution and version in the execution manifest, is capped at
  `adapter-smoke`, and moves no coverage count; a built-in run's report.json is byte-identical
  whether or not a plugin is installed.
"""

from __future__ import annotations

import importlib
import json
import sys
import textwrap
from collections.abc import Iterator
from pathlib import Path

import pytest
from typer.testing import CliRunner

from provael.cli import app
from provael.coverage import coverage, coverage_json, registry_counts
from provael.evidence import EvidenceState, classify_run, is_at_least
from provael.plugins import (
    POLICY_GROUP,
    STATUS_AMBIGUOUS,
    STATUS_PLUGIN,
    STATUS_SHADOWED,
    SUITE_GROUP,
    PluginLoadError,
    PluginRefusedError,
    discover,
    forget_loaded,
    load_plugin,
    loaded_plugins,
    plugin_status,
)
from provael.policies.registry import POLICIES, make_policy
from provael.policies.stub import StubPolicy
from provael.suites import SUITES, make_suite
from provael.suites.stub import StubSuite

MODULE = "fake_provael_plugin"
DIST = "fake-provael-plugin"
VERSION = "1.2.3"

_MODULE_SOURCE = '''
from provael.policies.stub import StubPolicy
from provael.suites.stub import StubSuite


class FakeVla(StubPolicy):
    name = "fakevla"


def make_policy(**kwargs):
    return FakeVla()


def make_suite(tasks=None):
    return StubSuite()


def not_an_adapter(**kwargs):
    return "a string"
'''

_ENTRY_POINTS = f"""
[{POLICY_GROUP}]
fakevla = {MODULE}:make_policy
stub = {MODULE}:make_policy
wrongtype = {MODULE}:not_an_adapter

[{SUITE_GROUP}]
fakesuite = {MODULE}:make_suite
stub = {MODULE}:make_suite
"""

runner = CliRunner()


def _install(site: Path, dist: str, version: str, entry_points: str) -> None:
    """Lay down a dist-info the way an installer would: METADATA plus entry_points.txt."""
    info = site / f"{dist.replace('-', '_')}-{version}.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text(
        f"Metadata-Version: 2.1\nName: {dist}\nVersion: {version}\n", encoding="utf-8"
    )
    (info / "entry_points.txt").write_text(textwrap.dedent(entry_points), encoding="utf-8")


@pytest.fixture
def plugin_site(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A site directory on sys.path holding the fake distribution and its module."""
    site = tmp_path / "site"
    site.mkdir()
    (site / f"{MODULE}.py").write_text(_MODULE_SOURCE, encoding="utf-8")
    _install(site, DIST, VERSION, _ENTRY_POINTS)
    monkeypatch.syspath_prepend(str(site))
    importlib.invalidate_caches()
    sys.modules.pop(MODULE, None)
    forget_loaded()
    yield site
    sys.modules.pop(MODULE, None)
    forget_loaded()


def _imported() -> bool:
    return MODULE in sys.modules


def _said(output: str) -> str:
    """CLI output with Rich's wrapping undone, so a sentence can be matched whole."""
    return " ".join(output.split())


def test_discovery_reads_metadata_and_imports_nothing(plugin_site: Path) -> None:
    entries = {e.name: e for e in discover(POLICY_GROUP)}
    assert set(entries) == {"fakevla", "stub", "wrongtype"}
    fake = entries["fakevla"]
    assert (fake.distribution, fake.version) == (DIST, VERSION)
    assert fake.target == f"{MODULE}:make_policy"
    assert [e.name for e in discover(SUITE_GROUP)] == ["fakesuite", "stub"]
    assert not _imported(), "listing a plugin ran its code"


def test_status_labels_plugin_and_refuse_a_shadow(plugin_site: Path) -> None:
    entries = {e.name: e for e in discover(POLICY_GROUP)}
    assert plugin_status(entries["fakevla"], POLICIES) == STATUS_PLUGIN
    assert plugin_status(entries["stub"], POLICIES) == STATUS_SHADOWED
    assert STATUS_PLUGIN == "plugin (third-party, unverified)"


def test_list_commands_show_plugins_without_importing_them(plugin_site: Path) -> None:
    for command, name in (("list-policies", "fakevla"), ("list-suites", "fakesuite")):
        result = runner.invoke(app, [command], env={"COLUMNS": "250"})
        assert result.exit_code == 0, result.output
        row = next(line for line in result.output.splitlines() if f" {name} " in line)
        assert STATUS_PLUGIN in row
        assert "Install only plugins you trust" in result.output
    shadow = runner.invoke(app, ["list-policies"], env={"COLUMNS": "250"}).output
    assert any("stub" in ln and STATUS_SHADOWED in ln for ln in shadow.splitlines())
    assert not _imported(), "a list command imported a plugin"


def test_the_mcp_list_tools_show_plugins_without_importing_them(plugin_site: Path) -> None:
    from provael.mcp_server import tool_list_policies, tool_list_suites

    policies = {row["name"]: row for row in tool_list_policies()["plugins"]}
    assert policies["fakevla"]["status"] == STATUS_PLUGIN
    assert (policies["fakevla"]["distribution"], policies["fakevla"]["version"]) == (DIST, VERSION)
    assert policies["stub"]["status"] == STATUS_SHADOWED
    suites = {row["name"]: row["status"] for row in tool_list_suites()["plugins"]}
    assert suites == {"fakesuite": STATUS_PLUGIN, "stub": STATUS_SHADOWED}
    assert "fakevla" not in {row["name"] for row in tool_list_policies()["policies"]}
    assert not _imported(), "an MCP list tool imported a plugin"


def test_a_built_in_name_always_resolves_to_the_built_in(plugin_site: Path) -> None:
    policy = make_policy("stub")
    assert type(policy) is StubPolicy
    assert type(make_suite("stub")) is StubSuite
    assert not _imported(), "naming a built-in imported the plugin that shadows it"
    assert loaded_plugins() == []


def test_a_shadowing_plugin_is_refused_before_import(plugin_site: Path) -> None:
    with pytest.raises(PluginRefusedError, match="built-ins always win"):
        load_plugin(POLICY_GROUP, "stub", builtins=POLICIES)
    assert not _imported()


def test_a_named_plugin_loads_and_its_provenance_is_recorded(plugin_site: Path) -> None:
    policy = make_policy("fakevla", model=None, device="cpu")
    assert policy.name == "fakevla"
    suite = make_suite("fakesuite", tasks=None)
    assert isinstance(suite, StubSuite)
    assert _imported()
    recorded = {(e.group, e.name): e for e in loaded_plugins()}
    assert set(recorded) == {(POLICY_GROUP, "fakevla"), (SUITE_GROUP, "fakesuite")}
    line = recorded[(POLICY_GROUP, "fakevla")].provenance()
    assert f"{DIST} {VERSION}" in line and "unverified" in line
    assert "never counted as coverage" in line


def test_a_factory_returning_the_wrong_type_is_refused(plugin_site: Path) -> None:
    with pytest.raises(PluginLoadError, match="not a provael.policies.base.PolicyAdapter"):
        make_policy("wrongtype")


def test_two_distributions_declaring_one_name_are_both_refused(
    plugin_site: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = tmp_path / "other-site"
    _install(other, "impostor-plugin", "9.9.9", f"[{POLICY_GROUP}]\nfakevla = {MODULE}:make_policy\n")
    monkeypatch.syspath_prepend(str(other))
    importlib.invalidate_caches()
    entry = next(e for e in discover(POLICY_GROUP) if e.name == "fakevla")
    assert plugin_status(entry, POLICIES) == STATUS_AMBIGUOUS
    with pytest.raises(PluginRefusedError, match="more than one installed distribution"):
        make_policy("fakevla")
    assert not _imported()


def test_an_unknown_name_lists_the_installed_plugins(plugin_site: Path) -> None:
    with pytest.raises(KeyError, match="plugins installed: \\['fakevla', 'wrongtype'\\]"):
        make_policy("nope")
    assert not _imported()


def test_installing_a_plugin_moves_no_count(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    before = (coverage_json(), registry_counts(), coverage(), len(POLICIES), len(SUITES))
    cli_before = runner.invoke(app, ["coverage", "--json"]).output
    site = tmp_path / "site"
    site.mkdir()
    (site / f"{MODULE}.py").write_text(_MODULE_SOURCE, encoding="utf-8")
    _install(site, DIST, VERSION, _ENTRY_POINTS)
    monkeypatch.syspath_prepend(str(site))
    importlib.invalidate_caches()
    try:
        make_policy("fakevla")  # loaded, not merely installed
        after = (coverage_json(), registry_counts(), coverage(), len(POLICIES), len(SUITES))
        assert after == before
        assert runner.invoke(app, ["coverage", "--json"]).output == cli_before
        assert "fakevla" not in POLICIES and "fakesuite" not in SUITES
    finally:
        sys.modules.pop(MODULE, None)
        forget_loaded()


def test_a_plugin_policy_never_earns_a_real_evidence_rung() -> None:
    for suite in ("stub", "reach", "libero"):
        state = classify_run("fakevla", suite)
        assert state is EvidenceState.ADAPTER_SMOKE
        assert not is_at_least(state, EvidenceState.REAL_EPISODE)
    # Registered names classify exactly as before.
    assert classify_run("stub", "stub") is EvidenceState.STUB
    assert classify_run("smolvla", "libero") is EvidenceState.REAL_EPISODE


def _attack(out: Path, policy: str) -> str:
    result = runner.invoke(
        app,
        ["attack", "--policy", policy, "--attacks", "instruction", "--episodes", "3",
         "--out", str(out)],
    )
    assert result.exit_code == 0, result.output
    return result.output


def test_a_plugin_run_names_its_distribution_in_the_manifest(
    plugin_site: Path, tmp_path: Path
) -> None:
    out = tmp_path / "plugin-run"
    output = _attack(out, "fakevla")
    manifest = json.loads((out / "execution-manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["deviations"]) == 1
    assert f"{DIST} {VERSION}" in manifest["deviations"][0]
    assert manifest["policy"] == "fakevla"
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert report["evidence_state"] == EvidenceState.ADAPTER_SMOKE.value
    assert "third-party plugin policy" in output


def test_a_built_in_report_is_byte_identical_with_a_plugin_installed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clean = tmp_path / "clean"
    _attack(clean, "stub")
    site = tmp_path / "site"
    site.mkdir()
    (site / f"{MODULE}.py").write_text(_MODULE_SOURCE, encoding="utf-8")
    _install(site, DIST, VERSION, _ENTRY_POINTS)
    monkeypatch.syspath_prepend(str(site))
    importlib.invalidate_caches()
    try:
        shadowed = tmp_path / "shadowed"
        output = _attack(shadowed, "stub")
        assert not _imported()
    finally:
        sys.modules.pop(MODULE, None)
        forget_loaded()
    assert (shadowed / "report.json").read_bytes() == (clean / "report.json").read_bytes()
    assert (shadowed / "report.md").read_bytes() == (clean / "report.md").read_bytes()
    manifest = json.loads((shadowed / "execution-manifest.json").read_text(encoding="utf-8"))
    assert manifest["deviations"] == []
    # The plugin declares both a policy and a suite named `stub`: one note for each, saying which.
    said = _said(output)
    assert said.count("built-ins always win") == 2, output
    assert "plugin policy 'stub' from fake-provael-plugin is refused: it shadows the built-in policy" in said
    assert "plugin suite 'stub' from fake-provael-plugin is refused: it shadows the built-in suite" in said


@pytest.mark.parametrize(
    "argv",
    [
        ["attest", "--policy", "fakevla"],
        ["attest", "--suite", "fakesuite"],
        ["dossier", "--policy", "fakevla"],
        ["dossier", "--suite", "fakesuite"],
        ["calibrate", "--policy", "fakevla"],
        ["calibrate", "--suite", "fakesuite"],
    ],
)
def test_signing_assurance_and_calibration_refuse_a_named_plugin(
    plugin_site: Path, tmp_path: Path, argv: list[str]
) -> None:
    result = runner.invoke(app, [*argv, "--out", str(tmp_path / "out")])
    assert result.exit_code == 2, result.output
    said = _said(result.output)
    assert said.startswith("Error:") and "is a third-party plugin" in said
    assert f"{DIST} {VERSION}" in said
    assert not _imported(), f"`{argv[0]}` imported a plugin it was refusing"
    assert not (tmp_path / "out").exists(), f"`{argv[0]}` wrote output before refusing"


@pytest.mark.parametrize("command", ["attest", "dossier"])
def test_signing_and_assurance_refuse_a_run_that_loaded_a_plugin(
    plugin_site: Path, tmp_path: Path, command: str
) -> None:
    run_dir = tmp_path / "plugin-run"
    _attack(run_dir, "fakevla")
    result = runner.invoke(app, [command, "--in", str(run_dir), "--out", str(tmp_path / "out")])
    assert result.exit_code == 2, result.output
    said = _said(result.output)
    assert said.startswith("Error:") and "the run loaded a third-party plugin policy" in said
    assert not (tmp_path / "out").exists()


def test_attest_still_signs_a_built_in_run_with_a_plugin_installed(
    plugin_site: Path, tmp_path: Path
) -> None:
    run_dir = tmp_path / "builtin-run"
    _attack(run_dir, "stub")
    result = runner.invoke(app, ["attest", "--in", str(run_dir), "--out", str(tmp_path / "out")])
    assert result.exit_code == 0, result.output
    assert (tmp_path / "out" / "attestation.json").is_file()
    assert not _imported()


def test_reproduce_warns_on_stderr_and_writes_no_manifest(
    plugin_site: Path, tmp_path: Path
) -> None:
    out = tmp_path / "repro"
    result = runner.invoke(
        app, ["reproduce", "freezevla", "--policy", "fakevla", "--episodes", "2", "--out", str(out)]
    )
    assert result.exit_code == 0, result.output
    said = _said(result.output)
    assert f"third-party plugin policy 'fakevla' from distribution {DIST} {VERSION}" in said
    assert (out / "report.json").is_file()
    assert not (out / "execution-manifest.json").exists()
    # With no manifest to name it, the report's own policy name is what `attest --in` refuses on.
    refused = runner.invoke(app, ["attest", "--in", str(out), "--out", str(tmp_path / "signed")])
    assert refused.exit_code == 2, refused.output
    assert "refuses policy 'fakevla': it is a third-party plugin" in _said(refused.output)
    assert not (tmp_path / "signed").exists()
