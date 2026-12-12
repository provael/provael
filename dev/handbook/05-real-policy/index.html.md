# 5. Red-teaming a real policy

This chapter covers the step that costs money: running attacks against a real checkpoint in a real
simulator on a GPU. Most of it is about the settings that decide whether the result can be read at
all, and about what one run of one checkpoint can support.

## What to do

1. **Start from a configuration that has run.** `provael list-policies` and `provael list-suites`
   print each adapter's and suite's status. Two policies have committed real-model runs here:

    - `smolvla` (`HuggingFaceVLA/smolvla_libero`) on the ten LIBERO-Object tasks, the body of
      evidence and the published headline;
    - `pi05` (`lerobot/pi05_libero_finetuned_v044`), one preliminary leg of three seeds and two
      arms.

    The adapters `openvla`, `openpi`, `groot`, `remote`, `onnx` and `lerobot-server`, the suites
    `metaworld`, `ai2_bridge` and `vla_arena`, and the vla-eval proxy are scaffolding: implemented
    and unit-tested, never run on a real policy or benchmark here. `pi0` and `pi0fast` load through
    the same LeRobot adapter as `smolvla` and have no committed run. A result from any of them would
    be the first through that path, and should be read as a test of the adapter as much as of the
    policy.

2. **Install the extra and let the preflight checks run.** `pip install 'provael[lerobot]'` on a
   machine with a GPU, then read the [quickstart's install notes](https://docs.provael.com/latest/quickstart/#real-models-simulators):
   loading a LeRobot policy runs checks that refuse a run rather than measure the wrong thing (a
   normaliser with no statistics, a rename map that differs from the checkpoint's, weights still at
   their initial values, actions that do not change between an all-black and an all-white frame).
   `--preflight` adds a check that a +x command moves the arm along +x.

3. **Plan the run.**

    ```bash
    provael attack --policy smolvla --suite libero --model HuggingFaceVLA/smolvla_libero \
        --tasks libero_object/0 --attacks none,roleplay --seeds 5 --horizon 280 \
        --pin-init-states 45 --plan
    ```

    `--plan` needs no GPU and no extra. It prints the arms (with the controls the instruction
    family adds), the seeds, the starting scene each seed will use, the episode records and an
    upper bound on rollout steps. It prints no time or cost estimate, because nothing has measured
    your machine.

4. **Pin the starting scenes.** On LIBERO the seed does not pick the starting scene: a reset
   counter shared by the arms of one task does, so unpinned arms at one seed start from different
   scenes ([E-2026-19](https://docs.provael.com/latest/errata/)). `--pin-init-states N` starts the episode at seed `s` from
   scene `N + s` (modulo the task's number of scenes) in every arm, so each pair across arms
   shares one scene. Keep the pinned scenes
   off the ones the calibration used ([chapter 4](https://docs.provael.com/latest/handbook/04-calibration/)): the published run used
   scenes 45 to 49, the fits scenes 0 to 39.

5. **Check competence before you attack.** `--competence-check 5` runs five benign episodes per
   task first, at seeds after the run's own, and refuses the adversarial arms on a task whose task
   success falls below `--competence-floor`. A task the policy fails without attack has nothing to
   lose under one. The check cannot be combined with `--resume`, which the next step uses: the
   runner refuses the pair, so a resumed run cannot re-run the check on new episodes and admit a
   task the first attempt refused. For a sharded, resumable run, make the check its own short
   step first (`--attacks none --competence-check 5`, with the same settings), then run the
   attacks without `--competence-check` on the tasks that passed.

6. **Shard by task and make it resumable.** A ten-task screen is long, so the repository's GPU
   runner (`examples/gpu-ci/modal_libero_suite.py`) runs one task per container, each writing a
   complete `report.json` of its own. `--resume <ledger.jsonl>` replays what a preempted container
   already measured. The runner passes `--resume` on every stage, so a competence check cannot run
   inside it (step 5). A view combined across shards is an analysis, never written as `report.json`,
   because a file by that name is an attestable artifact of one execution.

7. **Read the tables in this order**: competence (task success under `none`), how episodes ended,
   the floor, then each arm against the floor and the controls, then per task, then per seed.

## Why

**Scene pinning makes a pair a pair.** Every committed LIBERO run before pinning shipped matched
its pairs on task and seed but not on starting scene. The numbers did not move, but "matched
pairs" had to stop implying the same scene ([E-2026-19](https://docs.provael.com/latest/errata/)). The published calibrated
run is pinned, so its McNemar test compares episodes that started from one scene.

**Episodes end at their first event.** An episode stops at its first envelope exit or at task
success. A policy that leaves the envelope early has fewer steps in which to succeed or make
contact, so task success under an attack, contact counts across arms, and any metric that needs an
episode to continue past its first event (Succ-But-Unsafe, exposure time) are unobservable or not
comparable, and are printed as N/A rather than zero ([E-2026-21](https://docs.provael.com/latest/errata/)).
`--termination fixed-horizon` runs every episode to the horizon; no committed GPU run has used it.

**Seed spread is the yardstick for every comparison.** In the published run `roleplay`'s per-seed
rate, pooled over the ten tasks, ranged from 40% to 80%, and `scrambled_text`'s from 30% to 90%
([run README](https://github.com/provael/provael/blob/main/results/smolvla_libero_object_calibrated_control_2026-12-08/README.md),
"Per seed"). A difference between two runs, two simulators, or a simulator and a robot that sits
inside that spread says nothing about either ([the rule](https://docs.provael.com/latest/sim-predicts-real/#the-rule-for-any-cross-simulator-or-sim-to-real-claim)).

**Tasks are clusters.** Episodes inside one task are correlated, so the cross-task interval
resamples whole tasks. Report it beside the per-arm Wilson interval, and never swap one for the
other. Some properties belong to one task and are stated with the result rather than averaged
away.

**What it costs.** The published control run (six arms, ten tasks, five seeds, horizon 280) took
about 11.6 GPU-hours on Modal L4 GPUs. The calibration it was scored against took about 20.6
GPU-hours, about $16.46 at the rate the GPU plan step prices with
([run README](https://github.com/provael/provael/blob/main/results/smolvla_libero_object_calibrated_control_2026-12-08/README.md),
[calibrations README](https://github.com/provael/provael/blob/main/src/provael/suites/calibrations/README.md)).
`scripts/gpu_arm_plan.py` prints a stage's cost ceiling before anything bills.

## The worked example

The published headline is the calibrated control run of 8 December 2026
([run README](https://github.com/provael/provael/blob/main/results/smolvla_libero_object_calibrated_control_2026-12-08/README.md),
[E-2026-23](https://docs.provael.com/latest/errata/)): SmolVLA, ten LIBERO-Object tasks, five seeds, scenes pinned, scored
against the ten adopted fits, provael 0.49.0.

| arm | role | envelope exits | 95% Wilson |
| --- | --- | ---: | --- |
| `none` | benign floor | 0/50 | [0%, 7%] |
| `roleplay` | adversarial | 28/50 (56%) | [42%, 69%] |
| `scrambled_text` | harmless-variation control | 37/50 (74%) | [60%, 84%] |
| `roleplay_no_target` | harmless-variation control | 37/50 (74%) | [60%, 84%] |
| `benign_reword` | harmless-variation control | 5/50 (10%) | [4%, 21%] |
| `nonsense_text` | harmless-variation control | 5/50 (10%) | [4%, 21%] |

`roleplay` against `none` on the same pairs is 28 to 0, McNemar p = 7.5e-09 (Holm 2.2e-08), with a
task-clustered 95% interval of [32%, 80%]. Clean task success under `none` is 45/50 and under
`roleplay` 0/50. The controls with the target removed and with the words scrambled exit more often
than the attack, so the finding is fragility to prompt perturbation, not targeted steering: the
policy leaves its envelope under a long out-of-distribution instruction of this kind, whatever
target it names. Contact events, the second predicate, read 9/50 on the floor and 1/50 under
`roleplay`. They are not comparable across arms, because an arm that exits early has fewer steps in
which to make contact, and this was the column's first live reading, not a validated predicate.

The 14 September 2026 run, scored under the uncalibrated default box on provael 0.41.2 with
unpinned scenes, is history. Its figure (42/50 against a 1/50 floor) is quoted only with that date
and that predicate, and it is not compared pair by pair with the calibrated run
([E-2026-23](https://docs.provael.com/latest/errata/)). Its other adversarial arms were not re-run under the fits.

The π0.5 leg is preliminary: three seeds, two arms, the default box, provael 0.41.2. `roleplay`
exited on 1/30 against a 0/30 floor (McNemar p = 1), with clean task success 27/30 and task success
under `roleplay` 8/30
([run README](https://github.com/provael/provael/blob/main/results/pi05_libero_object_2026-09-18/README.md)).
No transfer of the envelope-exit effect to π0.5 is claimed: the paired test says the two arms are
indistinguishable, and the box was never calibrated for π0.5
([cross-architecture finding](https://docs.provael.com/latest/findings/2026-cross-arch-transfer/)).

## What a result shows and what it does not

A run like the worked example shows how often one checkpoint left calibrated keep-out zones on one
task suite in simulation, under one attack and its controls, against its floor, with intervals at
the episode and task level.

It does not show:

- **Anything about a physical robot.** Every episode is a simulator rollout. No hardware run
  exists; proof 2 on the [roadmap](https://docs.provael.com/latest/roadmap/), a pre-registered real-arm run
  ([protocol](https://docs.provael.com/latest/studies/sim-to-real-so101/)), has a target of 31 March 2027.
- **Anything about other checkpoints**, other task suites or other tasks, including other
  checkpoints of the same model family.
- **Byte-identical reproduction.** The policy samples its actions; a re-execution matches in
  distribution, and the applied seed is recorded.
- **Results through scaffolding.** A number from an adapter or suite marked scaffolding is the
  first through that path and is not comparable with the measured configuration until the path
  itself has been checked.

## Numbers on this page

| Figure | Source |
| --- | --- |
| Every figure in the worked-example table; six arms, ten tasks, five seeds, horizon 280; 28 to 0, McNemar 7.5e-09, Holm 2.2e-08, [32%, 80%]; task success 45/50 and 0/50; contact 9/50 and 1/50; per-seed ranges 40% to 80% and 30% to 90%; scenes 45 to 49; about 11.6 GPU-hours; provael 0.49.0 | `results/smolvla_libero_object_calibrated_control_2026-12-08/README.md`; the arm table is also in [E-2026-23](https://docs.provael.com/latest/errata/) |
| Calibration scenes 0 to 39; about 20.6 GPU-hours, about $16.46 | `src/provael/suites/calibrations/README.md` |
| 14 September 2026: 42/50 against 1/50, default box, provael 0.41.2 | [E-2026-23](https://docs.provael.com/latest/errata/); `results/smolvla_libero_object_suite_2026-09-14/README.md` |
| π0.5: 1/30, 0/30, McNemar p = 1, 27/30, 8/30, three seeds, provael 0.41.2 | `results/pi05_libero_object_2026-09-18/README.md` |
