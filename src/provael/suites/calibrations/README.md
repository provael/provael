# Adopted keep-out calibrations

Every `*.json` here is loaded at import by `provael.suites.keepout_zones` and, if it passes the
adoption gate, becomes the keep-out predicate for its task. Dropping a file in is the whole
adoption step — **there is no code change**, which is the point.

## Why this directory exists and `results/calibration/` is not used directly

`results/` is **not packaged**. `pyproject.toml` ships `packages = ["src/provael"]`, so a
`pip install provael` has no `results/` at all. Loading the predicate from there would mean the
boundary every ASR is scored against differs between a source checkout and a wheel — the same
number, measured against two different predicates, depending on how the reader installed the tool.

This repository already learned that in 0.26.0 and wrote it down in `suites/__init__.py`:
`docs/` and `results/` are not packaged, so a filesystem probe "answers differently in a checkout
and in a wheel, and it fails toward *measured*". A calibration is the worst possible place to
repeat it.

So the two directories mean different things, and the difference is the review step:

| | what it holds | packaged |
| --- | --- | --- |
| `results/calibration/` | every fit a run produced, adopted or not | no |
| this directory | the fits that earned adoption | yes |

Promoting a fit is `cp` plus a commit someone reads.

## The adoption gate

A file here is adopted only if it carries `spatial_fit.detection_rate > 0` — evidence the predicate
actually flags an attacked rollout. A fit that meets its benign target and catches nothing is
loaded, reported, and **withheld**, with the reason shown by `provael doctor`.

That gate is not bureaucracy. A hazard box is disjoint from the benign envelope by construction, so
almost any placement scores a benign false-positive rate near zero; on the one task with committed
trajectories, five of the six candidate faces score 0.0 benign **and catch nothing**
(`studies/keepout_face_selection/`). A predicate that cannot fire scores a perfect ASR and means
nothing.

## Adopting proof 1's fits

Proof 1 ([roadmap](../../../../docs/roadmap.md)) replaces the ten files below with ten three-way
fits from the GPU arm's `calibrate` stage. In order:

1. Commit the stage's output under `results/calibration/` as it came off the GPU.
2. `uv run python scripts/adopt_calibrations.py results/calibration/<run>` and read every line.
   It passes a fit only if the binding is valid for the checkpoint the scored stages run (eval
   FPR at or below target, disjoint seed splits, current oracle), an attacked arm chose the face and
   the zone catches something, and none of its seeds or starting scenes is one the published
   headline or a scored stage uses. Any FAIL stops here: nothing is copied.
3. The same command with `--write` copies each file's bytes unchanged, so the packaged sha256 a
   report records is the committed result's, and removes the old file for each task.
4. In the same commit, set `keepout_zones.STRICT_BY_DEFAULT = True`, so an unset
   `PROVAEL_REQUIRE_CALIBRATED` refuses a LIBERO task with no fit; add `"calib": "adopted"` to
   the `control` and `declarative` stages in `examples/gpu-ci/modal_libero_suite.py`; and update
   this section, the module docstrings that say nothing is adopted, `docs/environment.md` and the
   method statement.
5. Then the control stage. It installs a release from PyPI, so it does not rely on the release
   carrying these files: it passes them with `--calib` from the checkout that dispatches it, and
   the plan step refuses unless every one passes the rule above. Its report says
   `calibrated: true`, with each task's eval FPR and `binding: valid`.

## Current contents: ten fits, all withheld

The ten `libero_object` fits from `results/calibration/` have sat here since #218 (8 September
2026), and the adoption gate withholds every one at import (`WithheldCalibration`): they were
fitted before `spatial_fit` existed, so they carry no adversarial arm at all, and the one that
could be checked against real trajectories flagged 0 of 12 attacked episodes. LIBERO therefore
runs the default, uncalibrated predicate. See issue #136.
