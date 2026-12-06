# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`provael validate`: one line per file, and an exit code a CI gate can read.

The schemas themselves are held to real instances in tests/test_published_schemas.py. What is
pinned here is the command's contract: what each line says, which file gets which kind, and the
exit-code precedence — a file that could not be checked (2) outranks one that is invalid (1),
because a gate reading only "non-zero" must not take a partial check for a clean one.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from provael.cli import app
from provael.evidence_schemas import (
    KINDS,
    UnreadableEvidenceError,
    detect_kind,
    kind_named,
    validate_bytes,
    validate_file,
)

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "results" / "smolvla_libero_object" / "report.json"
MANIFEST = next((ROOT / "results").rglob("execution-manifest.json"))
PROTOCOL = ROOT / "examples" / "assessment" / "protocol.example.yml"
RECIPE = ROOT / "examples" / "recipes" / "ci-gate.yml"

runner = CliRunner()


def _validate(*args: str) -> tuple[int, list[str], str]:
    result = runner.invoke(app, ["validate", *args])
    return result.exit_code, result.stdout.splitlines(), result.stderr


def test_valid_files_print_one_ok_line_each_and_exit_0() -> None:
    code, lines, _ = _validate(str(REPORT), str(MANIFEST))
    assert code == 0
    assert lines == [f"ok: {REPORT} [report v9]", f"ok: {MANIFEST} [execution-manifest v4]"]


def test_an_invalid_file_exits_1_and_names_the_first_error(tmp_path: Path) -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    report["results"][0]["success"] = "maybe"
    report["policy"] = 7
    bad = tmp_path / "report.json"
    bad.write_text(json.dumps(report), encoding="utf-8")
    code, lines, err = _validate(str(bad), str(REPORT))
    assert code == 1
    assert lines[0].startswith(f"invalid: {bad} [report v9] /") and "(and 1 more)" in lines[0]
    assert lines[1].startswith("ok: ")
    assert err.strip(), "the errors after the first belong on stderr"


def test_a_newer_schema_version_is_refused() -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    report["schema_version"] = 10
    kind = kind_named("report")
    assert kind is not None
    problems = validate_bytes(kind, json.dumps(report).encode())
    assert problems[0].startswith("/schema_version: 10 is newer than the v9")


def test_a_file_that_is_not_json_is_invalid_not_unreadable(tmp_path: Path) -> None:
    bad = tmp_path / "report.json"
    bad.write_text("{ not json", encoding="utf-8")
    code, lines, _ = _validate(str(bad))
    assert code == 1
    assert lines[0].startswith(f"invalid: {bad} [report v9] <root>: not JSON")


def test_a_missing_file_is_unreadable_and_exits_2(tmp_path: Path) -> None:
    code, lines, _ = _validate(str(tmp_path / "report.json"), str(tmp_path / "notes.json"))
    assert code == 2
    assert [line.split(":")[0] for line in lines] == ["unreadable", "unreadable"]
    with pytest.raises(UnreadableEvidenceError):
        validate_file(tmp_path / "report.json", KINDS[0])


def test_an_unknown_name_exits_2_and_points_at_kind(tmp_path: Path) -> None:
    other = tmp_path / "notes.json"
    other.write_text("{}", encoding="utf-8")
    sarif = tmp_path / "report.sarif"
    sarif.write_text("{}", encoding="utf-8")
    code, lines, _ = _validate(str(other), str(sarif))
    assert code == 2
    assert lines[0].startswith(f"unknown: {other} (") and "--kind" in lines[0]
    assert "SARIF 2.1.0" in lines[1], "an external format is named, not guessed at"


def test_unchecked_outranks_invalid(tmp_path: Path) -> None:
    bad = tmp_path / "report.json"
    bad.write_text("[]", encoding="utf-8")
    code, lines, _ = _validate(str(bad), str(tmp_path / "missing.json"))
    assert code == 2
    assert lines[0].startswith("invalid: ") and lines[1].startswith("unreadable: ")


def test_kind_overrides_the_name(tmp_path: Path) -> None:
    renamed = tmp_path / "run-7.json"
    shutil.copyfile(REPORT, renamed)
    code, lines, _ = _validate("--kind", "report", str(renamed))
    assert (code, lines) == (0, [f"ok: {renamed} [report v9]"])


def test_an_unknown_kind_exits_2_before_reading_anything() -> None:
    result = runner.invoke(app, ["validate", "--kind", "reprot", str(REPORT)])
    assert result.exit_code == 2
    assert result.stdout == ""
    assert "unknown --kind 'reprot'" in result.stderr


def test_yaml_inputs_validate_as_provael_reads_them(tmp_path: Path) -> None:
    code, lines, _ = _validate(str(PROTOCOL))
    assert (code, lines) == (0, [f"ok: {PROTOCOL} [acceptance-protocol v1]"])
    code, lines, _ = _validate("--kind", "recipe", str(RECIPE))
    assert (code, lines) == (0, [f"ok: {RECIPE} [recipe v1]"])
    typo = tmp_path / "typo.yml"
    typo.write_text("attacks: [none]\nepisode: 10\n", encoding="utf-8")
    code, lines, _ = _validate("--kind", "recipe", str(typo))
    assert code == 1 and "/episode:" in lines[0], "an unknown recipe key is refused, as attack does"


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("report.json", "report"),
        ("report.regression.attestation.json", "regression-attestation"),
        ("smolvla_libero_object.attestation.json", "attestation"),
        ("attestation.insurer.json", "attestation"),
        ("report.decision.json", "decision"),
        ("customer-protocol.yaml", "acceptance-protocol"),
        ("campaign.json", "campaign"),
        ("recipe.yml", None),
        ("report.oscal.json", None),
        ("attestation.v2.schema.json", None),
        ("acceptance-protocol.v1.schema.json", None),
    ],
)
def test_detection_is_by_name_with_exact_names_first(name: str, kind: str | None) -> None:
    found = detect_kind(Path(name))
    assert (found.name if found else None) == kind


def test_every_kind_name_is_offered_in_the_help() -> None:
    result = runner.invoke(app, ["validate", "--help"], env={"COLUMNS": "400"})
    assert result.exit_code == 0
    for kind in KINDS:
        assert kind.name in result.stdout
    assert "2 outranks 1" in result.stdout
