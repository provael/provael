#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
# Any CI that can run `docker`: run a Provael red-team from the published container image and
# exit non-zero when `provael gate` fails. No Python on the host. Copy it into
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
# fixture written to be attackable, so under the example protocol its decision is `fail`, its
# adversarial ASR is above 0.5, and the script exits 1, which is the failing path working. The image
# carries the CPU core and no `[lerobot]` extra, so a real policy needs the pip route on a GPU
# machine instead (see Jenkinsfile, circleci-provael.yml or buildkite-provael.yml beside this file).
#
# The script ends with `provael gate` (docs/ci.md), the GitHub Action's rule as a command: it
# exits 1 when the release decision is `fail`, when the pooled adversarial ASR is above 0.5 (its
# default `--threshold`), on a regression against the baseline, or when nothing adversarial was
# measured, and reports every reason that applies. `provael attack` itself exits 0 whatever the
# decision is. `conditional` and `incomplete` decisions do not fail it; add `--release-mode` to
# the gate line to fail `incomplete` too.
set -euo pipefail

# Pin the release; `:latest` moves. PROVAEL_IMAGE overrides it, e.g. for a mirror.
IMAGE="${PROVAEL_IMAGE:-ghcr.io/provael/provael:0.51.0}"

# The repository is mounted at /work and the container runs as the calling user, so what it writes
# under runs/ belongs to the job and outlives `--rm`. HOME=/tmp: that user has no home in the image.
provael_container() {
  docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD:/work" -w /work "$@"
}

provael_container "$IMAGE" attack --recipe ci-gate --protocol .provael/protocol.yml \
  --sarif-out runs/provael/provael.sarif --out runs/provael

# The gate, with the regression check once a known-good report is committed.
if [ -f .provael/baseline.report.json ]; then
  provael_container "$IMAGE" gate --in runs/provael --protocol .provael/protocol.yml \
    --baseline .provael/baseline.report.json
else
  provael_container "$IMAGE" gate --in runs/provael --protocol .provael/protocol.yml
fi
