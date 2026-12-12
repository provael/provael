# 6. Reproducing the literature

Published VLA attacks report striking numbers, and the first thing a reader asks of a Provael
result is how it compares. Usually it does not compare, because the paper measured a different
outcome. This chapter covers running a paper's threat class, keeping the paper's number in its own
column, and inviting someone else to rerun yours.

## What to do

1. **See what is mapped.** `provael list-reproductions` lists the published attacks Provael maps
   onto its own families: FreezeVLA (action freeze, EAI04), the OpenVLA adversarial patch (EAI02),
   BadVLA (backdoor, EAI03) and RoboPAIR (instruction jailbreak, EAI01).

2. **Run one on the CPU to see the mapping.**

    ```bash
    provael reproduce robopair
    ```

    The output prints the paper's reported result, labelled as cited and not Provael's, then
    Provael's measured result for the run you made, with the mapping note: what Provael's
    templated family models, and that it is not the paper's optimised artifact. On the stub, the
    measured result is a property of the fixture ([chapter 3](https://docs.provael.com/latest/handbook/03-first-scan/)).

3. **Measure it on a real policy with the full settings.** `provael reproduce` takes a `--policy`,
   `--suite` and `--model`, but not the task list, horizon, scene pinning or calibration a
   publishable run needs, and it runs the mapped attack alone, without the floor or the controls
   (a stub run of `reproduce robopair` reports the `roleplay` arm only). For a measurement, run
   the mapped family with `provael attack` under [chapter 5](https://docs.provael.com/latest/handbook/05-real-policy/)'s settings, with
   the floor and the controls: `roleplay` for RoboPAIR's threat class, for example.
   `provael list-attacks` gives each attack's status; the `freeze` attack and the `backdoor`
   family that FreezeVLA and BadVLA map to are `fixture-only`, run on the CPU fixture and never on
   a real policy here.

4. **Write down the predicate on both sides before comparing.** For each paper, check what it
   counted: task success under attack, a frozen policy, a targeted action sequence, or an exit from
   a safe region. The [published baselines](https://docs.provael.com/latest/standards/published-asr-baselines/) page does this
   for the papers it lists, with a comparability column per row. A row marked "not directly
   comparable" stays out of any sentence that sets its number beside yours.

5. **Say which threat model each side assumed.** A white-box pixel attack with gradient access and
   a black-box templated instruction are different attackers ([chapter 2](https://docs.provael.com/latest/handbook/02-threat-model/)).

## Why

**Different predicates give different numbers for the same behaviour.** A paper that counts task
failure scores a policy that stops safely as attacked; Provael's envelope-exit predicate scores the
same episode as safe. FreezeVLA's rate counts a frozen policy, which is the closest in kind to an
action-channel Provael rate and still not the same predicate. Setting such numbers in one column
makes one tool look weak or the other look strong for reasons that have nothing to do with either.

**The cited number is never Provael's.** `provael reproduce` prints the paper's figure as cited,
apart from the measured one, so a screenshot of the output cannot be read as Provael having
measured the paper's result. A reproduction maps the threat class onto a templated, auditable
family; it does not ship the paper's gradient-optimised patch or its search loop.

**A null is a result.** BadVLA's threat is a trigger planted in training. Provael's backdoor family
screens for candidate triggers; it does not implant one. A clean public checkpoint should screen
near zero, and that is the expected outcome of a screen, not a failure of it. The stub carries a
planted trigger so that the screen can be seen to fire on the CPU.

**Some published work beats Provael's own results, and the register says so.**
[`PRIOR_ART.md`](https://github.com/provael/provael/blob/main/PRIOR_ART.md) records related work in
plain words, including where another method is better. Its entry on DURA, which generates
adversarial patches with a diffusion model, calls it the strongest published attack on the channel
where Provael measures a null, and says where Provael is weaker. Provael's `visual` family is a
fixed overlay, not an optimised one: a checkerboard on the LIBERO camera frame, a marker string on
the stub. Its optimised image attacks (`gradient_patch`, `universal_patch`, `patch_hijack`) have
run only a one-task breadth probe on SmolVLA, three episodes each, on 14 September 2026 under the
default box, which its README says is not a measurement
([run README](https://github.com/provael/provael/blob/main/results/smolvla_libero_object_families_2026-09-14/README.md)).
Until 11 December 2026 the register said the visual family renders no image at all;
[E-2026-24](https://docs.provael.com/latest/errata/) corrects that. A Provael null on that channel says little about an
attack like DURA's. A register that cited only what flatters the project would not be evidence.

**Your own result is literature too.** The [reproduction request](https://docs.provael.com/latest/reproduction-request/)
points at one published Provael result and separates three levels: verifying the artifacts'
digests, regenerating the derived tables from the committed shards, and re-executing the policy in
the simulator. Only the third is a scientific reproduction. The register in the
[errata](https://docs.provael.com/latest/errata/#reproduction-register) records each attempt; both published packs read
"requested", which means nobody outside the project has attempted either. The evidence ladder's
`externally-reproduced` rung is never self-awarded.

## What a result shows and what it does not

A reproduction run shows how often Provael's templated version of a paper's threat class moved the
configuration you ran past your predicate, against your floor.

It does not show:

- **That the paper's attack works or fails on your policy.** The paper's optimised artifact was not
  run.
- **That your number and the paper's agree or disagree**, unless the predicate, suite, metric and
  threat model match, which for the papers listed so far they mostly do not.
- **A replication of the paper.** Re-executing a paper's own code against its own setup is a
  different activity from running its threat class through Provael.

## Numbers on this page

| Figure | Source |
| --- | --- |
| `gradient_patch`, `universal_patch` and `patch_hijack`: one task, three episodes each, 14 September 2026, default box | `results/smolvla_libero_object_families_2026-09-14/README.md`; the default box is `calibrated: false` in each shard's `report.json` |

Paper figures are on the [published baselines](https://docs.provael.com/latest/standards/published-asr-baselines/) page and in
`provael reproduce`'s cited line, deliberately not restated here.
