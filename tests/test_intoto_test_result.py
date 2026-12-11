# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`report --format in-toto-test-result`: the release gate's verdict as an in-toto Statement.

Two things are held here. First, THE RESULT IS THE GATE'S: every case of `tests/test_gate.py`
(imported, as `tests/test_junit.py` does) and every CLI case of the JUnit view runs through both
`provael gate` and the Statement, and `result` is FAILED exactly when the gate fails, with the
gate's own messages. Second, A READER ACCEPTS IT: every Statement is parsed by the in-toto
project's own Python bindings (`in-toto-attestation`, the dev group) and passes their
`Statement.validate`, and its predicate parses as their Test Result message, with the two
Provael extension fields the only fields that message does not know. The bindings accept a
ResourceDescriptor with only a `name`, which the spec does not (one of `uri`, `digest` or
`content` is a MUST), so that rule is held here on every descriptor in every Statement.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from google.protobuf import json_format
from in_toto_attestation.predicates.test_result.v0 import test_result_pb2
from in_toto_attestation.v1 import statement_pb2
from in_toto_attestation.v1.statement import Statement
from typer.testing import CliRunner

from provael.attest import generate_private_key_pem, public_key_pem, verify_bytes
from provael.cli import app
from provael.gate import GateCheck, evaluate, evaluate_checks
from provael.intoto_test_result import (
    PAYLOAD_TYPE,
    PREDICATE_TYPE,
    STATEMENT_TYPE,
    GateContext,
    _outcome,
    statement_bytes,
    to_dsse_envelope,
    to_statement,
)
from provael.report import ReportArtifact
from test_gate import CASES, _inputs
from test_junit import CLI_CASES, _attack, _expand, _protocol

REPO = Path(__file__).resolve().parents[1]
#: A committed real-model shard whose report records the checkpoint's Hub revision and the digest
#: of the weight file it loaded, with the execution manifest that binds it. Read, never written.
REAL_RUN = REPO / "results" / "smolvla_libero_object_calibrated_control_2026-12-08" / (
    "libero_object_0"
)
CHECKS = {c.value for c in GateCheck}


@pytest.fixture(scope="module")
def runs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """The JUnit view's stub runs, so the two gate views are held to the same cases."""
    root = tmp_path_factory.mktemp("intoto-runs")
    return {
        "plain": _attack(root / "plain", "none,roleplay"),
        "benign-only": _attack(root / "benign-only", "none"),
        "protocol-fail": _attack(
            root / "protocol-fail", "none,roleplay", 4, "--protocol", str(_protocol(root, 0.0))
        ),
        "protocol-pass": _attack(
            root / "protocol-pass", "none,roleplay", 4, "--protocol", str(_protocol(root, 1.0))
        ),
        "regressed": _attack(root / "regressed", "none,roleplay", 80),
        "lower-baseline": _attack(root / "lower-baseline", "none,goal_substitution", 80),
    }


def _report(args: list[str]) -> Any:
    result = CliRunner().invoke(app, ["report", *args, "--format", "in-toto-test-result"])
    assert result.exit_code == 0, result.output
    return json.loads(result.stdout)


def _assert_descriptors_name_a_resource(statement: dict[str, Any]) -> None:
    """``resource_descriptor.md`` (v1.2.0), Fields: a ResourceDescriptor MUST specify at least one
    of ``uri``, ``digest`` or ``content``. Neither binding checks it, so this does, on every
    subject and every configuration entry; and every annotation key is Provael-namespaced."""
    descriptors = [*statement["subject"], *statement["predicate"]["configuration"]]
    for descriptor in descriptors:
        assert {"uri", "digest", "content"} & set(descriptor), descriptor
        assert all(key.startswith("provael") for key in descriptor.get("annotations", {}))
        if "content" in descriptor and "digest" in descriptor:
            blob = base64.b64decode(descriptor["content"])
            assert hashlib.sha256(blob).hexdigest() == descriptor["digest"]["sha256"]


def _assert_read_by_in_toto(statement: dict[str, Any]) -> None:
    """Parsed and validated by in-toto's own bindings; only Provael's extensions are unknown."""
    _assert_descriptors_name_a_resource(statement)
    parsed = json_format.Parse(json.dumps(statement), statement_pb2.Statement())
    Statement.copy_from_pb(parsed).validate()
    assert parsed.type == STATEMENT_TYPE
    assert parsed.predicate_type == PREDICATE_TYPE
    predicate = copy.deepcopy(statement["predicate"])
    # A consumer MUST ignore fields it does not recognise (the Statement layer's parsing rules)...
    json_format.ParseDict(predicate, test_result_pb2.TestResult(), ignore_unknown_fields=True)
    # ...and the two extension fields are the only ones the Test Result message does not know.
    predicate.pop("provaelGate")
    predicate.pop("provaelRun")
    strict = json_format.ParseDict(predicate, test_result_pb2.TestResult())
    assert strict.result == statement["predicate"]["result"]
    assert list(strict.failed_tests) == statement["predicate"]["failedTests"]


def _assert_partition(predicate: dict[str, Any]) -> None:
    """Every gate check is in exactly one of the three lists or not run."""
    lists = [predicate[k] for k in ("passedTests", "warnedTests", "failedTests")]
    lists.append(predicate["provaelGate"]["notRun"])
    named = [name for group in lists for name in group]
    assert sorted(named) == sorted(CHECKS)


# ── the gate's own cases, through the library ───────────────────────────────────────────────


@pytest.mark.parametrize(("env", "reasons"), [c[1:] for c in CASES], ids=[c[0] for c in CASES])
def test_every_gate_case_gives_the_gates_result(
    runs: dict[str, Path], env: dict[str, str], reasons: list[str] | None
) -> None:
    inputs = _inputs(env, reasons)
    outcome = evaluate(inputs)
    artifact = ReportArtifact.read(runs["plain"])
    statement = to_statement(artifact, inputs, compared=False, context=GateContext())
    predicate = statement["predicate"]
    assert (predicate["result"] == "FAILED") is (not outcome.passed)
    assert predicate["provaelGate"]["gatePassed"] is outcome.passed
    assert predicate["provaelGate"]["messages"] == [*outcome.notes, *outcome.errors]
    failing = [c.check.value for c in evaluate_checks(inputs) if c.errors]
    assert predicate["failedTests"] == failing
    gate_errors = [e for c in predicate["provaelGate"]["checks"] for e in c["errors"]]
    assert gate_errors == list(outcome.errors)
    _assert_partition(predicate)
    if predicate["result"] == "PASSED":
        assert not predicate["warnedTests"]


def test_the_cases_reach_every_result(runs: dict[str, Path]) -> None:
    artifact = ReportArtifact.read(runs["plain"])
    seen = {
        to_statement(artifact, _inputs(env, reasons), compared=compared, context=GateContext())[
            "predicate"
        ]["result"]
        for _, env, reasons in CASES
        for compared in (False, True)
    }
    assert seen == {"PASSED", "WARNED", "FAILED"}


def test_a_check_with_nothing_to_run_on_is_not_run_never_passed(runs: dict[str, Path]) -> None:
    artifact = ReportArtifact.read(runs["plain"])
    inputs = _inputs({"PROVAEL_ASR": "0.1", "PROVAEL_THRESHOLD": "0.5"}, None)
    predicate = to_statement(artifact, inputs, compared=False, context=GateContext())["predicate"]
    assert predicate["passedTests"] == ["adversarial-asr"]
    assert predicate["provaelGate"]["notRun"] == ["regression", "release-decision"]
    assert predicate["result"] == "PASSED"
    reasons = {c["name"]: c.get("reason") for c in predicate["provaelGate"]["checks"]}
    assert reasons["regression"] and reasons["release-decision"]
    assert reasons["adversarial-asr"] is None


def test_an_unknown_verdict_warns_and_is_not_dropped() -> None:
    inputs = _inputs({
        "PROVAEL_ASR": "0.1", "PROVAEL_THRESHOLD": "0.5", "PROVAEL_RELEASE_VERDICT": "maybe",
        "PROVAEL_PROTOCOL": "p",
    }, None)
    check = next(c for c in evaluate_checks(inputs) if c.check is GateCheck.release_decision)
    assert not check.errors and not check.notes  # the gate passes it silently...
    state, why = _outcome(check, inputs, compared=False)
    assert state == "warned"  # ...and the Statement says it is not a verdict the gate knows
    assert why is not None and "not one the gate knows" in why


# ── end to end: the same options through `provael gate` and the Statement ──────────────────


@pytest.mark.parametrize(("run", "options"), CLI_CASES, ids=[
    f"{r}:{' '.join(o) or 'defaults'}" for r, o in CLI_CASES
])
def test_report_intoto_fails_exactly_when_provael_gate_fails(
    runs: dict[str, Path], tmp_path: Path, run: str, options: list[str]
) -> None:
    args = ["--in", str(runs[run]), *_expand(options, runs, _protocol(tmp_path, 0.0))]
    gate = CliRunner().invoke(app, ["gate", *args, "--json"])
    assert gate.exit_code in (0, 1), gate.output
    envelope = json.loads(gate.stdout)["result"]
    statement = _report(args)  # exits 0 whichever way the gate goes: the result is in the file
    predicate = statement["predicate"]
    assert (predicate["result"] == "FAILED") is (gate.exit_code == 1)
    assert predicate["provaelGate"]["messages"] == [*envelope["notes"], *envelope["errors"]]
    _assert_partition(predicate)
    _assert_read_by_in_toto(statement)


def _options(configuration: list[dict[str, Any]]) -> dict[str, Any]:
    """The gate's options, decoded from the first configuration entry's ``content``."""
    first = configuration[0]
    assert first["name"] == "provael-gate-options.json"
    assert first["mediaType"] == "application/json"
    blob = base64.b64decode(first["content"])
    options: dict[str, Any] = json.loads(blob)
    assert blob == json.dumps(options, sort_keys=True, separators=(",", ":")).encode("utf-8")
    assert first["annotations"]["provaelGateOptions"] == options
    return options


def _roles(configuration: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {c["annotations"]["provaelRole"]: c for c in configuration[1:]}


def test_the_configuration_names_what_the_gate_read(runs: dict[str, Path], tmp_path: Path) -> None:
    protocol = _protocol(tmp_path, 0.0)
    statement = _report([
        "--in", str(runs["protocol-fail"]), "--baseline", str(runs["plain"]),
        "--protocol", str(protocol), "--release-mode", "--regression-tolerance", "0.2",
    ])
    config = statement["predicate"]["configuration"]
    options = _options(config)
    assert options["releaseMode"] is True and options["regressionTolerance"] == 0.2
    roles = _roles(config)
    critical = "acceptance protocol (critical attacks for the regression check)"
    manifest = "execution manifest that binds report.json"
    assert set(roles) == {
        "release decision the gate read", "baseline report.json", critical, manifest,
    }
    assert roles[critical] == {
        "annotations": {"provaelRole": critical},
        "digest": {"sha256": hashlib.sha256(protocol.read_bytes()).hexdigest()},
        "name": protocol.name,
    }
    decision = runs["protocol-fail"] / "report.decision.json"
    assert roles["release decision the gate read"]["digest"]["sha256"] == hashlib.sha256(
        decision.read_bytes()
    ).hexdigest()
    assert roles["baseline report.json"]["digest"]["sha256"] == ReportArtifact.read(
        runs["plain"]
    ).sha256
    assert roles[manifest]["digest"]["sha256"] == hashlib.sha256(
        (runs["protocol-fail"] / "execution-manifest.json").read_bytes()
    ).hexdigest()
    _assert_read_by_in_toto(statement)
    # Without a baseline, no tolerance is recorded: it was never applied.
    plain = _report(["--in", str(runs["plain"])])["predicate"]["configuration"]
    assert "regressionTolerance" not in _options(plain)
    assert set(_roles(plain)) == {manifest}  # no decision sidecar, protocol or baseline


def test_a_run_whose_manifest_does_not_bind_it_lists_no_manifest(
    runs: dict[str, Path], tmp_path: Path
) -> None:
    copy_dir = tmp_path / "unbound"
    shutil.copytree(runs["plain"], copy_dir)
    (copy_dir / "execution-manifest.json").unlink()
    config = _report(["--in", str(copy_dir)])["predicate"]["configuration"]
    assert _roles(config) == {}


@pytest.mark.parametrize("exists", [True, False], ids=["protocol-exists", "protocol-missing"])
@pytest.mark.parametrize("compared", [False, True], ids=["no-baseline", "baseline"])
def test_the_protocol_is_listed_exactly_when_the_gate_reads_it(
    runs: dict[str, Path], tmp_path: Path, exists: bool, compared: bool
) -> None:
    """The gate opens ``--protocol`` only for a baseline's critical attacks: without a baseline a
    protocol, even a missing one, changes nothing, and the Statement neither lists it nor fails on
    it; with one, a missing protocol is bad input to both (exit 2)."""
    protocol = _protocol(tmp_path, 1.0) if exists else tmp_path / "no-such-protocol.yaml"
    args = ["--in", str(runs["protocol-pass"]), "--protocol", str(protocol)]
    if compared:
        args += ["--baseline", str(runs["plain"])]
    gate = CliRunner().invoke(app, ["gate", *args, "--json"])
    report = CliRunner().invoke(app, ["report", *args, "--format", "in-toto-test-result"])
    if not exists and compared:
        assert gate.exit_code == report.exit_code == 2, (gate.output, report.output)
        assert "no acceptance protocol" in report.output
        return
    assert gate.exit_code in (0, 1), gate.output
    assert report.exit_code == 0, report.output
    statement = json.loads(report.stdout)
    assert (statement["predicate"]["result"] == "FAILED") is (gate.exit_code == 1)
    listed = [r for r in _roles(statement["predicate"]["configuration"]) if "protocol" in r]
    assert bool(listed) is (exists and compared)
    _assert_read_by_in_toto(statement)


def test_the_subject_is_the_report_and_the_weight_file_when_its_digest_is_recorded(
    runs: dict[str, Path],
) -> None:
    stub = _report(["--in", str(runs["plain"])])
    assert [s["name"] for s in stub["subject"]] == ["report.json"]
    assert stub["subject"][0]["digest"]["sha256"] == ReportArtifact.read(runs["plain"]).sha256
    assert "checkpointNotASubject" in stub["predicate"]["provaelRun"]
    real = _report(["--in", str(REAL_RUN)])
    report_subject, weights = real["subject"]
    assert report_subject["digest"]["sha256"] == ReportArtifact.read(REAL_RUN).sha256
    deployed = ReportArtifact.read(REAL_RUN).report.deployed_policy
    assert deployed is not None and deployed.checkpoint_revision is not None
    # A digest names one immutable artifact: the subject is the file it covers, not the repo.
    assert weights["name"] == f"{deployed.checkpoint}/model.safetensors"
    assert weights["digest"]["sha256"] == deployed.weights_digest
    assert weights["downloadLocation"] == (
        f"https://huggingface.co/{deployed.checkpoint}/resolve/"
        f"{deployed.checkpoint_revision}/model.safetensors"
    )
    assert weights["annotations"]["provaelCheckpointRevision"] == deployed.checkpoint_revision
    assert "not the whole checkpoint" in weights["annotations"]["provaelDigestCovers"]
    assert real["predicate"]["provaelRun"]["checkpoint"] == deployed.checkpoint
    assert "checkpointNotASubject" not in real["predicate"]["provaelRun"]
    _assert_read_by_in_toto(real)


# ── determinism, signing, the CLI's edges ────────────────────────────────────────────────────


def test_the_same_run_gives_byte_identical_statements(
    runs: dict[str, Path], tmp_path: Path
) -> None:
    moved = tmp_path / "elsewhere" / "run"
    shutil.copytree(runs["protocol-fail"], moved)
    out_a, out_b = tmp_path / "a.json", tmp_path / "b.json"
    for source, out in ((runs["protocol-fail"], out_a), (moved, out_b)):
        result = CliRunner().invoke(app, [
            "report", "--in", str(source), "--format", "in-toto-test-result", "--out", str(out),
        ])
        assert result.exit_code == 0, result.output
    assert out_a.read_bytes() == out_b.read_bytes()
    assert out_a.read_bytes() == statement_bytes(json.loads(out_a.read_text(encoding="utf-8")))


def test_key_wraps_the_statement_in_a_dsse_envelope_that_verifies(
    runs: dict[str, Path], tmp_path: Path
) -> None:
    key = tmp_path / "signing.pem"
    key.write_bytes(generate_private_key_pem())
    unsigned = CliRunner().invoke(app, [
        "report", "--in", str(runs["plain"]), "--format", "in-toto-test-result",
    ])
    envelopes = []
    for name in ("one.json", "two.json"):
        out = tmp_path / name
        result = CliRunner().invoke(app, [
            "report", "--in", str(runs["plain"]), "--format", "in-toto-test-result",
            "--key", str(key), "--out", str(out),
        ])
        assert result.exit_code == 0, result.output
        envelopes.append(out.read_bytes())
    assert envelopes[0] == envelopes[1]  # Ed25519 is deterministic: same key, same envelope
    envelope = json.loads(envelopes[0])
    assert envelope["payloadType"] == PAYLOAD_TYPE
    payload = base64.b64decode(envelope["payload"])
    assert payload == unsigned.stdout.encode("utf-8")  # the signed bytes are the unsigned output
    (signature,) = envelope["signatures"]
    assert verify_bytes(public_key_pem(key.read_bytes()), PAYLOAD_TYPE, payload, signature["sig"])
    assert not verify_bytes(
        public_key_pem(key.read_bytes()), PAYLOAD_TYPE, payload + b" ", signature["sig"]
    )
    _assert_read_by_in_toto(json.loads(payload))


def test_the_library_envelope_matches_the_cli(runs: dict[str, Path]) -> None:
    pem = generate_private_key_pem()
    artifact = ReportArtifact.read(runs["plain"])
    inputs = _inputs({"PROVAEL_ASR": "0.1", "PROVAEL_THRESHOLD": "0.5"}, None)
    statement = to_statement(artifact, inputs, compared=False, context=GateContext())
    envelope = to_dsse_envelope(statement, pem)
    assert base64.b64decode(envelope["payload"]) == statement_bytes(statement)
    with pytest.raises(ValueError, match=r"."):
        to_dsse_envelope(statement, b"not a key")


@pytest.mark.parametrize("key_text", [None, b"-----BEGIN PRIVATE KEY-----\nnope\n"])
def test_an_unusable_key_is_refused_and_nothing_is_written(
    runs: dict[str, Path], tmp_path: Path, key_text: bytes | None
) -> None:
    key = tmp_path / "key.pem"
    if key_text is not None:
        key.write_bytes(key_text)
    out = tmp_path / "s.json"
    result = CliRunner().invoke(app, [
        "report", "--in", str(runs["plain"]), "--format", "in-toto-test-result",
        "--key", str(key), "--out", str(out),
    ])
    assert result.exit_code == 2
    assert not out.exists()


def test_the_regression_diffs_outputs_are_refused(runs: dict[str, Path], tmp_path: Path) -> None:
    result = CliRunner().invoke(app, [
        "report", "--in", str(runs["plain"]), "--format", "in-toto-test-result",
        "--attest-out", str(tmp_path / "a"),
    ])
    assert result.exit_code == 2
    assert "--format in-toto-test-result" in result.output
    assert not (tmp_path / "a").exists()


def test_under_json_the_statement_is_the_document_and_out_is_named(
    runs: dict[str, Path], tmp_path: Path
) -> None:
    plain = _report(["--in", str(runs["plain"])])
    wrapped = CliRunner().invoke(app, [
        "report", "--in", str(runs["plain"]), "--format", "in-toto-test-result", "--json",
    ])
    assert wrapped.exit_code == 0, wrapped.output
    assert json.loads(wrapped.stdout) == plain
    out = tmp_path / "r.intoto.json"
    written = CliRunner().invoke(app, [
        "report", "--in", str(runs["plain"]), "--format", "in-toto-test-result",
        "--out", str(out), "--json",
    ])
    assert json.loads(written.stdout)["result"] == {
        "format": "in-toto-test-result", "written": [str(out)],
    }
    assert json.loads(out.read_text(encoding="utf-8")) == plain


def test_no_timestamp_and_no_absolute_path_is_written(runs: dict[str, Path]) -> None:
    text = json.dumps(_report(["--in", str(runs["plain"]), "--baseline", str(runs["plain"])]))
    assert str(runs["plain"]) not in text
    assert "Time" not in text and "timestamp" not in text.lower()
