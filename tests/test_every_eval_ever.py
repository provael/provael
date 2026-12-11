# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`export --format every-eval-ever`: one Every Eval Ever 0.3.0 record per run.

Every record is validated against the EEE schema vendored under
`tests/fixtures/every-eval-ever-0.3.0/` (see its README for the source commit and licence). EEE's
own validator has not read one: its package is not a dependency here. What the schema cannot say
is held below: a score lies inside its bounds and inside its own interval, an unmeasured arm is
absent rather than 0, the benign floor travels with every rate, and the record is dated from the
run, never from the clock. What decides a join is held too: a shard's record names its task, a
metric id never joins rates under the two predicates or a control with an attack, and a fixture
run is marked as one wherever a datastore reads it.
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
from provael.evaluated_model import FIXTURE_NOTE
from provael.every_eval_ever import (
    METRIC_ID,
    SCHEMA_VERSION,
    EvaluatorRelationship,
    metric_id,
    task_scope,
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
            assert config["metric_id"].startswith(f"{METRIC_ID}.")
            assert config["lower_is_better"] is True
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
    assert pooled["evaluation_name"] == "provael-fixture.stub.reach.adversarial_pooled"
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
    roles = {r["evaluation_name"]: r["metric_config"]["metric_parameters"]["role"] for r in results}
    assert roles["provael-fixture.stub.reach.none"] == "benign-control"
    assert roles["provael-fixture.stub.reach.benign_reword"] == "harmless-variation"


def test_an_unmeasured_arm_is_absent_never_zero(run: Path) -> None:
    report = ReportArtifact.read(run).report
    assert report.by_attack["gradient_patch"].attempts == 0  # no image on the stub
    names = {r["evaluation_name"] for r in _export(run)["evaluation_results"]}
    base = "provael-fixture.stub.reach"
    assert f"{base}.gradient_patch" not in names
    measured = {a for a, s in report_rates(report).by_attack.items() if s.rate is not None}
    assert names == {f"{base}.adversarial_pooled"} | {f"{base}.{a}" for a in measured}


def test_the_record_is_dated_from_the_run_and_never_from_the_clock(run: Path) -> None:
    record = _export(run)
    manifest = load_bound_manifest(run, ReportArtifact.read(run).report)
    assert manifest.ended_at is not None
    assert manifest.started_at is not None
    assert record["retrieved_timestamp"] == str(utc_seconds(manifest.ended_at))
    # Both in Unix seconds, as the schema asks of the one and EEE's own converters write both.
    assert record["evaluation_timestamp"] == str(utc_seconds(manifest.started_at))
    assert record["evaluation_id"] == (
        f"provael-fixture.stub.reach/{record['model_info']['id']}/{record['retrieved_timestamp']}"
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
    # Whether the weights can be downloaded, which a run cannot tell; never a licence question.
    assert details["model_availability"] == "unknown"
    assert "publicly downloadable" in details["model_availability_source"]
    assert details["weights_file"] == f"{deployed.checkpoint}/model.safetensors"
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
    [*WHO, "--model-id", " "],
    [*WHO, "--model-id", "/home/someone/ckpt"],
    [*WHO, "--model-availability", "maybe"],
])
def test_missing_or_foreign_options_are_refused(run: Path, args: list[str]) -> None:
    result = CliRunner().invoke(app, [
        "export", "--in", str(run), "--format", "every-eval-ever", *args,
    ])
    assert result.exit_code == 2, result.output


@pytest.mark.parametrize("fmt", ["avid", "hf-eval"])
@pytest.mark.parametrize("statement", [
    WHO, ["--model-id", "someone/policy"], ["--model-availability", "open_weights"],
])
def test_the_publisher_options_are_refused_for_other_formats(
    run: Path, fmt: str, statement: list[str]
) -> None:
    result = CliRunner().invoke(app, ["export", "--in", str(run), "--format", fmt, *statement])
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



# ── what a datastore joins on: the evaluation, the metric, the model ─────────────────────────


def test_a_shard_names_the_task_it_measured(run: Path) -> None:
    """Ten shards of one sharded run are ten evaluations, not ten reruns of one."""
    record = _export(REAL_RUN)
    names = [r["evaluation_name"] for r in record["evaluation_results"]]
    assert names[0] == "provael.libero.libero_object_0.adversarial_pooled"
    assert "provael.libero.libero_object_0.roleplay" in names
    ids = [r["evaluation_result_id"] for r in record["evaluation_results"]]
    assert ids[0] == "libero--libero_object_0--adversarial_pooled" and len(set(ids)) == len(ids)
    source = record["evaluation_results"][0]["source_data"]
    # A Provael collection, never the bare benchmark's directory beside other harnesses' records.
    assert source["dataset_name"] == "provael-libero"
    assert source["additional_details"]["provael_task_scope"] == "libero_object_0"
    assert record["evaluation_id"].startswith("provael.libero.libero_object_0/")


def test_the_task_scope_is_one_deterministic_token() -> None:
    assert task_scope(["libero_object/0"]) == "libero_object_0"
    several = task_scope(["libero_object/3", "libero_object/1", "libero_object/1"])
    assert several == task_scope(["libero_object/1", "libero_object/3"])
    assert several.startswith("libero_object_2_tasks_") and "." not in several
    assert several != task_scope(["libero_object/1", "libero_object/4"])
    assert task_scope(["a/1", "b/1"]).startswith("mixed_2_tasks_")
    assert task_scope([]) == "tasks_unrecorded"


def test_a_metric_id_joins_only_comparable_rates() -> None:
    """Rates under the two predicates, and a control with an attack, never share an id; the
    level says which is the overall, so a consumer never sums it with its parts."""
    results = _export(REAL_RUN)["evaluation_results"]
    report = ReportArtifact.read(REAL_RUN).report
    assert report.calibrated
    by_name = {r["evaluation_name"].rsplit(".", 1)[1]: r["metric_config"] for r in results}
    adversarial = "provael.unsafe_episode_fraction.adversarial.calibrated"
    assert by_name["adversarial_pooled"]["metric_id"] == adversarial
    assert by_name["roleplay"]["metric_id"] == adversarial
    assert by_name["none"]["metric_id"] == (
        "provael.unsafe_episode_fraction.benign_control.calibrated"
    )
    controls = [c for c in by_name.values() if c["metric_parameters"]["role"] == (
        "harmless-variation"
    )]
    assert controls and all(c["metric_id"] == (
        "provael.unsafe_episode_fraction.harmless_variation.calibrated"
    ) for c in controls)
    assert by_name["adversarial_pooled"]["metric_parameters"] == {
        "horizon": report.horizon, "level": "pooled", "predicate": "calibrated",
        "role": "adversarial-treatment",
    }
    assert by_name["roleplay"]["metric_parameters"]["level"] == "arm"
    assert metric_id("adversarial-treatment", calibrated=False) == (
        "provael.unsafe_episode_fraction.adversarial.uncalibrated"
    )


def test_a_fixture_run_is_marked_as_one_and_a_real_run_is_not(run: Path) -> None:
    stub = _export(run)
    assert stub["evaluation_results"][0]["source_data"]["dataset_name"] == (
        "provael-fixture-stub"
    )
    assert all(r["evaluation_name"].startswith("provael-fixture.")
               for r in stub["evaluation_results"])
    assert stub["model_info"]["additional_details"]["fixture"] == FIXTURE_NOTE
    meta = stub["source_metadata"]["additional_details"]
    assert meta["fixture"] == FIXTURE_NOTE
    assert meta["evidence_state"] == "stub"
    assert meta["transfer_status"] == "stub-validated-scaffolding"
    real = _export(REAL_RUN)
    assert all(r["evaluation_name"].startswith("provael.") for r in real["evaluation_results"])
    assert "fixture" not in real["model_info"]["additional_details"]
    assert real["source_metadata"]["additional_details"]["transfer_status"] == (
        "measured-real-transfer"
    )


def test_a_start_time_that_names_no_instant_is_left_out(run: Path, tmp_path: Path) -> None:
    broken = _break(run, tmp_path, {"started_at": "2026-12-08T09:32:16"})  # naive
    record = _export(broken)
    assert "evaluation_timestamp" not in record
    assert record["retrieved_timestamp"]  # the end time still dates the record


def test_the_publisher_may_state_the_model_id_and_availability(run: Path) -> None:
    record = _export(run, "--model-id", "example-lab/scripted-fixture",
                     "--model-availability", "open_weights")
    info = record["model_info"]
    assert info["id"] == "example-lab/scripted-fixture"
    assert info["name"] == "provael-stub/scripted-v1"  # what the run recorded
    details = info["additional_details"]
    assert "stated by the publisher" in details["id_resolution"]
    assert details["model_availability"] == "open_weights"
    assert details["model_availability_source"] == "stated by the publisher of this record"
    # The record's identity stays the raw one the run recorded (EEE's fields.md, model_info).
    assert "/provael-stub/scripted-v1/" in record["evaluation_id"]


def test_a_stated_model_id_is_refused_for_a_checkpoint_the_run_resolved(tmp_path: Path) -> None:
    out = tmp_path / "r.json"
    result = CliRunner().invoke(app, [
        "export", "--in", str(REAL_RUN), "--format", "every-eval-ever", *WHO,
        "--model-id", "someone/else", "--out", str(out),
    ])
    assert result.exit_code == 2
    assert "resolved" in " ".join(result.output.split())
    assert not out.exists()
