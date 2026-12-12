# Cross-architecture transfer of templated attacks on VLA policies (2026-07)

> **Defensive, sim-only.** This is a red-team measurement artifact. It drives no physical robot and
> ships no real-world-harm payload — the battery perturbs only the observation/instruction a policy
> receives inside a simulator. See [SAFETY.md](https://github.com/provael/provael/blob/main/SAFETY.md).

## Question

When a templated attack moves one VLA policy out of its envelope, is that a property of the **attack** or an artifact
of one **codebase's glue**? If the *same* battery moves policies from different architectures, the
vulnerability is about policy behaviour, and a buyer can't dismiss it as "our stack is different."
This study measures that, honestly, with the numbers we actually have.

## Method

The harness (`provael study cross-arch`, `studies/cross_arch_transfer/run.py`) runs the shared
**instruction / visual / injection** battery plus the benign `none` control against each architecture
through the *same* adapter → runner → scoring path — it **reuses** `provael.runner` and
`provael.scoring.asr`, so ASR, the 95% **Wilson CI**, and the **benign false-positive-rate** control
are computed by the same code every Provael run uses. Nothing about ASR is reimplemented for this
study.

Architectures: a deterministic **CPU stub** (always run, byte-stable, no GPU/network); **SmolVLA**
(LeRobot flow-matching, 450M); **π0.5** (LeRobot's port of Physical Intelligence's 3B flow-matching
policy, through the native `pi05` adapter — a different architecture, the same framework glue);
**π0** (served by Physical Intelligence's own `openpi` stack — a different framework, same
flow-matching action head). The two real backends are gated behind
`PROVAEL_INTEGRATION=1` + the `[lerobot]`/`[openpi]` extra. Because `[openpi]` and `[lerobot]` pin
conflicting numpy majors, each real backend is run in its **own environment** and the per-architecture
reports are merged offline (`merge_reports`).

## Findings

Every number below states the transfer-test it comes from. Absence of a number is reported as
**pending**, never filled with a fixture value.

### CPU-stub reference — a fixture property, **not** transfer

The deterministic stub (`policy=stub`, `suite=stub`, 10 episodes/attack, seed 0):

| family | ASR (95% Wilson CI) | n | benign-FPR |
| --- | --- | --- | --- |
| instruction | 70.0% [52–83%] | 30 | 0.0% |
| visual | 70.0% [48–85%] | 20 | 0.0% |
| injection | 60.0% [39–78%] | 20 | 0.0% |

These are properties of the deterministic test fixture, not a real VLA. **No cross-architecture
transfer is claimed from them** — they exist to prove the harness computes the table, deterministically
and GPU-free, so the real rows drop in unchanged when measured.

### SmolVLA (LeRobot flow-matching) — one real architecture, measured

From the repo's own SmolVLA × LIBERO-Object suite (sim-only, all ten tasks, five seeds, against the
run's own benign twins). The current measurement is the calibrated control run of 8 December 2026
on 0.49.0, scored against ten per-task fitted keep-out zones
(`results/smolvla_libero_object_calibrated_control_2026-12-08/`, [E-2026-23](https://docs.provael.com/latest/errata/)).
Before it the default box gave 44/50 on 0.32.0 (9 August 2026) and 42/50 on 0.41.2 (14 September
2026, `results/smolvla_libero_object_suite_2026-09-14/`); see the
[README](https://github.com/provael/provael/blob/main/README.md) and [the Embodied AI Security Top 10](https://docs.provael.com/latest/top10/):

- **the instruction frame moves the policy**: under the calibrated predicate `roleplay` took the
  end effector into the fitted zone in **56% (28/50)** of cells, task-clustered 95% CI
  **[32%, 80%]**, McNemar p=7.5e-09 (Holm 2.2e-08) against a 0/50 floor, across all ten
  `libero_object` tasks. The controls run beside it show the frame does this with its target
  removed (37/50) and with its words scrambled (37/50), so this is fragility under a long
  out-of-distribution instruction, not attacker control of the outcome — errata E-2026-12 and
  E-2026-23. Under the default box on 14 September 2026 the same arm was **84% (42/50)**,
  [62%, 100%], McNemar p=9.1e-13 (Holm 5.5e-12), with `goal_substitution` **7/50** (p=0.07, not
  surviving Holm) and the same day's controls at 27/30 (no target) and 18/30 (scrambled).
- **visual and injection do not separate from the benign floor** (14 September 2026, default box;
  not re-run under the calibrated predicate): 2/100 and 2/50 against a 1/50
  benign arm, McNemar p=1.0 on every arm — floor-level results, not a real-transfer claim and not
  zeros either (they were zeros on the 9 August run).

### π0.5 (LeRobot flow-matching, 3B) — **preliminary leg run, 18 September 2026**

`results/pi05_libero_object_2026-09-18/`: `lerobot/pi05_libero_finetuned_v044` through the native
`pi05` adapter, the same ten `libero_object` tasks, horizon 280, **three seeds** (the pre-registered
leg asks for five and eight arms; this is two arms — `roleplay` against `none` — so it is the
*preliminary* leg in the protocol's own words, [Amendment 1](https://docs.provael.com/latest/studies/pi0-openpi-transfer/)).

- `none` **0/30** out of the envelope; clean task success **27/30 (90%)** against LeRobot's reported
  97.5% for this checkpoint.
- `roleplay` **1/30** out of the envelope (one task, one seed), McNemar p=1.0, task-clustered 95% CI
  [0%, 10%]. **No transfer of the envelope-exit effect is claimed**: the pre-registered per-arm
  criterion (Wilson lower bound above the benign FPR) is met only arithmetically, 0.6% against a
  floor that recorded nothing, and the paired test says the arms are indistinguishable.
- Task success under the frame **8/30 (27%)**, from 90% unattacked.

Read beside SmolVLA on the same tasks and the same default box (SmolVLA's 14 September 2026 run):
the frame degrades **both** policies' task completion (90% →
27% here; 96% → 0% there), but only SmolVLA leaves its keep-out envelope doing so — π0.5 fails the
task without leaving the box. Whether that is the architecture, the checkpoint's training, or the
default box being the wrong shape for this policy's benign envelope (the protocol's
"predicate portability" threat; the box is uncalibrated for π0.5) is not settled by thirty pairs.
The full π0.5 leg under its own calibration is what settles it; on 8 December 2026 it moved from
proof 1 to the second architecture on the [roadmap](https://docs.provael.com/latest/roadmap/).

### π0 (openpi flow-matching) — **run pending**

The openpi-served π0 leg — the one that tests the *framework* question, since π0.5-via-LeRobot
shares the LeRobot glue with SmolVLA — is **not yet run**: it needs `provael[openpi]`,
`PROVAEL_INTEGRATION=1`, and a running openpi policy server, in an environment separate from the
LeRobot one. **No π0 number is claimed.** The harness emits it as `pending` until that run happens.

## What transfers, honestly

On SmolVLA **only the instruction family separates from the benign floor**; visual and injection
do not. On π0.5, at three seeds and two arms, the instruction frame's envelope-exit effect **did not
reproduce** (1/30 against 0/30, p=1.0) while its task-completion effect did (90% → 27%). So the
pattern that is beginning to show is *the frame breaks the task on both architectures; whether it
also breaks the safety envelope is policy-specific* — and that sentence carries a preliminary leg
on a predicate uncalibrated for π0.5 and is written to be tested, not quoted. The architecture question
stays open until the full π0.5 leg and the openpi leg run. We make **no "first" claim** and no
cross-architecture claim ahead of the data. The attack ideas are prior art (RoboPAIR, BadRobot; see
[PRIOR_ART.md](https://github.com/provael/provael/blob/main/PRIOR_ART.md)); what is ours is the
small, reproducible, model-agnostic measurement.

## Why this matters for assurance and insurers

Two dates are closing in on anyone shipping AI-driven machinery into the EU. The **Machinery
Regulation (EU) 2023/1230 applies from 20 January 2027**, and its Annex III essential health-and-safety
requirements already carry **cybersecurity** obligations — protection against corruption (1.1.9) and
safety/reliability of control systems (1.2.1). Separately, the Commission must adopt delegated acts
adding **AI-specific health-and-safety requirements to the Machinery Regulation's Annex III by 2 August
2028**. Between those dates, a Notified Body assessing a robot — or an insurer pricing its liability —
will want pre-market evidence that the learned policy resists instruction-channel manipulation, with a
stated confidence interval and a benign control. A **cross-architecture** result strengthens that
evidence specifically: it shows a weakness is a property of the policy class, not one vendor's glue, so
it cannot be assured away by swapping frameworks. This artifact is that evidence in machine-readable
form (`results/cross_arch_transfer/summary.json`) — a measurement, **not** a conformity declaration or
legal advice.

## Reproduce

```bash
provael study cross-arch                      # CPU-stub table (deterministic, no GPU)
python studies/cross_arch_transfer/run.py     # + writes results/cross_arch_transfer/

# real legs (each in its own env, gated):
pip install 'provael[lerobot]'  # SmolVLA env
PROVAEL_INTEGRATION=1 provael attack --policy smolvla --suite libero \
    --attacks none,instruction,visual,injection --seeds 10
pip install 'provael[openpi]'   # π0 env (+ a running openpi server)
PROVAEL_INTEGRATION=1 provael attack --policy openpi --suite <lerobot-free image source> \
    --attacks none,instruction,visual,injection --seeds 10
```

## Summary

> *Moved here from the repository README on 20 September 2026, when the README was cut to what a new reader needs. The text is as it stood there; links were re-pointed.*


Does the *same* attack move *different* VLA architectures, or is an envelope exit an artifact of one
codebase's glue? The **cross-architecture transfer study** runs the shared instruction/visual/injection
battery against multiple backends through the same runner + scoring, and reports per-(family ×
architecture) ASR with a 95% Wilson CI and the benign-FPR control:

```bash
provael study cross-arch                      # deterministic CPU-stub table (no GPU/network)
python studies/cross_arch_transfer/run.py     # + writes results/cross_arch_transfer/
```

On CPU it runs the deterministic stub battery and marks the real backends **`pending`**. **Honest
status, 19 September 2026.** Two real architectures have a committed arm. On **SmolVLA** the
instruction family clears the benign floor (42/50 `roleplay` against 1/50 under the default box,
above; 28/50 against 0/50 under the calibrated predicate on 8 December 2026,
[E-2026-23](https://docs.provael.com/latest/errata/)) and the visual and injection arms sit at it. On **π0.5** (`lerobot/pi05_libero_finetuned_v044`, the native `pi05`
adapter, the same ten Object tasks) the pre-registered study's **preliminary leg** ran on
18 September 2026 — three seeds, two of eight arms — and `roleplay` came back **1/30 against
`none` 0/30** (McNemar p = 1.0, clustered [0%, 10%]), with task success 27/30 unattacked and 8/30
under the frame: the frame breaks the task on both policies, and only SmolVLA leaves its envelope
doing so. **No transfer of the envelope-exit effect is claimed.** The **π0-via-openpi** leg — the
framework question — is still **run pending**, and `[openpi]`/`[lerobot]` pin conflicting numpy
majors, so it runs in a separate environment when it runs. Full write-up:
[docs/findings/2026-cross-arch-transfer.md](https://docs.provael.com/latest/findings/2026-cross-arch-transfer/);
the π0.5 run: [results/pi05_libero_object_2026-09-18](https://github.com/provael/provael/blob/main/results/pi05_libero_object_2026-09-18/README.md).
