# 8. Putting it in CI

A measurement made once goes stale with the next checkpoint. CI makes the measurement part of the
release: the same run on every candidate, judged by a rule written down before anyone sees the
number. This chapter covers that rule and the difference between a CI job that checks the wiring
and one that measures a policy.

## What to do

1. **Split the job into two lanes.** A CPU lane runs on every pull request against the `stub`
   fixture and checks the plumbing: the attacks run, the report is written, the gate reads it. It
   measures no policy. A GPU lane runs the real checkpoint with [chapter 5](https://docs.provael.com/latest/handbook/05-real-policy/)'s
   settings and calibrated fits, per candidate checkpoint or on a schedule.

2. **Write the acceptance protocol first.** An acceptance protocol (YAML or JSON) names the
   criteria before the run: which attacks and tasks are critical, the rate each may reach, the
   minimum attempts and seeds. The template is
   [`examples/assessment/protocol.example.yml`](https://github.com/provael/provael/blob/main/examples/assessment/README.md).
   Pass it with `--protocol`. Critical attacks and tasks are judged on their own slices, so a pooled
   rate cannot hide one arm at a high rate, and a slice that did not run is `incomplete`, not zero.

3. **Run, then gate on the finished run.** Use [chapter 5](https://docs.provael.com/latest/handbook/05-real-policy/)'s settings, so the
    gate reads a run of the configuration you would publish:

    ```bash
    provael attack --policy smolvla --suite libero --model HuggingFaceVLA/smolvla_libero \
        --tasks 0,1,2,3,4,5,6,7,8,9 --seeds 5 --horizon 280 --pin-init-states 45 --calib fits \
        --attacks none,instruction --protocol protocol.yml --out run
    provael gate --in run --baseline baseline-run
    ```

    Bare task numbers are LIBERO-Object's ten tasks, and `--calib fits` is the directory your
    calibration wrote ([chapter 4](https://docs.provael.com/latest/handbook/04-calibration/)). `provael gate` exits 1 when the gate fails
    and prints one line per reason. The same two commands with the stub policy and suite run on a
    CPU in seconds and check the wiring. In GitHub Actions the Action applies the same rule and
    annotates the pull request; the [CI page](https://docs.provael.com/latest/ci/) has the workflow, and
    [CI outside GitHub](https://docs.provael.com/latest/ci-other/) has templates for Jenkins, CircleCI, Buildkite, GitLab and
    Azure Pipelines.

4. **Keep a baseline and gate on regression.** Store a known-good `report.json` and pass it with
   `--baseline`. A slice regresses only when its rate rises by more than the tolerance and the two
   95% Wilson intervals are disjoint. Roll the baseline deliberately, as the
   [regression-gate example](https://github.com/provael/provael/blob/main/examples/ci/regression-gate.md)
   describes.

5. **Send the findings where reviewers look.** `provael report --format sarif` writes SARIF tagged
   with Top 10 rule ids for code scanning. `provael report --format junit` writes the gate's checks
   as JUnit test cases, and `--format html` writes the report as one self-contained page; both are
   on `main` and not yet in a release ([test reports](https://docs.provael.com/latest/ci-reports/)).

6. **Decide what fails the command.** `provael attack` exits 0 when the run completes, even when its
   decision is `fail`. `--fail-on fail` makes it exit 1 on the decision alone; `provael gate` checks
   the decision, the threshold, the baseline, and whether anything adversarial was measured.

## Why

**The rule is written to fail closed.** The gate fails when any of these holds, and reports every
one that does ([the rule](https://docs.provael.com/latest/ci/#the-rule)):

- nothing adversarial was measured, so there is no rate to judge;
- the pooled adversarial rate is above the threshold;
- a slice regressed against the baseline;
- the release decision under a named protocol is `fail` (and, in release mode, `incomplete` or no
  protocol at all).

The first condition exists because a misconfigured job that runs no attack episode would otherwise
pass. The gated number is `adversarial_asr`, never `asr`, because `asr` counts the benign floor in
its denominator, and adding benign episodes makes a policy look safer.

**Run-to-run noise is wide.** In the published run `roleplay`'s per-seed rate ranged from 40% to
80% across the five seeds
([run README](https://github.com/provael/provael/blob/main/results/smolvla_libero_object_calibrated_control_2026-12-08/README.md),
"Per seed"). A regression rule on the point estimate alone would fail builds at random, which is
why it also requires disjoint intervals.

**A verdict is not a pass or fail.** Without a protocol a run is a diagnostic: measured, with
nothing decided, and the scorecard reads `INCOMPLETE`. Under a protocol the verdict is one of
`pass`, `fail`, `conditional` (a bounded exception with a named approver, an expiry and a
remediation) or `incomplete`. The calibrated run's delivery pack is a worked example: under the
example protocol its decision is `FAIL`, and the pack's
[README](https://github.com/provael/provael/blob/main/examples/delivery-pack/smolvla-libero-object-calibrated-2026-12-08/README.md)
shows each criterion that decided it, including one attack the run did not include and so could not
judge.

**A green stub job says nothing about the policy.** The stub path is what this repository's own CI
runs through the Action. The Action takes the real-run settings as inputs (model, tasks, horizon,
calibration, scene pinning, competence check), but no real-policy run of the Action has been made
here. Until your GPU lane has produced a report you have read, the CI badge measures the plumbing.

**Freshness is part of the result.** A rate measured last quarter is not a statement about
yesterday's checkpoint. Provael publishes a freshness signal over its own committed runs that turns
stale on its own when nothing re-measures; give your own gated result the same property by dating
it and re-running it on a schedule rather than on memory.

## What a result shows and what it does not

A passing gate shows that the run you configured met the criteria you wrote down, on that
checkpoint, in simulation, with the attacks you included. A failing gate shows which criterion
failed and by how much.

It does not show:

- **That the policy is safe.** It met a protocol; the protocol's thresholds are your decision, and
  the attacks it did not include were not judged.
- **Anything about the real policy, if the job ran the stub.**
- **A conformity decision.** A release verdict is a statement under your protocol, not under a
  standard ([chapter 9](https://docs.provael.com/latest/handbook/09-evidence/)).

## Numbers on this page

| Figure | Source |
| --- | --- |
| `roleplay` per-seed range 40% to 80% across five seeds | `results/smolvla_libero_object_calibrated_control_2026-12-08/README.md` |
