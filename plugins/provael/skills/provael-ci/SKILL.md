---
name: provael-ci
description: >-
  Add Provael to a repository's CI: the GitHub Action (scan, SARIF to code scanning, release
  gate, per-checkpoint regression gate, signed attestation), the pre-commit hook, or another CI
  system. Use when the user wants Provael to run on every checkpoint or pull request, or asks what
  a Provael CI job does and does not block.
license: Apache-2.0
compatibility: >-
  GitHub Actions for the gate. The default stub run needs a CPU runner only; a real policy needs a
  GPU runner and the [lerobot] extra.
metadata:
  provael-version: "0.50.0"
  source: https://github.com/provael/provael
---

# Provael in CI

Before editing a workflow, show the user the change and say what it will gate. Adding a job that
runs a real policy spends GPU time: ask first (see the provael skill's rules).

## GitHub Actions: the gate

```yaml
permissions:
  contents: read
  security-events: write            # upload SARIF to code scanning

jobs:
  provael:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: provael/provael@v0.50.0
        with:
          attacks: none,instruction,visual,injection   # keep `none`: the benign control
          asr-threshold: "0.5"
          baseline: .provael/baseline.report.json      # per-checkpoint regression gate
          regression-tolerance: "0.05"
```

What fails the job:

- no adversarial episode measured at all (the gate fails closed rather than pass on nothing);
- the pooled adversarial ASR above `asr-threshold`;
- a regression against `baseline`: a slice regresses only when the candidate rate beats the
  baseline by more than the tolerance and the two 95% Wilson intervals are disjoint;
- with `protocol:` (an acceptance protocol, YAML or JSON; template in `examples/assessment/`), a
  release decision of `fail`; with `release-mode: "true"`, `incomplete` fails too, and so does
  having no protocol at all;
- with `defense:` set, the mitigation gate (see the `mitigation-verdict` output);
- with `checkpoint-path` or `checkpoint-digest` set, a failed `provael verify-checkpoint` before
  anything loads: no pinned digest (required unless `require-checkpoint-digest: "false"`), a
  digest mismatch, or pickle weights without `allow-pickle-checkpoint`.

`fail-on-regression: "false"` reports a regression without failing the job.

Without a protocol the run is a diagnostic: measured, with no release decision.

Useful outputs: `asr` (the adversarial rate, `adversarial_asr` in report.json), `release-verdict`,
`regressed`, `sarif-file`. With `sign: "true"` and
`signing-key: ${{ secrets.PROVAEL_SIGNING_KEY }}` it also writes a signed regression
attestation. The defaults run the CPU stub, which checks the wiring.

The Action cannot run a real policy on LIBERO today: it has no input for the checkpoint
(`--model`) or the episode length (`--horizon`), so `policy: smolvla` would load the base model,
which Provael refuses on LIBERO, with 8-step episodes. For a real policy, run
`provael attack --policy smolvla --suite libero --model <checkpoint> --horizon 280 ...` in your own
GPU step (install `provael[lerobot]`), then gate on that run with
`provael report --in <run> --baseline <baseline>/report.json` or on `report.decision.json`. The
reference workflow
`.github/workflows/checkpoint-security-gate.yml` in the Provael repo keeps the baseline in the
Actions cache and promotes each passing checkpoint.

Keep the version in `uses:` pinned to a release tag.

## pre-commit

```yaml
repos:
  - repo: https://github.com/provael/provael
    rev: v0.50.0
    hooks:
      - id: provael
        # default: a fast CPU stub smoke run (wiring check, not a real-policy gate)
```

## Other CI systems (GitLab, Azure, Jenkins and the rest)

The repository ships GitLab and Azure templates in `examples/ci/`. They run the scan and publish
SARIF, and they do not fail the job on the result: `provael attack` exits 0 when the run
completes, even when `report.decision.json` says `fail`, and `provael report --threshold` exits 0
above the threshold. To gate there today, read `verdict` from `report.decision.json` in your own
step and fail on it, or use `provael report --in <run> --baseline <baseline>/report.json`, which
does exit non-zero when the candidate regressed. Tell the user this plainly; do not describe
those templates as gates.

## After a run

Hand the outputs to the provael-triage skill: it says how to read the rate, the floor, the
decision and the SARIF without overstating them.
