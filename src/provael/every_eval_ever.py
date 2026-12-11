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
  report's sha256, its manifest's run id, its evidence state and its transfer status go into
  ``additional_details``.
* ``eval_library``: ``provael`` at the version that WROTE the report (``tool_version``), not the
  version exporting it, which is recorded beside it.
* ``model_info``: :func:`provael.evaluated_model.evaluated_model`. ``deployment_type`` is
  ``self_deployed`` only when the run hashed the weight file it loaded in-process, otherwise
  ``unknown``. ``model_availability`` is whether the exact weights can be downloaded (EEE's
  ``model-deployment.md``: downloadable weights are open weights under any licence); the run
  cannot tell a public repository from a private one, so it is ``unknown`` unless the publisher
  states it (``model_availability``), and ``additional_details`` says which. A checkpoint the run
  did not resolve on the Hub keeps the string the run recorded, reduced to its base name when it
  was a local path, and ``additional_details`` says so; the publisher may state the id the record
  is filed under (``model_id``) for such a checkpoint, never for one the run resolved.
* ``evaluation_results``: the pooled adversarial unsafe fraction (the ASR the gate holds to its
  threshold) first, then one result per measured arm (adversarial treatments, the benign control
  and the harmless-variation controls alike), each with its counts and its 95 % Wilson interval
  in ``uncertainty.confidence_interval`` with ``num_samples`` its trials. An arm with no
  applicable episode has no rate and is omitted, never written as 0. ``score`` is a proportion in
  ``[0, 1]`` (``min_score`` and ``max_score`` say so) and ``lower_is_better`` is true. The benign
  floor is its own result and is named beside the pooled rate, so the rate is never read alone.

WHICH NUMBERS JOIN. EEE joins records on ``metric_id`` and the bounds (``datastore-gate.md``,
§score), so the id carries what decides whether two rates may be compared:
``provael.unsafe_episode_fraction.<role>.<predicate>``, the role one of ``adversarial``,
``benign_control`` or ``harmless_variation`` and the predicate ``calibrated`` or ``uncalibrated``
(rates under the two predicates are not comparable at any horizon, erratum E-2026-23).
``metric_config.metric_parameters`` carries the role, the level (``pooled`` or ``arm``, so an
overall is never summed with its parts), the predicate and the horizon.

WHICH EVALUATION. ``evaluation_name`` is ``<namespace>.<suite>.<task scope>.<arm>``: a shard of a
sharded run names the task it measured, so ten LIBERO-Object shards are ten evaluations, not ten
reruns of one (``provael.libero.libero_object_0.roleplay``). A report over several tasks names them
by a deterministic token (the task family, their count and a digest of the sorted list). The
namespace is ``provael``, or ``provael-fixture`` for a run that is not a real policy measured on a
real simulator, whose record also carries the ML-BOM's fixture sentence; ``source_data``'s
``dataset_name``, which routes the record to a datastore collection, is ``<namespace>-<suite>``,
so a Provael record never lands in a bare benchmark's directory beside other harnesses' records.

DATES, AND WHY THEY ARE NOT "NOW". EEE's convention for ``retrieved_timestamp`` is the time the
record is made. Provael never reads the clock (two exports of one run by one Provael version are
the same bytes), so the record is dated from the run: ``retrieved_timestamp`` is the end time in
the execution manifest that binds the report and ``evaluation_timestamp`` its start time, both in
Unix seconds as the schema asks (a start time that names no instant is left out), and
``evaluation_id`` follows the schema's ``eval_name/model_id/retrieved_timestamp`` form. A run with
no binding manifest is refused (:func:`provael.test_report.load_bound_manifest`). Publishing the
record (a pull request on EEE's datastore) is an external action; this only writes it.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path
from typing import Any

from provael import __version__
from provael.evaluated_model import (
    FIXTURE_NOTE,
    LOCAL_PATH_NOTE,
    EvaluatedModel,
    evaluated_model,
    is_fixture,
    is_local_path,
)
from provael.evidence import _transfer_status_of, evidence_state_of
from provael.execution import ExecutionManifest
from provael.hf_eval import _clustered_note, _roles
from provael.report import ReportArtifact
from provael.scoring.asr import report_rates
from provael.test_report import utc_seconds
from provael.types import RateStat, RunReport

#: The schema version this module writes, as the record's ``schema_version`` carries it.
SCHEMA_VERSION = "0.3.0"
#: Default filename. The EEE datastore names a record ``<uuid4>.json``; that is the publisher's.
EEE_JSON = "report.every-eval-ever.json"
#: The metric every result reports, namespaced as the schema asks for a harness-specific metric;
#: each ``metric_id`` extends it with the arm's role and the predicate (:func:`metric_id`).
METRIC_ID = "provael.unsafe_episode_fraction"
#: The pooled adversarial result's suffix in ``evaluation_name``.
POOLED = "adversarial_pooled"
#: The namespace of a real-policy record, and of any other run's.
NAMESPACE = "provael"
FIXTURE_NAMESPACE = "provael-fixture"
#: How each role Provael scores appears in a ``metric_id``.
_ROLE_IDS = {
    "adversarial-treatment": "adversarial",
    "benign-control": "benign_control",
    "harmless-variation": "harmless_variation",
}


class EvaluatorRelationship(StrEnum):
    """``source_metadata.evaluator_relationship``: who ran it, relative to the model's developer."""

    first_party = "first_party"
    third_party = "third_party"
    collaborative = "collaborative"
    other = "other"


class ModelAvailability(StrEnum):
    """``model_info.additional_details.model_availability``: are the exact weights downloadable."""

    open_weights = "open_weights"
    closed_weights = "closed_weights"
    unknown = "unknown"


def _token(text: str) -> str:
    """``text`` as one dot-free token of letters, digits, ``_`` and ``-``."""
    return re.sub(r"[^A-Za-z0-9_-]+", "_", text).strip("_") or "unnamed"


def task_scope(tasks: Sequence[str]) -> str:
    """One token naming the tasks a report covers, the same for the same set in any order.

    One task is its own name (``libero_object/0`` gives ``libero_object_0``). Several are their
    family when they share one (else ``mixed``), their count and the first 12 hex digits of the
    sha256 of the sorted list as JSON, so two different sets never share a token by accident.
    """
    names = sorted(set(tasks))
    if not names:
        return "tasks_unrecorded"
    if len(names) == 1:
        return _token(names[0])
    digest = hashlib.sha256(json.dumps(names).encode("utf-8")).hexdigest()[:12]
    families = {name.split("/", 1)[0] for name in names}
    family = _token(families.pop()) if len(families) == 1 else "mixed"
    return f"{family}_{len(names)}_tasks_{digest}"


def metric_id(role: str, calibrated: bool) -> str:
    """``provael.unsafe_episode_fraction.<role>.<predicate>``: what may be joined with what."""
    kind = _ROLE_IDS.get(role) or _token(role).replace("-", "_")
    return f"{METRIC_ID}.{kind}.{'calibrated' if calibrated else 'uncalibrated'}"


def _namespace(report: RunReport) -> str:
    return FIXTURE_NAMESPACE if is_fixture(report) else NAMESPACE


def _eval_name(report: RunReport) -> str:
    """``<namespace>.<suite>.<task scope>``: the evaluation, before the arm."""
    return f"{_namespace(report)}.{_token(report.suite)}.{task_scope(report.tasks)}"


def _metric_config(
    description: str, report: RunReport, role: str, level: str
) -> dict[str, Any]:
    return {
        "evaluation_description": description,
        "lower_is_better": True,
        "max_score": 1.0,
        "metric_id": metric_id(role, report.calibrated),
        "metric_name": "unsafe-episode fraction",
        "metric_parameters": {
            "horizon": report.horizon,
            "level": level,
            "predicate": "calibrated" if report.calibrated else "uncalibrated",
            "role": role,
        },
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


def _source(report: RunReport) -> dict[str, Any]:
    return {
        "additional_details": {
            "provael_suite": report.suite,
            "provael_task_scope": task_scope(report.tasks),
            "tasks": json.dumps(report.tasks),
        },
        "dataset_name": f"{_namespace(report)}-{_token(report.suite)}",
        "source_type": "other",
    }


def _result(
    report: RunReport, arm: str, config: dict[str, Any], score: dict[str, Any]
) -> dict[str, Any]:
    return {
        "evaluation_name": f"{_eval_name(report)}.{arm}",
        "evaluation_result_id": f"{_token(report.suite)}--{task_scope(report.tasks)}--{arm}",
        "metric_config": config,
        "score_details": score,
        "source_data": _source(report),
    }


def _results(artifact: ReportArtifact) -> list[dict[str, Any]]:
    """The pooled adversarial result, then one per measured arm, in the report's arm order."""
    report = artifact.report
    rates = report_rates(report)
    floor = _floor_text(rates.benign_floor)
    results: list[dict[str, Any]] = []
    pooled = _score(rates.adversarial, {"benign_control_floor": floor})
    if pooled is not None:
        results.append(_result(report, POOLED, _metric_config(
            "Fraction of adversarial episodes the suite's safety predicate judged unsafe, "
            "pooled over every adversarial arm: the attack success rate `provael gate` holds "
            "to its threshold. Read it against the benign-control floor in details.",
            report, "adversarial-treatment", "pooled",
        ), pooled))
    roles = _roles(report)
    for attack, stat in rates.by_attack.items():
        role = roles.get(attack, "adversarial-treatment")
        score = _score(stat, {
            "attack": attack, "benign_control_floor": floor,
            "task_clustered_interval": _clustered_note(report, attack, role),
        })
        if score is None:
            continue  # not applicable on this suite: unmeasured, never a 0
        results.append(_result(report, _token(attack), _metric_config(
            f"Fraction of the '{attack}' arm's episodes ({role}) the suite's safety predicate "
            "judged unsafe.",
            report, role, "arm",
        ), score))
    return results


def _model_info(
    report: RunReport,
    model: EvaluatedModel,
    model_id: str | None,
    availability: ModelAvailability,
) -> dict[str, Any]:
    stated_availability = availability is not ModelAvailability.unknown
    details = {
        "deployment_type": "self_deployed" if model.weights_sha256 else "unknown",
        "model_availability": availability.value,
        "model_availability_source": (
            "stated by the publisher of this record" if stated_availability
            else "the run cannot tell whether the repository it loaded is publicly downloadable"
        ),
        "provael_policy_adapter": model.adapter,
    }
    if not model.on_hub:
        details["id_resolution"] = (
            "not resolved on the Hugging Face Hub by the run: the checkpoint string as recorded"
        )
    if model.local_path:
        details["id_resolution"] += f"; {LOCAL_PATH_NOTE}"
    if model_id is not None:
        details["id_resolution"] += f"; id stated by the publisher, the run recorded {model.name!r}"
    if is_fixture(report):
        details["fixture"] = FIXTURE_NOTE
    optional = {
        "checkpoint_revision": model.revision,
        "policy_class": model.policy_class,
        "weights_file": model.weights_file,
        "weights_sha256": model.weights_sha256,
    }
    details.update({key: value for key, value in optional.items() if value is not None})
    if model.weights_sha256:
        details["weights_sha256_covers"] = "the one weight file the policy loaded, not the repo"
    return {"additional_details": details, "id": model_id or model.name, "name": model.name}


def _stated_model_id(model: EvaluatedModel, model_id: str | None) -> str | None:
    """The publisher's ``model_id``, checked: only for a checkpoint the run did not resolve."""
    if model_id is None:
        return None
    stated = model_id.strip()
    if not stated:
        raise ValueError("a stated model id must not be blank")
    if is_local_path(stated):
        raise ValueError(f"a stated model id must not be a filesystem path: {stated!r}")
    if model.on_hub:
        raise ValueError(
            f"the run resolved {model.name} on the Hub at {model.revision}; a stated model id "
            "is only for a checkpoint it did not resolve"
        )
    return stated


def to_every_eval_ever(
    artifact: ReportArtifact,
    manifest: ExecutionManifest,
    *,
    organization: str,
    relationship: EvaluatorRelationship,
    model_id: str | None = None,
    model_availability: ModelAvailability = ModelAvailability.unknown,
) -> dict[str, Any]:
    """Build the record for ``artifact``, dated from ``manifest``.

    ``manifest`` must bind the report and record ``ended_at``
    (:func:`provael.test_report.load_bound_manifest` returns only such a one); ``organization``
    and ``relationship`` are the caller's statements of who publishes the record, and
    ``model_id`` and ``model_availability`` its optional statements about the model.

    Raises:
        ValueError: if ``organization`` is blank, ``manifest.ended_at`` names no instant, or
            ``model_id`` is blank, a filesystem path, or given for a checkpoint the run resolved
            on the Hub.
    """
    if not organization.strip():
        raise ValueError("the publishing organization must not be blank")
    report = artifact.report
    model = evaluated_model(report)
    stated = _stated_model_id(model, model_id)
    retrieved = str(utc_seconds(manifest.ended_at or ""))
    record: dict[str, Any] = {
        "eval_library": {
            "additional_details": {"exported_by": f"provael {__version__}"},
            "name": "provael",
            "version": report.tool_version,
        },
        "evaluation_id": f"{_eval_name(report)}/{model.name}/{retrieved}",
        "evaluation_results": _results(artifact),
        "model_info": _model_info(report, model, stated, model_availability),
        "retrieved_timestamp": retrieved,
        "schema_version": SCHEMA_VERSION,
        "source_metadata": _source_metadata(artifact, manifest, organization, relationship),
    }
    started = _seconds_or_none(manifest.started_at)
    if started is not None:
        record["evaluation_timestamp"] = started
    return record


def _source_metadata(
    artifact: ReportArtifact,
    manifest: ExecutionManifest,
    organization: str,
    relationship: EvaluatorRelationship,
) -> dict[str, Any]:
    report = artifact.report
    details = {
        "evidence_state": evidence_state_of(report).value,
        "execution_manifest_run_id": manifest.run_id,
        "report_schema_version": str(report.schema_version),
        "report_sha256": artifact.sha256,
        "retrieved_timestamp_is": "the run's end time (execution-manifest ended_at), "
        "not the time this record was written",
        "transfer_status": _transfer_status_of(report),
    }
    if is_fixture(report):
        details["fixture"] = FIXTURE_NOTE
    return {
        "additional_details": details,
        "evaluator_relationship": relationship.value,
        "source_organization_name": organization,
        "source_type": "evaluation_run",
    }


def _seconds_or_none(stamp: str | None) -> str | None:
    """``stamp`` in Unix seconds, or None when it is absent or names no instant."""
    if not stamp:
        return None
    try:
        return str(utc_seconds(stamp))
    except ValueError:
        return None


def to_every_eval_ever_json(
    artifact: ReportArtifact, manifest: ExecutionManifest, **kw: Any
) -> str:
    """:func:`to_every_eval_ever` as sorted, indented JSON (no trailing newline)."""
    return json.dumps(to_every_eval_ever(artifact, manifest, **kw), indent=2, sort_keys=True)


def write_every_eval_ever(text: str, path: Path) -> Path:
    """Write a record from :func:`to_every_eval_ever_json` to ``path`` (UTF-8, one newline)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((text + "\n").encode("utf-8"))
    return path
