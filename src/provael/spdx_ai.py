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
  :func:`provael.evaluated_model.evaluated_model` names it (a checkpoint recorded as a local path
  by its base name only), with ``software_primaryPurpose`` ``model``. A checkpoint whose Hub
  commit the run resolved also gets that commit as ``software_packageVersion``, the repository
  pinned at that commit (``https://huggingface.co/<repo>/tree/<commit>``) as
  ``software_downloadLocation`` and its purl as ``software_packageUrl``; anything else gets none of
  the three.
* ``ai_metric``: one DictionaryEntry per measured rate (the spec: "the measurement with which the
  AI model was evaluated ... robustness etc."): the pooled adversarial unsafe fraction, then each
  measured arm, keyed ``provael.<suite>.<arm>``, each value a compact JSON object holding the
  counts, the rate, its 95 % Wilson interval and the arm's role. An arm with no applicable episode
  has no entry, never a 0.
* ``report.json`` as a ``software_File`` with its sha256, and a ``hasTest`` relationship from the
  package to it (the spec: "Every `to` Element is a test artifact for the `from` Element").
* The package's comment states the run's evidence state and transfer status, and for a run that
  is not a real policy measured on a real simulator the ML-BOM's fixture sentence, so a stub run
  never reads as a model's evaluation.
* ``suppliedBy`` (an ``Agent``) and ``releaseTime`` only when the caller states them
  (``supplier``, ``release_time``): a run records neither.

WHAT IT LEAVES OUT, AND WHY. ``ai_safetyRiskAssessment`` is a categorisation under the EU general
risk assessment methodology (Regulation (EC) No 765/2008, Article 20); a simulated attack success
rate is not that assessment, so the field is absent. ``ai_metricDecisionThreshold`` is the
threshold a metric was computed with; no threshold computes these rates (the gate's threshold is
applied to them afterwards), so it is absent too.

The AIPackage class carries five external property restrictions (``minCount: 1``; neither the
SHACL model nor the JSON schema encodes them, so no validator here reports them):
``releaseTime``, ``suppliedBy``, ``software_downloadLocation``, ``software_packageVersion`` and
``software_primaryPurpose``. They belong to the class, so they hold whatever
``profileConformance`` says. ``primaryPurpose`` is always met; ``downloadLocation`` and
``packageVersion`` only for a checkpoint whose Hub commit the run resolved; ``releaseTime`` and
``suppliedBy`` only when the caller states them. None is invented, and the package's comment
lists every one the document does not meet. Separately, the AI profile adds two rules of its own,
one ``hasConcludedLicense`` and one ``hasDeclaredLicense`` relationship per AIPackage; a run
records no licence, so ``profileConformance`` is ``core`` and ``software`` only, never ``ai``. The
weight file's sha256 is not an integrity method for the package (it covers one file of the
repository), so it is stated in the package's comment, with the file it covers, not in
``verifiedUsing``.

DETERMINISM. ``created`` is the run's end time from the execution manifest that binds the report
(SPDX's own definition of ``created`` allows a date other than the moment of writing "as doing so
supports reproducible builds"); a run with no binding manifest is refused
(:func:`provael.test_report.load_bound_manifest`). Every ``spdxId`` is a UUIDv5 of the report's
sha256 and the element's role, so the same report gives the same identifiers and any change to it
gives others; the ``Tool`` element's role also carries the Provael version, so two versions'
documents never give two different Tools one identifier. The same run exported by the same
Provael version gives the same bytes.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from provael import __version__
from provael.evaluated_model import LOCAL_PATH_NOTE, EvaluatedModel, evaluated_model, evidence_line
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


@dataclass(frozen=True)
class Statements:
    """What the caller states about the package because a run records neither.

    ``supplier`` names who supplied the checkpoint (written as an SPDX ``Agent``, claiming neither
    a person nor an organization); ``release_time`` is when it was released, an ISO-8601 time with
    a UTC offset.
    """

    supplier: str | None = None
    release_time: str | None = None


def _id(report_sha256: str, role: str) -> str:
    return f"urn:uuid:{uuid.uuid5(ID_NAMESPACE, f'{report_sha256}/{role}')}"


def spdx_datetime(stamp: str) -> str:
    """``stamp`` in the one form SPDX's ``DateTime`` takes (``YYYY-MM-DDTHH:MM:SSZ``).

    Raises:
        ValueError: if ``stamp`` does not parse or names no UTC offset.
    """
    return datetime.fromtimestamp(utc_seconds(stamp), UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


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


def unmet_restrictions(model: EvaluatedModel, statements: Statements) -> list[str]:
    """The AIPackage class restrictions (``minCount: 1``) the document does not meet."""
    unmet = []
    if statements.release_time is None:
        unmet.append("releaseTime")
    if statements.supplier is None:
        unmet.append("suppliedBy")
    if not model.on_hub:
        unmet += ["software_downloadLocation", "software_packageVersion"]
    return unmet


def _comment(artifact: ReportArtifact, model: EvaluatedModel, statements: Statements) -> str:
    report = artifact.report
    predicate = "calibrated" if report.calibrated else "default, uncalibrated"
    parts = [
        f"Evaluated by Provael {report.tool_version} on the '{report.suite}' suite in simulation. "
        "Each ai_metric value is the fraction of an arm's episodes that the suite's "
        f"{predicate} safety predicate judged unsafe, with its counts and 95% Wilson interval; "
        "read an adversarial rate against the benign-control arm's. A simulation measurement, "
        "not a safety risk assessment, a certification or a statement of conformity.",
        evidence_line(report),
    ]
    unmet = unmet_restrictions(model, statements)
    if unmet:
        parts.append(
            "The AIPackage class requires (minCount 1) and this document does not carry, because "
            f"the run does not record them: {', '.join(unmet)}."
        )
    parts.append(
        "The document carries no licence for the package, since the run records none, and so "
        "does not claim the AI profile."
    )
    if model.local_path:
        parts.append(f"The name is a base name: {LOCAL_PATH_NOTE}.")
    if model.weights_sha256:
        parts.append(
            f"sha256 of the one weight file the policy loaded, {model.weights_file} (not of the "
            f"whole package): {model.weights_sha256}."
        )
    return " ".join(parts)


def _package(
    artifact: ReportArtifact, ids: dict[str, str], statements: Statements
) -> dict[str, Any]:
    model = evaluated_model(artifact.report)
    package: dict[str, Any] = {
        "comment": _comment(artifact, model, statements),
        "creationInfo": _CREATION,
        "name": model.name,
        "software_primaryPurpose": "model",
        "spdxId": ids["package"],
        "type": "ai_AIPackage",
    }
    if model.on_hub:
        package["software_downloadLocation"] = model.hub_tree_url
        package["software_packageUrl"] = model.purl
        package["software_packageVersion"] = model.revision
    if statements.release_time is not None:
        package["releaseTime"] = spdx_datetime(statements.release_time)
    if statements.supplier is not None:
        package["suppliedBy"] = ids["supplier"]
    metrics = _metrics(artifact)
    if metrics:
        package["ai_metric"] = metrics
    return package


def _supplier(ids: dict[str, str], statements: Statements) -> list[dict[str, Any]]:
    if statements.supplier is None:
        return []
    return [{
        "comment": "Stated by the publisher of this document; the run does not record it.",
        "creationInfo": _CREATION, "name": statements.supplier, "spdxId": ids["supplier"],
        "type": "Agent",
    }]


def _header(
    artifact: ReportArtifact, manifest: ExecutionManifest, ids: dict[str, str]
) -> list[dict[str, Any]]:
    """The creation info, who and what wrote the document, and the document itself."""
    return [
        {
            "@id": _CREATION, "created": spdx_datetime(manifest.ended_at or ""),
            "createdBy": [ids["agent"]], "createdUsing": [ids["tool"]],
            "specVersion": SPEC_VERSION, "type": "CreationInfo",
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
            "name": f"Provael evaluation of {evaluated_model(artifact.report).name}",
            "profileConformance": ["core", "software"],
            "rootElement": [ids["package"]],
            "spdxId": ids["document"],
            "type": "SpdxDocument",
        },
    ]


def to_spdx_ai(
    artifact: ReportArtifact, manifest: ExecutionManifest, statements: Statements | None = None
) -> dict[str, Any]:
    """The SPDX 3.0.1 JSON-LD document for ``artifact``, dated from ``manifest``.

    ``manifest`` must bind the report and record ``ended_at``
    (:func:`provael.test_report.load_bound_manifest` returns only such a one); ``statements``
    are the caller's word on what the run does not record.

    Raises:
        ValueError: if ``manifest.ended_at`` or a stated release time names no instant, or a
            stated supplier is blank.
    """
    statements = statements or Statements()
    if statements.supplier is not None and not statements.supplier.strip():
        raise ValueError("a stated supplier must not be blank")
    sha = artifact.sha256
    ids = {role: _id(sha, role) for role in (
        "document", "agent", "package", "report-file", "has-test",
    )}
    # Seeded with what they name, so two versions or two suppliers never share an identifier.
    ids["tool"] = _id(sha, f"tool/{__version__}")
    ids["supplier"] = _id(sha, f"supplier/{statements.supplier}")
    report = artifact.report
    graph: list[dict[str, Any]] = [
        *_header(artifact, manifest, ids),
        _package(artifact, ids, statements),
        *_supplier(ids, statements),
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


def to_spdx_ai_json(
    artifact: ReportArtifact, manifest: ExecutionManifest, statements: Statements | None = None
) -> str:
    """:func:`to_spdx_ai` as sorted, indented JSON (no trailing newline)."""
    return json.dumps(to_spdx_ai(artifact, manifest, statements), indent=2, sort_keys=True)


def write_spdx_ai(text: str, path: Path) -> Path:
    """Write a document from :func:`to_spdx_ai_json` to ``path`` (UTF-8, one trailing newline)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((text + "\n").encode("utf-8"))
    return path
