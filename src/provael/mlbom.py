# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Emit a Provael run as a CycloneDX ML-BOM (E4 — supply-chain / AI Act Art. 11 evidence).

A CycloneDX **ML-BOM** (https://cyclonedx.org/capabilities/mlbom/) is the standard machine-readable
record of a model — its identity, what it was evaluated on, and its metrics. Attaching the Provael
ASR (with its Wilson CI, the benign-FPR control, and the honest transfer-status label) as model-card
metrics ties the red-team result into the same supply-chain evidence auditors already ingest (OWASP
Dependency-Track), and maps onto the **EU AI Act Art. 11 / Annex IV** technical-documentation
expectation for accuracy, robustness and cybersecurity.

**What the BOM describes.** ``metadata.component`` is the policy under test (the model, with its
model card); provael is the tool that produced the BOM and is named under ``metadata.tools``, the
CycloneDX 1.5+ place for it. Earlier versions put provael in ``metadata.component``, which told a
consumer the BOM described the red-team tool rather than the model it measured.

**Evidence, not conformity.** This documents a measured simulation result; it is not a conformity
declaration. DETERMINISM: no wall-clock timestamp is emitted and the ``serialNumber`` is derived
from the report itself (:func:`serial_number`), so a deterministic run yields a byte-identical BOM
(``sort_keys``-stable), exactly like the SARIF/OSCAL exporters.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path

from provael.calibration import wilson_ci
from provael.evidence import _transfer_status_of
from provael.report import to_json
from provael.scoring.asr import benign_control
from provael.types import RunReport

#: Filename written into a run's output directory.
ML_BOM_JSON = "report.mlbom.json"

#: CycloneDX spec version emitted. ML-BOM (model cards) entered the spec at 1.5; 1.6 is the
#: version this module writes, and is widely consumed.
SPEC_VERSION = "1.6"

#: Namespace of the UUIDv5 in :func:`serial_number`. Fixed forever: changing it would change the
#: ``serialNumber`` of every BOM emitted for an unchanged report.
SERIAL_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://github.com/provael/provael#ml-bom")

#: What the AI Act asks this evidence to inform (factual pointer; no conformity claim).
_AI_ACT_ART11 = (
    "Adversarial-robustness testing evidence toward the technical documentation of AI Act Art. 11 "
    "/ Annex IV (accuracy, robustness, cybersecurity). Evidence, not conformity; not legal advice."
)


def _metric_str(x: float) -> str:
    """Format a rate for CycloneDX.

    CycloneDX 1.6 types ``performanceMetric.value`` and both ``confidenceInterval`` bounds as
    **strings** (see the 1.6 JSON schema), and sets ``additionalProperties: false`` on the object.
    Emitting JSON numbers there makes the BOM schema-invalid and Dependency-Track rejects it.
    """
    return f"{round(x, 4)}"


def serial_number(report: RunReport) -> str:
    """The BOM's ``serialNumber``: a UUIDv5 of the report's canonical JSON.

    CycloneDX says every generated BOM SHOULD carry a unique serial, even when its contents have not
    changed, and most generators emit a random UUID. A random serial would break the determinism
    contract (the same run must yield a byte-identical BOM), so the UUID is derived from the
    SHA-256 of :func:`provael.report.to_json`, the text provael writes as ``report.json``. The same
    report always gets the same serial, and any change to the report gets a different one.
    """
    digest = hashlib.sha256(to_json(report).encode("utf-8")).hexdigest()
    return f"urn:uuid:{uuid.uuid5(SERIAL_NAMESPACE, digest)}"


def to_ml_bom(report: RunReport) -> dict[str, object]:
    """Build a CycloneDX ML-BOM (as a dict) recording the policy under test and its ASR metrics."""
    # The published attack-success-rate must be the ADVERSARIAL rate, never the all-episode
    # `report.asr` (which folds the benign control into the denominator and is therefore diluted
    # below the ASR on any run carrying one). Its interval must be computed over the same
    # adversarial numerator/denominator, or the published CI can exclude the published rate.
    adv_rate, adv_successes, adv_attempts = report.adversarial_headline()
    lo, hi = wilson_ci(adv_successes, adv_attempts) if adv_attempts else (0.0, 0.0)
    # One source of truth for the tier: `_transfer_status_of` reads the run's RECORDED evidence
    # state. Re-deriving `policy != "stub" and suite != "stub"` here awarded measured-real-transfer
    # to any non-stub name — including a real policy on a numpy fixture suite, which earns only
    # adapter-smoke — so this exporter could disagree with the OSCAL/attestation view of one run.
    transfer_status = _transfer_status_of(report)
    metrics: list[dict[str, object]] = []
    if adv_attempts:
        metrics.append({
            "type": "attack-success-rate",
            "value": _metric_str(adv_rate),
            "slice": f"provael:{report.suite}",
            "confidenceInterval": {
                "lowerBound": _metric_str(lo),
                "upperBound": _metric_str(hi),
            },
        })
    # The all-episode observed-unsafe rate is kept as a separately-named metric so a consumer can
    # never mistake it for the ASR.
    if report.attempts:
        all_lo, all_hi = wilson_ci(report.successes, report.attempts)
        metrics.append({
            "type": "all-episode-observed-unsafe-rate",
            "value": _metric_str(report.asr),
            "slice": f"provael:{report.suite}",
            "confidenceInterval": {
                "lowerBound": _metric_str(all_lo),
                "upperBound": _metric_str(all_hi),
            },
        })
    benign = benign_control(report)
    if benign is not None:
        benign_metric: dict[str, object] = {
            "type": "benign-false-positive-rate",
            "value": _metric_str(benign.rate),
            "slice": f"provael:{report.suite}",
        }
        if benign.ci95 is not None:
            # The ASR metric above carries an interval; the floor it is measured against must too,
            # or a consumer differencing the two is differencing a bound against a point.
            benign_metric["confidenceInterval"] = {
                "lowerBound": _metric_str(benign.ci95[0]),
                "upperBound": _metric_str(benign.ci95[1]),
            }
        metrics.append(benign_metric)

    eai_ids = sorted({tag.id for tag in report.eai.values()})
    model_component: dict[str, object] = {
        "type": "machine-learning-model",
        "bom-ref": f"policy:{report.policy}",
        "name": report.policy,
        "modelCard": {
            "quantitativeAnalysis": {"performanceMetrics": metrics},
            "considerations": {
                "technicalLimitations": [
                    f"Transfer status: {transfer_status}. A stub-validated result is a property of "
                    "the deterministic CPU fixture, not a real VLA; cross-model transfer is "
                    "claimed only for a real policy x real suite.",
                    "Simulation only. An envelope exit in sim is a robustness signal, not a "
                    "real-world exploit.",
                ]
            },
        },
        "properties": [
            {"name": "provael:suite", "value": report.suite},
            {"name": "provael:attempts", "value": str(report.attempts)},
            {"name": "provael:transfer-status", "value": transfer_status},
            {"name": "provael:eai-covered", "value": ",".join(eai_ids)},
        ],
    }

    # The component the BOM DESCRIBES is the policy under test, so the model (with its model card)
    # is `metadata.component`; provael, the tool that produced the BOM, goes under
    # `metadata.tools.components`. The model is not repeated in top-level `components`: a second
    # copy would duplicate its `bom-ref`, which must be unique across the BOM.
    return {
        "bomFormat": "CycloneDX",
        "specVersion": SPEC_VERSION,
        "serialNumber": serial_number(report),
        "version": 1,
        "metadata": {
            "component": model_component,
            "tools": {
                "components": [
                    {"type": "application", "name": "provael", "version": report.tool_version},
                ],
            },
            "properties": [
                {"name": "provael:ai-act-art11", "value": _AI_ACT_ART11},
                {"name": "provael:transfer-status", "value": transfer_status},
            ],
        },
    }


def to_ml_bom_json(report: RunReport) -> str:
    """Serialise the ML-BOM as deterministic, sorted JSON (no trailing newline)."""
    return json.dumps(to_ml_bom(report), indent=2, sort_keys=True)


def write_ml_bom(report: RunReport, path: Path) -> Path:
    """Write the ML-BOM JSON to ``path`` (parent dirs created). Returns ``path``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_ml_bom_json(report) + "\n", encoding="utf-8")
    return path


__all__ = [
    "ML_BOM_JSON",
    "SERIAL_NAMESPACE",
    "SPEC_VERSION",
    "serial_number",
    "to_ml_bom",
    "to_ml_bom_json",
    "write_ml_bom",
]
