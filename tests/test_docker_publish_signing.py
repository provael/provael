# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The container image is signed and attested by the digest the build pushed, with scoped tokens.

WHY. Until December 2026 the GHCR image was the one adopter surface that shipped with nothing a
stranger could verify, while the wheel, the sdist and every release asset carried Sigstore bundles
and SLSA provenance. `docker-publish.yml` now signs it with cosign, attests its build provenance and
attests a CycloneDX SBOM of it. Each of those is easy to break without a failing run:

* sign a TAG instead of the digest, and the signature covers whatever the tag points at when the
  verifier looks, which an attacker with push access can change after signing;
* read the digest from somewhere other than the build step, and the records describe another image;
* widen a permission, and the job that executes the Dockerfile, or the one where syft parses the
  pushed image, holds an OIDC token or a write scope it never needed.

So this parses the workflow and holds all three. It reads YAML only; nothing here runs Docker.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "docker-publish.yml"
IMAGE = "ghcr.io/provael/provael"
#: The expression a signing step must use for the digest: the publish job's output.
DIGEST_EXPR = re.compile(r"\$\{\{\s*needs\.publish\.outputs\.digest\s*\}\}")
#: Scopes that let a token sign, attest or publish.
SENSITIVE = {"id-token", "attestations", "packages"}


def _doc() -> dict[str, Any]:
    doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(doc, dict)
    return doc


def _jobs() -> dict[str, dict[str, Any]]:
    return dict(_doc()["jobs"])


def _steps(job: str) -> list[dict[str, Any]]:
    return list(_jobs()[job]["steps"])


def _uses(job: str, action: str) -> dict[str, Any]:
    matches = [s for s in _steps(job) if str(s.get("uses", "")).startswith(f"{action}@")]
    assert len(matches) == 1, f"expected one {action} step in `{job}`, found {len(matches)}"
    return matches[0]


def test_the_triggers_platforms_and_tags_are_unchanged() -> None:
    """Signing was added around the build; the build itself was not to move."""
    on = _doc()[True]  # PyYAML reads the bare key `on` as the boolean True
    assert on["push"] == {"tags": ["v*"]} and "workflow_dispatch" in on
    build = _uses("publish", "docker/build-push-action")["with"]
    assert build["platforms"] == "linux/amd64,linux/arm64"
    assert build["push"] is True
    tags = _uses("publish", "docker/metadata-action")["with"]["tags"]
    assert "type=semver,pattern={{version}}" in tags and "type=raw,value=latest" in tags


def test_the_publish_job_exports_the_build_steps_digest() -> None:
    build = _uses("publish", "docker/build-push-action")
    step_id = build.get("id")
    assert step_id, "the build step has no id, so nothing can read its digest output"
    output = _jobs()["publish"]["outputs"]["digest"]
    assert re.fullmatch(rf"\$\{{\{{\s*steps\.{step_id}\.outputs\.digest\s*\}}\}}", output), output


def test_the_sign_job_waits_for_publish_and_sbom_and_reads_the_digest() -> None:
    sign = _jobs()["sign"]
    assert set(sign["needs"]) == {"publish", "sbom"}
    assert DIGEST_EXPR.fullmatch(sign["env"]["DIGEST"]), sign["env"]
    assert sign["env"]["IMAGE"] == IMAGE
    sbom = _jobs()["sbom"]
    assert sbom["needs"] == "publish"
    assert DIGEST_EXPR.fullmatch(sbom["env"]["DIGEST"]), sbom["env"]


@pytest.mark.parametrize(("job", "marker"), [("sign", "cosign sign"), ("sbom", "sbom-action")])
def test_the_digest_is_validated_before_it_is_used(job: str, marker: str) -> None:
    steps = _steps(job)
    guard = next(i for i, s in enumerate(steps) if "^sha256:[0-9a-f]{64}$" in str(s.get("run", "")))
    used = next(i for i, s in enumerate(steps) if marker in str(s.get("run") or s.get("uses")))
    assert guard < used
    assert "exit 1" in steps[guard]["run"]


def test_cosign_signs_by_digest_never_by_tag() -> None:
    (run,) = [str(s["run"]) for s in _steps("sign") if "cosign sign" in str(s.get("run", ""))]
    assert "cosign sign --yes" in run
    assert '"${IMAGE}@${DIGEST}"' in run, run
    assert ":latest" not in run and "${{" not in run, "a tag, or an expression pasted into shell"


def test_the_cosign_installer_names_the_cosign_it_installs() -> None:
    installer = _uses("sign", "sigstore/cosign-installer")
    assert re.fullmatch(r"v\d+\.\d+\.\d+", installer["with"]["cosign-release"])


def test_build_provenance_is_attested_by_digest_and_pushed() -> None:
    attest = _uses("sign", "actions/attest-build-provenance")["with"]
    assert attest["subject-name"] == IMAGE, "a tag in subject-name is refused by the action"
    assert DIGEST_EXPR.fullmatch(attest["subject-digest"])
    assert attest["push-to-registry"] is True


def test_the_sbom_is_of_the_pushed_digest_and_is_made_without_a_signing_scope() -> None:
    step = _uses("sbom", "anchore/sbom-action")
    assert step["env"]["SYFT_PLATFORM"] == "linux/amd64", "docs/verify-release.md names amd64"
    sbom = step["with"]
    assert sbom["image"].startswith(f"{IMAGE}@") and DIGEST_EXPR.search(sbom["image"])
    assert re.fullmatch(r"v\d+\.\d+\.\d+", sbom["syft-version"]), "syft must name its version"
    assert sbom["upload-release-assets"] is False, "release assets belong to release.yml"
    assert not any("sbom-action" in str(s.get("uses", "")) for s in _steps("sign")), (
        "syft runs in `sign` again, beside the OIDC token"
    )


def test_the_sign_job_attests_the_sbom_the_sbom_job_uploaded() -> None:
    sbom = _uses("sbom", "anchore/sbom-action")["with"]
    upload = _uses("sbom", "actions/upload-artifact")["with"]
    assert upload["path"] == sbom["output-file"]
    assert upload["if-no-files-found"] == "error"
    download = _uses("sign", "actions/download-artifact")["with"]
    assert download["name"] == upload["name"]
    attest = _uses("sign", "actions/attest")["with"]
    assert attest["sbom-path"] == sbom["output-file"]
    assert attest["subject-name"] == IMAGE
    assert DIGEST_EXPR.fullmatch(attest["subject-digest"])
    assert attest["push-to-registry"] is True


def test_signing_happens_after_the_digest_exists_and_in_order() -> None:
    names = [str(s.get("uses") or s.get("run")) for s in _steps("sign")]
    order = ["docker/login-action", "cosign-installer", "cosign sign",
             "attest-build-provenance", "actions/download-artifact", "actions/attest@"]
    positions = [next(i for i, n in enumerate(names) if marker in n) for marker in order]
    assert positions == sorted(positions), list(zip(order, positions, strict=True))


def test_top_level_permissions_grant_no_write() -> None:
    assert _doc()["permissions"] == {"contents": "read"}


def test_the_build_job_holds_no_signing_scope() -> None:
    """The job that runs the Dockerfile pushes the image and nothing else."""
    assert _jobs()["publish"]["permissions"] == {"contents": "read", "packages": "write"}


def test_the_sbom_job_can_only_read_packages() -> None:
    """syft parses the pushed image here; no write scope and no OIDC token sit beside it."""
    assert _jobs()["sbom"]["permissions"] == {"packages": "read"}


def test_the_sign_job_holds_exactly_what_signing_needs() -> None:
    assert _jobs()["sign"]["permissions"] == {
        "packages": "write",
        "id-token": "write",
        "attestations": "write",
    }


@pytest.mark.parametrize("job", ["publish", "sbom", "sign"])
def test_no_job_opts_into_a_scope_it_was_not_listed_for(job: str) -> None:
    allowed = {"publish": {"packages"}, "sbom": set(), "sign": SENSITIVE}[job]
    granted = {k for k, v in _jobs()[job]["permissions"].items() if v == "write"}
    assert granted <= allowed, f"`{job}` gained {granted - allowed}"


def test_only_the_sign_job_can_mint_an_oidc_token() -> None:
    holders = {name for name, job in _jobs().items() if "id-token" in job.get("permissions", {})}
    assert holders == {"sign"}


def test_no_other_job_exists_to_inherit_a_scope() -> None:
    assert set(_jobs()) == {"publish", "sbom", "sign"}, "a new job must declare its permissions"
