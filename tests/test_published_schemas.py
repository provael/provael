# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Every committed artifact validates against the published JSON Schema for its format.

WHY THESE SCHEMAS EXIST. A third party submitting a run had no machine-checkable contract for
`report.json` or `leaderboard.json`. The whole 475-file tree carried three `$schema` keys and none
of them described the two artifacts the project asks outsiders to produce. "Open submission queue"
with zero external rows and no schema is not an open queue; it is an invitation to guess.

WHY THEY ARE GENERATED FROM THE MODELS, NOT WRITTEN FROM THE ARTIFACTS. A schema inferred from
today's files describes today's files. Generated from `RunReport` / `Leaderboard` it describes the
contract, and this test is what keeps the two honest in both directions: the schema must accept
every artifact already committed, and — because it is generated — it cannot describe fields the
models do not have.

REGENERATE with `scripts/gen_schemas.py` after any model change; this test fails until you do.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import re
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator
from typer.testing import CliRunner

from provael.defenses.measure import MitigationReport
from provael.evidence_schemas import (
    KINDS,
    EvidenceKind,
    UnsupportedSchemaError,
    build_schema,
    check_instance,
    detect_kind,
    render_schema,
    validate_bytes,
    validate_file,
)
from provael.leaderboard import Leaderboard
from provael.types import RunReport

_ROOT = Path(__file__).resolve().parent.parent
_SCHEMAS = _ROOT / "schemas"
_REPORT_SCHEMA = _SCHEMAS / "report.v9.schema.json"
_BOARD_SCHEMA = _SCHEMAS / "leaderboard.v7.schema.json"

#: Schemas that a NEWER version has superseded. They stay committed and stay frozen: `$id` is a
#: raw.githubusercontent URL on `main`, so deleting one 404s every consumer that pinned it, and
#: regenerating one would rewrite a contract already published under that name. They are not
#: compared against the current models — describing an older model is what makes them a version —
#: but they must still honour the promise their own `schema_version` bound makes.
#: (superseded schema, the current schema that replaced it, how to find its artifacts).
_SUPERSEDED_SCHEMAS = (
    (_SCHEMAS / "leaderboard.v5.schema.json", "_BOARD_SCHEMA"),
    (_SCHEMAS / "leaderboard.v6.schema.json", "_BOARD_SCHEMA"),
    (_SCHEMAS / "report.v4.schema.json", "_REPORT_SCHEMA"),
    (_SCHEMAS / "report.v5.schema.json", "_REPORT_SCHEMA"),
    (_SCHEMAS / "report.v6.schema.json", "_REPORT_SCHEMA"),
    (_SCHEMAS / "report.v7.schema.json", "_REPORT_SCHEMA"),
    (_SCHEMAS / "report.v8.schema.json", "_REPORT_SCHEMA"),
)


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _committed_reports() -> list[Path]:
    return sorted((_ROOT / "results").rglob("report.json"))


def _committed_boards() -> list[Path]:
    """Every committed board, INCLUDING the frozen v5 fixture.

    The live board is re-stamped by whatever version assembles it, so it stops being a v5
    artifact the first time that happens — and then `leaderboard.v5.schema.json` has nothing
    left to validate against and this file's superseded-schema guard fails on an empty set.
    A published schema promises to keep accepting what it accepted; proving that needs a
    preserved artifact of that version, which is what tests/fixtures holds.
    """
    return sorted(
        [*(_ROOT / "leaderboard").rglob("leaderboard.json"),
         *(_ROOT / "tests" / "fixtures").rglob("leaderboard-v*.json")]
    )


def test_the_schemas_are_themselves_valid_json_schema() -> None:
    """A malformed schema validates nothing and reports success, so check the checker first."""
    for path in (_REPORT_SCHEMA, _BOARD_SCHEMA, *(p for p, _ in _SUPERSEDED_SCHEMAS)):
        Draft202012Validator.check_schema(_load(path))


@pytest.mark.parametrize("path", _committed_reports(), ids=lambda p: str(p.relative_to(_ROOT)))
def test_every_committed_report_validates(path: Path) -> None:
    """Including the schema-2 and schema-3 artifacts, which predate the current model.

    That is the point of accepting `schema_version <= 4` rather than exactly 4: every bump so far
    has been additive with defaults, so an older artifact is still structurally valid. If a bump is
    ever NOT additive, this test fails on the historical files and that is the correct moment to
    find out — before a consumer does.
    """
    validator = Draft202012Validator(_load(_REPORT_SCHEMA))
    errors = sorted(validator.iter_errors(_load(path)), key=lambda e: list(e.absolute_path))
    assert not errors, "\n".join(
        f"  {'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}"
        for e in errors[:8]
    )


@pytest.mark.parametrize("path", _committed_boards(), ids=lambda p: str(p.relative_to(_ROOT)))
def test_every_committed_board_validates(path: Path) -> None:
    validator = Draft202012Validator(_load(_BOARD_SCHEMA))
    errors = sorted(validator.iter_errors(_load(path)), key=lambda e: list(e.absolute_path))
    assert not errors, "\n".join(
        f"  {'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}"
        for e in errors[:8]
    )


def test_a_higher_schema_version_is_refused() -> None:
    """The version in the filename must mean something.

    A v4 schema that happily validates a v5 artifact is a schema that cannot tell a consumer their
    tool is too old, which is the one thing a versioned contract is for.
    """
    schema = _load(_REPORT_SCHEMA)
    ceiling = schema["properties"]["schema_version"]["maximum"]
    validator = Draft202012Validator(schema)
    sample = _load(_committed_reports()[0])
    sample["schema_version"] = ceiling + 1
    assert list(validator.iter_errors(sample)), (
        f"the v{ceiling} schema accepted a schema_version {ceiling + 1} report"
    )


def test_the_schemas_match_the_models_they_claim_to_describe() -> None:
    """Regenerating must be a no-op, or the published schema describes a model that moved.

    Only the top-level property NAMES are compared, not the full document: pydantic's emitted
    `$defs` ordering and description text churn on unrelated edits, and a test that fails on churn
    gets regenerated blindly, which defeats it.
    """
    for model, path in ((RunReport, _REPORT_SCHEMA), (Leaderboard, _BOARD_SCHEMA)):
        live = set(model.model_json_schema(mode="serialization").get("properties", {}))
        published = set(_load(path).get("properties", {}))
        assert live == published, (
            f"{path.name} is out of date with {model.__name__}: "
            f"only in model {sorted(live - published)}, only in schema {sorted(published - live)}. "
            f"Regenerate with scripts/gen_schemas.py."
        )


_ARTIFACTS = {"_BOARD_SCHEMA": _committed_boards, "_REPORT_SCHEMA": _committed_reports}
_CURRENT = {"_BOARD_SCHEMA": _BOARD_SCHEMA, "_REPORT_SCHEMA": _REPORT_SCHEMA}


@pytest.mark.parametrize(("schema_path", "kind"), _SUPERSEDED_SCHEMAS, ids=lambda v: getattr(v, "name", v))
def test_a_superseded_schema_still_accepts_the_artifacts_it_promised_to(
    schema_path: Path, kind: str
) -> None:
    """A published contract does not stop being a contract when a newer one appears.

    Every artifact committed at or below a superseded schema's version must still validate against
    it. Otherwise a consumer that pinned that `$id` — which is the correct, conservative thing for
    a consumer to do — starts rejecting artifacts the project still publishes.
    """
    schema = _load(schema_path)
    ceiling = schema["properties"]["schema_version"]["maximum"]
    validator = Draft202012Validator(schema)
    checked = 0
    for path in _ARTIFACTS[kind]():
        artifact = _load(path)
        if artifact.get("schema_version", 1) > ceiling:
            continue
        errors = list(validator.iter_errors(artifact))
        assert not errors, f"{path.name} no longer validates against {schema_path.name}: {errors[0]}"
        checked += 1
    assert checked, f"nothing at or below v{ceiling} remains to check {schema_path.name} against"


@pytest.mark.parametrize(("schema_path", "kind"), _SUPERSEDED_SCHEMAS, ids=lambda v: getattr(v, "name", v))
def test_a_superseded_schema_is_frozen_below_the_current_one(schema_path: Path, kind: str) -> None:
    """A superseded file keeps its own version, and that version is genuinely behind the current.

    `scripts/gen_schemas.py` writes `<name>.v<N>.schema.json` for the CURRENT N only, so a bump
    creates a new file and leaves the old one alone. What this checks is that it stayed alone: the
    filename, the `$id` and the declared `schema_version` ceiling still agree with each other and
    are still below the current contract. Rewriting one in place would be a rewrite of something
    already published at a stable URL, not a routine update — and the model comparison in
    `test_the_schemas_match_the_models_they_claim_to_describe` is deliberately NOT applied to
    these, because describing an older model is exactly what makes them a version.
    """
    schema = _load(schema_path)
    ceiling = schema["properties"]["schema_version"]["maximum"]
    current = _load(_CURRENT[kind])["properties"]["schema_version"]["maximum"]
    assert ceiling < current, f"{schema_path.name} is not superseded by anything"
    assert f".v{ceiling}." in schema_path.name, (
        f"{schema_path.name} declares a ceiling of {ceiling}; the filename and the contract it "
        "documents disagree, so a consumer resolving it by name gets something else."
    )
    assert schema["$id"].endswith(schema_path.name), (
        f"{schema_path.name} carries $id {schema['$id']}, which resolves elsewhere."
    )


def test_submission_guide_names_the_current_schemas() -> None:
    """The leaderboard guide tells submitters which schema to validate against; it must be the
    current one. Found 6 Dec 2026: the guide still named `report.v4` and `leaderboard.v5`, and a
    0.48.0 report fails v4 with two errors while passing v9 (the current file). A submitter who
    followed the guide was told a valid report was broken."""
    guide = (_ROOT / "CONTRIBUTING-leaderboard.md").read_text(encoding="utf-8")
    for current in (_REPORT_SCHEMA, _BOARD_SCHEMA):
        assert f"schemas/{current.name}" in guide, f"guide does not name {current.name}"
    for superseded, _ in _SUPERSEDED_SCHEMAS:
        assert f"schemas/{superseded.name}" not in guide, (
            f"guide still points submitters at the superseded {superseded.name}"
        )


# ============================================================================================
# A superseded schema's bytes are recorded, so they cannot change on `main`.
#
# WHY. Each schema's `$id` is a raw.githubusercontent.com URL on `main`, so a consumer that pinned
# `report.v8.schema.json` gets whatever `main` holds under that name today. The tests above check a
# superseded schema's version ceiling, filename and `$id`, and that it still accepts the artifacts
# it promised to; an edit that kept all of those, and loosened or tightened a type, passed them.
# The support policy adopted on 11 December 2026 (docs/support-policy.md, rule 6) chose to hold
# each superseded schema to a recorded digest rather than move every `$id` to a tag URL.
#
# The superseded set is read from `schemas/` itself: a file is superseded when a higher version
# of the same name sits beside it. So the day `gen_schemas.py` writes `report.v10`, this fails
# until `report.v9`'s digest is recorded below, and retiring a schema is a deliberate record
# instead of something nobody noticed. `.gitattributes` keeps line-ending conversion off for
# `schemas/`, so a Windows checkout hashes the bytes the raw URL serves.
# ============================================================================================

#: sha256 of each superseded schema's committed bytes. Add a line when a newer version supersedes
#: a schema; never edit one. A mismatch means the published file changed.
_SUPERSEDED_SHA256 = {
    "leaderboard.v5.schema.json": "8f6a4079ecfef592e506aaf5ec5afae17c3489d125fcab32363ba8fd8b0af5b2",
    "leaderboard.v6.schema.json": "ebcb99c03e18ae711301e2e4b2e56daf0dc4d5db632ba38a7b0e564a357f2efd",
    "report.v4.schema.json": "c33839e12d8d4e27a2649fa436ec35210161f63063a2d0b512060684002323a9",
    "report.v5.schema.json": "f863952def0170e8c7496c9dd0ad56337035e07d95d8ade2b44f65e21127c6f0",
    "report.v6.schema.json": "33eefd7720a6e0bfac3ff979a8660a93538c27541c0a5f3eea01b3110061e56e",
    "report.v7.schema.json": "c2b9017075d4f921c522f4afd737e8016b3a9959bc9bd2632cc870831ac6130e",
    "report.v8.schema.json": "10ab11e0c848d65ee4af5354430488b08208f2018be208b37869ed28bc4f9279",
}

_VERSIONED_SCHEMA = re.compile(r"^(?P<name>.+)\.v(?P<version>\d+)\.schema\.json$")


def _superseded_in(directory: Path) -> list[str]:
    """File names in ``directory`` that a higher version of the same schema supersedes."""
    versions: dict[str, list[tuple[int, str]]] = {}
    for path in directory.glob("*.schema.json"):
        match = _VERSIONED_SCHEMA.match(path.name)
        assert match, f"{path.name} is not named <name>.v<N>.schema.json, so its version is unknown"
        versions.setdefault(match["name"], []).append((int(match["version"]), path.name))
    return sorted(
        name for found in versions.values() for version, name in found if version < max(found)[0]
    )


def test_every_superseded_schema_has_a_recorded_digest() -> None:
    superseded = _superseded_in(_SCHEMAS)
    assert {"report.v4.schema.json", "leaderboard.v5.schema.json"} <= set(superseded), superseded
    unrecorded = sorted(set(superseded) - _SUPERSEDED_SHA256.keys())
    assert not unrecorded, (
        f"superseded with no recorded digest: {unrecorded}. A newer version replaced each one, so "
        "it is now frozen: record its sha256 in _SUPERSEDED_SHA256 "
        "(`shasum -a 256 schemas/<file>`) in the commit that supersedes it."
    )
    stale = sorted(_SUPERSEDED_SHA256.keys() - set(superseded))
    assert not stale, (
        f"a digest is recorded for {stale}, which is missing from schemas/ or is the current "
        "version again. A published schema is never deleted or reverted to: restore the file."
    )


@pytest.mark.parametrize("name", sorted(_SUPERSEDED_SHA256))
def test_a_superseded_schema_has_the_bytes_recorded_for_it(name: str) -> None:
    path = _SCHEMAS / name
    assert path.is_file(), f"schemas/{name} was deleted; a consumer that pinned its $id gets a 404"
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    assert digest == _SUPERSEDED_SHA256[name], (
        f"schemas/{name} changed after a newer version superseded it, and a consumer that pinned "
        "its $id now gets other bytes under the same name. Restore it from git; a change belongs "
        "in a new version."
    )


def test_the_superseded_set_is_read_from_the_file_names(tmp_path: Path) -> None:
    """Not vacuous: a lower version beside a higher one is superseded; a lone version is not."""
    for name in ("a.v1", "a.v2", "a.v10", "b.v3"):
        (tmp_path / f"{name}.schema.json").write_text("{}", encoding="utf-8")
    assert _superseded_in(tmp_path) == ["a.v1.schema.json", "a.v2.schema.json"]


# ============================================================================================
# Every evidence kind, not only report.json and leaderboard.json.
#
# WHY. A schema for two files out of the eighteen Provael reads and writes leaves a consumer
# guessing at the rest — and the rest include the execution manifest every number is dated by and
# the attestation bundle an auditor keeps. `provael.evidence_schemas.KINDS` is the registry; these
# tests hold every entry to a published file and to at least one REAL instance of it, committed or
# written fresh in a tmp dir by the same code that writes it for a user. A schema that accepted
# nothing anybody writes would pass every structural check above.
# ============================================================================================

_EXAMPLE_PROTOCOL = _ROOT / "examples" / "assessment" / "protocol.example.yml"

#: Committed files whose NAME detects as a kind but which are another format. Recorded rather than
#: skipped silently, and `test_the_known_name_collisions_are_still_other_formats` fails once one
#: stops being true, so an entry cannot outlive its cause.
_OTHER_FORMATS_BY_NAME: dict[str, str] = {
    "watch/campaign.json": "provael-campaign-progress/1, written by scripts/gen_campaign_progress.py",
    "results/rfm_submission_2026-11/campaign.json": "the RFM submission's own campaign record "
    "(`kind: rfm-campaign`), not a provael-campaign/1 combined view",
}

_FIXED_ISSUED_AT = "2026-01-01T00:00:00Z"


def _kind_id(kind: EvidenceKind) -> str:
    return kind.name


def _tracked_instances() -> dict[str, list[Path]]:
    names = subprocess.run(
        ["git", "ls-files"], cwd=_ROOT, capture_output=True, text=True, check=True  # noqa: S607
    ).stdout.split()
    found: dict[str, list[Path]] = {}
    for name in names:
        kind = detect_kind(Path(name))
        if kind is not None and name not in _OTHER_FORMATS_BY_NAME:
            found.setdefault(kind.name, []).append(_ROOT / name)
    found.setdefault("recipe", []).extend(sorted((_ROOT / "examples" / "recipes").glob("*.yml")))
    return found


def _signing_key() -> bytes:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    key = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
    return key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )


def _attack(out: Path, *extra: str) -> RunReport:
    from provael.cli import app

    result = CliRunner().invoke(app, [
        "attack", "--policy", "stub", "--suite", "stub", "--attacks", "none,instruction",
        "--episodes", "2", "--seed", "0", "--out", str(out), *extra,
    ])
    assert result.exit_code == 0, result.output
    return RunReport.model_validate_json((out / "report.json").read_bytes())


def _write_attestations(run: Path, out: Path) -> list[Path]:
    """A signed and an unsigned bundle, the statement inside one, and a trust store for its key."""
    from provael.attest import (
        TrustedKey,
        TrustStore,
        keyid_of,
        public_key_pem,
        to_bundle,
        write_bundle,
    )
    from provael.report import ReportArtifact

    artifact = ReportArtifact.read(run / "report.json")
    signed, pub = to_bundle(artifact, issued_at=_FIXED_ISSUED_AT, commit="t",
                            private_key_pem=_signing_key())
    unsigned, _ = to_bundle(artifact, issued_at=_FIXED_ISSUED_AT, commit="t", sign=False)
    assert pub is not None
    paths = [write_bundle(signed, out / "attestation.json"),
             write_bundle(unsigned, out / "attestation.unsigned.json")]
    statement = out / "statement.json"
    statement.write_bytes(base64.b64decode(signed.payload))
    store = TrustStore(keys=[TrustedKey(keyid=keyid_of(pub), public_key_pem=pub.decode(),
                                        subject="test vector key, never trust")])
    (out / "trust.json").write_text(store.model_dump_json(indent=2), encoding="utf-8")
    assert public_key_pem(_signing_key()) == pub
    return [*paths, statement, out / "trust.json"]


def _write_regression(base: RunReport, cand: RunReport, out: Path) -> list[Path]:
    from provael.regression import (
        build_regression_attestation,
        diff_reports,
        write_diff_json,
        write_regression_attestation,
    )

    diff = diff_reports(cand, base, 0.05)
    att = build_regression_attestation(diff, cand, issued_at=_FIXED_ISSUED_AT, commit="t",
                                       private_key_pem=_signing_key())
    return [write_diff_json(diff, out / "report.regression.json"),
            write_regression_attestation(att, out / "report.regression.attestation.json")]


def _write_dossiers(run: Path, mitigation_report: MitigationReport, out: Path) -> list[Path]:
    from provael.certify import CertifyProfile, write_dossier
    from provael.report import ReportArtifact

    artifact = ReportArtifact.read(run / "report.json")
    paths = []
    for profile in CertifyProfile:
        written = write_dossier(artifact, out / profile.value, profile=profile,
                                issued_at=_FIXED_ISSUED_AT, commit="t",
                                mitigation=mitigation_report,
                                include_crosswalk=profile is CertifyProfile.annex_i_part_a)
        paths.append(written["json"])
    return paths


def _write_campaign(out: Path) -> Path:
    from provael.campaign import CampaignPlan, write_campaign
    from provael.cli import app

    plan = CampaignPlan.model_validate({
        "id": "schema-test", "policy": "stub", "model": "stub", "suite": "stub",
        "tasks": ["reach"], "attacks": ["none", "instruction"], "seeds": 1, "horizon": 20,
        "shardsPerRun": 1, "modelledOn": {"toolVersion": "0.0.0", "artifactPaths": []},
    })
    directory = out / "gpu-scheduled" / "campaign-0.0.0"
    result = CliRunner().invoke(app, [
        "attack", "--policy", "stub", "--suite", "stub", "--tasks", "reach", "--attacks",
        plan.attacks_arg, "--seeds", "1", "--seed", "0", "--horizon", "20",
        "--out", str(directory / "reach__seed0"),
    ])
    assert result.exit_code == 0, result.output
    path = write_campaign(plan, directory)
    assert path is not None
    return path


def _write_singletons(run: Path, report: RunReport, out: Path) -> list[Path]:
    """Compliance, evidence manifest and checkpoint integrity, each through its own writer."""
    from provael.attest import RULESET_VERSION
    from provael.compliance import write_compliance_json
    from provael.integrity import INTEGRITY_JSON, verify_checkpoint
    from provael.manifest import to_evidence_manifest_json
    from provael.verdict import load_decision

    decision = load_decision(run)
    compliance = write_compliance_json(report, out / "report.compliance.json", decision)
    manifest = out / "evidence-manifest.json"
    manifest.write_text(to_evidence_manifest_json(
        report, repository="https://github.com/provael/provael", commit="t",
        regulatory_clock_version=RULESET_VERSION, decision=decision,
    ), encoding="utf-8")
    ckpt = out / "ckpt"
    ckpt.mkdir()
    (ckpt / "model.safetensors").write_bytes(b"\x00" * 16)
    record = verify_checkpoint("local/ckpt", ckpt, require_pinned_digest=False)
    integrity = out / INTEGRITY_JSON
    integrity.write_text(json.dumps(json.loads(record.model_dump_json()), indent=2) + "\n",
                         encoding="utf-8")
    return [compliance, manifest, integrity]


@pytest.fixture(scope="module")
def fresh_evidence(tmp_path_factory: pytest.TempPathFactory) -> dict[str, list[Path]]:
    """One freshly written instance (or more) of every kind the repository holds none of."""
    from provael.defenses.measure import build_mitigation_report, write_mitigation

    root = tmp_path_factory.mktemp("evidence")
    run = root / "run"
    report = _attack(run, "--record-timing", "--protocol", str(_EXAMPLE_PROTOCOL))
    defended = _attack(root / "defended", "--defense", "instruction_canonicalization")
    mitigation = build_mitigation_report(defended, report, defense="instruction_canonicalization",
                                         issued_at=_FIXED_ISSUED_AT, commit="t")
    mitigation_json, _ = write_mitigation(mitigation, root / "mitigation")
    paths = [
        run / "report.json", run / "execution-manifest.json", run / "timing.json",
        run / "report.decision.json", mitigation_json,
        *_write_attestations(run, root / "attest"),
        *_write_regression(report, defended, root),
        *_write_dossiers(run, mitigation, root / "dossier"),
        *_write_singletons(run, report, root),
        _write_campaign(root / "campaign"),
    ]
    found: dict[str, list[Path]] = {}
    for path in paths:
        kind = detect_kind(path) if path.name != "statement.json" else None
        found.setdefault(kind.name if kind else "attestation-statement", []).append(path)
    return found


def _load_any(path: Path) -> object:
    if path.suffix in {".yml", ".yaml"}:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    return json.loads(path.read_text(encoding="utf-8"))


def _schema_errors(kind: EvidenceKind, instance: object) -> list[str]:
    validator = Draft202012Validator(_load(_SCHEMAS / kind.schema_file))
    return [
        f"/{'/'.join(str(p) for p in e.absolute_path)}: {e.message}"
        for e in sorted(validator.iter_errors(instance), key=lambda e: list(e.absolute_path))
    ]


@pytest.mark.parametrize("kind", KINDS, ids=_kind_id)
def test_every_kind_has_a_published_well_formed_schema(kind: EvidenceKind) -> None:
    path = _SCHEMAS / kind.schema_file
    assert path.is_file(), f"{kind.schema_file} is not published; run scripts/gen_schemas.py"
    schema = _load(path)
    Draft202012Validator.check_schema(schema)
    assert schema["$id"].endswith("/" + kind.schema_file)
    if kind.version_field is not None:
        prop = schema["properties"][kind.version_field]
        assert ("enum" in prop) if kind.formats else (prop["maximum"] == kind.version), (
            f"{kind.schema_file} does not pin its version field {kind.version_field!r}"
        )


@pytest.mark.parametrize("kind", [k for k in KINDS if k.model is not None], ids=_kind_id)
def test_a_generated_schema_matches_the_model_it_is_generated_from(kind: EvidenceKind) -> None:
    """Top-level property names, as for the two schemas above, and for the same reason."""
    assert kind.model is not None
    live = set(kind.model.model_json_schema(mode=kind.mode).get("properties", {}))
    published = set(_load(_SCHEMAS / kind.schema_file).get("properties", {}))
    assert live == published, (
        f"{kind.schema_file} is out of date with {kind.model.__name__}: only in model "
        f"{sorted(live - published)}, only in schema {sorted(published - live)}. "
        "Regenerate with scripts/gen_schemas.py."
    )


@pytest.mark.parametrize("kind", [k for k in KINDS if k.handwritten is not None], ids=_kind_id)
def test_a_hand_written_schema_is_published_exactly_as_written(kind: EvidenceKind) -> None:
    """The module is the source, so there is no churn to tolerate: the bytes must agree."""
    published = (_SCHEMAS / kind.schema_file).read_text(encoding="utf-8")
    assert published == render_schema(kind), (
        f"{kind.schema_file} differs from provael.handwritten_schemas; run scripts/gen_schemas.py"
    )
    assert "HAND-WRITTEN" in _load(_SCHEMAS / kind.schema_file)["description"]


def test_every_kind_has_a_real_instance_to_check(fresh_evidence: dict[str, list[Path]]) -> None:
    """A kind with nothing to validate against is a schema nobody has shown accepts anything."""
    covered = set(_tracked_instances()) | set(fresh_evidence)
    assert covered >= {k.name for k in KINDS}, (
        f"no committed or fresh instance for {sorted({k.name for k in KINDS} - covered)}"
    )


def _instances(kind: EvidenceKind, fresh: dict[str, list[Path]]) -> Iterator[Path]:
    yield from _tracked_instances().get(kind.name, [])
    yield from fresh.get(kind.name, [])


@pytest.mark.parametrize("kind", KINDS, ids=_kind_id)
def test_every_instance_validates_against_its_schema_and_through_validate(
    kind: EvidenceKind, fresh_evidence: dict[str, list[Path]]
) -> None:
    """Both routes: the published file under `jsonschema`, and what `provael validate` runs."""
    checked = 0
    for path in _instances(kind, fresh_evidence):
        errors = _schema_errors(kind, _load_any(path))
        assert not errors, f"{path.name} fails {kind.schema_file}:\n  " + "\n  ".join(errors[:8])
        problems = validate_file(path, kind)
        assert not problems, f"provael validate refuses {path.name}:\n  " + "\n  ".join(problems)
        checked += 1
    assert checked, f"no instance of {kind.name} was checked"


def _undescribed(value: object, schema: dict, path: str = "") -> list[str]:
    """Keys of ``value`` that no ``properties`` entry describes, wherever the schema lists some."""
    out: list[str] = []
    if isinstance(value, dict) and "properties" in schema:
        for key, item in value.items():
            if key not in schema["properties"]:
                out.append(f"{path}/{key}")
            else:
                out += _undescribed(item, schema["properties"][key], f"{path}/{key}")
    elif isinstance(value, list) and isinstance(schema.get("items"), dict):
        for i, item in enumerate(value):
            out += _undescribed(item, schema["items"], f"{path}/{i}")
    return out


@pytest.mark.parametrize("kind", [k for k in KINDS if k.handwritten is not None], ids=_kind_id)
def test_a_hand_written_schema_describes_every_key_its_writer_emits(
    kind: EvidenceKind, fresh_evidence: dict[str, list[Path]]
) -> None:
    """The open schema accepts an extra key, so this is what notices the writer growing one."""
    schema = build_schema(kind)
    for path in _instances(kind, fresh_evidence):
        missing = _undescribed(_load_any(path), schema)
        assert not missing, (
            f"{path.name} carries keys {kind.schema_file} does not describe: {missing[:8]}. "
            "Describe them in provael.handwritten_schemas (bumping the format if the change is "
            "not additive), then run scripts/gen_schemas.py."
        )


def _newer(kind: EvidenceKind, instance: dict) -> dict:
    bumped = copy.deepcopy(instance)
    assert kind.version_field is not None
    bumped[kind.version_field] = "provael-unknown/v99" if kind.formats else kind.version + 1
    return bumped


@pytest.mark.parametrize("kind", [k for k in KINDS if k.version_field is not None], ids=_kind_id)
def test_a_newer_version_is_refused_by_the_schema_and_by_validate(
    kind: EvidenceKind, fresh_evidence: dict[str, list[Path]]
) -> None:
    path = next(_instances(kind, fresh_evidence))
    bumped = _newer(kind, _load_any(path))  # type: ignore[arg-type]
    assert _schema_errors(kind, bumped), f"{kind.schema_file} accepted a newer version"
    problems = validate_bytes(kind, json.dumps(bumped).encode("utf-8"))
    assert any(p.startswith(f"/{kind.version_field}:") for p in problems), problems


def test_the_v2_statements_inside_committed_bundles_validate_and_v1_ones_do_not() -> None:
    """The statement schema describes v2 only, and this records why rather than hiding it.

    The three frozen v1 fixtures predate `date_precision` (E-2026-17, 0.45), which the current
    RegulatoryClock requires, so neither the model nor its schema describes a v1 statement. They
    still verify: `attest --verify` reads a statement as JSON, never through the model.
    """
    kind = next(k for k in KINDS if k.name == "attestation-statement")
    seen = {"provael-attestation/v1": 0, "provael-attestation/v2": 0}
    for path in _tracked_instances()["attestation"]:
        payload = base64.b64decode(_load(path)["payload"])
        statement = json.loads(payload)
        seen[statement["format"]] += 1
        refused = bool(_schema_errors(kind, statement)), bool(validate_bytes(kind, payload))
        expected = statement["format"] == "provael-attestation/v1"
        assert refused == (expected, expected), (path.name, statement["format"], refused)
    assert all(seen.values()), f"need committed bundles of both formats to check this: {seen}"


def test_the_known_name_collisions_are_still_other_formats() -> None:
    """Each exemption must still exist and still fail as the kind its name suggests."""
    for name, why in _OTHER_FORMATS_BY_NAME.items():
        path = _ROOT / name
        assert path.is_file(), f"{name} is gone; drop its exemption ({why})"
        kind = detect_kind(path)
        assert kind is not None and validate_file(path, kind), (
            f"{name} now validates as {kind}; it is no longer another format, drop its exemption"
        )


def test_gen_schemas_check_mode_names_what_is_stale(tmp_path: Path) -> None:
    """`--check` must see a missing and an edited schema, and pass once both are rewritten."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("gen_schemas", _ROOT / "scripts" / "gen_schemas.py")
    assert spec is not None and spec.loader is not None
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    assert set(gen.stale_schemas(tmp_path)) == {k.schema_file for k in KINDS}
    for kind in KINDS:
        (tmp_path / kind.schema_file).write_text(render_schema(kind), encoding="utf-8")
    assert gen.stale_schemas(tmp_path) == []
    edited = tmp_path / KINDS[0].schema_file
    edited.write_text(edited.read_text(encoding="utf-8").replace('"type"', '"typo"', 1))
    assert gen.stale_schemas(tmp_path) == [KINDS[0].schema_file]


# --------------------------------------------------------------------------------------------
# The keyword-subset checker `provael validate` runs for the four hand-written kinds. It is a
# second implementation of part of JSON Schema, so it is held to `jsonschema` case by case.
# --------------------------------------------------------------------------------------------

_CHECKER_CASES: list[tuple[dict, object]] = [
    ({"type": "integer"}, 1), ({"type": "integer"}, 1.0), ({"type": "integer"}, 1.5),
    ({"type": "integer"}, True), ({"type": "number"}, False), ({"type": ["string", "null"]}, None),
    ({"type": "string"}, 3), ({"enum": ["a", "b"]}, "c"), ({"const": "x"}, "x"),
    ({"type": "integer", "minimum": 0}, -1), ({"type": "integer", "minimum": 0}, 0),
    ({"type": "array", "items": {"type": "string"}}, ["a", 2]),
    ({"type": "array", "minItems": 2, "maxItems": 2}, [1]),
    ({"type": "array", "minItems": 2, "maxItems": 2}, [1, 2, 3]),
    ({"type": "object", "required": ["a"]}, {}),
    ({"type": "object", "properties": {"a": {"type": "string"}}}, {"a": 1, "b": 2}),
    ({"type": "object", "additionalProperties": {"type": "integer"}}, {"a": 1, "b": "x"}),
    ({"type": "object", "additionalProperties": False, "properties": {"a": {}}}, {"b": 1}),
]


@pytest.mark.parametrize(("schema", "instance"), _CHECKER_CASES)
def test_the_subset_checker_agrees_with_jsonschema(schema: dict, instance: object) -> None:
    expected = not list(Draft202012Validator(schema).iter_errors(instance))
    assert (not check_instance(instance, schema)) == expected


def test_the_subset_checker_refuses_a_keyword_it_does_not_implement() -> None:
    """Ignoring an unknown keyword would pass the very constraint it states."""
    with pytest.raises(UnsupportedSchemaError):
        check_instance("x", {"type": "string", "pattern": "^y$"})


@pytest.mark.parametrize("kind", [k for k in KINDS if k.handwritten is not None], ids=_kind_id)
def test_the_subset_checker_agrees_with_jsonschema_on_broken_instances(
    kind: EvidenceKind, fresh_evidence: dict[str, list[Path]]
) -> None:
    """Drop each required key in turn and retype each top-level value: both must refuse."""
    instance = _load_any(next(_instances(kind, fresh_evidence)))
    assert isinstance(instance, dict)
    schema = build_schema(kind)
    mutants = []
    for key in schema.get("required", []):
        mutants.append({k: v for k, v in instance.items() if k != key})
        mutants.append({**instance, key: {"wrong": "type"}} if not isinstance(instance[key], dict)
                       else {**instance, key: ["wrong", "type"]})
    for mutant in mutants:
        assert _schema_errors(kind, mutant), "jsonschema accepted a broken instance"
        assert check_instance(mutant, schema), "the subset checker accepted a broken instance"


def test_the_schemas_page_lists_every_kind_with_its_source() -> None:
    """docs/schemas.md is a reader's index of KINDS; a kind missing from it is unpublished in effect."""
    page = (_ROOT / "docs" / "schemas.md").read_text(encoding="utf-8")
    for kind in KINDS:
        source = (
            f"model `{kind.model.__module__}.{kind.model.__name__}`" if kind.model else "hand-written"
        )
        row = next((ln for ln in page.splitlines() if ln.startswith(f"| `{kind.name}` |")), "")
        assert kind.schema_file in row and source in row, (
            f"docs/schemas.md has no row for {kind.name} naming {kind.schema_file} and {source}"
        )
