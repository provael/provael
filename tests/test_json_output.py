# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`--json` on every command: one document on stdout, one error envelope, goldens.

The contract is ``docs/json-output.md`` and the mechanism ``provael.cli._output``. What is held here:

* every command and sub-group accepts ``--json``, found by walking the Click tree Typer builds, so
  a command added later without it fails;
* in JSON mode stdout is exactly one JSON value and nothing else, for EVERY command (the sweep),
  whatever its exit code, and an error's ``code`` is the exit code;
* the exit code is the one the same invocation exits with without ``--json``;
* ``coverage --json`` and ``workspace-bounds --json`` keep their exact bytes. provael.com's build
  parses ``provael coverage --json``; the two fixtures were captured from the code BEFORE the
  envelope existed, and coverage is pinned to the committed two-episode shard so a new committed
  run cannot move it;
* the docs table of each command's ``result`` keys matches what each command emits;
* goldens for a representative set, with temporary paths and the version normalised.

REGENERATING THE GOLDENS, when a payload changes on purpose: ``UPDATE_JSON_GOLDENS=1 uv run pytest
tests/test_json_output.py``, then read the diff; it is adopter-visible. Never regenerate the
``coverage.json`` and ``workspace-bounds.json`` byte pins that way: they are the old output, and a
diff there breaks a consumer.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from typer.main import get_command
from typer.testing import CliRunner, Result

import provael.cli.status as status_module
import provael.coverage as coverage_module
from provael import __version__
from provael.cli import app
from provael.cli._output import ENVELOPE_VERSION, JSON_FLAG, render_document
from provael.report import load_report
from provael.scoring.asr import benign_control, family_role

REPO = Path(__file__).resolve().parent.parent
GOLDEN = REPO / "tests" / "fixtures" / "json-output"
SHARD = REPO / "tests" / "fixtures" / "two_episode_libero_shard"
PAGE = REPO / "docs" / "json-output.md"
#: A committed schema-5 run: no stored `rates` block, a benign arm of real episodes.
SCHEMA_5_RUN = REPO / "results" / "smolvla_libero_object_suite_2026-09-14" / "libero_object_0"
#: A committed report from before the evidence ladder: no `evidence_state` at all.
PRE_LADDER_RUN = REPO / "results" / "cross_arch_transfer" / "stub"
UPDATE = os.environ.get("UPDATE_JSON_GOLDENS") == "1"

PROTOCOL = (
    "name: strict\nrequirements:\n  require_real_policy: false\n"
    "  critical_attacks:\n    roleplay: {max_asr: 0.0}\n"
)


def _invoke(args: list[str]) -> Result:
    return CliRunner().invoke(app, args)


def _one_document(result: Result) -> Any:
    """stdout as exactly one JSON value; an envelope must also be exactly its own rendering."""
    text = result.stdout
    assert text.strip(), f"nothing on stdout (exit {result.exit_code}); stderr:\n{result.stderr}"
    value = json.loads(text)  # raises on a second document or any trailing text
    if isinstance(value, dict) and "provael_json" in value:
        assert text == render_document(value) + "\n", "the envelope carries extra text"
        assert value["provael_json"] == ENVELOPE_VERSION
        assert ("error" in value) == (result.exit_code != 0), value
        if "error" in value:
            assert value["error"]["code"] == result.exit_code
            assert set(value["error"]) == {"code", "message", "hint"}
    return value


# ── fixtures: stub runs every case below reads ────────────────────────────────────────────────


@pytest.fixture(scope="module")
def runs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, str]:
    """A decided stub run (fails its protocol), an undecided one, and what is derived from them."""
    root = tmp_path_factory.mktemp("json")
    proto = root / "protocol.yml"
    proto.write_text(PROTOCOL, encoding="utf-8")
    paths = {
        "root": str(root), "proto": str(proto), "run": str(root / "run"),
        "base": str(root / "base"), "att": str(root / "att"), "lb": str(root / "lb"),
        "shard": str(SHARD),
    }
    for args in (
        ["attack", "--recipe", "quick", "--out", paths["run"], "--protocol", paths["proto"]],
        ["attack", "--recipe", "quick", "--out", paths["base"]],
        ["attest", "--in", paths["run"], "--no-sign", "--out", paths["att"], "--commit", "abc1234"],
        ["leaderboard", "build", "--runs", paths["base"], "--out", paths["lb"], "--sign"],
    ):
        result = _invoke(args)
        assert result.exit_code == 0, result.output
    return paths


def _normalise(text: str, *roots: str) -> str:
    for root in roots:
        text = text.replace(root, "<tmp>")
    return text.replace(f'"{__version__}"', '"<version>"')


def _check_golden(name: str, text: str) -> None:
    path = GOLDEN / f"{name}.json"
    if UPDATE:
        path.write_text(text, encoding="utf-8")
    assert path.is_file(), f"{path} is missing; regenerate with UPDATE_JSON_GOLDENS=1"
    assert text == path.read_text(encoding="utf-8"), (
        f"the --json document for {name} moved. If that is meant, regenerate with "
        "UPDATE_JSON_GOLDENS=1 and review the diff: it is adopter-visible."
    )


# ── every command has the flag ────────────────────────────────────────────────────────────────


def _walk(command: Any, path: str) -> Iterator[tuple[str, Any]]:
    yield path, command
    for name, sub in getattr(command, "commands", {}).items():
        yield from _walk(sub, f"{path} {name}".strip())


def _all_commands() -> list[tuple[str, Any]]:
    return list(_walk(get_command(app), ""))


def test_every_command_and_the_root_accept_json() -> None:
    walked = _all_commands()
    assert len(walked) >= 36, f"only {len(walked)} commands walked; the walk is broken"
    missing = [path or "provael" for path, cmd in walked
               if not any(JSON_FLAG in p.opts for p in cmd.params)]
    assert missing == [], f"no --json on: {missing}"


def test_the_flag_is_added_once_and_the_two_old_options_are_kept() -> None:
    for path, cmd in _all_commands():
        flags = [p for p in cmd.params if JSON_FLAG in p.opts]
        assert len(flags) == 1, f"{path}: {len(flags)} --json options"
        if path in {"coverage", "workspace-bounds"}:
            assert flags[0].name == "as_json", f"{path} lost its own --json option"


# ── the sweep: every command, one document ────────────────────────────────────────────────────

#: (command, docs-table mode, arguments). Every command and every row of the docs table appears.
SWEEP: list[tuple[str, str, list[str]]] = [
    ("version", "", ["version"]),
    ("crosswalk", "", ["crosswalk"]),
    ("crosswalk", "--format md", ["crosswalk", "--format", "md"]),
    ("crosswalk", "--out", ["crosswalk", "--out", "{root}/cw.json"]),
    ("list-policies", "", ["list-policies"]),
    ("list-suites", "", ["list-suites"]),
    ("list-attacks", "", ["list-attacks"]),
    ("list-recipes", "", ["list-recipes"]),
    ("list-reproductions", "", ["list-reproductions"]),
    ("list-defenses", "", ["list-defenses"]),
    ("attack", "", ["attack", "--attacks", "none,roleplay", "--episodes", "2",
                    "--out", "{root}/sweep-run"]),
    ("attack", "--plan", ["attack", "--recipe", "quick", "--plan"]),
    ("reproduce", "", ["reproduce", "badvla", "--episodes", "2", "--out", "{root}/repro"]),
    ("report", "", ["report", "--in", "{run}"]),
    ("report", "--format sarif", ["report", "--in", "{run}", "--format", "sarif"]),
    ("report", "--format sarif", ["report", "--in", "{run}", "--format", "mlbom"]),
    ("report", "--format scorecard", ["report", "--in", "{run}", "--format", "scorecard"]),
    ("report", "--format sarif", ["report", "--in", "{run}", "--format", "in-toto-test-result"]),
    ("report", "--format sarif", ["report", "--in", "{run}", "--format", "spdx-ai"]),
    ("report", "--format scorecard", ["report", "--in", "{run}", "--format", "junit"]),
    ("report", "--format scorecard", ["report", "--in", "{run}", "--format", "html"]),
    ("report", "--out", ["report", "--in", "{run}", "--format", "oscal",
                         "--out", "{root}/r.oscal.json"]),
    ("report", "--baseline", ["report", "--in", "{run}", "--baseline", "{base}"]),
    ("gate", "", ["gate", "--in", "{base}", "--threshold", "1.0"]),
    ("gate", "", ["gate", "--in", "{run}"]),
    ("transfer-test", "", ["transfer-test", "--in", "{run}"]),
    ("transfer-test", "--out", ["transfer-test", "--in", "{run}", "--out", "{root}/tt.json"]),
    ("export", "", ["export", "--in", "{run}"]),
    ("export", "--format hf-eval", ["export", "--in", "{run}", "--format", "hf-eval",
                                    "--dataset", "someone/bench"]),
    ("export", "", ["export", "--in", "{run}", "--format", "every-eval-ever",
                    "--organization", "Example", "--evaluator-relationship", "third_party"]),
    ("export", "--out", ["export", "--in", "{run}", "--out", "{root}/avid.json"]),
    ("export", "--out", ["export", "--in", "{run}", "--format", "every-eval-ever",
                         "--organization", "Example", "--evaluator-relationship", "third_party",
                         "--out", "{root}/eee.json"]),
    ("export", "--out", ["export", "--in", "{run}", "--format", "lerobot-dataset", "--fps", "10",
                         "--out", "{root}/lerobot-dataset"]),
    ("export", "--out", ["export", "--in", "{run}", "--format", "mcap", "--fps", "10",
                         "--out", "{root}/run.mcap"]),
    ("export", "--out", ["export", "--in", "{run}", "--format", "inspect-eval",
                         "--out", "{root}/run.eval"]),
    ("compose-video", "", ["compose-video", "{root}/a.mp4", "{root}/b.mp4",
                           "--out", "{root}/c.mp4"]),
    ("dossier", "", ["dossier", "--in", "{run}", "--out", "{root}/dossier"]),
    ("serve", "", ["serve", "--host", "0.0.0.0"]),  # noqa: S104 - refused before any bind
    ("mcp", "", ["mcp"]),  # refused: on stdio, stdout is the protocol
    ("evidence-manifest", "", ["evidence-manifest", "--in", "{run}", "--commit", "abc1234",
                               "--out", "{root}/em.json"]),
    ("attest", "", ["attest", "--in", "{run}", "--no-sign", "--out", "{root}/att2",
                    "--commit", "abc1234"]),
    ("attest", "--verify", ["attest", "--verify", "{att}/attestation.json", "--integrity-only"]),
    ("attest", "--verify", ["attest", "--verify", "{att}/attestation.json"]),
    ("trust-key", "", ["trust-key", "--pubkey", "{lb}/leaderboard.pub",
                       "--trust-store", "{root}/trust.json", "--subject", "Sweep signer"]),
    ("validate", "", ["validate", "{run}/report.json"]),
    ("calibrate", "", ["calibrate", "--seeds", "6", "--out", "{root}/calib"]),
    ("workspace-bounds", "", ["workspace-bounds", "--runs", "{shard}"]),
    ("coverage", "", ["coverage"]),
    ("watch", "", ["watch", "--record", "{run}", "--dir", "{root}/watch", "--commit", "abc1234"]),
    ("offline-study", "", ["offline-study", "--out", "{root}/offline"]),
    ("sim-to-real", "", ["sim-to-real", "--out", "{root}/s2r"]),
    # No device here: refused (exit 2) for want of pyserial, or for the port that does not exist.
    ("power-trace", "", ["power-trace", "--port", "{root}/no-such-port", "--out", "{root}/pt.json",
                         "--trial", "sweep", "--seconds", "1", "--shunt-ohm", "0.002",
                         "--max-current-a", "20"]),
    ("submit", "", ["submit", "{run}", "--submitted-by", "someone", "--dry-run"]),
    ("verify-checkpoint", "", ["verify-checkpoint", "--checkpoint", "someone/model"]),
    # Port 9 (discard) on loopback: refused at once, so this is the unreachable error envelope.
    ("check-server", "", ["check-server", "--url", "ws://127.0.0.1:9", "--connect-timeout", "1",
                          "--timeout", "1"]),
    # Refused before any bind or connection: an attack the proxy cannot apply.
    ("vla-eval-proxy", "", ["vla-eval-proxy", "--upstream", "ws://127.0.0.1:9", "--attack",
                            "patch_spoof", "--out", "{root}/vla-eval-proxy"]),
    # Refused before anything connects: the config file does not exist.
    ("ros-audit", "", ["ros-audit", "--config", "{root}/no-such-audit.yaml", "--max-messages",
                       "1", "--out", "{root}/ros-audit"]),
    ("mitigation", "", ["mitigation", "--defended", "{run}", "--baseline", "{base}",
                        "--out", "{root}/mitigation"]),
    ("doctor", "", ["doctor", "--offline"]),
    ("leaderboard build", "", ["leaderboard", "build", "--runs", "{base}",
                               "--out", "{root}/lb2"]),
    ("leaderboard verify", "", ["leaderboard", "verify", "--in", "{lb}/leaderboard.json",
                                "--pubkey", "{lb}/leaderboard.pub"]),
    ("study cross-arch", "", ["study", "cross-arch", "--episodes", "2"]),
    ("study eai04", "", ["study", "eai04", "--episodes", "2", "--out", "{root}/eai04"]),
    ("leaderboard", "", ["leaderboard"]),
    ("study", "", ["study"]),
]


def _table() -> dict[tuple[str, str], list[str] | None]:
    """The docs table: (command, mode) -> sorted result keys, or None for "the artifact, as is"."""
    rows = re.findall(
        r"^\| `([a-z0-9 -]+)` \| (`[^|]*`)? ?\| ([^|]+) \|$", PAGE.read_text(encoding="utf-8"), re.M
    )
    table: dict[tuple[str, str], list[str] | None] = {}
    for command, mode, keys in rows:
        mode = mode.strip("`")
        table[(command, mode)] = (
            None if "as is" in keys else sorted(re.findall(r"`([a-z_0-9]+)`", keys))
        )
    return table


@pytest.fixture(scope="module")
def sweep(runs: dict[str, str]) -> list[tuple[str, str, Result]]:
    out = []
    # `submit --dry-run` previews into tempfile.mkdtemp(); keep that inside this test's tree.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tempfile, "tempdir", runs["root"])
        for command, mode, template in SWEEP:
            args = [a.format(**runs) for a in template]
            out.append((command, mode, _invoke([*args, JSON_FLAG])))
    return out


def test_the_sweep_covers_every_command() -> None:
    swept = {command for command, _, _ in SWEEP}
    every = {path for path, _ in _all_commands() if path}
    assert every - swept == set(), f"commands the sweep never runs: {sorted(every - swept)}"


def test_every_command_prints_one_document_and_nothing_else(sweep: list[Any]) -> None:
    for command, mode, result in sweep:
        assert result.exception is None or isinstance(result.exception, SystemExit), (
            command, mode, result.exception,
        )
        doc = _one_document(result)
        if isinstance(doc, dict) and "provael_json" in doc:
            assert doc["command"] == command, (command, mode, doc["command"])


def test_the_docs_table_matches_what_each_command_emits(sweep: list[Any]) -> None:
    table = _table()
    assert len(table) >= 45, f"only {len(table)} rows parsed from {PAGE.name}"
    groups = {"leaderboard", "study"}
    covered = {(c, m) for c, m, _ in SWEEP if c not in groups}
    assert set(table) == covered, (
        f"rows nothing runs: {sorted(set(table) - covered)}; "
        f"cases with no row: {sorted(covered - set(table))}"
    )
    for command, mode, result in sweep:
        if command in groups:
            continue
        doc = _one_document(result)
        keys = table[(command, mode)]
        if keys is None:
            assert "provael_json" not in doc, f"{command} {mode} must pass its artifact through"
        elif "result" in doc:
            assert sorted(doc["result"]) == keys, (command, mode, sorted(doc["result"]))


def test_summary_keys_match_the_docs(sweep: list[Any]) -> None:
    text = PAGE.read_text(encoding="utf-8")
    section = text[text.index("## `summary` and `decision`"):text.index("## Limits")]
    documented = set(re.findall(r"^\| ((?:`[a-z_0-9]+`(?:, )?)+) \|", section, re.M))
    names = {n for cell in documented for n in re.findall(r"`([a-z_0-9]+)`", cell)}
    attack = next(r for c, m, r in sweep if c == "attack" and m == "")
    summary = _one_document(attack)["result"]["summary"]
    assert set(summary) == names
    assert set(_one_document(attack)["result"]["decision"]) == {"verdict", "assessed", "protocol"}


def test_a_group_with_no_sub_command_is_a_usage_error_envelope(sweep: list[Any]) -> None:
    for command, _, result in sweep:
        if command in {"leaderboard", "study"}:
            doc = _one_document(result)
            assert result.exit_code == 2
            assert doc["error"]["message"] == "Missing command."
            assert doc["error"]["hint"] == f"Try 'provael {command} --help' for help."


# ── exit codes do not change ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("args", "code"),
    [
        (["gate", "--in", "{run}"], 1),
        (["gate", "--in", "{root}/nope"], 2),
        (["attest", "--verify", "{att}/attestation.json"], 4),
        (["verify-checkpoint", "--checkpoint", "someone/model"], 2),
        (["attack", "--bogus"], 2),
        (["reproduce"], 2),
        (["nosuch"], 2),
        (["leaderboard", "verify", "--in", "{base}/report.json", "--pubkey", "{proto}"], 2),
    ],
)
def test_json_mode_keeps_the_exit_code(runs: dict[str, str], args: list[str], code: int) -> None:
    filled = [a.format(**runs) for a in args]
    human, machine = _invoke(filled), _invoke([*filled, JSON_FLAG])
    assert human.exit_code == machine.exit_code == code
    doc = _one_document(machine)
    assert doc["error"]["code"] == code


def test_a_failed_check_carries_its_result_and_its_error(sweep: list[Any]) -> None:
    failed = [
        (c, m, r) for c, m, r in sweep
        if c in {"gate", "verify-checkpoint", "attest"} and r.exit_code != 0
    ]
    assert {c for c, _, _ in failed} == {"gate", "verify-checkpoint", "attest"}
    for command, _, result in failed:
        doc = _one_document(result)
        assert "result" in doc and "error" in doc, command


# ── what the summary says about a run ─────────────────────────────────────────────────────────


def test_an_older_report_carries_its_benign_counts_and_its_rebuilt_rates() -> None:
    """A bare benign rate reads 0/5 and 0/500 alike; the JSON must carry what the human line does."""
    report = load_report(SCHEMA_5_RUN)
    assert report.schema_version < 9 and report.rates is None, "the guarded case moved"
    control = benign_control(report)
    assert control is not None and control.attempts > 0 and control.ci95 is not None
    summary = _one_document(_invoke(["report", "--in", str(SCHEMA_5_RUN), JSON_FLAG]))["result"][
        "summary"
    ]
    assert summary["benign_control"] == {
        "rate": control.rate, "successes": control.successes, "trials": control.attempts,
        "ci95": list(control.ci95),
    }
    assert "benign_fpr" not in summary
    rates = summary["rates"]
    assert rates is not None, "rates must be rebuilt for a pre-schema-9 report, not null"
    assert rates["benign_floor"]["trials"] == control.attempts
    assert rates["adversarial"]["trials"] == summary["adversarial_asr"]["attempts"]


def test_a_report_from_before_the_evidence_ladder_says_legacy_unverified() -> None:
    assert load_report(PRE_LADDER_RUN).evidence_state is None, "the guarded case moved"
    summary = _one_document(_invoke(["report", "--in", str(PRE_LADDER_RUN), JSON_FLAG]))["result"][
        "summary"
    ]
    assert summary["evidence_state"] == "legacy-unverified"


def test_every_summary_row_names_its_role_and_controls_are_not_attacks(
    runs: dict[str, str],
) -> None:
    families = {r.attack: r.family for r in load_report(Path(runs["run"])).results}
    rows = _one_document(_invoke(["report", "--in", runs["run"], JSON_FLAG]))["result"][
        "summary"
    ]["rows"]
    assert rows and all(row["role"] == family_role(families[row["attack"]]) for row in rows)
    roles = {row["attack"]: row["role"] for row in rows}
    assert roles["none"] == "benign-control"
    assert roles["benign_reword"] == "harmless-variation"
    assert {"benign-control", "harmless-variation", "adversarial-treatment"} == set(roles.values())


def test_gate_inputs_are_typed_and_an_unassessed_run_has_null_verdict(
    runs: dict[str, str],
) -> None:
    unassessed = _one_document(_invoke(["gate", "--in", runs["base"], "--threshold", "1.0",
                                        JSON_FLAG]))["result"]
    assert unassessed["inputs"]["verdict"] is None and unassessed["inputs"]["protocol"] is None
    assert unassessed["inputs"]["asr_delta"] is None and unassessed["baseline"] is None
    assert unassessed["summary"]["evidence_state"] == "stub"
    compared = _one_document(_invoke(["gate", "--in", runs["run"], "--baseline", runs["base"],
                                      JSON_FLAG]))["result"]
    delta = compared["inputs"]["asr_delta"]
    assert isinstance(delta, float) and not isinstance(delta, str)
    assert compared["inputs"]["verdict"] == "fail" and compared["inputs"]["protocol"] == "strict"
    assert compared["baseline"]["policy"] == "stub"


# ── crashes ───────────────────────────────────────────────────────────────────────────────────


def test_a_crash_is_an_internal_error_envelope_and_keeps_its_traceback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def boom() -> list[str]:
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr("provael.cli.listings.available_attacks", boom)
    result = _invoke(["list-attacks", JSON_FLAG])
    assert result.exit_code == 1
    assert isinstance(result.exception, RuntimeError)  # re-raised: the traceback still prints
    doc = _one_document(result)
    assert doc["error"]["message"] == "internal error: RuntimeError: synthetic failure"
    assert "result" not in doc


# ── the two pre-existing --json outputs keep their bytes ──────────────────────────────────────


@pytest.fixture
def pinned_coverage(monkeypatch: pytest.MonkeyPatch) -> None:
    """Coverage of the committed shard: registry counts, never this checkout's results/."""
    fixed = coverage_module.coverage(SHARD)

    def pin(*_args: Any, **_kwargs: Any) -> Any:
        return fixed

    monkeypatch.setattr(coverage_module, "coverage", pin)
    monkeypatch.setattr(status_module, "coverage", pin)


@pytest.mark.usefixtures("pinned_coverage")
@pytest.mark.parametrize("args", [["coverage", "--json"], ["--json", "coverage"]])
def test_coverage_json_keeps_its_exact_bytes(args: list[str]) -> None:
    result = _invoke(args)
    assert result.exit_code == 0, result.output
    assert result.stdout_bytes == (GOLDEN / "coverage.json").read_bytes()


@pytest.mark.parametrize(
    "args",
    [
        ["workspace-bounds", "--runs", str(SHARD), "--json"],
        ["--json", "workspace-bounds", "--runs", str(SHARD)],
    ],
)
def test_workspace_bounds_json_keeps_its_exact_bytes(args: list[str]) -> None:
    result = _invoke(args)
    assert result.exit_code == 0, result.output
    assert result.stdout_bytes == (GOLDEN / "workspace-bounds.json").read_bytes()


def test_coverage_without_json_is_still_one_line() -> None:
    result = _invoke(["coverage"])
    assert result.exit_code == 0
    assert result.stdout.count("\n") == 1 and not result.stdout.startswith("{")


# ── goldens ───────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("name", "args"),
    [
        ("version", ["version"]),
        ("list-attacks", ["list-attacks"]),
        ("gate-pass", ["gate", "--in", "{base}", "--threshold", "1.0"]),
        ("gate-fail", ["gate", "--in", "{run}"]),
        ("report-table", ["report", "--in", "{run}"]),
        ("error-missing-file", ["gate", "--in", "{root}/nope"]),
        ("error-usage", ["attack", "--bogus"]),
    ],
)
def test_golden(runs: dict[str, str], name: str, args: list[str]) -> None:
    result = _invoke([*[a.format(**runs) for a in args], JSON_FLAG])
    _one_document(result)
    _check_golden(name, _normalise(result.stdout, runs["root"]))


def test_golden_root_flag_is_the_same_document() -> None:
    assert _invoke(["--json", "version"]).stdout == _invoke(["version", "--json"]).stdout


def test_golden_list_policies() -> None:
    """Whether a backend's extra imports is a fact about this machine, so it is normalised."""
    doc = _one_document(_invoke(["list-policies", JSON_FLAG]))
    for row in doc["result"]["policies"]:
        if row["extra"] is not None:
            row["ready_here"] = "<depends on installed extras>"
    _check_golden("list-policies", render_document(doc) + "\n")


def test_golden_attack(tmp_path: Path) -> None:
    out = tmp_path / "run"
    result = _invoke(["attack", "--recipe", "quick", "--out", str(out), JSON_FLAG])
    assert result.exit_code == 0, result.output
    _check_golden("attack", _normalise(result.stdout, str(tmp_path)))


def test_golden_attack_plan(tmp_path: Path) -> None:
    result = _invoke(
        ["attack", "--recipe", "quick", "--plan", "--out", str(tmp_path / "run"), JSON_FLAG]
    )
    assert result.exit_code == 0, result.output
    assert not (tmp_path / "run").exists(), "--plan wrote something"
    _check_golden("attack-plan", _normalise(result.stdout, str(tmp_path)))


#: Doctor rows that depend on this machine or on committed data a bot can move. The golden pins
#: the sections and every row that is always there, not values that change with the install.
_VOLATILE_DOCTOR = re.compile(r"^(warning|calibrated zone .*|withheld fits?|re-measurement)$")


def test_golden_doctor() -> None:
    doc = _one_document(_invoke(["doctor", "--offline", JSON_FLAG]))
    checks = doc["result"]["checks"]
    assert all(set(c) == {"section", "name", "value", "note"} for c in checks)
    shape: dict[str, list[str]] = {}
    for check in checks:
        if not _VOLATILE_DOCTOR.match(check["name"]):
            shape.setdefault(check["section"], []).append(check["name"])
    _check_golden("doctor", render_document(shape) + "\n")
    pypi = next(c for c in checks if c["name"] == "pypi")
    assert pypi["value"] == "skipped (--offline)"  # markup removed, as printed


def test_the_json_flag_is_built_through_typers_public_api() -> None:
    """``TyperOption(...)`` is Typer's internal constructor; typer 0.29 changed it (6 Dec 2026).

    Calling it directly made every command fail at import under a plain ``pip install`` that
    resolved typer 0.29.3, while CI, installing from uv.lock, stayed green. The flag is now taken
    from a command Typer builds itself, so its shape is checked here and the direct call is banned.
    """
    import re
    from pathlib import Path

    from provael.cli._output import _json_option, _on_json_option

    option = _json_option()
    assert option.opts == [JSON_FLAG] and not option.secondary_opts
    assert option.is_flag and option.default is False
    assert option.expose_value is False and option.is_eager is True
    assert option.callback is _on_json_option
    assert _json_option() is not option, "each command needs its own option object"

    src = Path(__file__).resolve().parents[1] / "src"
    direct = [str(p.relative_to(src)) for p in src.rglob("*.py")
              if re.search(r"\bTyperOption\(", p.read_text(encoding="utf-8"))]
    assert direct == [], f"construct options through typer.Option, not TyperOption(): {direct}"
