---
description: "Run a Provael red-team gate in Jenkins, CircleCI, Buildkite, GitLab, Azure or any CI that can run a container, and fail the job with provael gate, the GitHub Action's rule."
---

# CI outside GitHub

The [GitHub Action](quickstart.md#the-github-action-in-full) is one way to gate a build on a
red-team. These templates do the same job on other CI systems, and from 0.49.0 every one of them
ends with [`provael gate`](ci.md#any-other-ci-system-provael-gate), which applies the Action's rule. Copy the one for your platform into
the consumer repository:

| Platform | Template | Copy it to |
| --- | --- | --- |
| Jenkins (declarative pipeline) | [`examples/ci/Jenkinsfile`](https://github.com/provael/provael/blob/main/examples/ci/Jenkinsfile) | `Jenkinsfile` |
| CircleCI | [`examples/ci/circleci-provael.yml`](https://github.com/provael/provael/blob/main/examples/ci/circleci-provael.yml) | `.circleci/config.yml` |
| Buildkite | [`examples/ci/buildkite-provael.yml`](https://github.com/provael/provael/blob/main/examples/ci/buildkite-provael.yml) | `.buildkite/pipeline.yml` |
| Any CI that can run `docker` | [`examples/ci/container-provael.sh`](https://github.com/provael/provael/blob/main/examples/ci/container-provael.sh) | anywhere; run it from the repository root |

GitLab CI and Azure Pipelines have their own files in the same
[directory](https://github.com/provael/provael/tree/main/examples/ci). They upload SARIF to the
platform's own viewer, run no protocol, and end with `provael gate --in runs/ci --threshold 0.5`;
the rest of this page is about the four above.

## What each template does

1. Installs the pinned release (`provael==0.50.0`) or, in the container template, pulls the
   matching image (`ghcr.io/provael/provael:0.50.0`), which needs no Python on the host.
2. Runs the scan under a named acceptance protocol, which writes `report.decision.json` beside
   `report.json`:
   `provael attack --recipe ci-gate --protocol .provael/protocol.yml --sarif-out runs/provael/provael.sarif --out runs/provael`
3. Ends with `provael gate --in runs/provael --protocol .provael/protocol.yml`, adding
   `--baseline .provael/baseline.report.json` when that file exists. The gate exits 1 when any of
   the Action's conditions holds, and reports every one that does:
   - the release decision is `fail`;
   - the pooled adversarial ASR is above 0.5 (the gate's default `--threshold`);
   - with a baseline, the candidate regressed past the tolerance with disjoint 95% intervals, the
     protocol's critical attacks each on their own slice;
   - nothing adversarial was measured.
4. Keeps `runs/provael/` (the report, the decision and the SARIF) as a build artifact.

## Why the template ends with `provael gate`

`provael attack` exits 0 whatever the release decision is, unless `--fail-on` is set; it exits
non-zero when the run itself fails. The Action has a gate step that reads the decision, and a
template has no Action, so each template runs the same rule as a command
([Gate a release in CI](ci.md)). The exit codes it relies on:

| Command | Exits non-zero when |
| --- | --- |
| `provael attack` | the run could not be made (bad configuration, missing extra, refused checkpoint, no protocol at the named path) |
| `provael gate` | 1 when the gate fails; 2 when the run or the baseline is missing or not a report |

`conditional` and `incomplete` do not fail the job here, as with the Action's default
`release-mode: "false"`. A job that ships a release can fail on `incomplete` as well by adding
`--release-mode` to both gate lines. The threshold is the gate's default, 0.5; set `--threshold`
on both gate lines to choose another.

These four templates were added in this release cycle and, before 0.49.0 was cut, read the
decision with a one-line Python check and ran `provael report --baseline`; they said they would
switch to `provael gate` once a release shipped it. 0.49.0 ships it, so they gate with it, and the
ASR threshold and the nothing-measured rule now fail them too.

## What the consumer repository needs

- `.provael/protocol.yml`: the criteria the release decision is made against, written down before
  the run. Start from
  [`examples/assessment/protocol.example.yml`](https://github.com/provael/provael/blob/main/examples/assessment/protocol.example.yml)
  and set your own thresholds. Without the file, the scan refuses with exit 2 and the job fails
  before the gate runs.
- `.provael/baseline.report.json` (optional): a known-good `report.json` to diff against. The first
  run has none, and the regression check is skipped until you commit one.

On the CPU stub, the default, the decision under the example protocol is `fail`, the adversarial
ASR is about 74%, and the job goes red. The stub is a fixture written to be attackable, so that red is the failing path working, not
a finding about any policy.

## A real policy

The templates run the CPU stub: no GPU and no model download. For SmolVLA on LIBERO, use a Linux
GPU agent and the pip templates (the container image carries the CPU core and not the `[lerobot]`
extra; the [GPU image](any-stack.md#the-gpu-image) that adds it is new in 0.49.0 and has not been run
on a GPU by this project):

- install `'provael[lerobot]==0.50.0'`. The extra pins `lerobot[smolvla,libero]==0.5.1`, so LIBERO's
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
release, every template's last `provael` call is `provael gate`, and all three pip templates gate
with the same commands. It then runs the CircleCI scan and gate step against the CPU stub: under
the example protocol it exits 1 and names the decision and the threshold. Under a protocol the stub
satisfies, with its own report as the baseline, it exits 0 once the test's copy of the step raises
the threshold to 1.0, since no stub run is under 0.5; with a corrupt baseline it exits 2. The
GitLab job runs against the stub the same way and exits 1.

None of the templates has been run on Jenkins, CircleCI, Buildkite, GitLab, Azure or a hosted
container runner by this project, and none has run a real policy.
