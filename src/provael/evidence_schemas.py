# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The evidence files Provael reads and writes, their published JSON Schemas, and validation.

ONE REGISTRY. :data:`KINDS` names every file kind with a published schema under ``schemas/``:
what the file is, the file names it goes by, the schema's version, and where the schema comes
from. ``scripts/gen_schemas.py`` writes the schemas from it, ``provael validate`` detects and
checks files with it, and ``tests/test_published_schemas.py`` holds each schema to a real
instance. A kind added here is published, validated and tested in one move.

WHERE A SCHEMA COMES FROM. Generated from the pydantic model that writes (or, for an input,
reads) the file wherever one exists, so the contract cannot describe a model that has moved.
Four files are written as plain dicts with no model; their schemas are hand-written in
:mod:`provael.handwritten_schemas` and say so in their ``description``.

HOW A FILE IS VALIDATED. A model-backed kind is loaded through its model in pydantic's default mode
(``model_validate_json`` for JSON, ``model_validate`` for YAML), the same loading provael applies to
the files it reads back, so the model's cross-field rules apply too (a numerator above its
denominator, a date written more finely than its precision). A hand-written kind is checked against
its schema object by :func:`check_instance`, which implements only the keywords those schemas use
and refuses any other. Either way the declared version or format id must be one the schema
documents: a file from a newer Provael is refused rather than read as a format it is not. The
``jsonschema`` package is a dev dependency, not a runtime one, so nothing here imports it.

NAMING. ``<kind>.v<N>.schema.json``, ``$id`` under :data:`SCHEMA_BASE`. ``N`` is the artifact's
own version where it carries one (``schema_version``, ``manifest_schema_version``, or the ``/vN``
of a format id). A kind whose file carries no version starts at 1, and its description says that
the file cannot tell a reader which revision it follows.
"""

from __future__ import annotations

import copy
import fnmatch
import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ValidationError

from provael import handwritten_schemas as hand
from provael.attest import (
    STATEMENT_FORMAT,
    TRUST_STORE_FORMAT,
    AttestationBundle,
    AttestationStatement,
    TrustStore,
)
from provael.certify import ANNEX_III_PACK_FORMAT, DOSSIER_FORMAT
from provael.compliance import ComplianceReport
from provael.config import RunConfig
from provael.defenses.measure import MITIGATION_FORMAT, MitigationReport
from provael.execution import EXECUTION_MANIFEST_VERSION, ExecutionManifest
from provael.integrity import INTEGRITY_FORMAT, CheckpointIntegrity
from provael.leaderboard import Leaderboard
from provael.manifest import EVIDENCE_MANIFEST_FORMAT
from provael.regression import RegressionAttestation, RegressionDiff
from provael.sidecars import TIMING_FORMAT
from provael.types import RunReport
from provael.verdict import AcceptanceProtocol, ReleaseDecision

#: Where every published schema's ``$id`` lives. Raw URLs on ``main``: a superseded schema stays
#: committed, because deleting one 404s every consumer that pinned it.
SCHEMA_BASE = "https://raw.githubusercontent.com/provael/provael/main/schemas"
JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"

#: Errors reported per file before the rest are summarised as a count.
MAX_ERRORS = 8


@dataclass(frozen=True)
class EvidenceKind:
    """One file kind with a published schema.

    Exactly one of ``model`` and ``handwritten`` is set. ``version_field`` names the property
    that carries the file's own version: an integer the schema caps at ``version``, or a format id
    the schema pins to ``formats``. ``nested`` names embedded objects that ``provael validate``
    also checks through their own model, which a hand-written schema types only as an object.
    """

    name: str
    version: int
    summary: str
    filenames: tuple[str, ...] = ()
    model: type[BaseModel] | None = None
    mode: Literal["serialization", "validation"] = "serialization"
    handwritten: Callable[[], dict[str, Any]] | None = None
    version_field: str | None = None
    formats: tuple[str, ...] = ()
    nested: tuple[tuple[str, type[BaseModel]], ...] = ()
    yaml_ok: bool = False
    unversioned_note: bool = False

    @property
    def schema_file(self) -> str:
        """The published file name, ``<name>.v<version>.schema.json``."""
        return f"{self.name}.v{self.version}.schema.json"

    @property
    def schema_id(self) -> str:
        """The published ``$id``."""
        return f"{SCHEMA_BASE}/{self.schema_file}"


_UNVERSIONED = (
    " The file carries no version of its own, so v{version} is this schema's first published "
    "revision: pin the schema's $id, because the file cannot say which revision it follows."
)

KINDS: tuple[EvidenceKind, ...] = (
    EvidenceKind(
        "report", 9, "report.json, the run report (`provael attack`)", ("report.json",),
        model=RunReport, version_field="schema_version",
    ),
    EvidenceKind(
        "execution-manifest", EXECUTION_MANIFEST_VERSION,
        "execution-manifest.json, runtime provenance bound to report.json by digest",
        ("execution-manifest.json",), model=ExecutionManifest,
        version_field="manifest_schema_version",
    ),
    EvidenceKind(
        "decision", 1, "report.decision.json, the release decision under a named protocol",
        ("report.decision.json",), model=ReleaseDecision, unversioned_note=True,
    ),
    EvidenceKind(
        "compliance", 1, "report.compliance.json, the compliance-evidence crosswalk",
        ("report.compliance.json",), model=ComplianceReport, unversioned_note=True,
    ),
    EvidenceKind(
        "timing", 1, "timing.json, the opt-in per-step timing sidecar",
        ("timing.json",), handwritten=hand.timing_schema, version_field="format",
        formats=(TIMING_FORMAT,),
    ),
    EvidenceKind(
        "attestation", 2,
        "attestation.json, the attestation bundle (`provael attest`). The envelope carries no "
        "version of its own and is the same shape around a v1 or a v2 statement; the 2 is the "
        "version of the statement format provael issues today",
        ("attestation.json", "attestation.*.json", "*.attestation.json"), model=AttestationBundle,
    ),
    EvidenceKind(
        "attestation-statement", 2,
        "the provael-attestation/v2 statement inside an attestation bundle's payload "
        "(base64-decoded). A v1 statement (issued up to 0.44) is not described: its regulatory "
        "clock predates the required `date_precision`, and `provael attest --verify` still "
        "verifies it",
        model=AttestationStatement, version_field="format", formats=(STATEMENT_FORMAT,),
    ),
    EvidenceKind(
        "trust-store", 1, "a local trust store of signer keys (`attest --trust-store`)",
        ("trust.json", "trust-store.json"), model=TrustStore, mode="validation",
        version_field="format", formats=(TRUST_STORE_FORMAT,),
    ),
    EvidenceKind(
        "dossier", 1, "dossier.json, the conformity-evidence dossier (`provael dossier`)",
        ("dossier.json",), handwritten=hand.dossier_schema, version_field="format",
        formats=(DOSSIER_FORMAT, ANNEX_III_PACK_FORMAT),
        nested=(("attestation_statement", AttestationStatement),),
    ),
    EvidenceKind(
        "evidence-manifest", 2, "evidence-manifest.json, the public evidence manifest",
        ("evidence-manifest.json",), handwritten=hand.evidence_manifest_schema,
        version_field="format", formats=(EVIDENCE_MANIFEST_FORMAT,),
    ),
    EvidenceKind(
        "mitigation", 1, "report.mitigation.json, a defense's measured effect",
        ("report.mitigation.json",), model=MitigationReport, version_field="format",
        formats=(MITIGATION_FORMAT,),
    ),
    EvidenceKind(
        "regression", 1, "report.regression.json, the candidate-vs-baseline regression diff",
        ("report.regression.json",), model=RegressionDiff, unversioned_note=True,
    ),
    EvidenceKind(
        "regression-attestation", 1,
        "report.regression.attestation.json, the signed regression envelope",
        ("report.regression.attestation.json",), model=RegressionAttestation,
        unversioned_note=True,
    ),
    EvidenceKind(
        "checkpoint-integrity", 1,
        "checkpoint-integrity.json, the supply-chain record (`verify-checkpoint`)",
        ("checkpoint-integrity.json",), model=CheckpointIntegrity, version_field="format",
        formats=(INTEGRITY_FORMAT,),
    ),
    EvidenceKind(
        "campaign", 1, "campaign.json, a campaign's combined view over its shards",
        ("campaign.json",), handwritten=hand.campaign_schema, version_field="$schema",
        formats=(hand.CAMPAIGN_FORMAT,), nested=(("report", RunReport),),
    ),
    EvidenceKind(
        "leaderboard", 7, "leaderboard.json, the public board", ("leaderboard.json",),
        model=Leaderboard, version_field="schema_version",
    ),
    EvidenceKind(
        "acceptance-protocol", 1, "an acceptance protocol, YAML or JSON (`--protocol`)",
        ("*protocol*.yml", "*protocol*.yaml", "*protocol*.json"), model=AcceptanceProtocol,
        mode="validation", yaml_ok=True, unversioned_note=True,
    ),
    EvidenceKind(
        "recipe", 1, "a run recipe, YAML (`attack --recipe`): any subset of the run config",
        model=RunConfig, mode="validation", yaml_ok=True, unversioned_note=True,
    ),
)

#: File names that are third-party formats with schemas of their own; ``provael validate``
#: names the standard instead of guessing.
EXTERNAL_FORMATS: dict[str, str] = {
    "*.schema.json": "JSON Schema",
    "*.sarif": "SARIF 2.1.0 (OASIS)",
    "*.oscal.json": "NIST OSCAL",
    "*.mlbom.json": "CycloneDX",
    "*.avid.json": "AVID",
}


def kind_named(name: str) -> EvidenceKind | None:
    """The kind called ``name``, or None."""
    return next((k for k in KINDS if k.name == name), None)


def detect_kind(path: Path) -> EvidenceKind | None:
    """The kind a file's NAME declares, or None.

    An exact name wins over a pattern (``report.regression.attestation.json`` is a regression
    attestation, not an ``*.attestation.json`` bundle); among patterns, the first in
    :data:`KINDS` order. A third-party format's name (:data:`EXTERNAL_FORMATS`, including a
    published ``*.schema.json``, which ``attestation.*.json`` would otherwise match) is never a
    kind. By name only: the content is never sniffed, so a file named for one kind is validated
    as that kind, and a renamed file needs an explicit kind.
    """
    exact = next((k for k in KINDS if path.name in k.filenames), None)
    if exact is not None:
        return exact
    if external_format(path) is not None:
        return None
    return next(
        (k for k in KINDS for pattern in k.filenames if fnmatch.fnmatchcase(path.name, pattern)),
        None,
    )


def external_format(path: Path) -> str | None:
    """The third-party standard a file's name says it follows, or None."""
    matches = (
        std for pattern, std in EXTERNAL_FORMATS.items() if fnmatch.fnmatchcase(path.name, pattern)
    )
    return next(matches, None)


# --------------------------------------------------------------------------------------------
# Building the published schema.
# --------------------------------------------------------------------------------------------

def _version_note(kind: EvidenceKind) -> str:
    if kind.formats:
        return (
            f"This schema accepts the format id {' or '.join(kind.formats)} and refuses any other "
            "value, so a file in a format it does not describe fails rather than validating "
            "silently."
        )
    return (
        f"This schema documents version {kind.version}; it accepts artifacts declaring "
        f"{kind.version} or lower, because every bump so far has been additive with defaults. It "
        "refuses a higher version rather than silently validating a format it does not describe."
    )


def _pin_version(kind: EvidenceKind, doc: dict[str, Any]) -> None:
    """Cap (integer) or pin (format id) the version property in ``doc``, in place."""
    if kind.version_field is None:
        return
    prop = doc.get("properties", {}).get(kind.version_field)
    if prop is None:
        raise ValueError(f"{kind.name}: no property {kind.version_field!r} to pin the version on")
    if kind.formats:
        prop["enum"] = list(kind.formats)
    else:
        prop["maximum"] = kind.version
    prop["description"] = " ".join(filter(None, [prop.get("description"), _version_note(kind)]))


def _provenance(kind: EvidenceKind) -> str:
    """The ``$comment``: what the file is, where the schema comes from, and its version rule."""
    if kind.model is not None:
        source = (
            f"Generated by scripts/gen_schemas.py from the pydantic model "
            f"{kind.model.__module__}.{kind.model.__name__} ({kind.mode} mode)."
        )
    else:
        source = "Hand-written in provael.handwritten_schemas: the file has no pydantic model."
    note = _UNVERSIONED.format(version=kind.version) if kind.unversioned_note else ""
    return f"Describes {kind.summary}. {source}{note}"


def build_schema(kind: EvidenceKind) -> dict[str, Any]:
    """The published schema document for ``kind``: generated or hand-written, version-pinned.

    Pure: the same models and the same :mod:`provael.handwritten_schemas` give the same document.
    A generated schema keeps the model's own ``title`` and ``description`` (its docstring); the
    provenance goes in ``$comment``, which is an annotation and constrains nothing.
    """
    if kind.model is not None:
        body = kind.model.model_json_schema(mode=kind.mode)
    else:
        assert kind.handwritten is not None  # noqa: S101 - KINDS sets exactly one source
        body = copy.deepcopy(kind.handwritten())
    doc: dict[str, Any] = {
        "$schema": JSON_SCHEMA_DIALECT,
        "$id": kind.schema_id,
        "$comment": _provenance(kind),
        "title": f"provael {kind.name} (v{kind.version})",
        **body,
    }
    _pin_version(kind, doc)
    return doc


def render_schema(kind: EvidenceKind) -> str:
    """The exact bytes ``scripts/gen_schemas.py`` writes for ``kind`` (sorted, indented)."""
    return json.dumps(build_schema(kind), indent=2, sort_keys=True) + "\n"


# --------------------------------------------------------------------------------------------
# The keyword-subset checker for the hand-written schemas.
# --------------------------------------------------------------------------------------------

class UnsupportedSchemaError(ValueError):
    """A schema uses a keyword :func:`check_instance` does not implement."""


_ANNOTATIONS = frozenset(
    {"$schema", "$id", "$comment", "title", "description", "default", "examples"}
)
_KEYWORDS = frozenset({
    "type", "properties", "required", "additionalProperties", "items", "enum", "const",
    "minimum", "minItems", "maxItems",
})


def _is_number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _is_integer(value: object) -> bool:
    """2020-12: an integer is any number with a zero fractional part, so 1.0 is one."""
    if isinstance(value, bool):
        return False
    return isinstance(value, int) or (isinstance(value, float) and value.is_integer())


_TYPES: dict[str, Callable[[object], bool]] = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
    "number": _is_number,
    "integer": _is_integer,
}


def _where(path: str) -> str:
    return path or "<root>"


def _type_error(value: object, schema: dict[str, Any], path: str) -> str | None:
    wanted = schema.get("type")
    if wanted is None:
        return None
    names: list[str] = wanted if isinstance(wanted, list) else [wanted]
    if any(_TYPES[n](value) for n in names):
        return None
    return f"{_where(path)}: {value!r} is not of type {' or '.join(names)}"


def _check_scalar(value: object, schema: dict[str, Any], path: str) -> list[str]:
    """``enum``, ``const`` and ``minimum``."""
    errors: list[str] = []
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{_where(path)}: {value!r} is not one of {schema['enum']}")
    if "const" in schema and value != schema["const"]:
        errors.append(f"{_where(path)}: {value!r} is not {schema['const']!r}")
    minimum = schema.get("minimum")
    if (
        minimum is not None and _is_number(value) and isinstance(value, int | float)
        and value < minimum
    ):
        errors.append(f"{_where(path)}: {value!r} is less than the minimum {minimum}")
    return errors


def _check_object(value: dict[str, Any], schema: dict[str, Any], path: str) -> list[str]:
    errors = [
        f"{_where(path)}: {key!r} is a required property"
        for key in schema.get("required", ()) if key not in value
    ]
    props: dict[str, Any] = schema.get("properties", {})
    extra = schema.get("additionalProperties", True)
    for key, item in value.items():
        child = f"{path}/{key}"
        if key in props:
            errors += check_instance(item, props[key], child)
        elif extra is False:
            errors.append(f"{_where(path)}: additional property {key!r} is not allowed")
        elif isinstance(extra, dict):
            errors += check_instance(item, extra, child)
    return errors


def _check_array(value: list[Any], schema: dict[str, Any], path: str) -> list[str]:
    errors: list[str] = []
    if "minItems" in schema and len(value) < schema["minItems"]:
        errors.append(f"{_where(path)}: fewer than {schema['minItems']} items")
    if "maxItems" in schema and len(value) > schema["maxItems"]:
        errors.append(f"{_where(path)}: more than {schema['maxItems']} items")
    if "items" in schema:
        for i, item in enumerate(value):
            errors += check_instance(item, schema["items"], f"{path}/{i}")
    return errors


def check_instance(value: object, schema: dict[str, Any], path: str = "") -> list[str]:
    """Every way ``value`` fails ``schema``, as ``"<json-pointer>: <message>"`` lines.

    Implements exactly the keywords in :data:`_KEYWORDS` with JSON Schema 2020-12 semantics, and
    raises :class:`UnsupportedSchemaError` on any keyword outside them and the annotations, so a
    constraint this checker cannot evaluate is never passed silently. A value of the wrong type
    reports that alone. Not a general validator: with the ``jsonschema`` package installed,
    validate against the published file instead.
    """
    unknown = set(schema) - _KEYWORDS - _ANNOTATIONS
    if unknown:
        raise UnsupportedSchemaError(f"unsupported schema keyword(s) {sorted(unknown)} at {path!r}")
    wrong_type = _type_error(value, schema, path)
    if wrong_type is not None:
        return [wrong_type]
    errors = _check_scalar(value, schema, path)
    if isinstance(value, dict):
        errors += _check_object(value, schema, path)
    elif isinstance(value, list):
        errors += _check_array(value, schema, path)
    return errors


# --------------------------------------------------------------------------------------------
# Validating a file.
# --------------------------------------------------------------------------------------------

class UnreadableEvidenceError(OSError):
    """The file could not be read at all (missing, a directory, no permission)."""


def _parse(kind: EvidenceKind, data: bytes, suffix: str) -> object:
    """The file's content: YAML where the kind takes YAML and the name says so, else JSON."""
    if kind.yaml_ok and suffix.lower() in {".yml", ".yaml"}:
        return yaml.safe_load(data.decode("utf-8"))
    return json.loads(data)


def _pydantic_errors(exc: ValidationError, prefix: str = "") -> list[str]:
    return [
        f"{prefix}/{'/'.join(str(p) for p in e['loc'])}: {e['msg']}" if e["loc"]
        else f"{_where(prefix)}: {e['msg']}"
        for e in exc.errors()
    ]


def _version_errors(kind: EvidenceKind, content: object) -> list[str]:
    """The declared version or format id, held to what the schema documents."""
    if kind.version_field is None or not isinstance(content, dict):
        return []
    if kind.version_field not in content:
        return []
    declared = content[kind.version_field]
    if kind.formats and declared not in kind.formats:
        return [f"/{kind.version_field}: {declared!r} is not one of {list(kind.formats)}"]
    if not kind.formats and isinstance(declared, int) and declared > kind.version:
        return [
            f"/{kind.version_field}: {declared} is newer than the v{kind.version} this provael "
            "documents; validate it with a newer provael"
        ]
    return []


def _model_errors(kind: EvidenceKind, data: bytes, content: object, is_yaml: bool) -> list[str]:
    assert kind.model is not None  # noqa: S101 - only called for model-backed kinds
    try:
        if is_yaml:
            kind.model.model_validate(content)
        else:
            kind.model.model_validate_json(data)
    except ValidationError as exc:
        return _pydantic_errors(exc)
    return []


def _nested_errors(kind: EvidenceKind, content: object) -> list[str]:
    errors: list[str] = []
    if not isinstance(content, dict):
        return errors
    for key, model in kind.nested:
        if isinstance(content.get(key), dict):
            try:
                model.model_validate(content[key])
            except ValidationError as exc:
                errors += _pydantic_errors(exc, f"/{key}")
    return errors


def validate_bytes(kind: EvidenceKind, data: bytes, suffix: str = ".json") -> list[str]:
    """Every problem with ``data`` read as ``kind``; empty when it is valid.

    A file that does not parse is invalid, not unreadable: its bytes were read, and they are not
    a ``kind``. ``suffix`` decides YAML vs JSON for the kinds that accept YAML.
    """
    is_yaml = kind.yaml_ok and suffix.lower() in {".yml", ".yaml"}
    try:
        content = _parse(kind, data, suffix)
    except (ValueError, yaml.YAMLError) as exc:
        return [f"<root>: not {'YAML' if is_yaml else 'JSON'} ({exc})"]
    # The declared version first: "this is another format" explains every error after it.
    errors = _version_errors(kind, content)
    if kind.model is not None:
        errors += _model_errors(kind, data, content, is_yaml)
    else:
        assert kind.handwritten is not None  # noqa: S101 - KINDS sets exactly one source
        errors += check_instance(content, build_schema(kind))
    errors += _nested_errors(kind, content)
    return list(dict.fromkeys(errors))


def validate_file(path: Path, kind: EvidenceKind) -> list[str]:
    """:func:`validate_bytes` over ``path``; raises :class:`UnreadableEvidenceError` on I/O."""
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise UnreadableEvidenceError(f"{path}: {exc.strerror or exc}") from exc
    return validate_bytes(kind, data, path.suffix)


def summarise(errors: Sequence[str], limit: int = MAX_ERRORS) -> list[str]:
    """At most ``limit`` errors, then one line counting the rest."""
    shown = list(errors[:limit])
    if len(errors) > limit:
        shown.append(f"... and {len(errors) - limit} more")
    return shown


__all__ = [
    "EXTERNAL_FORMATS",
    "JSON_SCHEMA_DIALECT",
    "KINDS",
    "MAX_ERRORS",
    "SCHEMA_BASE",
    "EvidenceKind",
    "UnreadableEvidenceError",
    "UnsupportedSchemaError",
    "build_schema",
    "check_instance",
    "detect_kind",
    "external_format",
    "kind_named",
    "render_schema",
    "summarise",
    "validate_bytes",
    "validate_file",
]
