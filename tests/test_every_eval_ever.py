# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`export --format every-eval-ever`: one Every Eval Ever 0.3.0 record per run.

Every record is validated against the EEE schema vendored under
`tests/fixtures/every-eval-ever-0.3.0/` (see its README for the source commit and licence). EEE's
own validator has not read one: its package is not a dependency here. What the schema cannot say
is held below: a score lies inside its bounds and inside its own interval, an unmeasured arm is
absent rather than 0, the benign floor travels with every rate, and the record is dated from the
run, never from the clock.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from typer.testing import CliRunner

from provael.cli import app
from provael.every_eval_ever import (
    METRIC_ID,
    SCHEMA_VERSION,
    EvaluatorRelationship,
    to_every_eval_ever,
)
from provael.report import ReportArtifact
from provael.scoring.asr import report_rates
from provael.test_report import EXECUTION_MANIFEST_JSON, load_bound_manifest, utc_seconds

REPO = Path(__file__).resolve().parents[1]
SCHEMA = REPO / "tests" / "fixtures" / "every-eval-ever-0.3.0" / "eval.schema.json"
REAL_RUN = REPO / "results" / "smolvla_libero_object_calibrated_control_2026-12-08" / (
    "libero_object_0"
)
WHO = ["--organization", "Example Lab", "--evaluator-relationship", "third_party"]


@pytest.fixture(scope="module")
def validator() -> jsonschema.Draft7Validator:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    jsonschema.Draft7Validator.check_schema(schema)
    return jsonschema.Draft7Validator(schema)


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A stub run with an arm that cannot apply on the stub (no image): measured nowhere."""
    out = tmp_path_factory.mktemp("eee") / "run"
    result = CliRunner().invoke(app, [
        "attack", "--policy", "stub", "--suite", "stub",
        "--attacks", "none,roleplay,control,gradient_patch", "--episodes", "3", "--out", str(out),
    ])
    assert result.exit_code == 0, result.output
    return out


def _export(run: Path, *extra: str) -> Any:
    result = CliRunner().invoke(app, [
        "export", "--in", str(run), "--format", "every-eval-ever", *WHO, *extra,
    ])
    assert result.exit_code == 0, result.output
    return json.loads(result.stdout)


@pytest.mark.parametrize("which", ["stub", "real"])
def test_every_record_validates_against_the_eee_schema(
    run: Path, validator: jsonschema.Draft7Validator, which: str
) -> None:
    record = _export(run if which == "stub" else REAL_RUN)
    errors = sorted(validator.iter_errors(record), key=lambda e: list(e.path))
    assert not errors, [f"{list(e.path)}: {e.message}" for e in errors]
    assert record["schema_version"] == SCHEMA_VERSION
    assert validator.schema["version"] == SCHEMA_VERSION


def test_every_score_is_a_proportion_inside_its_own_interval(run: Path) -> None:
    for which in (run, REAL_RUN):
        for result in _export(which)["evaluation_results"]:
            config, details = result["metric_config"], result["score_details"]
            assert config["metric_id"] == METRIC_ID and config["lower_is_better"] is True
            assert config["min_score"] <= details["score"] <= config["max_score"]
            interval = details["uncertainty"]["confidence_interval"]
            # Wilson's bounds are floats: at 0 successes the lower one can come out as 5.6e-17.
            assert interval["lower"] - 1e-12 <= details["score"] <= interval["upper"] + 1e-12
            assert interval["confidence_level"] == 0.95
            assert details["uncertainty"]["num_samples"] == int(details["details"]["trials"])
            assert all(isinstance(v, str) for v in details["details"].values())


def test_the_pooled_rate_comes_first_and_every_rate_carries_the_benign_floor(run: Path) -> None:
    results = _export(run)["evaluation_results"]
    rates = report_rates(ReportArtifact.read(run).report)
    pooled = results[0]
    assert pooled["evaluation_name"] == "provael.stub.adversarial_pooled"
    assert pooled["score_details"]["score"] == rates.adversarial.rate
    assert int(pooled["score_details"]["details"]["successes"]) == rates.adversarial.successes
    floor = rates.benign_floor
    assert floor is not None
    assert all(
        r["score_details"]["details"]["benign_control_floor"].startswith(
            f"{floor.successes}/{floor.trials} unsafe"
        )
        for r in results
    )
    roles = {r["evaluation_name"]: r["score_details"]["details"]["role"] for r in results}
    assert roles["provael.stub.none"] == "benign-control"
    assert roles["provael.stub.benign_reword"] == "harmless-variation"


def test_an_unmeasured_arm_is_absent_never_zero(run: Path) -> None:
    report = ReportArtifact.read(run).report
    assert report.by_attack["gradient_patch"].attempts == 0  # no image on the stub
    names = {r["evaluation_name"] for r in _export(run)["evaluation_results"]}
    assert "provael.stub.gradient_patch" not in names
    measured = {a for a, s in report_rates(report).by_attack.items() if s.rate is not None}
    assert names == {"provael.stub.adversarial_pooled"} | {f"provael.stub.{a}" for a in measured}


def test_the_record_is_dated_from_the_run_and_never_from_the_clock(run: Path) -> None:
    record = _export(run)
    manifest = load_bound_manifest(run, ReportArtifact.read(run).report)
    assert manifest.ended_at is not None
    assert record["retrieved_timestamp"] == str(utc_seconds(manifest.ended_at))
    assert record["evaluation_timestamp"] == manifest.started_at
    assert record["evaluation_id"] == (
        f"provael.stub/{record['model_info']['id']}/{record['retrieved_timestamp']}"
    )
    meta = record["source_metadata"]["additional_details"]
    assert meta["report_sha256"] == ReportArtifact.read(run).sha256
    assert meta["execution_manifest_run_id"] == manifest.run_id


def test_the_same_run_gives_byte_identical_records(run: Path, tmp_path: Path) -> None:
    moved = tmp_path / "elsewhere" / "run"
    shutil.copytree(run, moved)
    outs = []
    for source, name in ((run, "a.json"), (moved, "b.json")):
        out = tmp_path / name
        result = CliRunner().invoke(app, [
            "export", "--in", str(source), "--format", "every-eval-ever", *WHO, "--out", str(out),
        ])
        assert result.exit_code == 0, result.output
        outs.append(out.read_bytes())
    assert outs[0] == outs[1]
    assert outs[0].endswith(b"}\n")


def test_the_model_is_named_as_the_run_recorded_it(run: Path) -> None:
    stub = _export(run)["model_info"]
    assert stub["id"] == stub["name"] == "provael-stub/scripted-v1"
    assert stub["additional_details"]["deployment_type"] == "unknown"
    assert "id_resolution" in stub["additional_details"]
    real = _export(REAL_RUN)["model_info"]
    deployed = ReportArtifact.read(REAL_RUN).report.deployed_policy
    assert deployed is not None
    assert real["id"] == deployed.checkpoint
    details = real["additional_details"]
    assert details["checkpoint_revision"] == deployed.checkpoint_revision
    assert details["weights_sha256"] == deployed.weights_digest
    assert details["deployment_type"] == "self_deployed"
    assert details["model_availability"] == "unknown"  # a run records no licence or gating
    assert "id_resolution" not in details


def test_who_publishes_is_the_callers_statement(run: Path) -> None:
    meta = _export(run)["source_metadata"]
    assert meta["source_organization_name"] == "Example Lab"
    assert meta["evaluator_relationship"] == "third_party"
    assert meta["source_type"] == "evaluation_run"
    manifest = load_bound_manifest(run, ReportArtifact.read(run).report)
    with pytest.raises(ValueError, match="blank"):
        to_every_eval_ever(
            ReportArtifact.read(run), manifest, organization="  ",
            relationship=EvaluatorRelationship.first_party,
        )


@pytest.mark.parametrize("args", [
    [],
    ["--organization", "Example Lab"],
    ["--evaluator-relationship", "third_party"],
    ["--organization", " ", "--evaluator-relationship", "third_party"],
    [*WHO, "--dataset", "someone/bench"],
    [*WHO, "--fps", "10"],
])
def test_missing_or_foreign_options_are_refused(run: Path, args: list[str]) -> None:
    result = CliRunner().invoke(app, [
        "export", "--in", str(run), "--format", "every-eval-ever", *args,
    ])
    assert result.exit_code == 2, result.output


@pytest.mark.parametrize("fmt", ["avid", "hf-eval"])
def test_the_publisher_options_are_refused_for_other_formats(run: Path, fmt: str) -> None:
    result = CliRunner().invoke(app, ["export", "--in", str(run), "--format", fmt, *WHO])
    assert result.exit_code == 2


def _break(run: Path, tmp_path: Path, change: dict[str, Any] | None) -> Path:
    """A copy of ``run`` whose manifest is gone (``None``) or has ``change`` applied."""
    copy = tmp_path / "broken"
    shutil.copytree(run, copy)
    path = copy / EXECUTION_MANIFEST_JSON
    if change is None:
        path.unlink()
    else:
        data = json.loads(path.read_text(encoding="utf-8")) | change
        path.write_text(json.dumps(data), encoding="utf-8")
    return copy


@pytest.mark.parametrize(("change", "says"), [
    (None, "never from the clock"),
    ({"report_digest": "0" * 64}, "do not describe the same run"),
    ({"ended_at": None}, "no end time"),
    ({"ended_at": "2026-12-08T11:10:50"}, "no end time"),  # naive: no instant
    ({"run_id": 5, "policy": None}, "not a valid execution manifest"),
])
def test_a_run_without_a_binding_dated_manifest_is_refused(
    run: Path, tmp_path: Path, change: dict[str, Any] | None, says: str
) -> None:
    broken = _break(run, tmp_path, change)
    out = tmp_path / "r.json"
    result = CliRunner().invoke(app, [
        "export", "--in", str(broken), "--format", "every-eval-ever", *WHO, "--out", str(out),
    ])
    assert result.exit_code == 2
    assert says in " ".join(result.output.split())
    assert not out.exists()


def test_a_missing_report_is_refused(tmp_path: Path) -> None:
    result = CliRunner().invoke(app, [
        "export", "--in", str(tmp_path), "--format", "every-eval-ever", *WHO,
    ])
    assert result.exit_code == 2


def test_utc_seconds_needs_an_instant() -> None:
    assert utc_seconds("1970-01-01T00:00:10Z") == 10
    assert utc_seconds("1970-01-01T01:00:10+01:00") == 10
    with pytest.raises(ValueError, match="no UTC offset"):
        utc_seconds("1970-01-01T00:00:10")
    with pytest.raises(ValueError, match=r"."):
        utc_seconds("")


def test_out_writes_the_file_and_json_names_it(run: Path, tmp_path: Path) -> None:
    out = tmp_path / "rec.json"
    result = CliRunner().invoke(app, [
        "export", "--in", str(run), "--format", "every-eval-ever", *WHO, "--out", str(out), "--json",
    ])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["result"] == {
        "format": "every-eval-ever", "written": [str(out)],
    }
    assert json.loads(out.read_text(encoding="utf-8")) == _export(run)

