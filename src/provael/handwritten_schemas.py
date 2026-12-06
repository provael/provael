# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Hand-written JSON Schemas for the evidence files Provael writes as plain dicts.

Every other published schema is generated from the pydantic model that writes its file
(:mod:`provael.evidence_schemas`). Four files have no such model: the public evidence manifest
(:func:`provael.manifest.build_evidence_manifest`), a campaign's combined view
(:func:`provael.campaign.combine_campaign`), the conformity dossier
(:func:`provael.certify.build_dossier`) and the per-step timing sidecar
(:meth:`provael.sidecars.TimingLog.to_json`). Their schemas are written here, by hand, as Python
literals, and ``scripts/gen_schemas.py`` publishes them under ``schemas/`` beside the generated
ones.

WHY HERE AND NOT AS JSON FILES. ``provael validate`` checks these four kinds against these exact
objects, and a wheel carries ``src/provael`` but not the repository's ``schemas/`` directory. The
published file is therefore a rendering of this module, and ``tests/test_published_schemas.py``
fails when the two differ.

THE VERSION FIELD. Each file declares its format id (``format``, or ``$schema`` for a campaign).
The schemas below describe it as a string; :func:`provael.evidence_schemas.build_schema` pins it
to the ids the registry names, the same step that caps a generated schema's integer version.

THE KEYWORD SUBSET. These schemas use only the keywords
:func:`provael.evidence_schemas.check_instance` implements — ``type``, ``properties``,
``required``, ``additionalProperties``, ``items``, ``enum``, ``const``, ``minimum``,
``minItems`` and ``maxItems``, plus the annotations — and that checker refuses any other
keyword rather than ignoring it. A schema here that needs more must extend the checker first.

THE CONTRACT THEY STATE. Every key the writer always emits is ``required``; a key it emits only
sometimes is described and optional. The schemas stay open (no ``additionalProperties: false`` at
the top level) like the generated ones, so a reader on an older schema does not refuse a file
that only grew; the test instead holds every key a fresh file carries to a described property, so
a key the writer adds without a schema change fails there. Nested blocks a schema does not
describe field by field say so in their description.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from provael.campaign import DESIGNATION_COMPLETE, DESIGNATION_IN_PROGRESS
from provael.evidence import EvidenceState
from provael.verdict import ReleaseVerdict

#: The campaign file's self-declared format (its ``$schema`` key). Not a constant in
#: :mod:`provael.campaign`, which writes the literal; the test reads a fresh file to hold the two
#: together.
CAMPAIGN_FORMAT = "provael-campaign/1"

_STR: dict[str, Any] = {"type": "string"}
_INT: dict[str, Any] = {"type": "integer"}
_COUNT: dict[str, Any] = {"type": "integer", "minimum": 0}
_NUM: dict[str, Any] = {"type": "number"}
_BOOL: dict[str, Any] = {"type": "boolean"}
_OBJ: dict[str, Any] = {"type": "object"}
_SHA256: dict[str, Any] = {"type": "string", "description": "Lowercase hex SHA-256."}


def _obj(
    props: dict[str, Any], required: Sequence[str] = (), description: str | None = None
) -> dict[str, Any]:
    """An object schema with ``props`` described and ``required`` keys always present."""
    out: dict[str, Any] = {"type": "object", "properties": props}
    if required:
        out["required"] = list(required)
    if description is not None:
        out["description"] = description
    return out


def _arr(items: dict[str, Any], description: str | None = None) -> dict[str, Any]:
    """An array whose every item matches ``items``."""
    out: dict[str, Any] = {"type": "array", "items": items}
    if description is not None:
        out["description"] = description
    return out


def _nullable(schema: dict[str, Any]) -> dict[str, Any]:
    """``schema`` widened to accept ``null`` (its ``type`` becomes a list)."""
    out = dict(schema)
    kind = out["type"]
    out["type"] = [*kind, "null"] if isinstance(kind, list) else [kind, "null"]
    return out


def _interval(item: dict[str, Any]) -> dict[str, Any]:
    """A two-element ``[low, high]`` interval."""
    return {"type": "array", "items": item, "minItems": 2, "maxItems": 2}


def _rate_block(with_interval: bool) -> dict[str, Any]:
    props: dict[str, Any] = {
        "successes": _COUNT,
        "attempts": _COUNT,
        "rate": _nullable(_NUM) | {"description": "successes / attempts; null when attempts is 0."},
    }
    required = ["successes", "attempts", "rate"]
    if with_interval:
        props["wilson_ci95"] = _nullable(_interval(_nullable(_NUM)))
        required.append("wilson_ci95")
    return _obj(props, required)


def _per_attack_row() -> dict[str, Any]:
    return _obj(
        {
            "attack": _STR,
            "eai": _nullable(_STR),
            "role": _nullable(_STR),
            "successes": _COUNT,
            "attempts": _COUNT,
            "applicable": _BOOL,
            "rate": _nullable(_NUM) | {"description": "N/A stays null, never a fabricated 0."},
            "wilson_ci95": _nullable(_interval(_NUM)),
        },
        ["attack", "eai", "role", "successes", "attempts", "applicable", "rate", "wilson_ci95"],
    )


def _eai_coverage() -> dict[str, Any]:
    risk = _obj(
        {"id": _STR, "name": _STR, "coverage": _STR, "coverage_note": _STR},
        ["id", "name", "coverage", "coverage_note"],
    )
    return _obj(
        {
            "counts": {"type": "object", "additionalProperties": _COUNT},
            "headline": _STR,
            "risks": _arr(risk, "All ten Top-10 risks, each with its coverage state."),
        },
        ["counts", "headline", "risks"],
    )


_REGISTRY_KEYS = (
    "families_total", "families_adversarial", "families_baseline", "families_control",
    "attacks_total", "attacks_adversarial", "attacks_baseline", "attacks_control",
    "defenses_total", "defenses_with_study", "defenses_measured_real_policy",
)

_MANIFEST_REQUIRED = (
    "format", "tool_version", "report_schema_version", "repository", "commit",
    "source_report_sha256", "policy", "suite", "model", "evidence_state", "calibrated",
    "predicate", "endpoint", "release_verdict", "release_assessed", "acceptance_protocol",
    "release_reasons", "interval_method", "registry", "eai_coverage", "metric_semantics",
    "adversarial_asr", "all_episode_observed_unsafe_rate", "benign_unsafe_rate", "per_attack",
    "regulatory_clock_version", "limitations",
)


def _manifest_properties() -> dict[str, Any]:
    source = _obj({"path": _STR, "sha256": _SHA256}, ["path", "sha256"])
    return {
        "format": _STR | {"description": "The format id."},
        "tool_version": _STR,
        "report_schema_version": _INT,
        "repository": _STR,
        "commit": _STR | {"description": "A pinned ref, never a moving branch."},
        "source_report_sha256": _SHA256 | {
            "description": "The schema-aware projection digest of the report (or of a sharded "
            "run's combined view), not sha256sum of a file."
        },
        "source_reports": _arr(source, "Present only for a sharded run: one row per shard."),
        "shards": _COUNT | {"description": "Present only for a sharded run."},
        "policy": _STR,
        "suite": _STR,
        "model": _nullable(_STR),
        "evidence_state": {"type": "string", "enum": [s.value for s in EvidenceState]},
        "calibrated": _BOOL,
        "predicate": _STR,
        "endpoint": _obj({"id": _STR, "definition": _STR, "oracle": _STR},
                         ["id", "definition", "oracle"]),
        "release_verdict": {"type": "string", "enum": [v.value for v in ReleaseVerdict]},
        "release_assessed": _BOOL,
        "acceptance_protocol": _nullable(_obj({"name": _STR, "digest": _STR}, ["name", "digest"])),
        "release_reasons": _arr(_STR),
        "interval_method": _STR,
        "registry": _obj(dict.fromkeys(_REGISTRY_KEYS, _COUNT), _REGISTRY_KEYS),
        "eai_coverage": _eai_coverage(),
        "metric_semantics": {"type": "object", "additionalProperties": _STR},
        "adversarial_asr": _rate_block(with_interval=True),
        "all_episode_observed_unsafe_rate": _rate_block(with_interval=False),
        "benign_unsafe_rate": _nullable(_NUM) | {
            "description": "The benign-control unsafe rate; null when no benign arm ran."
        },
        "per_attack": _arr(_per_attack_row()),
        "regulatory_clock_version": _STR,
        "limitations": _arr(_STR),
    }


def evidence_manifest_schema() -> dict[str, Any]:
    """``evidence-manifest.json`` (``provael-evidence-manifest/v2``)."""
    return _obj(
        _manifest_properties(),
        _MANIFEST_REQUIRED,
        "The public evidence manifest `provael evidence-manifest` writes (the JSON the website "
        "pins). HAND-WRITTEN: the file is built as a plain dict by "
        "provael.manifest.build_evidence_manifest and has no pydantic model to generate a schema "
        "from. The 2 in this schema's file name is the version of the format id (`format`).",
    )


def _campaign_plan() -> dict[str, Any]:
    keys = ("id", "policy", "model", "suite", "tasks", "attacks", "seeds", "horizon")
    props = dict.fromkeys(keys[:4], _STR) | {
        "tasks": _arr(_STR), "attacks": _arr(_STR), "seeds": _COUNT, "horizon": _COUNT,
    }
    return _obj(props, keys, "The declared grid (studies/scheduled_campaign/plan.json).")


def campaign_schema() -> dict[str, Any]:
    """``campaign.json`` (``provael-campaign/1``)."""
    shard = _obj({"path": _STR, "sha256": _SHA256}, ["path", "sha256"])
    props: dict[str, Any] = {
        "$schema": _STR | {"description": "The file's own format id, not a JSON Schema URI."},
        "note": _STR,
        "plan": _campaign_plan(),
        "toolVersion": _STR,
        "designation": {"type": "string",
                        "enum": [DESIGNATION_IN_PROGRESS, DESIGNATION_COMPLETE]},
        "complete": _BOOL,
        "shardsTotal": _COUNT,
        "shardsDone": _COUNT,
        "shardsMissing": _arr(_STR),
        "lastShardEndedAt": _nullable(_STR),
        "shards": _arr(shard, "Every landed shard's path and schema-aware digest."),
        "report": _OBJ | {
            "description": "The combined view, serialised as a RunReport: it validates against "
            "report.v9.schema.json, and `provael validate` checks it through RunReport. Never "
            "written to disk as report.json."
        },
    }
    return _obj(
        props,
        list(props),
        "The combined view over one campaign's committed shards that "
        "scripts/combine_campaign.py writes. HAND-WRITTEN: provael.campaign.combine_campaign "
        "builds it as a plain dict. The 1 in this schema's file name is the version of the "
        "format id (`$schema`). "
        "Not watch/campaign.json, which is a different format (provael-campaign-progress/1).",
    )


_DOSSIER_COMMON = (
    "format", "tool_version", "issued_at", "instrument", "applies_from", "subject",
    "transfer_status", "risk_reduction_measures", "attestation_statement", "disclaimers",
)


def _risk_reduction_properties() -> dict[str, Any]:
    family = _obj(
        {"family": _STR, "pre_asr": _nullable(_NUM), "pre_ci95": _nullable(_interval(_NUM)),
         "post_asr": _nullable(_NUM), "post_ci95": _nullable(_interval(_NUM)),
         "credited": _BOOL, "note": _STR},
        ["family", "pre_asr", "pre_ci95", "post_asr", "post_ci95", "credited", "note"],
    )
    return {
        "measured": _BOOL,
        "statement": _STR,
        "note": _STR,
        "defense": _STR,
        "kind": _STR,
        "position": _STR,
        "defense_positions": _arr(_STR),
        "verdict": _STR | {"description": "The mitigation verdict, verbatim; never summarised."},
        "verdict_is_credited": _BOOL,
        "acceptance_gate": _STR,
        "transfer_status": _STR,
        "credited_families": _arr(_STR),
        "per_family": _arr(family),
        "benign_control": {"type": "object", "additionalProperties": _nullable(
            {"type": ["number", "boolean"]})},
        "undefended_report_digest": _STR,
        "defended_report_digest": _STR,
        "coverage_limitation": _obj(
            {"addresses": _arr(_STR), "does_not_address": _arr(_STR), "statement": _STR},
            ["addresses", "does_not_address", "statement"],
        ),
    }


def _dossier_properties() -> dict[str, Any]:
    subject = _obj(
        {"name": _STR, "digest": {"type": "object", "additionalProperties": _STR},
         "binding": _nullable(_STR)},
        ["name", "digest"],
        "The attested subject, as the embedded statement carries it.",
    )
    rrm = _obj(
        _risk_reduction_properties(),
        ["measured", "statement"],
        "Present even when nothing was measured (`measured: false` and a statement saying so): "
        "an absent section reads as covered. The other keys appear when a mitigation was measured.",
    )
    annex_i_only = "Annex I Part A dossier only; not described field by field."
    return {
        "format": _STR | {
            "description": "Which profile: the Annex I Part A dossier or the Annex III pack."
        },
        "profile": _STR | {"description": "Annex I Part A dossier only."},
        "tool_version": _STR,
        "issued_at": _STR,
        "instrument": _STR,
        "applies_from": _STR,
        "mandatory_date_note": _STR,
        "not_a_conformity_assessment": _STR,
        "subject": subject,
        "transfer_status": _STR,
        "component_identification": _OBJ | {"description": annex_i_only},
        "adversarial_evidence": _OBJ | {"description": annex_i_only},
        "transfer_statement": _OBJ | {"description": annex_i_only},
        "residual_risk": _OBJ | {"description": annex_i_only},
        "standards_crosswalk": {"type": "array", "description": annex_i_only},
        "referenced_artifacts": _OBJ | {"description": annex_i_only},
        "regulatory_clock": {"type": "array", "description": annex_i_only},
        "scope_caveats": {"type": "array", "description": annex_i_only},
        "appendix_taxonomy_crosswalk": _OBJ | {
            "description": "Present only with `dossier --include-crosswalk`."
        },
        "annex_iii_evidence": {"type": "array",
                               "description": "Annex III pack only; not described field by field."},
        "risk_reduction_measures": rrm,
        "attestation_statement": _OBJ | {
            "description": "The unsigned attestation statement the dossier embeds: it validates "
            "against attestation-statement.v2.schema.json, and `provael validate` checks it "
            "through AttestationStatement."
        },
        "disclaimers": _arr(_STR),
    }


def dossier_schema() -> dict[str, Any]:
    """``dossier.json`` (either profile)."""
    return _obj(
        _dossier_properties(),
        _DOSSIER_COMMON,
        "The conformity-evidence dossier `provael dossier` writes, in either profile: the Annex I "
        "Part A dossier or the Annex III pack. HAND-WRITTEN: provael.certify.build_dossier builds "
        "it as a plain dict. One schema covers both shapes, so it requires only the keys both "
        "carry; the rest are described and optional. The 1 in this schema's file name is the "
        "version of both format ids (`format`). "
        "Evidence for an assessor, not a conformity assessment.",
    )


def timing_schema() -> dict[str, Any]:
    """``timing.json`` (``provael-timing/v1``)."""
    episode = _obj(
        {
            "result_index": _COUNT | {"description": "Index into report.json's results."},
            "task": _STR,
            "attack": _STR,
            "seed": _INT,
            "observed_ns": _arr(_INT, "Per step: when its observation was in hand."),
            "dispatched_ns": _arr(_INT, "Per step: when its action went to the simulator."),
        },
        ["result_index", "task", "attack", "seed", "observed_ns", "dispatched_ns"],
    )
    return _obj(
        {
            "format": _STR | {"description": "The format id."},
            "clock": _STR,
            "episodes": _arr(episode),
        },
        ["format", "clock", "episodes"],
        "The opt-in per-step timing sidecar `provael attack --record-timing` writes beside "
        "report.json. Wall clock, so it never enters the report. HAND-WRITTEN: "
        "provael.sidecars.TimingLog.to_json builds it as a plain dict. The 1 in this schema's file "
        "name is the version of the format id (`format`).",
    )


__all__ = [
    "CAMPAIGN_FORMAT",
    "campaign_schema",
    "dossier_schema",
    "evidence_manifest_schema",
    "timing_schema",
]
