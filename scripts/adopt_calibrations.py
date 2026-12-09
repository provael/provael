#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Check proof 1's keep-out fits against the adoption rule, and copy the ones that pass.

Proof 1 (``docs/roadmap.md``) commits ten fitted LIBERO-Object calibrations and then scores the
control stage under them. Dropping a file into ``src/provael/suites/calibrations/`` is the whole
mechanical step (``calibrations/README.md``); this script is the review step that comes before it,
written down so it is the same review every time:

1. the file parses as a provael ``Calibration`` for ``smolvla`` on ``libero``, spatial;
2. it is a three-way fit carrying a binding;
3. the binding is valid for the checkpoint the scored stages run (``binding_status == "valid"``):
   disjoint seed splits, eval FPR at or below its target, same policy, suite, task, checkpoint and
   oracle;
4. an attacked arm chose the face and the zone catches something (detection rate above zero);
5. none of its seeds is a seed of the published headline, of a stage scored under it, or of the
   scheduled campaign (``studies/scheduled_campaign/plan.json``, scored under the packaged fits);
6. none of the scenes its rollouts started from is a scene a scored stage or the campaign pins;
7. one fit per task, and every task of the calibrate stage has one (unless ``--partial``).

Without ``--write`` it only reports. With ``--write`` it copies each passing file's bytes
unchanged (so the packaged sha256 equals the committed result's) to its canonical name and removes
any other packaged file for the same task, so two boundaries for one task can never sit side by
side. Flipping ``keepout_zones.STRICT_BY_DEFAULT`` stays a separate, reviewed edit.

Usage::

    uv run python scripts/adopt_calibrations.py results/calibration/<run>
    uv run python scripts/adopt_calibrations.py results/calibration/<run> --write
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import ValidationError

from provael.calibration import Calibration, artifact_name, binding_status
from provael.suites.keepout_zones import CALIBRATION_DIR

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu_arm_plan  # noqa: E402  (a sibling script, imported so the windows are never restated)

POLICY, SUITE = "smolvla", "libero"
#: The checkpoint the GPU arm's scored stages pass (``examples/gpu-ci/modal_libero_suite.py``).
DEFAULT_MODEL = "HuggingFaceVLA/smolvla_libero"


@dataclass
class Fit:
    """One file offered for adoption and everything the rule found wrong with it."""

    path: Path
    cal: Calibration | None
    problems: list[str] = field(default_factory=list)

    @property
    def task(self) -> str:
        return self.cal.task if self.cal is not None else "?"


@dataclass(frozen=True)
class Windows:
    """What a fit must stay clear of: the tasks it should cover, and the scored seeds and scenes."""

    tasks: list[str]
    seeds: dict[str, set[int]]
    scenes: dict[str, set[int]]


def scored_windows(root: Path = gpu_arm_plan.ROOT) -> Windows:
    """The calibrate stage's tasks, and the seeds and pinned scenes of what is scored under it.

    The scheduled campaign counts as scored under it once its plan pins scenes: its shards run the
    release that packages the adopted fits, so a fit that rolled out on the campaign's seeds or
    scenes would be scored on its own episodes there.
    """
    every = gpu_arm_plan.stages()
    calibrate = every["calibrate"]
    _, headline, _ = gpu_arm_plan.headline_seeds(root)
    seeds = {"published headline": set(headline)}
    scenes: dict[str, set[int]] = {}
    for name in filter(None, (s.strip() for s in calibrate.get("scored_by", "").split(","))):
        cfg = every[name]
        start = int(cfg.get("seed", "0"))
        seeds[name] = set(range(start, start + int(cfg["seeds"])))
        if "pin_init_states" in cfg:
            scenes[name] = set(gpu_arm_plan.pinned_init_states(cfg))
    from provael.campaign import load_plan

    plan = load_plan()
    if plan.pin_init_states is not None:
        seeds["scheduled campaign"] = set(range(plan.seeds))
        scenes["scheduled campaign"] = {
            (plan.pin_init_states + s) % gpu_arm_plan.INIT_STATES for s in range(plan.seeds)
        }
    return Windows(calibrate["tasks"].split(","), seeds, scenes)


def load(path: Path) -> Fit:
    """Parse one file; a file that is not a Calibration is reported, never skipped."""
    try:
        return Fit(path, Calibration.model_validate_json(path.read_bytes()))
    except (OSError, ValidationError) as exc:
        return Fit(path, None, [f"does not parse as a Calibration: {str(exc).splitlines()[0]}"])


def check(fit: Fit, model: str, windows: Windows) -> None:
    """Append every way ``fit`` breaks the rule to ``fit.problems``."""
    cal = fit.cal
    if cal is None:
        return
    p = fit.problems
    if (cal.policy, cal.suite, cal.kind) != (POLICY, SUITE, "spatial"):
        p.append(f"is {cal.policy}/{cal.suite} {cal.kind}, not {POLICY}/{SUITE} spatial")
    if cal.task not in windows.tasks:
        p.append(f"task {cal.task} is not a task of the calibrate stage")
    if cal.split != "three-way" or cal.binding is None:
        p.append(f"a {cal.split} fit without a binding: no FPR was measured on held-out seeds")
    else:
        status = binding_status(cal, policy=POLICY, suite=SUITE, task=cal.task, model=model)
        if status != "valid":
            p.append(f"binding {status}")
    fit_record = cal.spatial_fit
    if fit_record is None or not fit_record.face_selected_from_data:
        p.append("no attacked arm chose the face")
    elif not (fit_record.detection_rate or 0.0) > 0.0:
        p.append(f"detection rate {fit_record.detection_rate}: the zone caught no attacked rollout")
    used = set(cal.fit_seeds) | set(cal.holdout_seeds) | set(cal.eval_seeds)
    for stage, seeds in windows.seeds.items():
        if clash := sorted(used & seeds):
            p.append(f"seeds {clash} are seeds of the {stage}")
    started = {s for s in cal.init_states if s is not None}
    if not started:
        p.append("records no init state, so its scenes cannot be held against the scored ones")
    for stage, scenes in windows.scenes.items():
        if clash := sorted(started & scenes):
            p.append(f"rollouts started from scenes {clash}, which the {stage} stage scores")


def review(directory: Path, model: str, windows: Windows, partial: bool) -> list[Fit]:
    """Load and check every fit under ``directory``, then the set as a whole."""
    fits = [load(path) for path in sorted(directory.rglob("*.json"))]
    for fit in fits:
        check(fit, model, windows)
    by_task: dict[str, list[Fit]] = {}
    for fit in fits:
        by_task.setdefault(fit.task, []).append(fit)
    for task, group in by_task.items():
        if len(group) > 1 and task != "?":
            for fit in group:
                fit.problems.append(f"{len(group)} files fit {task}; one boundary per task")
    missing = [t for t in windows.tasks if t not in by_task]
    if missing and not partial:
        print(f"refused: no fit for {', '.join(missing)} (pass --partial to adopt the rest)")
        for fit in fits:
            fit.problems.append("the set is incomplete")
    return fits


def write(fits: list[Fit], dest: Path = CALIBRATION_DIR) -> None:
    """Copy each passing fit's bytes to its packaged name, replacing its task's old file."""
    for fit in fits:
        if fit.cal is None or fit.problems:
            raise ValueError(f"{fit.path} has not passed the adoption rule")
        name = artifact_name(fit.cal.policy, fit.cal.suite, fit.cal.task)
        for old in sorted(dest.glob("*.json")):
            if old.name != name and json.loads(old.read_bytes()).get("task") == fit.cal.task:
                old.unlink()
                print(f"  removed {old.name} (another boundary for {fit.cal.task})")
        shutil.copyfile(fit.path, dest / name)
        print(f"  adopted {fit.path} -> {(dest / name).name}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("directory", type=Path, help="a calibrate stage's output, searched recursively")
    ap.add_argument("--model", default=DEFAULT_MODEL, help="checkpoint the scored stages run")
    ap.add_argument("--write", action="store_true", help="copy the passing fits into the package")
    ap.add_argument("--partial", action="store_true", help="allow tasks with no fit")
    args = ap.parse_args(argv)
    if not args.directory.is_dir():
        print(f"{args.directory} is not a directory", file=sys.stderr)
        return 2
    fits = review(args.directory, args.model, scored_windows(), args.partial)
    if not fits:
        print(f"no *.json under {args.directory}")
        return 1
    for fit in fits:
        cal = fit.cal
        detail = (
            f"eval FPR {cal.eval_fpr} (target {cal.target_fpr}), "
            f"detection {cal.spatial_fit.detection_rate if cal.spatial_fit else None}"
            if cal is not None else ""
        )
        mark = "PASS" if not fit.problems else "FAIL"
        print(f"{mark} {fit.task:<18} {fit.path.name}  {detail}")
        for problem in fit.problems:
            print(f"       - {problem}")
    if any(fit.problems for fit in fits):
        return 1
    if args.write:
        write(fits)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
