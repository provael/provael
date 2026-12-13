# π0.5's keep-out calibrations

This directory holds π0.5's adopted keep-out fits for LIBERO-Object: one file per task, named
`pi05__libero__<task>.json`, each the bytes the GPU arm's `pi05-calibrate` stage wrote. **It holds
none yet.** Nothing on π0.5 has run on the GPU arm, and no π0.5 result is stated anywhere from it.

## Why not the package

The packaged fits (`src/provael/suites/calibrations/`) are keyed by task alone, and every LIBERO
run reads them, whatever its policy. A π0.5 fit adopted there would replace SmolVLA's fit for its
task, and every SmolVLA run after it would be scored against a boundary fitted on π0.5's
trajectories. So π0.5's fits live here, outside `src/`, and reach a run only through `--calib`:

- `examples/gpu-ci/modal_libero_suite.py` copies this directory into the image of a stage whose
  `calib` is `pi05` (its `CALIB_SETS`), at `/calib-pi05`, and that stage passes it with `--calib`.
- On the 0.51.0 release the image installs, `--calib` loads only fits whose policy and suite are
  the run's own, and an installed fit comes before the packaged one in the hazard predicate, the
  contact column and the predicate record, with its binding checked against π0.5 and its
  checkpoint. Nothing in `src/` changed for this, so nothing waits for a release.
- A task this directory has no fit for would fall back to the packaged SmolVLA fit, and strict mode
  would not refuse it. So `scripts/gpu_arm_plan.py` refuses a stage scored against this set unless
  every one of its tasks has a fit here that passes the adoption rule.

## Filling it

1. Run the `pi05-timing` stage, then `pi05-calibrate`, from `.github/workflows/gpu-arm.yml`. The
   stage comments in the example derive each one's cost and ceiling. `pi05-calibrate` writes its
   fits under `results/calibration/`, as `calibrate` does. The workflow's job stops at 360
   minutes, GitHub's cap for a hosted runner, and `modal run` stops the app when the job does.
   `pi05-calibrate`'s worst-case shard is about 186 minutes, so near the worst case the run fits
   only if Modal starts most of its ten L4 containers together. If they start in two waves, the job
   is killed before "Keep the run" and nothing is committed. The retrieval and upload steps still
   run, so the fits already written are in the run's 90-day artifact; place them under
   `results/calibration/` in a pull request before adopting them.
2. `uv run python scripts/adopt_calibrations.py --stage pi05-calibrate results/calibration/<run>`
   and read every line. The rule is the packaged set's (its README lists it), held to π0.5 and
   `lerobot/pi05_libero_finetuned_v044`, and to the seeds and scenes of `pi05-control`.
3. The same command with `--write` copies the passing files here, byte for byte.
4. Then `pi05-control`, Amendment 2's eight arms (`docs/studies/pi0-openpi-transfer.md`), which
   the plan step refuses until step 3 is done. Amendment 2's Zenodo deposit, which the plan step
   also requires, is recorded (`REGISTRATIONS` in `scripts/gpu_arm_plan.py`). Kept, its run is published
   beside SmolVLA's headline, never in its place (`provael.watch.HEADLINE_POLICY`); the stage's
   comment gives its cost.
