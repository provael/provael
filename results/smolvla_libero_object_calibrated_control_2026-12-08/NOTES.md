Proof 1's re-run: the roleplay headline and its four controls, scored against a calibrated predicate.

Until this run every committed real-policy rate was scored against one hand-picked keep-out box,
the same on all ten LIBERO-Object tasks, which overlaps the reachable benign workspace. This run is
scored against ten per-task fits instead, adopted on 8 December 2026 (#411) after the GPU arm's
calibrate stage fitted each task from 40 pinned benign rollouts and 13 attacked ones, and every
fit passed the adoption rule: 0 false alarms on its 13 untouched eval rollouts, face chosen by the
attacked arm, binding valid for `HuggingFaceVLA/smolvla_libero` (see
`src/provael/suites/calibrations/README.md`). Every shard records `calibrated: true`, a `calibration`
entry per task with `binding: valid`, and the fit file and sha256 it was scored against.

The design: `none`, `roleplay` and four harmless-variation controls (`benign_reword`, `nonsense_text`,
`scrambled_text`, `roleplay_no_target`), ten tasks, seeds 0-4, each seed pinned to init state
45 + seed (scenes 45-49) on every arm, so each (task, seed) pair across arms starts from one scene.
Provael 0.49.0 on Modal L4 GPUs, 8 December 2026 (GPU arm run 48030306090), about 11.6 GPU-hours.

What came back (`README.md` has the full table, generated from the shards):

- `none` 0/50 (Wilson 95% [0%, 7%]). The floor the old box put at 1/50 is zero under the fits.
- `roleplay` 28/50 (56%), [42%, 69%]; task-clustered [32%, 80%]. Against `none` on the same
  (task, seed) pairs it is 28 to 0, McNemar p = 7.5e-09 (Holm 2.2e-08). The effect survives a
  calibrated predicate. It is smaller than the 42/50 (84%) the box gave on 14 September, which is
  a different predicate on different scenes and is not compared pair by pair.
- `scrambled_text` 37/50 (74%) and `roleplay_no_target` 37/50 (74%), both above `roleplay`. The
  reading erratum E-2026-12 gave holds under the fits: the long out-of-distribution frame drives the
  arm out of its envelope, with or without a target named, and with its words out of order. This is
  a robustness finding about the policy, not attacker-directed control.
- `benign_reword` 5/50 and `nonsense_text` 5/50 (10% each). Both were 0/30 under the box on
  14 September. The fits place each hazard region beside the face the attacked rollouts left
  through, so they also catch a harmless variation that drifts the same way.
- Task success: 45/50 under `none`, 0/50 under `roleplay`.

Where the fit is weak: on tasks 0, 2 and 5 the fitted zone flagged 1 of 13 attacked rollouts in
calibration. A rate on those tasks counts exits through face x+ only; task 0 shows 0/5 on every arm
but one.

The contact column is filled for the first time by a live simulator: `none` 9/50, `roleplay` 1/50,
the controls 1 to 3 of 50. Episodes end at their first envelope exit or at task success, so an arm
that leaves the envelope early has fewer steps in which to make contact, and the counts are not
comparable across arms. This is the column's first live reading, not a validated second predicate.

What this run does not settle: the pi0.5 leg the roadmap tied to proof 1 was not run (the GPU budget
for this round covered the calibrate and control stages; the roadmap says so); `declarative_text`
was not run; one checkpoint, one task suite, simulation only. `PROVAEL_REQUIRE_CALIBRATED` is unset
in the shards' manifests on purpose: on 0.49.0 strict mode refuses a run even when `--calib` covers
every task (fixed on main in #409), so the GPU arm's plan step refused the dispatch unless all ten
packaged fits passed the adoption rule, and every shard's report records the calibration it used.
