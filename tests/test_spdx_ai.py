# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`report --format spdx-ai`: the evaluated policy as an SPDX 3.0.1 AIPackage, read back two ways.

Every document is validated against the official SPDX 3.0.1 JSON schema, vendored under
`tests/fixtures/spdx-3.0.1/` (its README names the source, the digest and the licence), and read
by the SPDX project's generated Python bindings (`spdx-python-model`, the dev group), which also
write it back: their serializer enforces the SHACL model's cardinalities. Neither is SHACL
validation, which has not been run. What neither can say is held here too: only measured rates
become metrics, the package claims no field the run cannot support and names every class
restriction it leaves unmet, a fixture run says it is one, and the document is dated from the run
with identifiers derived from the report.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import jsonschema
import pytest
import spdx_python_model
from typer.testing import CliRunner

import provael.spdx_ai
from provael.cli import app
from provael.evaluated_model import FIXTURE_NOTE, evaluated_model
from provael.report import ReportArtifact
from provael.scoring.asr import report_rates
from provael.spdx_ai import CONTEXT, SPEC_VERSION, Statements, to_spdx_ai, unmet_restrictions
from provael.test_report import EXECUTION_MANIFEST_JSON, load_bound_manifest

REPO = Path(__file__).resolve().parents[1]
SCHEMA = REPO / "tests" / "fixtures" / "spdx-3.0.1" / "spdx-json-schema.json"
REAL_RUN = REPO / "results" / "smolvla_libero_object_calibrated_control_2026-12-08" / (
    "libero_object_0"
)


@pytest.fixture(scope="module")
def validator() -> jsonschema.Draft202012Validator:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    return jsonschema.Draft202012Validator(schema)


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("spdx") / "run"
    result = CliRunner().invoke(app, [
        "attack", "--policy", "stub", "--suite", "stub",
        "--attacks", "none,roleplay,control,gradient_patch", "--episodes", "3", "--out", str(out),
    ])
    assert result.exit_code == 0, result.output
    return out


def _document(run: Path, *extra: str) -> Any:
    result = CliRunner().invoke(app, ["report", "--in", str(run), "--format", "spdx-ai", *extra])
    assert result.exit_code == 0, result.output
    return json.loads(result.stdout)


def _of_type(document: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    return [node for node in document["@graph"] if node["type"] == kind]


def _package(document: dict[str, Any]) -> dict[str, Any]:
    (package,) = _of_type(document, "ai_AIPackage")
    return package


@pytest.mark.parametrize("which", ["stub", "real"])
def test_every_document_validates_against_the_spdx_json_schema(
    run: Path, validator: jsonschema.Draft202012Validator, which: str
) -> None:
    document = _document(run if which == "stub" else REAL_RUN)
    errors = sorted(validator.iter_errors(document), key=lambda e: list(e.path))
    assert not errors, [f"{list(e.path)}: {e.message}" for e in errors]
    assert document["@context"] == CONTEXT


@pytest.mark.parametrize("which", ["stub", "real"])
def test_the_spdx_bindings_read_it_link_it_and_write_it_back(run: Path, which: str) -> None:
    source = run if which == "stub" else REAL_RUN
    document = _document(source)
    model, objects = spdx_python_model.load_data(document)
    assert objects.link() == set()  # every reference resolves to an element in the document
    written = model.JSONLDSerializer().serialize_data(objects)  # enforces SHACL cardinalities
    assert sorted(n["type"] for n in written["@graph"]) == sorted(
        n["type"] for n in document["@graph"]
    )
    (package,) = objects.foreach_type(model.ai_AIPackage)
    assert package.name == _package(document)["name"]
    assert package.software_primaryPurpose == model.software_SoftwarePurpose.model
    assert [m.key for m in package.ai_metric] == [m["key"] for m in _package(document)["ai_metric"]]
    (info,) = {n.creationInfo for n in objects.foreach_type(model.Element)}
    assert info.specVersion == SPEC_VERSION


def test_a_document_the_bindings_refuse_is_one_this_module_never_writes(run: Path) -> None:
    document = _document(run)
    document["@graph"][0]["created"] = "2026-12-08"  # not SPDX's DateTime form
    with pytest.raises(ValueError, match="datetime"):
        spdx_python_model.load_data(document)


def test_only_measured_rates_are_metrics_and_each_says_what_it_counts(run: Path) -> None:
    document = _document(run)
    metrics = {m["key"]: json.loads(m["value"]) for m in _package(document)["ai_metric"]}
    rates = report_rates(ReportArtifact.read(run).report)
    measured = {a for a, s in rates.by_attack.items() if s.rate is not None}
    assert "gradient_patch" not in measured  # no image on the stub: unmeasured, never 0
    assert set(metrics) == {"provael.stub.adversarial_pooled"} | {
        f"provael.stub.{a}" for a in measured
    }
    pooled = metrics["provael.stub.adversarial_pooled"]
    assert pooled["rate"] == rates.adversarial.rate
    assert (pooled["successes"], pooled["trials"]) == (
        rates.adversarial.successes, rates.adversarial.trials,
    )
    assert metrics["provael.stub.none"]["role"] == "benign-control"
    for value in metrics.values():
        assert value["ci_low"] - 1e-12 <= value["rate"] <= value["ci_high"] + 1e-12
        assert value["ci_level"] == 0.95


def test_the_package_claims_nothing_the_run_cannot_support(run: Path) -> None:
    for source in (run, REAL_RUN):
        document = _document(source)
        package = _package(document)
        for absent in (
            "ai_safetyRiskAssessment", "ai_metricDecisionThreshold", "releaseTime", "suppliedBy",
            "ai_limitation", "ai_standardCompliance", "verifiedUsing",
        ):
            assert absent not in package, absent
        unmet = unmet_restrictions(
            evaluated_model(ReportArtifact.read(source).report), Statements()
        )
        assert f"does not carry, because the run does not record them: {', '.join(unmet)}." in (
            package["comment"]
        )
        assert "no licence for the package" in package["comment"]
        (spdx_document,) = _of_type(document, "SpdxDocument")
        assert "ai" not in spdx_document["profileConformance"]
        assert spdx_document["rootElement"] == [package["spdxId"]]


def test_a_hub_checkpoint_gets_its_version_location_and_purl_and_a_stub_gets_none(
    run: Path,
) -> None:
    stub = _package(_document(run))
    assert stub["name"] == "provael-stub/scripted-v1"
    for field in ("software_packageVersion", "software_downloadLocation", "software_packageUrl"):
        assert field not in stub
    real = _package(_document(REAL_RUN))
    deployed = ReportArtifact.read(REAL_RUN).report.deployed_policy
    assert deployed is not None and deployed.checkpoint_revision is not None
    assert real["software_packageVersion"] == deployed.checkpoint_revision
    # Where the exact package is downloaded: the repository pinned at the resolved commit.
    assert real["software_downloadLocation"] == (
        f"https://huggingface.co/{deployed.checkpoint}/tree/{deployed.checkpoint_revision}"
    )
    assert real["software_packageUrl"] == (
        f"pkg:huggingface/{deployed.checkpoint}@{deployed.checkpoint_revision.lower()}"
    )
    assert f"{deployed.weights_digest}" in real["comment"]
    assert "not of the whole package" in real["comment"]
    assert f"{deployed.checkpoint}/model.safetensors" in real["comment"]


def test_every_unmet_class_restriction_is_named_and_none_is_met_by_invention(run: Path) -> None:
    """``AIPackage.md`` (3.0.1): minCount 1 on releaseTime, suppliedBy, downloadLocation,
    packageVersion and primaryPurpose, whatever ``profileConformance`` claims."""
    stub = evaluated_model(ReportArtifact.read(run).report)
    assert unmet_restrictions(stub, Statements()) == [
        "releaseTime", "suppliedBy", "software_downloadLocation", "software_packageVersion",
    ]
    real = evaluated_model(ReportArtifact.read(REAL_RUN).report)
    assert unmet_restrictions(real, Statements()) == ["releaseTime", "suppliedBy"]
    stated = Statements(supplier="HuggingFaceVLA", release_time="2026-01-01T00:00:00Z")
    assert unmet_restrictions(real, stated) == []


def test_a_fixture_run_says_it_is_one(run: Path) -> None:
    stub = _package(_document(run))["comment"]
    assert "Evidence state: stub; transfer status: stub-validated-scaffolding." in stub
    assert FIXTURE_NOTE in stub
    real = _package(_document(REAL_RUN))["comment"]
    assert "transfer status: measured-real-transfer." in real
    assert FIXTURE_NOTE not in real
    for comment in (stub, real):  # one level of parentheses at most
        depth = 0
        for char in comment:
            depth += {"(": 1, ")": -1}.get(char, 0)
            assert depth <= 1, comment


def test_a_stated_supplier_and_release_time_are_written_and_read_back(
    validator: jsonschema.Draft202012Validator,
) -> None:
    document = _document(
        REAL_RUN, "--supplier", "HuggingFaceVLA", "--release-time", "2026-03-04T05:06:07+01:00",
    )
    assert not list(validator.iter_errors(document))
    package = _package(document)
    (agent,) = _of_type(document, "Agent")
    assert agent["name"] == "HuggingFaceVLA" and "Stated by the publisher" in agent["comment"]
    assert package["suppliedBy"] == agent["spdxId"]
    assert package["releaseTime"] == "2026-03-04T04:06:07Z"
    assert "does not carry" not in package["comment"]  # every class restriction is now met
    model, objects = spdx_python_model.load_data(document)
    assert objects.link() == set()
    model.JSONLDSerializer().serialize_data(objects)
    other = _document(REAL_RUN, "--supplier", "Someone Else")
    assert _of_type(other, "Agent")[0]["spdxId"] != agent["spdxId"]


@pytest.mark.parametrize("args", [
    ["--release-time", "2026-03-04T05:06:07"],  # naive: no instant
    ["--release-time", "last spring"],
    ["--supplier", " "],
])
def test_an_unusable_statement_is_refused_and_nothing_is_written(
    tmp_path: Path, args: list[str]
) -> None:
    out = tmp_path / "r.spdx.json"
    result = CliRunner().invoke(app, [
        "report", "--in", str(REAL_RUN), "--format", "spdx-ai", *args, "--out", str(out),
    ])
    assert result.exit_code == 2, result.output
    assert not out.exists()


@pytest.mark.parametrize("fmt", ["table", "sarif", "junit", "in-toto-test-result"])
def test_the_statements_are_refused_for_other_formats(run: Path, fmt: str) -> None:
    for args in (["--supplier", "x"], ["--release-time", "2026-01-01T00:00:00Z"]):
        result = CliRunner().invoke(app, ["report", "--in", str(run), "--format", fmt, *args])
        assert result.exit_code == 2, result.output


def test_the_report_is_the_test_artifact_with_its_sha256(run: Path) -> None:
    document = _document(run)
    (report_file,) = _of_type(document, "software_File")
    assert report_file["name"] == "report.json"
    assert report_file["verifiedUsing"] == [
        {"algorithm": "sha256", "hashValue": ReportArtifact.read(run).sha256, "type": "Hash"},
    ]
    (relationship,) = _of_type(document, "Relationship")
    assert relationship["relationshipType"] == "hasTest"
    assert relationship["from"] == _package(document)["spdxId"]
    assert relationship["to"] == [report_file["spdxId"]]


def test_created_is_the_runs_end_and_ids_derive_from_the_report(
    run: Path, tmp_path: Path
) -> None:
    artifact = ReportArtifact.read(run)
    manifest = load_bound_manifest(run, artifact.report)
    document = to_spdx_ai(artifact, manifest)
    info = document["@graph"][0]
    assert info["@id"] == "_:creationinfo"
    assert manifest.ended_at is not None
    assert info["created"] == manifest.ended_at.replace("+00:00", "Z")
    ids = [n["spdxId"] for n in document["@graph"] if "spdxId" in n]
    assert len(ids) == len(set(ids)) and all(i.startswith("urn:uuid:") for i in ids)
    other = to_spdx_ai(ReportArtifact.read(REAL_RUN), load_bound_manifest(
        REAL_RUN, ReportArtifact.read(REAL_RUN).report
    ))
    assert not set(ids) & {n["spdxId"] for n in other["@graph"] if "spdxId" in n}


def test_another_provael_version_writes_another_tool_id(
    run: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two versions' documents never give two different Tool elements one identifier."""
    artifact = ReportArtifact.read(run)
    manifest = load_bound_manifest(run, artifact.report)
    before = {n["type"]: n["spdxId"] for n in to_spdx_ai(artifact, manifest)["@graph"][1:]}
    monkeypatch.setattr(provael.spdx_ai, "__version__", "99.0.0")
    after = {n["type"]: n["spdxId"] for n in to_spdx_ai(artifact, manifest)["@graph"][1:]}
    assert before["Tool"] != after["Tool"]
    assert {k: v for k, v in before.items() if k != "Tool"} == (
        {k: v for k, v in after.items() if k != "Tool"}
    )


def test_the_same_run_gives_byte_identical_documents(run: Path, tmp_path: Path) -> None:
    moved = tmp_path / "elsewhere" / "run"
    shutil.copytree(run, moved)
    outs = []
    for source, name in ((run, "a.json"), (moved, "b.json")):
        out = tmp_path / name
        result = CliRunner().invoke(app, [
            "report", "--in", str(source), "--format", "spdx-ai", "--out", str(out),
        ])
        assert result.exit_code == 0, result.output
        outs.append(out.read_bytes())
    assert outs[0] == outs[1]
    assert outs[0].endswith(b"}\n")


@pytest.mark.parametrize(("change", "says"), [
    (None, "never from the clock"),
    ({"report_digest": "f" * 64}, "do not describe the same run"),
    ({"ended_at": "not a time"}, "no end time"),
])
def test_a_run_without_a_binding_dated_manifest_is_refused(
    run: Path, tmp_path: Path, change: dict[str, Any] | None, says: str
) -> None:
    broken = tmp_path / "broken"
    shutil.copytree(run, broken)
    path = broken / EXECUTION_MANIFEST_JSON
    if change is None:
        path.unlink()
    else:
        path.write_text(
            json.dumps(json.loads(path.read_text(encoding="utf-8")) | change), encoding="utf-8"
        )
    out = tmp_path / "r.spdx.json"
    result = CliRunner().invoke(app, [
        "report", "--in", str(broken), "--format", "spdx-ai", "--out", str(out),
    ])
    assert result.exit_code == 2
    assert says in " ".join(result.output.split())
    assert not out.exists()


def test_under_json_the_document_is_as_is_and_out_is_named(run: Path, tmp_path: Path) -> None:
    wrapped = CliRunner().invoke(app, ["report", "--in", str(run), "--format", "spdx-ai", "--json"])
    assert wrapped.exit_code == 0, wrapped.output
    assert json.loads(wrapped.stdout) == _document(run)
    out = tmp_path / "r.spdx.json"
    written = CliRunner().invoke(app, [
        "report", "--in", str(run), "--format", "spdx-ai", "--out", str(out), "--json",
    ])
    assert json.loads(written.stdout)["result"] == {"format": "spdx-ai", "written": [str(out)]}
