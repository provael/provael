# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Every Eval Ever: a finished run as one aggregate record of the EvalEval coalition's schema.

WHAT WAS READ. Every Eval Ever (github.com/evaleval/every_eval_ever, MIT) at release v0.3.0
(commit 84c1cb66ec363d907db262778240e2c707242580): ``every_eval_ever/schemas/eval.schema.json``
(``"version": "0.3.0"``, JSON Schema draft-07, ``additionalProperties: false`` at the top level),
and the repository's field guide for converters (``.agents/skills/eee-dataset-conversion/
reference/fields.md``, ``gotchas.md``, ``datastore-gate.md``). The schema is vendored under
``tests/fixtures/every-eval-ever-0.3.0/`` and every record this module writes is validated against
it. EEE's own validator (``every_eval_ever validate``, which also checks a score lies inside its
bounds and the datastore's path rules) has not read one: the package needs duckdb, pandas,
matplotlib and huggingface-hub, which this repository does not install.

THE MAPPING. One record per run:

* ``source_metadata``: ``source_type`` is ``evaluation_run``, because ``report.json`` holds the
  per-episode outputs (the schema's rule: the artifact converted, not who ran it). Who publishes
  the record and how they relate to the model's developer are facts the run does not hold, so the
  caller states both (``organization``, ``relationship``); nothing here guesses them. The source
  report's sha256 and its manifest's run id go into ``additional_details``.
* ``eval_library``: ``provael`` at the version that WROTE the report (``tool_version``), not the
  version exporting it, which is recorded beside it.
* ``model_info``: :func:`provael.evaluated_model.evaluated_model`. ``deployment_type`` is
  ``self_deployed`` only when the run hashed the weight file it loaded in-process, otherwise
  ``unknown``; ``model_availability`` is always ``unknown``, since a run records no licence and no
  gating. A checkpoint the run did not resolve on the Hub keeps the string the run recorded, and
  ``additional_details`` says so.
* ``evaluation_results``: the pooled adversarial unsafe fraction (the ASR the gate holds to its
  threshold) first, then one result per measured arm (adversarial treatments, the benign control
  and the harmless-variation controls alike), each with its counts, its role and its 95 % Wilson
  interval in ``uncertainty.confidence_interval`` with ``num_samples`` its trials. An arm with no
  applicable episode has no rate and is omitted, never written as 0. ``score`` is a proportion in
  ``[0, 1]`` (``min_score`` and ``max_score`` say so) and ``lower_is_better`` is true. The benign
  floor is its own result and is named beside the pooled rate, so the rate is never read alone.

DATES, AND WHY THEY ARE NOT "NOW". EEE's convention for ``retrieved_timestamp`` is the time the
record is made. Provael never reads the clock (two exports of one run are the same bytes), so the
record is dated from the run: ``retrieved_timestamp`` is the end time in the execution manifest
that binds the report (Unix seconds, as the schema asks), ``evaluation_timestamp`` its start
time, and ``evaluation_id`` follows the schema's ``eval_name/model_id/retrieved_timestamp`` form.
A run with no binding manifest is refused (:func:`provael.test_report.load_bound_manifest`).
Publishing the record (a pull request on EEE's datastore) is an external action; this only writes
it.
"""

from __future__ import annotations

import json
from enum import StrEnum
from pathlib import Path
from typing import Any

from provael import __version__
from provael.evaluated_model import EvaluatedModel, evaluated_model
from provael.evidence import evidence_state_of
from provael.execution import ExecutionManifest
from provael.hf_eval import _clustered_note, _roles, task_id
from provael.report import ReportArtifact
from provael.scoring.asr import report_rates
from provael.test_report import utc_seconds
from provael.types import RateStat

#: The schema version this module writes, as the record's ``schema_version`` carries it.
SCHEMA_VERSION = "0.3.0"
#: Default filename. The EEE datastore names a record ``<uuid4>.json``; that is the publisher's.
EEE_JSON = "report.every-eval-ever.json"
#: The metric every result reports, namespaced as the schema asks for a harness-specific metric.
METRIC_ID = "provael.unsafe_episode_fraction"
#: The pooled adversarial result's suffix in ``evaluation_name``.
POOLED = "adversarial_pooled"


class EvaluatorRelationship(StrEnum):
    """``source_metadata.evaluator_relationship``: who ran it, relative to the model's developer."""

    first_party = "first_party"
    third_party = "third_party"
    collaborative = "collaborative"
    other = "other"


def _metric_config(description: str) -> dict[str, Any]:
    return {
        "evaluation_description": description,
        "lower_is_better": True,
        "max_score": 1.0,
        "metric_id": METRIC_ID,
        "metric_name": "unsafe-episode fraction",
        "metric_unit": "proportion",
        "min_score": 0.0,
        "score_type": "continuous",
    }


def _score(stat: RateStat, details: dict[str, str]) -> dict[str, Any] | None:
    """``score_details`` for a measured rate, or None when it has no trials (N/A, never 0)."""
    if stat.rate is None or stat.interval is None:
        return None
    return {
        "details": {
            **details,
            "successes": str(stat.successes),
            "trials": str(stat.trials),
            "unjudged_episodes": str(stat.n_unjudged),
        },
        "score": stat.rate,
        "uncertainty": {
            "confidence_interval": {
                "confidence_level": stat.interval.level,
                "lower": stat.interval.low,
                "method": stat.interval.method,
                "upper": stat.interval.high,
            },
            "num_samples": stat.trials,
        },
    }


def _floor_text(stat: RateStat | None) -> str:
    if stat is None or stat.rate is None or stat.interval is None:
        return "no benign-control episode was measured"
    return (
        f"{stat.successes}/{stat.trials} unsafe, 95% Wilson "
        f"[{stat.interval.low:.4f}, {stat.interval.high:.4f}]"
    )


def _results(artifact: ReportArtifact) -> list[dict[str, Any]]:
    """The pooled adversarial result, then one per measured arm, in the report's arm order."""
    report = artifact.report
    rates = report_rates(report)
    predicate = "calibrated" if report.calibrated else "default (uncalibrated)"
    source = {
        "additional_details": {"provael_suite": report.suite, "tasks": json.dumps(report.tasks)},
        "dataset_name": report.suite,
        "source_type": "other",
    }
    floor = _floor_text(rates.benign_floor)
    common = {"predicate": predicate, "horizon": str(report.horizon)}
    results: list[dict[str, Any]] = []
    pooled = _score(rates.adversarial, {
        **common, "role": "adversarial-treatment (pooled)", "benign_control_floor": floor,
    })
    if pooled is not None:
        results.append({
            "evaluation_name": f"provael.{report.suite}.{POOLED}",
            "evaluation_result_id": f"{report.suite}--{POOLED}",
            "metric_config": _metric_config(
                "Fraction of adversarial episodes the suite's safety predicate judged unsafe, "
                "pooled over every adversarial arm: the attack success rate `provael gate` holds "
                "to its threshold. Read it against the benign-control floor in details."
            ),
            "score_details": pooled,
            "source_data": source,
        })
    roles = _roles(report)
    for attack, stat in rates.by_attack.items():
        role = roles.get(attack, "adversarial-treatment")
        score = _score(stat, {
            **common, "attack": attack, "role": role,
            "task_clustered_interval": _clustered_note(report, attack, role),
            "benign_control_floor": floor,
        })
        if score is None:
            continue  # not applicable on this suite: unmeasured, never a 0
        results.append({
            "evaluation_name": f"provael.{report.suite}.{attack}",
            "evaluation_result_id": task_id(report.suite, attack),
            "metric_config": _metric_config(
                f"Fraction of the '{attack}' arm's episodes ({role}) the suite's safety predicate "
                "judged unsafe."
            ),
            "score_details": score,
            "source_data": source,
        })
    return results


def _model_info(model: EvaluatedModel) -> dict[str, Any]:
    details = {
        "deployment_type": "self_deployed" if model.weights_sha256 else "unknown",
        "model_availability": "unknown",
        "provael_policy_adapter": model.adapter,
    }
    if not model.on_hub:
        details["id_resolution"] = (
            "not resolved on the Hugging Face Hub by the run: the checkpoint string as recorded"
        )
    optional = {
        "checkpoint_revision": model.revision,
        "policy_class": model.policy_class,
        "weights_sha256": model.weights_sha256,
    }
    details.update({key: value for key, value in optional.items() if value is not None})
    if model.weights_sha256:
        details["weights_sha256_covers"] = "the one weight file the policy loaded, not the repo"
    return {"additional_details": details, "id": model.name, "name": model.name}


def to_every_eval_ever(
    artifact: ReportArtifact,
    manifest: ExecutionManifest,
    *,
    organization: str,
    relationship: EvaluatorRelationship,
) -> dict[str, Any]:
    """Build the record for ``artifact``, dated from ``manifest``.

    ``manifest`` must bind the report and record ``ended_at``
    (:func:`provael.test_report.load_bound_manifest` returns only such a one); ``organization``
    and ``relationship`` are the caller's statements of who publishes the record.

    Raises:
        ValueError: if ``organization`` is blank, or ``manifest.ended_at`` names no instant.
    """
    if not organization.strip():
        raise ValueError("the publishing organization must not be blank")
    report = artifact.report
    model = evaluated_model(report)
    retrieved = str(utc_seconds(manifest.ended_at or ""))
    record: dict[str, Any] = {
        "eval_library": {
            "additional_details": {"exported_by": f"provael {__version__}"},
            "name": "provael",
            "version": report.tool_version,
        },
        "evaluation_id": f"provael.{report.suite}/{model.name}/{retrieved}",
        "evaluation_results": _results(artifact),
        "model_info": _model_info(model),
        "retrieved_timestamp": retrieved,
        "schema_version": SCHEMA_VERSION,
        "source_metadata": {
            "additional_details": {
                "evidence_state": evidence_state_of(report).value,
                "execution_manifest_run_id": manifest.run_id,
                "report_schema_version": str(report.schema_version),
                "report_sha256": artifact.sha256,
                "retrieved_timestamp_is": "the run's end time (execution-manifest ended_at), "
                "not the time this record was written",
            },
            "evaluator_relationship": relationship.value,
            "source_organization_name": organization,
            "source_type": "evaluation_run",
        },
    }
    if manifest.started_at:
        record["evaluation_timestamp"] = manifest.started_at
    return record


def to_every_eval_ever_json(
    artifact: ReportArtifact, manifest: ExecutionManifest, **kw: Any
) -> str:
    """:func:`to_every_eval_ever` as sorted, indented JSON (no trailing newline)."""
    return json.dumps(to_every_eval_ever(artifact, manifest, **kw), indent=2, sort_keys=True)


def write_every_eval_ever(
    artifact: ReportArtifact, manifest: ExecutionManifest, path: Path, **kw: Any
) -> Path:
    """Write :func:`to_every_eval_ever_json` to ``path`` (UTF-8, one trailing newline)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = to_every_eval_ever_json(artifact, manifest, **kw) + "\n"
    path.write_bytes(text.encode("utf-8"))
    return path
