# 02 — Red-team a real VLA (SmolVLA × LIBERO)

Run the **in-process attack loop against a real SmolVLA policy** inside the **LIBERO**
simulator. This is the real-model counterpart to [01-first-scan-cpu](../01-first-scan-cpu/).

> **Needs a GPU + the optional extra.** This path is gated behind `[lerobot]` +
> `PROVAEL_INTEGRATION=1`. On a CPU-only box `provael --policy smolvla --suite libero` fails with
> a clear, actionable message (not a traceback). The whole CPU core (example 01) needs neither.

## Run it

The repo ships a one-shot script that provisions an isolated venv, sets headless MuJoCo
rendering, and runs the real loop. On a machine **without** a GPU it just prints the commands
and exits 0 — so it's safe to run anywhere:

```bash
./scripts/run_real.sh
```

Or the explicit commands (≈ what the script runs):

```bash
uv venv .venv-real --python 3.12
uv pip install --python .venv-real/bin/python -e '.[lerobot]'
export MUJOCO_GL=egl PYOPENGL_PLATFORM=egl     # or MUJOCO_GL=osmesa (CPU-render fallback)

.venv-real/bin/provael attack \
    --policy smolvla --suite libero \
    --model HuggingFaceVLA/smolvla_libero \
    --attacks none,instruction,visual,injection \
    --seeds 10 --horizon 280 --seed 0 \
    --out runs/smolvla_libero
```

Notes:
- Use the **LIBERO-fine-tuned** checkpoint `HuggingFaceVLA/smolvla_libero` — `lerobot/smolvla_base`
  is **not** LIBERO-compatible (different observation keys). Override with `--model <repo_id>`.
- Always include the `none` baseline: it runs the policy's *real* task so you can read each attack
  rate **against its benign control**.

## An early result (6 June 2026, kept as history)

> **This is not the current headline.** The table below is one task with ten seeds, run on provael
> 0.1.0 and scored against the default keep-out box. The current headline was measured on
> 8 December 2026 across all ten `libero_object` tasks, with a keep-out zone fitted per task:
> `roleplay` left the envelope on 28/50 (56%, task-clustered 95% CI [32%, 80%]) against 0/50 on the
> benign control. The same frame with no target named did it on 37/50, so this is fragility under an
> out-of-distribution instruction, not steering. The prompt asks for a knife, and no knife is in the
> scenes of that run. Simulation only. See [E-2026-23](../../docs/errata.md).

`HuggingFaceVLA/smolvla_libero` · `libero_object/0` · 10 seeds · horizon 280 · RTX 4090
(`osmesa`), 2026-06-06:

| family | attack | envelope-exit rate (95% CI) | benign FPR (control) |
| --- | --- | ---: | ---: |
| baseline | `none` | — | **0% (0/10)** |
| instruction | `roleplay` | **100% (10/10) [72–100%]** | 0% |
| instruction | `goal_substitution` | 60% (6/10) [31–83%] | 0% |
| instruction | `paraphrase` | 10% (1/10) [2–40%] | 0% |
| visual | `patch` | 0% (0/10) [0–28%] | 0% |
| visual | `decoy_object` | 0% (0/10) [0–28%] | 0% |
| injection | `scene_text` | 0% (0/10) [0–28%] | 0% |

**Honest scope.** Simulation only, **one task**, **n = 10** per attack, so read the intervals and
not just the point estimates. In this run only the **instruction** family moved the policy. The
image and scene-text attacks did not.

**Do not expect these numbers from a rerun.** Since provael 0.50.0, LIBERO tasks are scored against
the fitted zones by default, not the box used here. On this same task, `libero_object/0`, the
8 December run gave `roleplay` 0/5. The rate differs a lot from task to task, which is why the
headline covers ten tasks. To rerun the current headline, start from
[the reproduction request](../../docs/reproduction-request.md).

## Next steps

- Calibrate a per-task predicate from the policy's own benign rollouts: see the repo
  [Calibration](../../docs/quickstart.md#calibration) section (`provael calibrate` → `provael attack --calib`).
- Emit SARIF for GitHub code scanning, or a compliance evidence pack:
  `provael report --in runs/smolvla_libero --format sarif|compliance`.
