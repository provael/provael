# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The evaluated policy, read once for every outside format: nothing guessed, nothing invented."""

from __future__ import annotations

from pathlib import Path

import pytest

from provael.config import RunConfig
from provael.evaluated_model import EvaluatedModel, evaluated_model
from provael.report import load_report
from provael.runner import run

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
    model = evaluated_model(run(RunConfig(policy="stub", suite="stub", attacks=["none"],
                                          episodes=1, seed=0)))
    assert model.name == "provael-stub/scripted-v1"
    assert model.adapter == "stub"
    assert model.revision is None and not model.on_hub
    assert model.purl is None and model.hub_url is None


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
    assert model.hub_url == f"https://huggingface.co/{deployed.checkpoint}"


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
    assert not model.on_hub and model.purl is None and model.hub_url is None
