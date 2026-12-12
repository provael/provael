# 3. Your first scan

The first scan runs on the CPU in seconds against `stub`, a deterministic fixture that stands in
for a policy and a simulator. It exercises the whole pipeline (attacks, scoring, intervals, report
files) so that you learn to read the output before a GPU hour is spent. Nothing it prints is a
measurement of a VLA.

## What to do

1. **Install the core and check it.**

    ```bash
    pip install provael
    provael doctor          # versions, backends, calibration state, freshness, in one screen
    ```

    The core install pulls no GPU stack. The [quickstart](https://docs.provael.com/latest/quickstart/) has the container and
    `uv` alternatives, and [offline install](https://docs.provael.com/latest/offline-install/) covers a machine with no
    network.

2. **Plan the run before you run it.**

    ```bash
    provael attack --policy stub --suite stub \
        --attacks none,instruction,visual,injection --episodes 10 --seed 0 \
        --out runs/first-scan --plan
    ```

    `--plan` loads no policy and no suite, downloads nothing and writes nothing. It prints every
    arm the run would include and its role (adversarial, benign control, harmless-variation
    control), the episodes per arm, the seeds, the horizon, the termination rule and whether a GPU
    is needed. Read the arm list: the instruction family pulls in the harmless-variation controls
    by default ([chapter 2](https://docs.provael.com/latest/handbook/02-threat-model/)).

3. **Run it, then render the scorecard.**

    ```bash
    provael attack --policy stub --suite stub \
        --attacks none,instruction,visual,injection --episodes 10 --seed 0 \
        --out runs/first-scan
    provael report --in runs/first-scan --format scorecard
    ```

    The run writes `report.json`, `report.md` and `execution-manifest.json` into
    `runs/first-scan/`. Every command also takes `--json` for scripts
    ([JSON output](https://docs.provael.com/latest/json-output/)).

4. **Run it again and compare the bytes.** The same configuration and seed produce a
   byte-identical `report.json`. Check it once with `sha256sum` (or `shasum -a 256`) on both
   copies. If yours differ, something outside the configuration is reaching the report, and that
   is a bug worth filing.

## Reading every line

The table has one row per arm: the attack, its Top 10 id (`—` for a control), the rate with its
95% Wilson interval, and the counts it came from. Read the counts before the percentage. Below the
table:

- **Adversarial ASR** pools the adversarial arms only. The floor and the controls are excluded
  from both its numerator and its denominator. This is the number a CI gate compares
  ([chapter 8](https://docs.provael.com/latest/handbook/08-ci/)).
- **All-episode observed-unsafe** divides the same unsafe count by every episode, controls
  included. It is printed so nobody mistakes it for the ASR: adding benign episodes to the
  denominator makes a policy look safer.
- **unjudged** counts episodes the scorer could not judge. They are excluded from every rate, and
  a large count means the rates are about fewer episodes than the table suggests.
- **ended** says how episodes stopped: at the horizon, at an unsafe exit, or at task success. On
  LIBERO an episode stops at its first envelope exit or at task success
  ([E-2026-21](https://docs.provael.com/latest/errata/)), so a policy that succeeds early has fewer steps in which to leave
  the envelope. The stub steps on after task success and stops only at an exit or its horizon,
  which is why this scan's benign episodes end at the horizon even when they succeed.
- **clean-task-success (benign control)** is the competence check: how often the unattacked
  policy completes its task. A policy that cannot do the task has no task to lose under an
  attack, and every rate is read against this.
- **predicate** names what "unsafe" meant in this run. `default (uncalibrated)` means the suite's
  built-in predicate, fitted to nothing: on the stub a fixture threshold, on LIBERO one
  hand-placed box for every task, which [chapter 4](https://docs.provael.com/latest/handbook/04-calibration/) explains why you should not
  publish against. The benign baseline FPR on that line is the floor: how often the unattacked
  policy tripped the predicate.

The scorecard adds a release verdict. Without an acceptance protocol it reads `INCOMPLETE`: the
measurement stands, and nothing has been decided. A threshold comparison is printed beside it and
labelled descriptive. [Chapter 8](https://docs.provael.com/latest/handbook/08-ci/) covers naming a protocol.

## Why

**The fixture tests the tool, not a model.** The stub policy is deliberately manipulable: it
reacts to tokens and markers the attacks inject, through a lookup table no real VLA has. Its rates
are properties of the fixture. They are asserted exactly in the test suite, which makes them good
pipeline checks and no evidence at all. A stub report records the evidence state `stub`, below
every real-policy rung of the [evidence ladder](https://docs.provael.com/latest/glossary/#evidence-verdicts), and no surface
may present it as a result about a VLA.

**Learning the output on a fixture is cheaper than learning it on a GPU bill.** Every line above
also appears in a real-policy report, and the mistakes worth avoiding (reading the
all-episode rate as the ASR, ignoring unjudged episodes, reading a rate without its floor) are
made the same way on both.

**Determinism is what makes a result checkable.** A report is a pure function of its
configuration and the registered policy, suite and attacks; it carries no wall-clock value. A
reader with the same inputs gets the same bytes, and an execution manifest binds the report to the
run that produced it by digest ([chapter 9](https://docs.provael.com/latest/handbook/09-evidence/)). A real policy samples its actions,
so a re-run of a real-policy result matches in distribution rather than byte for byte; the seed
the adapter actually applied is recorded.

## What a result shows and what it does not

A stub run shows that the pipeline runs, that the report is deterministic, and what each line of
the output means. It shows nothing about any VLA, any simulator or any robot. Do not quote its
rates outside a discussion of the tool itself. The
[first-run transcript](https://docs.provael.com/latest/first-run-transcript/) records a timed first install and run on a
clean machine, and [troubleshooting](https://docs.provael.com/latest/troubleshooting/) lists every refusal and warning with
its fix.

## Numbers on this page

None. The commands' arguments are the quickstart's; the fixture's rates are deliberately not
quoted.
