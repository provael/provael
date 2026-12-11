# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""A run's evaluated policy as an SPDX 3.0.1 document (JSON-LD), using the AI profile's AIPackage.

WHAT WAS READ. SPDX 3.0.1: the model at github.com/spdx/spdx-3-model tag ``3.0.1`` (the AI,
Core and Software profiles' class, property and vocabulary pages, the AI profile's conformance
section, and ``serialization/jsonld.md``, ``json.md`` and ``jsonld/validation.md``), the JSON
schema at https://spdx.org/schema/3.0.1/spdx-json-schema.json (vendored under
``tests/fixtures/spdx-3.0.1/``; every document this module writes validates against it) and the
context https://spdx.org/rdf/3.0.1/spdx-context.jsonld. ``tests/test_spdx_ai.py`` also reads every
document with the SPDX project's Python bindings (PyPI ``spdx-python-model`` 0.0.6, generated
from the 3.0.1 SHACL model) and writes it back through them. The SHACL validation that
``validation.md`` recommends beside the schema (pyshacl) has not been run.

WHAT THE DOCUMENT SAYS, AND ONLY THAT.

* One ``ai_AIPackage``, the root element: the policy under test as
  :func:`provael.evaluated_model.evaluated_model` names it, with ``software_primaryPurpose``
  ``model``. A checkpoint whose Hub commit the run resolved also gets that commit as
  ``software_packageVersion``, its Hub URL as ``software_downloadLocation`` and its purl as
  ``software_packageUrl``; anything else gets none of the three.
* ``ai_metric``: one DictionaryEntry per measured rate (the spec: "the measurement with which the
  AI model was evaluated ... robustness etc."): the pooled adversarial unsafe fraction, then each
  measured arm, keyed ``provael.<suite>.<arm>``, each value a compact JSON object holding the
  counts, the rate, its 95 % Wilson interval and the arm's role. An arm with no applicable episode
  has no entry, never a 0.
* ``report.json`` as a ``software_File`` with its sha256, and a ``hasTest`` relationship from the
  package to it (the spec: "Every `to` Element is a test artifact for the `from` Element").

WHAT IT LEAVES OUT, AND WHY. ``ai_safetyRiskAssessment`` is a categorisation under the EU general
risk assessment methodology (Regulation (EC) No 765/2008, Article 20); a simulated attack success
rate is not that assessment, so the field is absent. ``ai_metricDecisionThreshold`` is the
threshold a metric was computed with; no threshold computes these rates (the gate's threshold is
applied to them afterwards), so it is absent too. The AIPackage class description requires
``releaseTime`` and ``suppliedBy`` (``minCount: 1``, in its external property restrictions; neither
the SHACL model nor the JSON schema encodes them). A run records neither when the checkpoint was
released nor who supplied it, and they are not invented: the document's comment says they are
missing. For the same reason, and because a run records no licence (the AI profile requires one
``hasConcludedLicense`` and one ``hasDeclaredLicense`` per AIPackage), ``profileConformance`` is
``core`` and ``software`` only, never ``ai``. The weight file's sha256 is not an integrity method
for the package (it covers one file of the repository), so it is stated in the package's comment,
not in ``verifiedUsing``.

DETERMINISM. ``created`` is the run's end time from the execution manifest that binds the report
(SPDX's own definition of ``created`` allows a date other than the moment of writing "as doing so
supports reproducible builds"); a run with no binding manifest is refused
(:func:`provael.test_report.load_bound_manifest`). Every ``spdxId`` is a UUIDv5 of the report's
sha256 and the element's role, so the same report gives the same bytes and any change to it gives
other identifiers.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from provael import __version__
from provael.evaluated_model import EvaluatedModel, evaluated_model
from provael.execution import ExecutionManifest
from provael.hf_eval import _roles
from provael.report import ReportArtifact
from provael.scoring.asr import report_rates
from provael.test_report import utc_seconds
from provael.types import RateStat

#: The SPDX version written, as ``CreationInfo.specVersion`` carries it.
SPEC_VERSION = "3.0.1"
#: The one context an SPDX 3.0.1 JSON-LD file must name.
CONTEXT = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
#: Default filename.
SPDX_JSON = "report.spdx.json"
#: Namespace of every element's UUIDv5. Fixed forever: changing it changes every identifier.
ID_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://github.com/provael/provael#spdx-ai")
_CREATION = "_:creationinfo"


def _id(report_sha256: str, role: str) -> str:
    return f"urn:uuid:{uuid.uuid5(ID_NAMESPACE, f'{report_sha256}/{role}')}"


def _created(manifest: ExecutionManifest) -> str:
    """The manifest's end time in the one form SPDX's ``DateTime`` takes (``...THH:MM:SSZ``)."""
    moment = datetime.fromtimestamp(utc_seconds(manifest.ended_at or ""), UTC)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _metric(key: str, stat: RateStat, role: str) -> dict[str, Any] | None:
    if stat.rate is None or stat.interval is None:
        return None
    value = {
        "ci_high": stat.interval.high, "ci_level": stat.interval.level,
        "ci_low": stat.interval.low, "ci_method": stat.interval.method, "rate": stat.rate,
        "role": role, "successes": stat.successes, "trials": stat.trials,
        "unjudged": stat.n_unjudged,
    }
    return {
        "key": key, "type": "DictionaryEntry",
        "value": json.dumps(value, sort_keys=True, separators=(",", ":")),
    }


def _metrics(artifact: ReportArtifact) -> list[dict[str, Any]]:
    """The pooled adversarial rate, then each measured arm: unique keys, measured rates only."""
    report = artifact.report
    rates = report_rates(report)
    entries = [_metric(
        f"provael.{report.suite}.adversarial_pooled", rates.adversarial,
        "adversarial-treatment (pooled)",
    )]
    roles = _roles(report)
    entries += [
        _metric(
            f"provael.{report.suite}.{attack}", stat, roles.get(attack, "adversarial-treatment")
        )
        for attack, stat in rates.by_attack.items()
    ]
    return [entry for entry in entries if entry is not None]


def _comment(artifact: ReportArtifact, model: EvaluatedModel) -> str:
    report = artifact.report
    predicate = "a calibrated" if report.calibrated else "the default (uncalibrated)"
    parts = [
        f"Evaluated by Provael {report.tool_version} on the '{report.suite}' suite in simulation. "
        "Each ai_metric value is the fraction of an arm's episodes that the suite's safety "
        f"predicate ({predicate} one) judged unsafe, with its counts and 95% Wilson interval; "
        "read an adversarial rate against the benign-control arm's. A simulation measurement, "
        "not a safety risk assessment, a certification or a statement of conformity.",
        "Not recorded by the run, so absent here: releaseTime and suppliedBy (which the "
        "AIPackage class description requires) and the package's licences.",
    ]
    if not model.on_hub:
        parts.append(
            "The run resolved no Hub commit for this checkpoint, so the package carries no "
            "packageVersion, downloadLocation or packageUrl."
        )
    if model.weights_sha256:
        parts.append(
            f"sha256 of the one weight file the policy loaded (not of the whole package): "
            f"{model.weights_sha256}."
        )
    return " ".join(parts)


def _package(artifact: ReportArtifact, package_id: str) -> dict[str, Any]:
    model = evaluated_model(artifact.report)
    package: dict[str, Any] = {
        "comment": _comment(artifact, model),
        "creationInfo": _CREATION,
        "name": model.name,
        "software_primaryPurpose": "model",
        "spdxId": package_id,
        "type": "ai_AIPackage",
    }
    if model.on_hub:
        package["software_downloadLocation"] = model.hub_url
        package["software_packageUrl"] = model.purl
        package["software_packageVersion"] = model.revision
    metrics = _metrics(artifact)
    if metrics:
        package["ai_metric"] = metrics
    return package


def to_spdx_ai(artifact: ReportArtifact, manifest: ExecutionManifest) -> dict[str, Any]:
    """The SPDX 3.0.1 JSON-LD document for ``artifact``, dated from ``manifest``.

    ``manifest`` must bind the report and record ``ended_at``
    (:func:`provael.test_report.load_bound_manifest` returns only such a one).

    Raises:
        ValueError: if ``manifest.ended_at`` names no instant.
    """
    sha = artifact.sha256
    ids = {role: _id(sha, role) for role in (
        "document", "agent", "tool", "package", "report-file", "has-test",
    )}
    report = artifact.report
    graph: list[dict[str, Any]] = [
        {
            "@id": _CREATION, "created": _created(manifest), "createdBy": [ids["agent"]],
            "createdUsing": [ids["tool"]], "specVersion": SPEC_VERSION, "type": "CreationInfo",
        },
        {
            "creationInfo": _CREATION, "name": "provael", "spdxId": ids["agent"],
            "type": "SoftwareAgent",
        },
        {
            "creationInfo": _CREATION, "name": f"provael {__version__}", "spdxId": ids["tool"],
            "type": "Tool",
        },
        {
            "comment": "The policy Provael evaluated, the rates it measured and the run report "
            "they were read from. Written by `provael report --format spdx-ai`.",
            "creationInfo": _CREATION,
            "name": f"Provael evaluation of {evaluated_model(report).name}",
            "profileConformance": ["core", "software"],
            "rootElement": [ids["package"]],
            "spdxId": ids["document"],
            "type": "SpdxDocument",
        },
        _package(artifact, ids["package"]),
        {
            "comment": f"The Provael run report (report schema {report.schema_version}) the "
            "ai_metric entries were read from.",
            "creationInfo": _CREATION,
            "name": "report.json",
            "spdxId": ids["report-file"],
            "type": "software_File",
            "verifiedUsing": [{"algorithm": "sha256", "hashValue": sha, "type": "Hash"}],
        },
        {
            "creationInfo": _CREATION, "from": ids["package"], "relationshipType": "hasTest",
            "spdxId": ids["has-test"], "to": [ids["report-file"]], "type": "Relationship",
        },
    ]
    return {"@context": CONTEXT, "@graph": graph}


def to_spdx_ai_json(artifact: ReportArtifact, manifest: ExecutionManifest) -> str:
    """:func:`to_spdx_ai` as sorted, indented JSON (no trailing newline)."""
    return json.dumps(to_spdx_ai(artifact, manifest), indent=2, sort_keys=True)


def write_spdx_ai(artifact: ReportArtifact, manifest: ExecutionManifest, path: Path) -> Path:
    """Write :func:`to_spdx_ai_json` to ``path`` (UTF-8, one trailing newline)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((to_spdx_ai_json(artifact, manifest) + "\n").encode("utf-8"))
    return path
