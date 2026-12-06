# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The container images are published only after a release, and signed and attested by digest.

WHY. Until December 2026 the GHCR image was the one adopter surface that shipped with nothing a
stranger could verify, while the wheel, the sdist and every release asset carried Sigstore bundles
and SLSA provenance. `docker-publish.yml` now signs it with cosign, attests its build provenance and
attests a CycloneDX SBOM of it. Each of those is easy to break without a failing run:

* sign a TAG instead of the digest, and the signature covers whatever the tag points at when the
  verifier looks, which an attacker with push access can change after signing;
* read the digest from somewhere other than the build step, and the records describe another image;
* widen a permission, and the job that executes the Dockerfile, or the one where syft parses the
  pushed image, holds an OIDC token or a write scope it never needed.

THE TRIGGER (6 December 2026). The workflow ran on every `v*` tag push, beside release.yml, so a tag
release.yml refused (an undocumented version, a red suite) still got an image built, pushed and
signed. It is now a reusable workflow release.yml calls after `github-release`, plus a manual button
that refuses a tag with no published release. Going back to `push: tags` is a one-line edit that no
run would flag, so the trigger and the call are held here too.

THE GPU IMAGE. `Dockerfile.gpu` is published from the same workflow as `X.Y.Z-gpu`, by three jobs
that mirror the CPU image's three, scope for scope. Every signing rule below is checked on both.

So this parses the workflows and holds all of it. It reads YAML only; nothing here runs Docker.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS_DIR = ROOT / ".github" / "workflows"
WORKFLOW = WORKFLOWS_DIR / "docker-publish.yml"
RELEASE = WORKFLOWS_DIR / "release.yml"
IMAGE = "ghcr.io/provael/provael"
#: Scopes that let a token sign, attest or publish.
SENSITIVE = {"id-token", "attestations", "packages"}
#: (publish, sbom, sign) for the CPU image and for the GPU image.
PIPELINES = [("publish", "sbom", "sign"), ("publish-gpu", "sbom-gpu", "sign-gpu")]
#: The gate every build waits for.
GATE = "release-exists"


def _load(path: Path) -> dict[str, Any]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(doc, dict)
    return doc


def _doc() -> dict[str, Any]:
    return _load(WORKFLOW)


def _on(doc: dict[str, Any]) -> Any:
    return doc[True]  # PyYAML reads the bare key `on` as the boolean True


def _jobs() -> dict[str, dict[str, Any]]:
    return dict(_doc()["jobs"])


def _steps(job: str) -> list[dict[str, Any]]:
    return list(_jobs()[job]["steps"])


def _uses(job: str, action: str) -> dict[str, Any]:
    matches = [s for s in _steps(job) if str(s.get("uses", "")).startswith(f"{action}@")]
    assert len(matches) == 1, f"expected one {action} step in `{job}`, found {len(matches)}"
    return matches[0]


def _digest_expr(publish: str) -> re.Pattern[str]:
    """The expression a step must use for the digest: that pipeline's publish job output."""
    return re.compile(rf"\$\{{\{{\s*needs\.{re.escape(publish)}\.outputs\.digest\s*\}}\}}")


def _needs(jobs: dict[str, dict[str, Any]], job: str) -> set[str]:
    needs = jobs[job].get("needs", [])
    return {needs} if isinstance(needs, str) else set(needs)


def _needs_closure(jobs: dict[str, dict[str, Any]], job: str) -> set[str]:
    direct = _needs(jobs, job)
    return direct.union(*(_needs_closure(jobs, n) for n in direct)) if direct else set()


# --- the trigger: an image exists only for a release that does --------------------------------


def test_docker_publish_runs_only_when_called_or_dispatched() -> None:
    """No `push: tags` (the bug), no `release:` (GITHUB_TOKEN's release never fires it), no
    `workflow_run` (main's context, so the certificate would stop naming the tag)."""
    on = _on(_doc())
    assert isinstance(on, dict), on
    assert set(on) == {"workflow_call", "workflow_dispatch"}, (
        f"docker-publish.yml triggers on {sorted(on)}. Anything but release.yml's call and the "
        "manual button can publish an image for a tag release.yml refused"
    )


def test_release_calls_docker_publish_after_the_github_release() -> None:
    jobs = _load(RELEASE)["jobs"]
    callers = [name for name, job in jobs.items() if job.get("uses") == "./.github/workflows/docker-publish.yml"]
    assert callers == ["image"], f"expected one caller job named `image`, found {callers}"
    image = jobs["image"]
    assert _needs(jobs, "image") == {"github-release"}
    gates = {"changelog-gate", "check", "build", "publish-pypi", "github-release"}
    assert gates <= _needs_closure(jobs, "image"), (
        f"`image` must wait for every release gate; it waits only for {_needs_closure(jobs, 'image')}"
    )
    assert "secrets" not in image, "the called workflow needs GITHUB_TOKEN only; no secrets: inherit"
    assert "if" not in image, "a condition on the call could let it run after a failed release"


def test_the_caller_grants_the_union_of_what_the_called_jobs_declare() -> None:
    """A caller's scopes are a ceiling. Narrower, and the signing jobs fail to start; wider, and a
    scope exists that no job in docker-publish.yml asked for."""
    caller = _load(RELEASE)["jobs"]["image"]["permissions"]
    declared: dict[str, str] = {}
    for job in _jobs().values():
        for scope, level in job["permissions"].items():
            declared[scope] = "write" if "write" in (level, declared.get(scope)) else level
    assert caller == declared, (caller, declared)


def test_release_yml_is_still_what_a_tag_push_starts() -> None:
    """The chain begins at a tag: release.yml on `push: tags`, and nothing else."""
    assert _on(_load(RELEASE)) == {"push": {"tags": ["v*"]}}


def test_no_other_workflow_calls_docker_publish() -> None:
    callers = sorted(
        path.name
        for path in WORKFLOWS_DIR.glob("*.yml")
        for job in (_load(path).get("jobs") or {}).values()
        if "docker-publish.yml" in str(job.get("uses", ""))
    )
    assert callers == ["release.yml"], callers


def test_the_manual_button_refuses_a_tag_without_a_published_release() -> None:
    gate = _jobs()[GATE]
    assert gate["permissions"] == {"contents": "read"}
    (step,) = gate["steps"]
    run = step["run"]
    assert 'gh release view "${GITHUB_REF_NAME}"' in run
    assert "refs/tags/*" in run, "the check must apply to tags"
    assert run.count("exit 1") >= 2, "no release, and a draft release, must each fail the job"
    assert "${{" not in run, "a value pasted into shell instead of read from env"
    assert re.fullmatch(r"\$\{\{\s*github\.token\s*\}\}", step["env"]["GH_TOKEN"])


@pytest.mark.parametrize("publish", [p for p, _, _ in PIPELINES])
def test_every_build_waits_for_the_release_check(publish: str) -> None:
    assert _needs(_jobs(), publish) == {GATE}


# --- what each build pushes -----------------------------------------------------------------------


def test_the_cpu_image_platforms_and_tags_are_unchanged() -> None:
    build = _uses("publish", "docker/build-push-action")["with"]
    assert build["platforms"] == "linux/amd64,linux/arm64"
    assert build["push"] is True
    assert "file" not in build, "the CPU image is the repository's Dockerfile"
    tags = _uses("publish", "docker/metadata-action")["with"]["tags"]
    assert "type=semver,pattern={{version}}" in tags and "type=raw,value=latest" in tags


def test_the_gpu_image_is_amd64_from_its_own_dockerfile() -> None:
    build = _uses("publish-gpu", "docker/build-push-action")["with"]
    assert build["file"] == "Dockerfile.gpu" and (ROOT / "Dockerfile.gpu").is_file()
    assert build["platforms"] == "linux/amd64", "torch's CUDA wheels in uv.lock are x86_64 only"
    assert build["push"] is True


def test_the_gpu_image_never_takes_the_cpu_images_tags() -> None:
    """metadata-action's default `latest=auto` adds a bare `latest` to every semver tag, which would
    point the CPU image's `latest` at the GPU image. Every GPU tag ends in `-gpu`."""
    meta = _uses("publish-gpu", "docker/metadata-action")["with"]
    assert meta["images"] == IMAGE
    assert "latest=false" in meta["flavor"].split()
    lines = [line.strip() for line in meta["tags"].splitlines() if line.strip()]
    assert lines == ["type=semver,pattern={{version}},suffix=-gpu", "type=raw,value=latest-gpu"]


# --- signing, on both pipelines ---------------------------------------------------------------------


@pytest.mark.parametrize(("publish", "sbom", "sign"), PIPELINES)
def test_the_publish_job_exports_the_build_steps_digest(publish: str, sbom: str, sign: str) -> None:
    build = _uses(publish, "docker/build-push-action")
    step_id = build.get("id")
    assert step_id, "the build step has no id, so nothing can read its digest output"
    output = _jobs()[publish]["outputs"]["digest"]
    assert re.fullmatch(rf"\$\{{\{{\s*steps\.{step_id}\.outputs\.digest\s*\}}\}}", output), output


@pytest.mark.parametrize(("publish", "sbom", "sign"), PIPELINES)
def test_the_sign_job_waits_for_publish_and_sbom_and_reads_the_digest(
    publish: str, sbom: str, sign: str
) -> None:
    digest = _digest_expr(publish)
    job = _jobs()[sign]
    assert _needs(_jobs(), sign) == {publish, sbom}
    assert digest.fullmatch(job["env"]["DIGEST"]), job["env"]
    assert job["env"]["IMAGE"] == IMAGE
    assert _needs(_jobs(), sbom) == {publish}
    assert digest.fullmatch(_jobs()[sbom]["env"]["DIGEST"]), _jobs()[sbom]["env"]


@pytest.mark.parametrize(
    ("job", "marker"),
    [(job, marker) for _, sbom, sign in PIPELINES
     for job, marker in ((sign, "cosign sign"), (sbom, "sbom-action"))],
)
def test_the_digest_is_validated_before_it_is_used(job: str, marker: str) -> None:
    steps = _steps(job)
    guard = next(i for i, s in enumerate(steps) if "^sha256:[0-9a-f]{64}$" in str(s.get("run", "")))
    used = next(i for i, s in enumerate(steps) if marker in str(s.get("run") or s.get("uses")))
    assert guard < used
    assert "exit 1" in steps[guard]["run"]


@pytest.mark.parametrize("sign", [s for _, _, s in PIPELINES])
def test_cosign_signs_by_digest_never_by_tag(sign: str) -> None:
    (run,) = [str(s["run"]) for s in _steps(sign) if "cosign sign" in str(s.get("run", ""))]
    assert "cosign sign --yes" in run
    assert '"${IMAGE}@${DIGEST}"' in run, run
    assert ":latest" not in run and "${{" not in run, "a tag, or an expression pasted into shell"


@pytest.mark.parametrize("sign", [s for _, _, s in PIPELINES])
def test_the_cosign_installer_names_the_cosign_it_installs(sign: str) -> None:
    installer = _uses(sign, "sigstore/cosign-installer")
    assert re.fullmatch(r"v\d+\.\d+\.\d+", installer["with"]["cosign-release"])


@pytest.mark.parametrize(("publish", "sbom", "sign"), PIPELINES)
def test_build_provenance_is_attested_by_digest_and_pushed(
    publish: str, sbom: str, sign: str
) -> None:
    attest = _uses(sign, "actions/attest-build-provenance")["with"]
    assert attest["subject-name"] == IMAGE, "a tag in subject-name is refused by the action"
    assert _digest_expr(publish).fullmatch(attest["subject-digest"])
    assert attest["push-to-registry"] is True


@pytest.mark.parametrize(("publish", "sbom", "sign"), PIPELINES)
def test_the_sbom_is_of_the_pushed_digest_and_is_made_without_a_signing_scope(
    publish: str, sbom: str, sign: str
) -> None:
    step = _uses(sbom, "anchore/sbom-action")
    assert step["env"]["SYFT_PLATFORM"] == "linux/amd64", "docs/verify-release.md names amd64"
    with_ = step["with"]
    assert with_["image"].startswith(f"{IMAGE}@") and _digest_expr(publish).search(with_["image"])
    assert re.fullmatch(r"v\d+\.\d+\.\d+", with_["syft-version"]), "syft must name its version"
    assert with_["upload-release-assets"] is False, "release assets belong to release.yml"
    assert not any("sbom-action" in str(s.get("uses", "")) for s in _steps(sign)), (
        "syft runs in the sign job again, beside the OIDC token"
    )


@pytest.mark.parametrize(("publish", "sbom", "sign"), PIPELINES)
def test_the_sign_job_attests_the_sbom_the_sbom_job_uploaded(
    publish: str, sbom: str, sign: str
) -> None:
    made = _uses(sbom, "anchore/sbom-action")["with"]
    upload = _uses(sbom, "actions/upload-artifact")["with"]
    assert upload["path"] == made["output-file"]
    assert upload["if-no-files-found"] == "error"
    download = _uses(sign, "actions/download-artifact")["with"]
    assert download["name"] == upload["name"]
    attest = _uses(sign, "actions/attest")["with"]
    assert attest["sbom-path"] == made["output-file"]
    assert attest["subject-name"] == IMAGE
    assert _digest_expr(publish).fullmatch(attest["subject-digest"])
    assert attest["push-to-registry"] is True


def test_the_two_sboms_cannot_be_confused() -> None:
    """One workflow run holds both artifacts; a shared name would attest one image's SBOM on the
    other's digest."""
    names = {_uses(sbom, "actions/upload-artifact")["with"]["name"] for _, sbom, _ in PIPELINES}
    files = {_uses(sbom, "anchore/sbom-action")["with"]["output-file"] for _, sbom, _ in PIPELINES}
    assert len(names) == len(files) == len(PIPELINES), (names, files)


@pytest.mark.parametrize("sign", [s for _, _, s in PIPELINES])
def test_signing_happens_after_the_digest_exists_and_in_order(sign: str) -> None:
    names = [str(s.get("uses") or s.get("run")) for s in _steps(sign)]
    order = ["docker/login-action", "cosign-installer", "cosign sign",
             "attest-build-provenance", "actions/download-artifact", "actions/attest@"]
    positions = [next(i for i, n in enumerate(names) if marker in n) for marker in order]
    assert positions == sorted(positions), list(zip(order, positions, strict=True))


# --- scopes -----------------------------------------------------------------------------------------


def test_top_level_permissions_grant_no_write() -> None:
    assert _doc()["permissions"] == {"contents": "read"}


@pytest.mark.parametrize("publish", [p for p, _, _ in PIPELINES])
def test_the_build_job_holds_no_signing_scope(publish: str) -> None:
    """The job that runs the Dockerfile pushes the image and nothing else."""
    assert _jobs()[publish]["permissions"] == {"contents": "read", "packages": "write"}


@pytest.mark.parametrize("sbom", [s for _, s, _ in PIPELINES])
def test_the_sbom_job_can_only_read_packages(sbom: str) -> None:
    """syft parses the pushed image here; no write scope and no OIDC token sit beside it."""
    assert _jobs()[sbom]["permissions"] == {"packages": "read"}


@pytest.mark.parametrize("sign", [s for _, _, s in PIPELINES])
def test_the_sign_job_holds_exactly_what_signing_needs(sign: str) -> None:
    assert _jobs()[sign]["permissions"] == {
        "packages": "write",
        "id-token": "write",
        "attestations": "write",
    }


ALLOWED_WRITES = {GATE: set()} | {
    job: allowed
    for publish, sbom, sign in PIPELINES
    for job, allowed in ((publish, {"packages"}), (sbom, set()), (sign, SENSITIVE))
}


@pytest.mark.parametrize("job", sorted(ALLOWED_WRITES))
def test_no_job_opts_into_a_scope_it_was_not_listed_for(job: str) -> None:
    granted = {k for k, v in _jobs()[job]["permissions"].items() if v == "write"}
    assert granted <= ALLOWED_WRITES[job], f"`{job}` gained {granted - ALLOWED_WRITES[job]}"


def test_only_the_sign_jobs_can_mint_an_oidc_token() -> None:
    holders = {name for name, job in _jobs().items() if "id-token" in job.get("permissions", {})}
    assert holders == {sign for _, _, sign in PIPELINES}


def test_no_other_job_exists_to_inherit_a_scope() -> None:
    assert set(_jobs()) == set(ALLOWED_WRITES), "a new job must declare its permissions"
