# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Each release attaches its SLSA provenance as `provael-X.Y.Z.intoto.jsonl`.

WHY. release.yml has attested the wheel, the sdist, the SBOM and SHA256SUMS since 0.42.0, and has
signed each with a cosign bundle since 0.44.0, but the attestation lived only in GitHub's store.
OpenSSF Scorecard's Signed-Releases check gives a release 10 only for a `*.intoto.jsonl` asset and
read 8 on each of 0.44.0 to 0.48.0 (30 November 2026); a reader without GitHub's API had no
provenance file to verify against either. The attest action writes the bundle it created to
`bundle-path`, so the release copies that file in. These tests hold the wiring: the file comes from
that output and nowhere else, it reaches `gh release create`, and the expression travels through
`env:` rather than into the script. They read YAML only; nothing runs.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

RELEASE = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "release.yml"


def _job(name: str) -> dict[str, Any]:
    doc = yaml.safe_load(RELEASE.read_text(encoding="utf-8"))
    return dict(doc["jobs"][name])


def _steps() -> list[dict[str, Any]]:
    return list(_job("github-release")["steps"])


def _index(predicate: Any) -> int:
    return next(i for i, step in enumerate(_steps()) if predicate(step))


def test_the_provenance_step_has_an_id_and_covers_wheel_and_sdist() -> None:
    attest = _steps()[_index(lambda s: "attest-build-provenance" in str(s.get("uses", "")))]
    assert attest.get("id") == "provenance"
    subjects = attest["with"]["subject-path"]
    assert "dist/*.whl" in subjects and "dist/*.tar.gz" in subjects


def test_the_intoto_file_is_the_attest_actions_bundle() -> None:
    attach = _steps()[_index(lambda s: ".intoto.jsonl" in str(s.get("run", "")))]
    assert re.fullmatch(
        r"\$\{\{\s*steps\.provenance\.outputs\.bundle-path\s*\}\}", attach["env"]["BUNDLE"]
    ), attach["env"]
    run = attach["run"]
    assert 'out="dist/provael-${GITHUB_REF_NAME#v}.intoto.jsonl"' in run
    assert 'cp "${BUNDLE}" "${out}"' in run
    assert "${{" not in run, "the bundle path must reach the script through env:, not inline"
    assert "exit 1" in run, "an empty bundle-path must fail the release, not attach nothing"


def test_the_intoto_file_is_attached_after_the_attestation_and_before_the_release() -> None:
    attest = _index(lambda s: "attest-build-provenance" in str(s.get("uses", "")))
    attach = _index(lambda s: ".intoto.jsonl" in str(s.get("run", "")))
    create = _index(lambda s: "gh release create" in str(s.get("run", "")))
    assert attest < attach < create
    assert '"${GITHUB_REF_NAME}" dist/*' in _steps()[create]["run"], "dist/* uploads the file"


def test_the_release_job_did_not_gain_a_scope() -> None:
    assert _job("github-release")["permissions"] == {
        "contents": "write",
        "id-token": "write",
        "attestations": "write",
    }


def test_pypi_keeps_its_pep_740_attestations() -> None:
    publish = next(
        s for s in _job("publish-pypi")["steps"]
        if str(s.get("uses", "")).startswith("pypa/gh-action-pypi-publish@")
    )
    assert publish["with"]["attestations"] is True
