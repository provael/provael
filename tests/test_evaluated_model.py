# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The evaluated policy, read once for every outside format: nothing guessed, nothing invented,
and no directory of the machine that ran it written into a file made to be published."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from provael.cli import app
from provael.config import RunConfig
from provael.evaluated_model import (
    LOCAL_CHECKPOINT,
    EvaluatedModel,
    evaluated_model,
    is_fixture,
    is_local_path,
)
from provael.execution import report_digest
from provael.report import load_report
from provael.runner import run
from provael.test_report import EXECUTION_MANIFEST_JSON

REAL_RUN = Path(__file__).resolve().parents[1] / "results" / (
    "smolvla_libero_object_calibrated_control_2026-12-08"
) / "libero_object_0"
COMMIT = "6721902BC4D61E50A3BFDB11DFB4CB626F05D102"


def _model(checkpoint: str | None, revision: str | None) -> EvaluatedModel:
    return EvaluatedModel(
        name=checkpoint or "stub", adapter="stub", checkpoint=checkpoint, revision=revision,
        weights_sha256=None, policy_class=None,
    )


def test_a_stub_run_names_its_fixture_and_claims_no_hub_identity() -> None:
    report = run(RunConfig(policy="stub", suite="stub", attacks=["none"], episodes=1, seed=0))
    assert is_fixture(report)
    model = evaluated_model(report)
    assert model.name == "provael-stub/scripted-v1"
    assert model.adapter == "stub"
    assert model.revision is None and not model.on_hub
    assert model.purl is None and model.hub_tree_url is None


def test_a_committed_run_names_the_checkpoint_it_loaded_at_the_commit_it_resolved() -> None:
    report = load_report(REAL_RUN)
    deployed = report.deployed_policy
    assert deployed is not None
    model = evaluated_model(report)
    assert model.name == model.checkpoint == deployed.checkpoint
    assert model.revision == deployed.checkpoint_revision
    assert model.weights_sha256 == deployed.weights_digest
    assert model.policy_class == deployed.policy_class
    assert model.on_hub
    assert model.purl == f"pkg:huggingface/{deployed.checkpoint}@{deployed.checkpoint_revision}"
    assert model.hub_tree_url == (
        f"https://huggingface.co/{deployed.checkpoint}/tree/{deployed.checkpoint_revision}"
    )
    assert model.weights_file == f"{deployed.checkpoint}/model.safetensors"
    assert model.weights_url == (
        f"https://huggingface.co/{deployed.checkpoint}/resolve/{deployed.checkpoint_revision}/"
        "model.safetensors"
    )
    assert not model.local_path and not is_fixture(report)


def test_the_requested_checkpoint_is_the_fallback_then_the_adapter() -> None:
    report = load_report(REAL_RUN)
    assert evaluated_model(report.model_copy(update={"deployed_policy": None})).name == (
        report.model
    )
    bare = report.model_copy(update={"deployed_policy": None, "model": None})
    model = evaluated_model(bare)
    assert model.name == bare.policy and model.checkpoint is None and not model.on_hub


def test_the_purl_lowercases_the_commit_as_purl_spec_requires() -> None:
    model = _model("lerobot/smolvla_base", COMMIT)
    assert model.purl == f"pkg:huggingface/lerobot/smolvla_base@{COMMIT.lower()}"


@pytest.mark.parametrize(("checkpoint", "revision"), [
    ("lerobot/smolvla_base", None),  # a Hub id whose commit the run did not resolve
    ("lerobot/smolvla_base", "main"),  # a branch, not a commit
    ("/models/smolvla", COMMIT),  # a local path
    ("smolvla", COMMIT),  # no namespace
    ("a/b/c", COMMIT),
    ("../escape", COMMIT),
    ("org/name with space", COMMIT),
])
def test_anything_short_of_a_resolved_hub_commit_gets_no_url_or_purl(
    checkpoint: str, revision: str | None
) -> None:
    model = _model(checkpoint, revision)
    assert not model.on_hub and model.purl is None and model.hub_tree_url is None


@pytest.mark.parametrize(("recorded", "written"), [
    ("/home/someone/models/smolvla", "smolvla"),
    ("~/models/smolvla", "smolvla"),
    ("./smolvla/", "smolvla"),
    ("../ckpt", "ckpt"),
    ("runs/a/model.onnx", "model.onnx"),
    ("C:\\Users\\someone\\policy.onnx", "policy.onnx"),
    ("/", LOCAL_CHECKPOINT),
])
def test_a_local_path_is_reduced_to_its_base_name(recorded: str, written: str) -> None:
    report = load_report(REAL_RUN)
    assert report.deployed_policy is not None
    local = report.model_copy(update={
        "deployed_policy": report.deployed_policy.model_copy(update={"checkpoint": recorded}),
    })
    model = evaluated_model(local)
    assert is_local_path(recorded)
    assert model.name == model.checkpoint == written and model.local_path
    assert not model.on_hub and model.purl is None and model.weights_url is None


@pytest.mark.parametrize("kept", ["HuggingFaceVLA/smolvla_libero", "smolvla", "outputs/ckpt"])
def test_a_hub_id_or_a_bare_name_is_kept_whole(kept: str) -> None:
    assert not is_local_path(kept)


def test_the_weight_file_is_the_checkpoint_when_it_names_one() -> None:
    onnx = EvaluatedModel(
        name="policy.onnx", adapter="onnx", checkpoint="policy.onnx", revision=None,
        weights_sha256="0" * 64, policy_class=None, local_path=True,
    )
    assert onnx.weights_file == "policy.onnx" and onnx.weights_url is None
    assert _model("lerobot/smolvla_base", COMMIT).weights_file is None  # no digest, no file


def _with_local_checkpoint(source: Path, target: Path) -> Path:
    """A copy of the stub run ``source`` whose report records a checkpoint loaded from a local
    path under ``target`` (with a weight digest, so in-toto names it as a subject), its
    execution manifest re-bound to the changed report."""
    shutil.copytree(source, target)
    report = load_report(target)
    assert report.deployed_policy is not None
    checkpoint = str(target / "weights" / "smolvla_local")
    local = report.model_copy(update={
        "model": checkpoint,
        "deployed_policy": report.deployed_policy.model_copy(update={
            "checkpoint": checkpoint, "weights_digest": "a" * 64,
        }),
    })
    (target / "report.json").write_text(local.model_dump_json(indent=2), encoding="utf-8")
    manifest_path = target / EXECUTION_MANIFEST_JSON
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["report_digest"] = report_digest(load_report(target))
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return target


def test_no_output_writes_a_local_path(tmp_path: Path) -> None:
    """A checkpoint loaded from ``<run dir>/weights/...`` and a run directory read by absolute
    path: neither directory appears in any of the three outputs, only the checkpoint's base
    name, and each output says it is one."""
    stub = tmp_path / "stub"
    attack = CliRunner().invoke(app, [
        "attack", "--policy", "stub", "--suite", "stub", "--attacks", "none,roleplay",
        "--episodes", "2", "--out", str(stub),
    ])
    assert attack.exit_code == 0, attack.output
    run_dir = _with_local_checkpoint(stub, tmp_path / "abs" / "run").resolve()
    assert run_dir.is_absolute()
    commands = {
        "eee": ["export", "--format", "every-eval-ever", "--organization", "Example Lab",
                "--evaluator-relationship", "third_party"],
        "in-toto": ["report", "--format", "in-toto-test-result", "--baseline", str(run_dir)],
        "spdx": ["report", "--format", "spdx-ai"],
    }
    for name, command in commands.items():
        result = CliRunner().invoke(app, [*command, "--in", str(run_dir)])
        assert result.exit_code == 0, (name, result.output)
        text = result.stdout
        for leaked in (str(run_dir), str(tmp_path.resolve()), str(tmp_path), "/weights/"):
            assert leaked not in text, (name, leaked)
        assert "smolvla_local" in text, name
        assert "local filesystem path" in text, name
