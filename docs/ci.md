---
description: "Fail a CI job on a Provael result: the GitHub Action, provael gate for any other CI system, and attack --fail-on."
---

# Gate a release in CI

!!! note "New in 0.49.0"
    `provael gate` and `provael attack --fail-on` are new in 0.49.0; 0.48.0 and earlier have
    neither. The GitHub Action's gate is older.

A Provael run measures. Something else has to decide whether that measurement fails the job.
The GitHub Action and `provael gate` apply the rule below in full; `provael attack --fail-on`
applies its last part, the release decision, alone.

## The rule

A run fails the gate when any of these holds. Every one is checked and reported, so a run that
fails three ways shows all three, even when nothing adversarial was measured.

1. **Nothing adversarial was measured**: no applicable adversarial episode, so there is no attack
   rate to judge. This fails rather than passes.
2. **The pooled adversarial ASR is above the threshold** (default 0.5). The gated number is
   `adversarial_asr` in `report.json`, never `asr`: `asr` counts the benign control in its
   denominator, so adding the control would make a policy look safer.
3. **A regression against a baseline run**: the rate rose by more than the tolerance (default
   0.05) and the two 95% Wilson intervals are disjoint. Both conditions, so run-to-run noise does
   not trip it.
4. **The release decision is `fail`** under a named acceptance protocol (`--protocol`; a template
   is in `examples/assessment/`). In release mode, `incomplete` and a run with no protocol named
   fail too. `conditional` never fails; it is reported.

Without a protocol, a run is a diagnostic: measured, with nothing decided.

## GitHub Actions

The Action applies the rule and annotates the pull request. Its gate inputs are `asr-threshold`,
`baseline`, `regression-tolerance`, `fail-on-regression`, `protocol` and `release-mode`; see the
README's GitHub Action section for a workflow. Its defaults run the CPU stub, which checks the
wiring. Since 0.49.0 it also takes the run settings a real policy needs, each passed to
`provael attack` only when set: `model` (the checkpoint), `tasks`, `horizon` (the episode length),
`recipe`, `calib`, `termination`, `accelerator`, `pin-init-states` and `competence-check`, plus
`install-spec` for the `[lerobot]` extra on a Linux GPU runner. No real-policy run of the Action
has been made: the stub path is what this repository's CI exercises. Running the CLI and gating
with `provael gate`, as below, is the path a real policy has been through.

## Any other CI system: `provael gate`

Run the scan, then gate on the finished run:

```bash
provael attack --policy smolvla --suite libero --model HuggingFaceVLA/smolvla_libero \
    --horizon 280 --attacks none,instruction,visual,injection --protocol protocol.yml --out run
provael gate --in run --threshold 0.5 --baseline baseline-run
```

The same two commands with the default stub policy and suite (drop the first line's real-policy
flags) run on a CPU in seconds, which checks the wiring.

`provael gate` exits 1 when the gate fails and 0 when it passes, and prints one line per reason.
Its options mirror the Action's inputs: `--threshold`, `--baseline`, `--regression-tolerance`,
`--no-fail-on-regression`, `--protocol` (the protocol whose critical attacks the regression diff
also gates on their own slices) and `--release-mode`. The rule lives in one module,
`provael.gate`, and a test holds it to the Action's own copy case by case.

From 0.49.0 every template in
[`examples/ci/`](https://github.com/provael/provael/tree/main/examples/ci) for a system other than
GitHub (Jenkins, CircleCI, Buildkite, GitLab, Azure Pipelines and a plain-container script) ends
with `provael gate`, so each applies this rule: [CI outside GitHub](ci-other.md).

## `provael attack --fail-on`

`provael attack` exits 0 whenever the run completes, even when its release decision is `fail`.
That stays the default until 1.0. To fail the command itself on the decision:

- `--fail-on fail` exits 1 when the decision is `fail`.
- `--fail-on incomplete` also exits 1 on `incomplete` or when no protocol was named (release mode).

Every output is written before it exits. `--fail-on` reads the decision only: it does not check
the threshold, a baseline, or whether anything adversarial was measured. For those, use
`provael gate`.

## Test reports and a page for reviewers

`provael report --format junit` writes the gate's checks as JUnit XML, which GitLab, Azure DevOps,
Jenkins, CircleCI and the GitHub JUnit reporter actions show as test results, and
`--format html` writes `report.md` as one page a reviewer can open without the CLI:
[Test reports and an HTML page](ci-reports.md).

## Exit codes

The full list, command by command, is on [Exit codes](exit-codes.md).

## Reading the result from a script

Every command takes `--json` (from 0.49.0). `provael gate --json` prints one JSON
document on stdout, with `passed`, `errors` and `notes` under `result`, and an `error` object when
it exits non-zero; the exit codes are the same. See [JSON output](json-output.md).
