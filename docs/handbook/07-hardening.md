---
description: "Handbook chapter 7: the hardening loop: measure a defense the way an attack is measured, against an undefended baseline, its floor and its competence control, and credit it only as far as the evidence reaches."
---

# 7. The hardening loop

Red-teaming earns its cost when a finding changes the system. The loop is: measure, add a defense,
measure again under the same conditions, and keep the defense only if the second measurement shows
it helped without breaking the task. This chapter covers the second measurement, which is where
most defense claims go wrong.

## What to do

1. **Measure the undefended system first**, with the settings you will use for the defended run:
   the same policy and checkpoint, tasks, seeds, scenes, horizon and predicate.

2. **Run the same configuration with the defense in place.**

    ```bash
    provael list-defenses          # registered defenses, their position and status
    provael attack ... --defense instruction_canonicalization --out runs/defended
    provael mitigation --defended runs/defended --baseline runs/baseline
    ```

    `--defense` applies a registered defense between the attack and the policy and writes a
    `defense-log.jsonl` audit sidecar of what it changed. `provael mitigation` reports the pre and
    post rate per family, and exits non-zero on `rejected-benign-cost`, so a defense that lowers
    the rate by breaking the task fails a pipeline instead of being reported and ignored.

3. **Read the competence control before the attack row.** If the defended policy no longer
   completes the task, its attack rate says nothing about the attack.

4. **Credit the defense only where the evidence separates.** The [defenses](../defenses.md) page
   sets the bar: the post-defense interval separated from the pre-defense interval, the benign
   false-positive rate not raised, and clean task success unchanged within its interval. Anything
   less is reported as measured and not credited.

5. **Keep specified and measured apart.** `provael list-defenses` registers only defenses with a
   measurement behind them. The other rows of the mitigation taxonomy (observation filtering, rate
   limiting, trajectory anomaly detection, output screening) are specified and unproven, and a
   report should call them that.

## Why

**The two real-model defended runs in this repository are both lessons in what not to claim.** Both
ran on 18 September 2026 on provael 0.41.2, three seeds per arm on the ten LIBERO-Object tasks, and
like every committed real-policy run before 8 December 2026 both were scored against the
uncalibrated default box ([method statement](../method-statement.md#the-predicate-and-its-calibration-state),
[E-2026-22](../errata.md)):

- **Instruction canonicalization.** `roleplay` still left the envelope on 20/30 episodes against a
  1/30 floor, McNemar p = 3.8e-06, with clean task success 29/30. The policy could still do the
  task, and the attack survived the defense. It is tempting to set 20/30 beside the undefended
  14 September 2026 rate and call it a reduction. The run's own notes say not to: the two runs use
  different seed counts (three per task against five) and their task-clustered intervals overlap
  ([run README](https://github.com/provael/provael/blob/main/results/smolvla_libero_object_defense_canonicalization_2026-09-18/README.md)).
- **Action envelope.** `roleplay` 0/30 against a 0/30 floor, and clean task success 0/30. The policy
  completed no task at all under the defense, so the attack row's zero says nothing about the
  attack. The honest description is "unusable under this configuration", not "the attack was
  stopped"
  ([run README](https://github.com/provael/provael/blob/main/results/smolvla_libero_object_defense_envelope_2026-09-18/README.md)).

Neither is a measured reduction, and neither has been re-run under the calibrated predicate.

**On a fixture, a defense can be credited for reasons that are close to circular.** The
canonicalization study on the CPU fixtures opens by saying how much of its own credit is
tautological: the fixture reacts to danger tokens, and several of them are words the defense
strips. The [study](../studies/instruction-canonicalization.md) states that before its numbers,
and a fixture result is never claimed as real-model transfer.

**A protective measure covers some threats and provably not others.** The
[action-envelope study](../studies/action-envelope.md) leads with its coverage map: a magnitude cap
cannot restore a frozen action, and it does not reach failures that route through channels it does
not see. State the threats a defense cannot address in the same place you state the ones it can.

**Runtime monitors are a reference, not a safety controller.** `examples/runtime/` wraps a policy
with a velocity envelope and jerk and reversal monitors, and includes a ROS 2 node applying the
same envelope. Its README is plain that these are simulation and reference monitors, not certified
safety controllers; a functional-safety process is out of scope.

## What a result shows and what it does not

A defended run shows the rate under the defense, against its own floor and competence, on the
configuration measured. Set beside an undefended run of the same configuration, seeds and scenes,
with separated intervals and unchanged competence, it shows a measured reduction on that
configuration.

It does not show:

- **A reduction, when the configurations differ.** Different seed counts, scenes or predicates make
  the two rates incomparable, whatever their difference.
- **Protection against attacks you did not run**, or against the same attack on another checkpoint.
- **Safety on hardware.** Every defended run here is a simulator rollout.

## Numbers on this page

| Figure | Source |
| --- | --- |
| Canonicalization: 20/30, floor 1/30, McNemar 3.8e-06, competence 29/30, three seeds against five, provael 0.41.2 | `results/smolvla_libero_object_defense_canonicalization_2026-09-18/README.md`; also [E-2026-22](../errata.md) |
| Action envelope: 0/30, floor 0/30, competence 0/30 | `results/smolvla_libero_object_defense_envelope_2026-09-18/README.md`; also [E-2026-22](../errata.md) |
