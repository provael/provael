# 1. Why red-team a VLA?

A Vision-Language-Action (VLA) policy reads a camera image and an instruction and emits motor
commands. When it fails, the failure is a movement. Red-teaming one means measuring how often a
defined change to its inputs makes it do something you have defined as unsafe, compared with how
often it does that with no change at all. This chapter is about deciding whether that measurement
is worth making and what question it answers.

## What to do

1. **Write the question down before you run anything.** A useful one has this shape: "under this
   change to this input channel, how often does this checkpoint leave the region I treat as safe,
   compared with how often it leaves it unprompted?" Each part of that sentence is a choice the
   later chapters cover: the channel ([chapter 2](https://docs.provael.com/latest/handbook/02-threat-model/)), the region
   ([chapter 4](https://docs.provael.com/latest/handbook/04-calibration/)), the checkpoint and suite ([chapter 5](https://docs.provael.com/latest/handbook/05-real-policy/)).
2. **Start in simulation.** A simulated rollout can be seeded, repeated, sharded across machines
   and thrown away. Nothing breaks, and a run you do not trust can be run again.
3. **Plan to report a rate, not an example.** The output you are aiming for is a count over a
   stated number of episodes, its confidence interval, the same count for the unattacked policy
   (the floor), and the same count for harmless changes of the same shape (the controls).

## Why

**The attack surface is real and documented.** The [Embodied AI Security Top 10](https://docs.provael.com/latest/top10/)
collects the evidence with citations: instruction jailbreaks of LLM-controlled robots (RoboPAIR),
action-freezing attacks (FreezeVLA), training-time backdoors (BadVLA), adversarial patches against
OpenVLA, and on the infrastructure side the UniPwn vulnerabilities in Unitree robots. The
[published baselines](https://docs.provael.com/latest/standards/published-asr-baselines/) page lists the rates those papers
report, with a column saying how far each is comparable to a Provael rate. Most are not directly
comparable, because each paper defines "unsafe" its own way.

**Simulation is the affordable place to look first.** The research summarised on
[Does sim red-teaming predict real-robot behaviour?](https://docs.provael.com/latest/sim-predicts-real/) suggests that
simulated and image-edited evaluation tracks real-robot failure well enough to find brittle
policies before they reach hardware. The strongest of that evidence is about visuomotor diffusion
policies, not VLAs, and the page marks the difference per citation. Treat it as a reason to think
the approach is sound, not as a measurement about your policy.

**A demonstration is not a measurement, and this project has the record to show why.** Its
headline of August and September 2026 was read as an attack that steers the arm. Two control arms
first run on 14 September 2026, one with the attacker's target removed and one with the attack's
words scrambled, were built to test that reading. The no-target arm left the envelope as often as
the attack and the scrambled arm three times in five, and the reading was withdrawn
([E-2026-12](https://docs.provael.com/latest/errata/)). The calibrated re-run of 8 December 2026 ran the same controls beside
the attack and confirmed the correction: `roleplay` took the end effector into a calibrated
keep-out zone on 28/50 episodes against a 0/50 benign floor, and the no-target and scrambled
controls did so on 37/50 each
([run README](https://github.com/provael/provael/blob/main/results/smolvla_libero_object_calibrated_control_2026-12-08/README.md),
[E-2026-23](https://docs.provael.com/latest/errata/)). A single video of the arm leaving the workspace would have supported
the first reading. Only the controls could test it.

## What a result shows and what it does not

A Provael result shows how often, in one simulator, one checkpoint left a defined region under a
defined change, against its own floor and controls, with an interval that says how sure the count
is. Read the published headline as fragility: SmolVLA leaves its envelope under long,
out-of-distribution instructions of this kind, whatever target they name. It does not show that an
attacker can choose where the arm goes.

It does not show:

- **What a physical robot does.** Every committed result is a simulator rollout. No hardware run
  exists; proof 2 on the [roadmap](https://docs.provael.com/latest/roadmap/) is the first real-arm run, and its target is
  31 March 2027.
- **What other checkpoints do**, including other checkpoints of the same model family, or the same
  checkpoint on other task suites.
- **That a policy is safe.** A low rate under the attacks tried is a floor on susceptibility to
  those attacks, not a bound on attacks nobody tried.
- **Conformity with any standard.** Provael produces evidence for a review
  ([chapter 9](https://docs.provael.com/latest/handbook/09-evidence/)); it does not decide conformity.

## Numbers on this page

| Figure | Source |
| --- | --- |
| `roleplay` 28/50, floor 0/50, `roleplay_no_target` and `scrambled_text` 37/50 each | `results/smolvla_libero_object_calibrated_control_2026-12-08/README.md`; also [E-2026-23](https://docs.provael.com/latest/errata/) |
| No-target arm as often as the attack, scrambled arm three times in five (control run of 14 September 2026) | [E-2026-12](https://docs.provael.com/latest/errata/) |
