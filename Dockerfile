# Reproducible Provael image (CPU core — no GPU, no model). Multi-stage uv build.
#   docker build -t provael .
#   docker run --rm provael attack --recipe full-sweep
#
# BOTH BASES ARE PINNED BY DIGEST, not by tag. A tag is a moving pointer: `python:3.12-slim-bookworm`
# is rebuilt on every CVE patch, so the same Dockerfile builds a different image next week and the
# published `provael/provael:0.33.0` stops being reproducible from its own source. For a security
# tool that ships evidence artifacts, "which base did this run on" has to have one answer.
#
# Each digest is the MULTI-ARCH INDEX (application/vnd.oci.image.index.v1+json), never a per-arch
# manifest. Pinning one architecture's manifest would silently drop arm64 from the published image —
# which already happened once here, in the other direction, and was invisible to CI because the
# runner is x86_64. Verify before changing:
#
#   docker buildx imagetools inspect python@sha256:4766d8... | head -3   # must say "Index"
#
# To refresh, resolve the tag and confirm the media type is an index:
#   crane digest python:3.12-slim-bookworm
#
# THE UV PIN MUST TRACK THE LOCKFILE FORMAT, not just "some uv". When uv.lock was `revision = 3`,
# a field uv 0.5.11 predates entirely, the old pin failed at `uv sync --locked` with:
#
#     error: Failed to parse `uv.lock` / TOML parse error at line 3320
#
# It had been broken for a while and nobody saw it, because nothing built this image — the
# Dockerfile shipped in the repo and was never exercised by CI. ci.yml now builds it on every PR
# (build only, no push) so the next drift fails in review instead of on the first publish attempt.
#
# UV 0.13.14, FROM 11 DECEMBER 2026. Releases 0.33.0 to 0.50.0 built this image with uv 0.9.18,
# which has three advisories: CVE-2026-119327 (its bundled CA store trusts an emSign root whose
# intermediate CA keys are compromised), CVE-2026-114109 (file write through entry-point names) and
# CVE-2026-114110 (file deletion through RECORD entries); SECURITY.md says what they reached. The pin
# names its version in the tag as well as the digest, because the digest alone said nothing an audit
# could read: ci.yml's "Audit tools the Dockerfiles pin (pip-audit)" step reads the version with
# scripts/dockerfile_tool_pins.py and audits it, and tests/test_dockerfiles.py holds Dockerfile.gpu
# to the same pin. The plain uv image holds its two binaries (/uv, /uvx) and no shell, so it is a
# stage to copy uv out of, not a base to build on.
# resolved 2026-12-11 from ghcr.io/astral-sh/uv:0.13.14
FROM ghcr.io/astral-sh/uv:0.13.14@sha256:c27ad011934a5ce853963fef628d402706dac38f6621bf9ccdae416e8fb225e8 AS uv

# THE BUILD STAGE IS THE RUNTIME'S OWN BASE (the same python digest as below), so the venv's
# interpreter link points at the interpreter the runtime stage has, by construction. uv's
# python3.12-bookworm-slim images stopped at 0.9.30. UV_PYTHON_DOWNLOADS=never: the interpreter is
# the base's, and no `uv sync` below may fetch another.
# python:3.12-slim-bookworm, resolved 2026-08-10.
FROM python@sha256:4766d8b510c428e595d74b9cc5bbb2fae8e26316fffb4adc89908d79aacd58a2 AS build
COPY --from=uv /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Two phases, so that editing src/ does not re-resolve and reinstall the dependency tree: the
# first layer's cache key covers only the lockfile, the second only the project. README.md is
# needed in phase one because pyproject's `readme = "README.md"` is read during metadata prep.
# `--extra attest` (cryptography) is installed so `provael attest` can sign inside the image.
# Without it the image's own signing command failed at run time (found 6 Dec 2026); the rest of
# the image stays the CPU core, with no ML stack. `--extra remote` (websockets, msgpack) lets the
# image reach a policy served elsewhere (`--policy remote`, `provael check-server`).
COPY pyproject.toml uv.lock README.md ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --extra attest --extra remote --no-install-project

COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --extra attest --extra remote --no-editable

# --- runtime: copy only the venv, no build tooling ---
# python:3.12-slim-bookworm, resolved 2026-08-10.
FROM python@sha256:4766d8b510c428e595d74b9cc5bbb2fae8e26316fffb4adc89908d79aacd58a2 AS runtime
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"
# Defence in depth: the CPU CLI needs no root, so run as an unprivileged user.
RUN useradd --create-home --uid 10001 provael
USER provael

# WORKDIR must be somewhere this user can WRITE, and /app is root-owned. Every run writes its
# report to `--out` (default `runs/`, relative to cwd), so with WORKDIR /app the very first
# command anyone tries dies on:
#
#     PermissionError: [Errno 13] Permission denied: 'runs'
#
# `provael --version` still worked, which is exactly why this survived: the image looked fine to
# anything that did not actually run a scan. Keep the unprivileged user — drop the unwritable cwd.
#
# To keep results after `--rm`, mount over it:
#   docker run --rm -v "$PWD/runs:/home/provael/runs" ghcr.io/provael/provael:latest attack --recipe quick
WORKDIR /home/provael

ENTRYPOINT ["provael"]
CMD ["--help"]
