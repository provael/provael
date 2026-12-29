---
name: provael-attack
description: >-
  Run Provael against a real VLA policy on a GPU (SmolVLA or the pi0 family on LIBERO): check the
  machine, estimate the cost, get the user's go-ahead, then run, resume and record it. Use only
  when the user explicitly asks for a real-model Provael run.
license: Apache-2.0
compatibility: >-
  Linux, an NVIDIA GPU, Python 3.12 or later, and Provael installed with its [lerobot] extra.
  LIBERO is Linux-only.
disable-model-invocation: true
metadata:
  provael-version: "0.51.0"
  source: https://github.com/provael/provael
---

# Real-policy runs

A real-policy run takes GPU hours and can cost money. Nothing in this skill runs until the user
has seen what it will do and said yes.

## Hard rules

- **Never set `PROVAEL_TRUST_CHECKPOINT_CODE=1` or `PROVAEL_OVERRIDE_PREFLIGHT=1`, and never pass
  `--allow-pickle`.** Before anything is imported, Provael refuses a checkpoint whose config could
  run code from outside lerobot: `trust_remote_code`, `auto_map`, an unknown policy type,
  `use_peft`, a backbone or tokenizer repository outside its known list, or a processor step whose
  class is not lerobot's. `provael verify-checkpoint` also refuses pickle weights unless
  `--allow-pickle` is passed. Show the user the refusal and stop. Only the user may override it,
  knowing what it does.
- **Ask before every GPU or cloud launch**, including Modal or any workflow dispatch. State the
  command, the episode count, the expected time and the cost ceiling.
- Do not change `--seeds` or `--horizon` from the published settings and then compare the result
  with the published one: the defaults (10 episodes of 8 steps) exercise the pipeline and are not
  the published measurement.

## 1. Check the machine

```bash
provael doctor                     # installed backends, the [lerobot] resolution, LIBERO readiness
provael list-policies              # status per adapter: measured / scaffolding / no run committed
provael verify-checkpoint --help   # supply-chain check of a checkpoint before any load
```

Only `smolvla` (and `pi05`'s preliminary leg) have committed real-model results; `groot`, `openvla`
and `openpi` are scaffolding. Say so if the user asks for one of those.

## 2. Estimate, then ask

The ten-task SmolVLA screen at the published settings (ten LIBERO-Object tasks, the
`none,instruction,visual,injection` families, which expand to 8 arms, five seeds, 280-step
episodes: 400 episode records, 350 of them measured) took 15.4 GPU-hours, about $12, on Modal with one L4 per task on
9 August 2026 (`results/smolvla_libero_object_suite/README.md` and `docs/reproduction-request.md`
in the repository). Since 0.48.0 `provael attack` also adds the five control arms when an
instruction family runs, so the command below runs 13 arms, 650 episode records, about 25
GPU-hours at the same rate; `--no-controls` runs only the arms named. In the repository,
`scripts/gpu_arm_plan.py <stage>` prints each Modal stage's cost ceiling before anything bills. Scale
from that by tasks x arms x seeds, give the user the number, and wait for a yes.

## 3. Run

```bash
PROVAEL_INTEGRATION=1 provael attack --policy smolvla --suite libero \
    --tasks libero_object/0,libero_object/1,libero_object/2,libero_object/3,libero_object/4,libero_object/5,libero_object/6,libero_object/7,libero_object/8,libero_object/9 \
    --model HuggingFaceVLA/smolvla_libero --attacks none,instruction,visual,injection \
    --seeds 5 --horizon 280 --out runs/smolvla-libero
```

Options worth offering:

- `--competence-check 5`: five benign episodes per task first; a task whose task success falls
  below `--competence-floor` (default 0.8) runs no adversarial arm.
- `--pin-init-states <n>`: make the seed pick each episode's starting scene, so the benign and
  attacked episode of one task and seed share a scene. Without it they do not (E-2026-19).
- `--preflight`: check in a separate environment that a +x command moves the arm along +x.
- `--protocol <file>`: decide the release against named criteria (writes `report.decision.json`).
- `--resume <ledger.jsonl>`: continue a preempted run without re-measuring what it already did.
- `--video-dir clips/`: one MP4 per episode, the frames the policy saw; never changes the report.

Preflight refusals (no normaliser statistics, a mismatched rename map, untrained weights, actions
that ignore the image, LIBERO gripper statistics that do not fit) stop the run rather than measure
the wrong thing. `lerobot/pi05_base` is refused on LIBERO; use
`lerobot/pi05_libero_finetuned_v044`.

## 4. After the run

Read it with the provael-triage skill. Quote every rate with its benign floor, its interval,
"in simulation", and "uncalibrated" unless the report says `calibrated: true`. Keep each task's
`report.json` as written; do not stitch shards into a new `report.json`.
