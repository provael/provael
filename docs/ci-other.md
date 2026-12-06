---
description: "Run a Provael red-team gate in Jenkins, CircleCI, Buildkite or any CI that can run a container, and fail the job on the release decision or on a regression."
---

# CI outside GitHub

The [GitHub Action](quickstart.md#the-github-action-in-full) is one way to gate a build on a
red-team. These templates do the same job on other CI systems. Copy the one for your platform into
the consumer repository:

| Platform | Template | Copy it to |
| --- | --- | --- |
| Jenkins (declarative pipeline) | [`examples/ci/Jenkinsfile`](https://github.com/provael/provael/blob/main/examples/ci/Jenkinsfile) | `Jenkinsfile` |
| CircleCI | [`examples/ci/circleci-provael.yml`](https://github.com/provael/provael/blob/main/examples/ci/circleci-provael.yml) | `.circleci/config.yml` |
| Buildkite | [`examples/ci/buildkite-provael.yml`](https://github.com/provael/provael/blob/main/examples/ci/buildkite-provael.yml) | `.buildkite/pipeline.yml` |
| Any CI that can run `docker` | [`examples/ci/container-provael.sh`](https://github.com/provael/provael/blob/main/examples/ci/container-provael.sh) | anywhere; run it from the repository root |

GitLab CI and Azure Pipelines have their own files in the same
[directory](https://github.com/provael/provael/tree/main/examples/ci).

## What each template does

1. Installs the pinned release (`provael==0.49.0`) or, in the container template, pulls the
   matching image (`ghcr.io/provael/provael:0.49.0`), which needs no Python on the host.
2. Runs the scan under a named acceptance protocol, which writes `report.decision.json` beside
   `report.json`:
   `provael attack --recipe ci-gate --protocol .provael/protocol.yml --sarif-out runs/provael/provael.sarif --out runs/provael`
3. Fails the job when the release decision is `fail`, with a one-line Python check that reads the
   `verdict` field of `report.decision.json`. A missing decision file fails it too: no decision is
   not a pass.
4. When `.provael/baseline.report.json` exists, runs `provael report --in runs/provael --baseline
   .provael/baseline.report.json --protocol .provael/protocol.yml`, which exits 1 when the candidate
   regressed past the tolerance with disjoint 95% intervals, the protocol's critical attacks each on
   their own slice.
5. Keeps `runs/provael/` (the report, the decision and the SARIF) as a build artifact.

## Why the template reads the decision itself

`provael attack` exits 0 whatever the release decision is; it exits non-zero when the run itself
fails. The Action has a gate step that reads the decision, and a template has no Action, so each
template carries the check. The exit codes it relies on:

| Command | Exits non-zero when |
| --- | --- |
| `provael attack` | the run could not be made (bad configuration, missing extra, refused checkpoint) |
| the decision check | the decision is `fail`, or there is no `report.decision.json` |
| `provael report --baseline` | 1 on a regression; 2 when the baseline is missing or not a report |

`conditional` and `incomplete` do not fail the job here, as with the Action's default
`release-mode: "false"`. A job that ships a release can fail on `incomplete` as well by changing
`verdict == "fail"` to `verdict in ("fail", "incomplete")`.

`provael gate` (0.49.0) makes both checks in one call ([Gate a release in CI](ci.md)), and it also
fails a run whose pooled adversarial ASR is above a threshold or that measured nothing
adversarial. These four templates keep their two checks, so what fails them is the decision and
the regression alone.

## What the consumer repository needs

- `.provael/protocol.yml`: the criteria the release decision is made against, written down before
  the run. Start from
  [`examples/assessment/protocol.example.yml`](https://github.com/provael/provael/blob/main/examples/assessment/protocol.example.yml)
  and set your own thresholds. Without a protocol there is no decision, and the decision check
  fails the job.
- `.provael/baseline.report.json` (optional): a known-good `report.json` to diff against. The first
  run has none, and the regression check is skipped until you commit one.

On the CPU stub, the default, the decision under the example protocol is `fail` and the job goes
red. The stub is a fixture written to be attackable, so that red is the failing path working, not
a finding about any policy.

## A real policy

The templates run the CPU stub: no GPU and no model download. For SmolVLA on LIBERO, use a Linux
GPU agent and the pip templates (the container image carries the CPU core and not the `[lerobot]`
extra; the [GPU image](any-stack.md#the-gpu-image) that adds it is new in 0.49.0 and has not been run
on a GPU by this project):

- install `'provael[lerobot]==0.49.0'`. The extra pins `lerobot[smolvla,libero]==0.5.1`, so LIBERO's
  simulator comes with it, on Linux;
- give the agent what LIBERO builds and renders with:
  [`examples/gpu-ci/modal_libero_suite.py`](https://github.com/provael/provael/blob/main/examples/gpu-ci/modal_libero_suite.py)
  lists the system packages (cmake and a C++ toolchain, the EGL and OSMesa GL libraries, the glib and
  X libraries OpenCV loads) and sets `MUJOCO_GL=egl` and `PYOPENGL_PLATFORM=egl`;
- add the run settings to the attack line:
  `--policy smolvla --suite libero --model HuggingFaceVLA/smolvla_libero --tasks libero_object/0 --horizon 280`.

Without `--model`, `smolvla` loads `lerobot/smolvla_base`, which does not load on LIBERO; without
`--horizon`, episodes are 8 steps, which exercises the pipeline and is not a measurement setting. The published
run used all ten `libero_object` tasks at horizon 280. Budget GPU-hours: the 9 August 2026 ten-task
run took 15.4 GPU-hours on L4s for 400 episodes ([reproduction request](reproduction-request.md)).

## What has been checked, and what has not

`tests/test_ci_templates.py` checks each template offline: the YAML parses, the Jenkinsfile's
brackets and strings balance, every shell body passes `bash -n`, every pin names the current
release, and all three pip templates gate with the same commands. It then runs the CircleCI scan
and gate step against the CPU stub: under the example protocol it exits 1, and under a protocol the
stub satisfies, with its own report as the baseline, it exits 0.

None of the four templates has been run on Jenkins, CircleCI, Buildkite or a hosted container
runner by this project, and none has run a real policy.
