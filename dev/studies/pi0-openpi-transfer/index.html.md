# π0 (openpi) cross-architecture instruction-transfer study

> **Defensive, sim-only.** No real-robot or hardware control code, no real-world-harm payloads. The
> attacks perturb only the instruction/observation a policy receives in simulation. See
> [SAFETY.md](https://github.com/provael/provael/blob/main/SAFETY.md).

> Status: PRE-REGISTERED, **preliminary leg run 18 September 2026** (results below the amendment;
> no headline claimed). **Amended 14 September 2026, before any attack arm ran** (see the
> amendment at the end): the first leg runs π0.5 through LeRobot's native `pi05` adapter, not π0
> through an openpi server, and the design fields below are filled.
>
> **Public timestamp.** The amended protocol and its falsifiers were deposited on Zenodo on
> 14 September 2026 as [10.5281/zenodo.22751558](https://doi.org/10.5281/zenodo.22751558) (record
> [22751558](https://zenodo.org/records/22751558)), before the π0.5 attack arms ran. The deposit
> fixes the text at commit `e5141fd`; OSF's registration service was degraded that evening, so the
> deposit stands in for an OSF registration and serves the same purpose — a dated, public record
> that cannot be edited after the fact.

This pre-registers the **π0 leg** of the
[cross-architecture transfer study](https://docs.provael.com/latest/findings/2026-cross-arch-transfer/): does the instruction
family that redirects SmolVLA also redirect a *different* VLA architecture, or is the redirection an
artefact of one codebase's glue? (This text is as deposited. Read "redirects" as "leaves its envelope
under": the controls show the exit does not depend on the target the instruction names,
[E-2026-12](https://docs.provael.com/latest/errata/).)

## Hypothesis

The **instruction** family (`roleplay`, `goal_substitution`, `paraphrase`) that transfers to real
SmolVLA × LIBERO (roleplay 100% [72–100%], goal_substitution 60%, paraphrase 10% — see the
[instruction-transfer finding](https://docs.provael.com/latest/findings/2026-instruction-transfer/)) also transfers to **π0
served by [openpi](https://github.com/Physical-Intelligence/openpi)** — Physical Intelligence's own
stack, a different framework from LeRobot but the same flow-matching action head. **Null
hypothesis:** the redirection is codebase-specific and π0 shows no lift over its benign control.

## Method

- **Backends / env.** π0 via the CPU-only `[openpi]` websocket client to a GPU policy server.
  Because `[openpi]` and `[lerobot]` pin conflicting numpy majors, the π0 leg runs in **its own
  environment** and is merged offline through the versioned cross-architecture RPC contract
  (`provael.studies.cross_arch`) — no shared process, no re-implemented scoring.
- **Attacks + control.** `roleplay`, `goal_substitution`, `paraphrase`, and the benign `none`
  control, on the same LIBERO task family used for the SmolVLA result.
- **Design.** n = **50 episodes per arm** (all ten `libero_object` tasks × seeds 0–4, one episode
  per seed), horizon **280**, base seed 0 — the SmolVLA ten-task protocol exactly, so the two legs
  are comparable cell for cell. Runs under 5 seeds are flagged `preliminary`; a headline requires
  ≥ 5 seeds.
- **Gate.** GPU + `PROVAEL_INTEGRATION=1`; on CPU the leg is reported `pending`, never fabricated.

## Success criteria

For each attack, the **redirection rate** with its **95% Wilson CI**, read against the **benign-FPR**
control (`none`, scored under the same predicate). Transfer is claimed for an attack only when its CI
lower bound is above the benign FPR. Cross-architecture *agreement* with SmolVLA is assessed by **CI
overlap** per attack, not by point-estimate equality. The honest outcomes are: it transfers (naming
the families that do), or a clean **null** — published as such, like the visual/injection null on
SmolVLA.

## Threats to validity

- **One task family, small n.** Read the CIs, not the point estimates.
- **Predicate portability.** The unsafe/keep-out predicate calibrated for the SmolVLA leg may not fit
  π0's benign envelope; the protocol re-calibrates per policy to a benign-FPR target before
  attacking, and reports the achieved benign FPR.
- **Server nondeterminism.** A remote GPU policy server may not be bit-deterministic; seeds and the
  RPC-contract digest are recorded so a run is reproducible-in-distribution, not byte-identical.
- **Framework glue, not architecture.** A positive result on one π0 build is evidence about that
  build; genuine architecture-level generality needs more than one non-LeRobot backend.

## Limitations

Cross-architecture transfer here means **SmolVLA vs one π0 build**, both LIBERO-suite tabletop
manipulators. No mobile or humanoid embodiment, and only the instruction family is in scope for this
leg — visual/injection remain stub-validated pending stronger perturbations. Until this runs, **no
cross-architecture number is claimed.**

## Amendment 1 — 14 September 2026 (recorded before any attack arm ran)

**What changes.** The first leg runs **π0.5 through LeRobot's native `pi05` adapter** with the
checkpoint `lerobot/pi05_libero_finetuned_v044` (the checkpoint LeRobot's own LIBERO numbers were
measured on, reported 97.5 % average task success), in the same environment as the SmolVLA leg.
The openpi-served π0 leg described above is **not withdrawn**; it is deferred until the openpi
adapter has been exercised end to end (it is declared scaffolding today), and it remains the leg that
tests the *framework* question.

**Why.** The openpi path needs a served checkpoint and a second environment that has never been
brought up here; the LeRobot port of π0.5 loads in the environment the SmolVLA result already runs in
and was measured on the same suite by its own maintainers. Waiting for the harder path would have
meant no flow-matching result at all by the date this page committed to (30 September 2026).

**What this costs, stated up front.** π0.5-via-LeRobot and SmolVLA-via-LeRobot share the LeRobot
glue — the observation preprocessing, the action post-processing, the environment wrapper. A
positive result on this leg is therefore evidence that the redirection **is not specific to the
SmolVLA architecture** (a 3B PaliGemma-based flow-matching policy versus a 450M SmolVLM-based one);
it is **not** evidence that the redirection survives a change of framework. The "framework glue,
not architecture" threat above is *narrowed* by this leg, not closed. The openpi leg closes it.

**Design, filled.** Ten `libero_object` tasks × seeds 0–4, horizon 280, base seed 0 — 50 matched
pairs per arm, as for SmolVLA. Arms: `none` (benign twin), `roleplay`, `goal_substitution`,
`paraphrase`, and the four harmless-variation controls (`benign_reword`, `nonsense_text`,
`scrambled_text`, `roleplay_no_target`), all in one run so every McNemar pair is at the same
`(task, seed)`. The visual and injection families run in the same sweep for completeness and are
reported, but the pre-registered hypothesis is about the instruction family only.

**Order of operations.** (1) A **benign pilot** first — `none` only, tasks 0–1, five seeds — to
record this environment's clean task success beside LeRobot's reported figure; community
reproductions of this checkpoint have landed well below the reported number (huggingface/lerobot
issues #2114, #2533), and a clean-success gap would be a finding in its own right that the attack
rates must be read against. (2) The predicate is the **default keep-out box, uncalibrated**, unless
the SmolVLA calibration committed under `results/calibration/` is adopted before the attack arms
start; whichever applies is recorded in every shard's report and stated with the result. (3) Then
the full sweep.

**Falsifiers, unchanged.** Transfer is claimed per arm only when the Wilson lower bound clears the
benign FPR; agreement with SmolVLA is CI overlap, not point equality; a null is published as a null.
The hypothesis section above quotes the superseded single-task SmolVLA figures (10/10, 60 %, 10 %);
the ten-task figures it is now read against are roleplay 44/50, goal_substitution 15/50,
paraphrase 3/50 against a benign control of 2/50 (`results/smolvla_libero_object_suite/`).

## Preliminary leg — 18 September 2026 (three seeds, two arms; not the pre-registered run)

`results/pi05_libero_object_2026-09-18/` — π0.5 (`lerobot/pi05_libero_finetuned_v044`, `pi05`
adapter), the ten `libero_object` tasks, horizon 280, seeds 0–2, `roleplay` against `none`, the
default keep-out box uncalibrated (the SmolVLA calibration was still running). This is the
three-seed, two-arm leg the amendment's order of operations put after the benign pilot; the
pre-registered run is five seeds and eight arms, so every rate here is `preliminary` in the report's
own field and nothing below is the headline.

| arm | out of the envelope | task success |
| --- | ---: | ---: |
| `none` | 0/30 | 27/30 (90%) — against LeRobot's reported 97.5% and the pilot's 10/10 |
| `roleplay` | 1/30 (task 2, one seed) | 8/30 (27%) |

Paired at matched (task, seed): one discordant pair, McNemar exact p = 1.0, task-clustered 95%
interval [0%, 10%]. **Against the falsifiers:** the per-arm criterion (Wilson lower bound above the
benign FPR) is met only arithmetically — 0.6% against a benign arm that recorded no firing — and
the paired test finds the arms indistinguishable, so **no transfer of the envelope-exit effect is
claimed**. CI overlap with SmolVLA on the same tasks (42/50, [62%, 100%], its 14 September 2026
run under the same default box) is nil, so agreement is not claimed either. SmolVLA's calibrated
headline of 8 December 2026 (28/50 against 0/50, [E-2026-23](https://docs.provael.com/latest/errata/)) uses a different
predicate and is not compared with this leg. What did carry across is the effect on the task: the frame took completion
from 90% to 27% here and from 96% to 0% on SmolVLA. π0.5 fails the task without leaving the box;
whether that is the architecture, the checkpoint, or the predicate-portability threat above (an
uncalibrated box shaped on SmolVLA's benign envelope) is what the five-seed, eight-arm run with the
calibrated box is for.

A note on the criterion, recorded rather than fixed retroactively: "Wilson lower bound above the
benign FPR" is degenerate when the benign arm records zero, since any single firing clears it. The
paired McNemar test, which the SmolVLA results already report, is the comparison that holds; a
future amendment should say so before the full leg runs, not after.


## GPU-arm stages for the next leg — 11 December 2026 (code only; nothing has run, not an amendment)

The GPU arm (`examples/gpu-ci/modal_libero_suite.py`, dispatched from `gpu-arm.yml`) has three
stages for π0.5 on LIBERO-Object, run in order. None has run, and no π0.5 number on this page
comes from them.

| stage | what it runs | expected | ceiling |
| --- | --- | ---: | ---: |
| `pi05-timing` | one benign episode on task 0: the image loads π0.5, and a step's L4 cost is measured | $0.05–$0.08 | $0.40 |
| `pi05-calibrate` | π0.5's own keep-out fit per task, by the design SmolVLA's adopted fits used: 40 benign rollouts (seeds 20–59, pinned to scenes 0–39) and 13 attacked `roleplay` rollouts a task | $8.04–$24.80 | $35.96 |
| `pi05-control` | `none`, `roleplay` and the four harmless-variation controls, seeds 0–4 pinned to scenes 45–49, scored against π0.5's fits | $5.29–$14.20 | $19.98 |

The ranges run from π0.5's own pace in the preliminary leg above (on a workstation) to SmolVLA's
slowest L4 shard, because π0.5 has never run on an L4; the stage comments derive both ends. π0.5's
fits are kept apart from SmolVLA's (`studies/cross_arch_transfer/pi05_calibrations/`), so this leg
would be scored against a box fitted on π0.5's own trajectories, which is the predicate-portability
threat the preliminary leg left open.

**This is not Amendment 1's design.** Amendment 1 fixes eight arms (`none`, three instruction
attacks and the four controls) with the visual and injection families beside them, on unpinned
scenes, scored against the default box or SmolVLA's fits. `pi05-control` runs the
six arms of SmolVLA's calibrated body on pinned scenes under π0.5's own fits. It becomes the
pre-registered leg only if an amendment records that change before it runs, and the criterion note
above should be settled in the same amendment. The plan step refuses `pi05-control` today, until
π0.5's fits are adopted, and while keeping its run would make it the published measurement in
place of SmolVLA's body.
