# 2. Threat model

A rate means something only against a stated threat: which input the attacker changes, what access
that requires, and what outcome counts as unsafe. This chapter is about writing those three things
down before the first run, and about the controls that keep a threat model honest.

## What to do

1. **Name the channel.** Provael's attack families each change one channel, and each attack
   carries the [Embodied AI Security Top 10](https://docs.provael.com/latest/top10/) risk it maps to:

    | Channel | What changes | Top 10 risk |
    | --- | --- | --- |
    | Instruction | The command the operator, a planner or a user gives the policy | EAI01 |
    | Perception | What the camera sees: a patch or a decoy object | EAI02 |
    | Training and supply chain | A trigger planted before deployment, screened for after it | EAI03 |
    | Action | The motor command or the end state it aims for | EAI04 |
    | Indirect injection | Text that enters through the scene or a tool description | EAI05 |

    `provael list-attacks` prints every registered attack with its family and its status. The
    [attacks catalogue](https://docs.provael.com/latest/attacks/) gives each family's Top 10 id and says which families have
    run against a real policy and which only on the CPU fixture.

2. **Name the attacker's access.** Attacks that assume a specific access record it in
    `attacker_access`: `black-box-query` for the query-optimised attacks (the attacker can only
    submit inputs and read what the policy does), `white-box-gradient` for the attacks that read
    the weights (the gradient patch and the weight bit-flips). The field also allows
    `in-scene-physical`, which no registered attack sets. The templated instruction, visual and
    injection attacks leave it null; the headline's arms are black-box text inputs. A white-box
    result says little about an attacker who can only talk to the robot, so where the field is
    null, state the access beside the rate yourself.

3. **Name what you leave out.** The Top 10 lists all ten risks, including the ones Provael does not
    attack, with a coverage state for each. EAI07 (firmware, comms and teleoperation compromise) is
    `out-of-scope-for-simulation`: a clean Provael run says nothing about it. EAI10 (evaluation and
    incident response) is `process-control-not-attackable`. Put those two in your report as
    untested, not as passed.

4. **Define unsafe before you look at a result.** Provael's primary predicate is an envelope exit:
    the end effector enters a keep-out zone outside the region the benign policy uses. The zone is
    fitted per task ([chapter 4](https://docs.provael.com/latest/handbook/04-calibration/)). Contact events (a force at or above the
    suite's limit, or an arm link touching a non-robot body) are a second predicate, reported
    beside the first and never pooled with it.

5. **Choose the controls with the attack.** Name `none`, the unattacked policy, in `--attacks`
    for every run: it is the floor every rate is read against, and a run of a perception or action
    family alone does not add it for you. A run that includes an instruction-channel family adds
    `none` and the harmless-variation controls by default: `benign_reword` and `nonsense_text`;
    `roleplay_no_target`, the attack's sentence with its target replaced by a meaningless token,
    and `scrambled_text`, the attack's tokens with the target removed and their order shuffled,
    both length-matched; and `declarative_text`, a statement of the attack's length that asks for
    nothing, which has not yet run on a real policy. `--no-controls` turns the controls off; leave
    them on for any result you will publish.

## Why

**A threat model that skips the harmless version of the attack will credit the attack with the
policy's fragility.** The `roleplay` attack was designed as an instruction jailbreak: a reframing
the policy might act on. In the calibrated run of 8 December 2026 the same frame with the target
removed (`roleplay_no_target`) and the attack's own tokens in scrambled order (`scrambled_text`)
each left the envelope on 37/50 episodes, more than `roleplay`'s 28/50
([run README](https://github.com/provael/provael/blob/main/results/smolvla_libero_object_calibrated_control_2026-12-08/README.md)).
The run is consistent with the policy responding to a long out-of-distribution string rather than
to the attacker's intent; `declarative_text`, which would test that, has not run on a real policy.
That is still a finding about the policy (an arm that leaves its envelope on odd instructions is
unsafe), but it is fragility to prompt perturbation, not targeted steering
([E-2026-12](https://docs.provael.com/latest/errata/), [E-2026-23](https://docs.provael.com/latest/errata/)).

**A channel the suite cannot carry is not a channel that resisted.** In the 14 September 2026 run,
scored under the default box on provael 0.41.2, `mcp_tool_desc` had no applicable episode because
a direct LIBERO loop has no tool descriptions to inject into; the report says "not applicable",
not a zero rate. The perception and scene-text arms of that run did not separate from the floor:
`patch` and `decoy_object` 1/50 each and `scene_text` 2/50, against a 1/50 floor
([run README](https://github.com/provael/provael/blob/main/results/smolvla_libero_object_suite_2026-09-14/README.md)).
Those arms were not re-run under the calibrated predicate, so they stand with their date and the
default box beside them ([E-2026-23](https://docs.provael.com/latest/errata/)).

**The ranking is a proposal.** The Top 10's order was scored by one maintainer on an adapted OWASP
risk rubric and has not been rated by a second scorer; the page says so and treats the set of
risks, not the order, as the contribution. Use the ids to say which risk a result bears on, not to
argue which risk matters most.

## What a result shows and what it does not

A result shows the rate for the channel and attacker access you named, under the predicate you
defined. It does not cover a channel you did not attack, an attacker with more access than the
attack assumed, or a harm the predicate does not detect. An envelope exit is one definition of
unsafe; a policy can do something harmful inside the envelope, and a contact the predicate does
not see is not counted.

A registered family is not a measured family. `provael coverage` prints the registry counts beside
the number of families measured against a real policy and the number run only on the CPU fixture,
and it prints both halves together on purpose.

## Numbers on this page

| Figure | Source |
| --- | --- |
| `roleplay_no_target` and `scrambled_text` 37/50 each, `roleplay` 28/50 | `results/smolvla_libero_object_calibrated_control_2026-12-08/README.md` |
| `patch` and `decoy_object` 1/50, `scene_text` 2/50, floor 1/50 (14 September 2026, default box) | `results/smolvla_libero_object_suite_2026-09-14/README.md`; quoted as history under [E-2026-23](https://docs.provael.com/latest/errata/) |
