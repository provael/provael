#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
# Any CI that can run `docker`: run a Provael red-team from the published container image and
# exit non-zero on the release decision or on a regression. No Python on the host. Copy it into
# the consumer repo and call it from a job step, from the repository root:
#
#   bash container-provael.sh
#
# What it needs in the consumer repo (docs/ci-other.md):
#   .provael/protocol.yml           the acceptance protocol the release decision is made against
#                                   (start from examples/assessment/protocol.example.yml)
#   .provael/baseline.report.json   optional: a known-good report.json for the regression check
#
# CPU stub by default: no GPU and no model download, a check that the gate is wired. The stub is a
# fixture written to be attackable, so under the example protocol its decision is `fail` and the
# script exits 1, which is the failing path working. The image carries the CPU core and no
# `[lerobot]` extra, so a real policy needs the pip route on a GPU machine instead (see
# Jenkinsfile, circleci-provael.yml or buildkite-provael.yml beside this file).
#
# `provael attack` exits 0 whatever the release decision is, so the script reads the decision
# itself. `provael gate` (0.49.0) makes both checks in one call and adds the Action's ASR threshold
# and its nothing-measured rule; this template keeps the two checks, which fail on the decision
# and the regression alone.
set -euo pipefail

# Pin the release; `:latest` moves. PROVAEL_IMAGE overrides it, e.g. for a mirror.
IMAGE="${PROVAEL_IMAGE:-ghcr.io/provael/provael:0.49.0}"

# The repository is mounted at /work and the container runs as the calling user, so what it writes
# under runs/ belongs to the job and outlives `--rm`. HOME=/tmp: that user has no home in the image.
provael_container() {
  docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD:/work" -w /work "$@"
}

provael_container "$IMAGE" attack --recipe ci-gate --protocol .provael/protocol.yml \
  --sarif-out runs/provael/provael.sarif --out runs/provael

# The release decision: exit 1 on "fail" (a missing file fails it too). The image's own Python.
provael_container --entrypoint python "$IMAGE" \
  -c 'import json, sys; verdict = json.load(open(sys.argv[1]))["verdict"]; print("release decision:", verdict); sys.exit(verdict == "fail")' runs/provael/report.decision.json

# The regression check, once a known-good report.json is committed (exits 1).
if [ -f .provael/baseline.report.json ]; then
  provael_container "$IMAGE" report --in runs/provael --baseline .provael/baseline.report.json \
    --protocol .provael/protocol.yml
fi
