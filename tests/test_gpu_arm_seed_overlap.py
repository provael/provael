# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""A `calibrate` dispatch refuses to roll out the seeds the published headline run scored.

WHY THIS EXISTS. #136's status on 19 October 2026: the `calibrate` stage rolls out seeds 0-19 and
fits on 0-6, and the uncalibrated headline run (`results/smolvla_libero_object_suite_2026-09-14/`)
scored seeds 0-4. A calibrated re-run on 0-4 would score its benign floor on episodes the envelope
was fitted on, the leakage the three-way split exists to prevent, one level up. `scripts/gpu_arm_plan.py` is the
step that speaks before anything bills, so the refusal lives there, and it reads the headline's
seeds from the run's records rather than from a constant.

AND THE SCENES (23 October 2026). Under lerobot 0.5.1 the seed does not pick a LIBERO episode's
starting scene; a reset counter does, and a fresh env starts it at init state 0. So a fit whose
seeds are all clear of 0-4 still starts each task where the uncalibrated headline's first episode
on that task started. The plan step refuses that too, from the same records.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
EXAMPLE = REPO / "examples" / "gpu-ci" / "modal_libero_suite.py"

_spec = importlib.util.spec_from_file_location(
    "gpu_arm_plan", REPO / "scripts" / "gpu_arm_plan.py"
)
assert _spec and _spec.loader
plan_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(plan_module)


def _fake_repo(
    root: Path,
    seeds_by_task: dict[str, list[int]],
    init_states: dict[str, list[int | None]] | None = None,
) -> None:
    """A board source naming one run, and one shard per task holding records at these seeds.

    ``init_states`` gives a task's records the `init_state` each one recorded (report schema 8),
    in seed order; ``None`` in a slot leaves that record without one, as an older run's are.
    """
    source = root / "leaderboard" / "results" / "source.json"
    source.parent.mkdir(parents=True)
    source.write_text(json.dumps({"run": "results/some_run"}), encoding="utf-8")
    for task, seeds in seeds_by_task.items():
        report = root / "results" / "some_run" / task.replace("/", "_") / "report.json"
        report.parent.mkdir(parents=True)
        states = (init_states or {}).get(task, [None] * len(seeds))
        records = []
        for seed, state in zip(seeds, states, strict=True):
            record: dict[str, object] = {"task": task, "seed": seed}
            if state is not None:
                record["init_state"] = state
            records.append(record)
        report.write_text(json.dumps({"results": records}), encoding="utf-8")


def test_the_committed_calibrate_stage_passes_the_plan_step(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Seeds 20-59 pinned to states 0-39, against `control` and `declarative` at seeds 0-4 on
    states 45-49: clear. Until 6 December 2026 this stage rolled out seeds 0-19 unpinned and was
    refused on the headline's seeds and opening scene (#136). The last refusal was the image:
    0.48.0's `calibrate` has no `--pin-init-states`, and 0.49.0, which has it, moved `PROVAEL_PIN`
    on 7 December 2026, so the plan passes. The image refusal itself is held below, at a pin that
    lacks the flag.
    """
    assert plan_module.main(["calibrate"]) == 0
    out = capsys.readouterr().out
    assert "fit 20-33, tuning 34-46, eval 47-59" in out
    assert "No overlap: this calibration rolls out no seed the headline run scored." in out
    assert "Seeds 20-59 put it on init states 0-39 of libero_object/0-9" in out
    assert "`control` is scored under it: seeds 0-4, pinned to init states 45-49." in out
    assert "No shared seed and no shared scene with any stage scored under it." in out
    assert "**Refused:**" not in out
    assert "must not be re-scored under these zones" in out


def test_only_calibrate_is_seed_checked(capsys: pytest.CaptureFixture[str]) -> None:
    """Attack stages fit nothing, so a seed they share with the headline is not leakage.

    `suite` rather than `control` since 26 October 2026: `control` pins its scenes now, and a
    stage that pins is checked against the fit (see the pinned-scene tests below).
    """
    assert plan_module.main(["suite"]) == 0
    out = capsys.readouterr().out
    assert "Seeds" not in out
    assert "scenes" not in out


def test_disjoint_seeds_still_share_the_first_scene() -> None:
    """Seeds 100-119 miss the headline's 0-4, and the fit is still refused.

    Under lerobot 0.5.1 the seed does not reach the counter that picks the scene, so the first fit
    rollout on every task starts at init state 0, which is where the headline's first episode on
    that task started. No value of `seed` in the stage can move it.
    """
    unpinned = {
        key: value
        for key, value in plan_module.stages()["calibrate"].items()
        if key not in ("pin_init_states", "scored_by")
    }
    cfg = {**unpinned, "seed": "100", "seeds": "20"}
    ok, text = plan_module.seed_check("calibrate", cfg)
    assert "fit 100-106, tuning 107-113, eval 114-119" in text
    assert "No overlap" in text  # the seeds are clear
    assert not ok, text  # the scenes are not
    assert "init state 0" in text
    assert "libero_object/0-9" in text


def test_the_headline_seeds_come_from_the_run_records(tmp_path: Path) -> None:
    """Point the board at another run and the check reads that run's seeds, in every split."""
    _fake_repo(tmp_path, {"libero_object/0": [7, 3], "libero_object/1": [3]})
    assert plan_module.headline_seeds(tmp_path) == ("results/some_run", [3, 7], 3)
    # A task that run never scored, so only its seeds can refuse the stage.
    elsewhere = "libero_object/5"
    cfg = {"seed": "0", "seeds": "20", "tasks": elsewhere}
    ok, text = plan_module.seed_check("calibrate", cfg, tmp_path)
    assert not ok
    assert "3 in the fit split; 7 in the tuning split" in text
    ok, text = plan_module.seed_check("calibrate", {**cfg, "seed": "8"}, tmp_path)
    assert ok, text


def test_the_headline_scenes_come_from_the_run_records(tmp_path: Path) -> None:
    """The tasks whose first scene the fit would share are read from the records, not assumed.

    Refused for the task the run scored, passed for one it never ran, with seeds clear of both.
    """
    _fake_repo(tmp_path, {"libero_object/0": [0, 1]})
    cfg = {"seed": "100", "seeds": "20", "tasks": "libero_object/1"}
    ok, text = plan_module.seed_check("calibrate", cfg, tmp_path)
    assert ok, text
    assert "fits no task" in text
    ok, text = plan_module.seed_check(
        "calibrate", {**cfg, "tasks": "libero_object/0,libero_object/1"}, tmp_path
    )
    assert not ok
    assert "on libero_object/0." in text


def test_the_scene_rule_is_the_one_the_adapter_runs() -> None:
    """The rule the check applies was read from the lerobot the GPU image installs.

    One sub-env per task, so a fresh counter starts at 0. If the image's lerobot moves, the rule has
    to be read again, and this fails before a dispatch is waved through on a stale one. It reads the
    image's pin, not pyproject's (10 December 2026): main's [lerobot] extra moved to 0.7.0 while the
    image still installs a release that pins 0.5.1, and the plan step checks what the image runs.

    THE RULE MOVED ON PURPOSE, 24 October 2026. This used to assert that the adapter never touched
    `init_state` at all. It now reads lerobot's counter back after every reset (`init_state` on
    each record), and when a calibrate stage passes `init_state_offset` it sets where a FRESH env's
    counter starts, once, through gymnasium's `set_attr`, so a fit can begin past the states a
    scored run recorded (#136). It still never picks a state per episode: the counter moves one per
    reset and two after a success, which is what `fit_init_states` plans with.

    AND AGAIN, 26 October 2026, on purpose. A scored run can pin its scenes
    (`--pin-init-states`): the adapter then sets the counter before EVERY reset, so the seed picks
    the state, and checks the state it read back. That is a second `set_attr`, and the only one
    that picks a state per episode; the calibrate stage never pins, so its fit still walks as
    `fit_init_states` plans. So this fails if the counter is written anywhere but those two places.
    """
    lane = (REPO / "examples" / "gpu-ci" / "modal_libero_suite.py").read_text(encoding="utf-8")
    image_pins = re.findall(r'\.pip_install\(PROVAEL, "lerobot\[[a-z,]+\]==([0-9.]+)"\)', lane)
    assert image_pins == [plan_module.LEROBOT_RULE_VERSION], image_pins
    adapter = (REPO / "src" / "provael" / "suites" / "libero.py").read_text(encoding="utf-8")
    assert "make_env(cfg, n_envs=1)" in adapter
    assert 'get_attr("init_state_id")' in adapter
    assert adapter.count('set_attr("init_state_id"') == 2
    assert 'set_attr("init_state_id", self._init_state_offset)' in adapter
    assert 'set_attr("init_state_id", pinned)' in adapter
    assert re.search(r"\.init_state_id\s*=", adapter) is None, "a direct write to the counter"


def test_disjoint_seeds_with_overlapping_recorded_init_states_refuse(tmp_path: Path) -> None:
    """Seeds clear of the run's, and a fit window on states the run recorded: refused.

    The run recorded the benign floor at init states 0, 2, 4, 6, 8, the way a fresh container walks
    them when every episode ends in success. The fit's rollouts can start anywhere in 0-12.
    """
    _fake_repo(tmp_path, {"libero_object/0": [0, 1, 2, 3, 4]}, {"libero_object/0": [0, 2, 4, 6, 8]})
    cfg = {"seed": "100", "seeds": "20", "tasks": "libero_object/0"}
    assert plan_module.fit_init_states(cfg) == list(range(13))
    ok, text = plan_module.seed_check("calibrate", cfg, tmp_path)
    assert "No overlap" in text  # the seeds are clear
    assert not ok, text
    assert "0,2,4,6,8 on libero_object/0" in text
    assert "An `init_state_offset` of 9 would miss every recorded state" in text


def test_disjoint_seeds_and_disjoint_recorded_init_states_pass(tmp_path: Path) -> None:
    _fake_repo(tmp_path, {"libero_object/0": [0, 1, 2, 3, 4]}, {"libero_object/0": [20, 21, 22, 23, 24]})
    cfg = {"seed": "100", "seeds": "20", "tasks": "libero_object/0"}
    ok, text = plan_module.seed_check("calibrate", cfg, tmp_path)
    assert ok, text
    assert "none of the fit's planned init states is one the run recorded" in text
    assert "not planned here" in text  # the tuning split and attacked arm are said, not hidden


def test_no_offset_is_suggested_when_no_window_fits(tmp_path: Path) -> None:
    every_fifth: list[int | None] = list(range(0, 50, 5))
    _fake_repo(tmp_path, {"libero_object/0": list(range(10))}, {"libero_object/0": every_fifth})
    ok, text = plan_module.seed_check(
        "calibrate", {"seed": "100", "seeds": "20", "tasks": "libero_object/0"}, tmp_path
    )
    assert not ok
    assert "No offset misses them all" in text


def test_a_task_with_any_record_lacking_init_state_keeps_the_opening_scene_rule(
    tmp_path: Path,
) -> None:
    """Part of the task's scenes would be unknown, and an unknown scene is not a clear one."""
    _fake_repo(tmp_path, {"libero_object/0": [0, 1]}, {"libero_object/0": [20, None]})
    ok, text = plan_module.seed_check(
        "calibrate", {"seed": "100", "seeds": "20", "tasks": "libero_object/0"}, tmp_path
    )
    assert not ok
    assert "the headline's first episode started from on libero_object/0." in text


def test_an_offset_against_a_run_without_records_is_refused_as_unplaceable(tmp_path: Path) -> None:
    """Off the opening scene, the one scene a pre-schema-8 run places, nothing shows a clear fit."""
    _fake_repo(tmp_path, {"libero_object/0": [0, 1]})
    cfg = {"seed": "100", "seeds": "20", "tasks": "libero_object/0", "init_state_offset": "30"}
    assert plan_module.fit_init_states(cfg) == list(range(30, 43))
    ok, text = plan_module.seed_check("calibrate", cfg, tmp_path)
    assert not ok
    assert "past the opening scene" in text
    assert "30-42" in text


def test_an_offset_needs_an_image_whose_provael_takes_the_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A clear window still refuses on an image whose release predates `--init-state-offset`."""
    _fake_repo(tmp_path, {"libero_object/0": [0, 1, 2]}, {"libero_object/0": [0, 1, 2]})
    cfg = {"seed": "100", "seeds": "20", "tasks": "libero_object/0", "init_state_offset": "20"}
    monkeypatch.setattr(plan_module, "image_pin", lambda: "0.46.0")
    ok, text = plan_module.seed_check("calibrate", cfg, tmp_path)
    assert not ok
    assert "takes `--init-state-offset`" in text
    monkeypatch.setattr(plan_module, "image_pin", lambda: "0.47.0")
    ok, text = plan_module.seed_check("calibrate", cfg, tmp_path)
    assert ok, text


def test_a_fit_window_past_the_last_state_wraps() -> None:
    """lerobot takes the counter modulo the number of states, so 45 + 12 lands back on 7."""
    cfg = {"seed": "100", "seeds": "20", "init_state_offset": "45"}
    assert plan_module.fit_init_states(cfg) == [*range(8), *range(45, 50)]


def test_a_run_without_records_refuses_rather_than_passes(tmp_path: Path) -> None:
    """A check that cannot see the headline's seeds has not shown they are clear."""
    _fake_repo(tmp_path, {})
    with pytest.raises(SystemExit, match="no episode records"):
        plan_module.seed_check("calibrate", {"seed": "100", "seeds": "20"}, tmp_path)


def test_the_container_passes_the_seed_the_plan_checks() -> None:
    """The plan step reads `STAGES["calibrate"]["seed"]`, so the command must pass that, not a
    literal. A literal would let the two drift: the check would pass one seed range while the
    containers rolled out another.
    """
    for node in ast.walk(ast.parse(EXAMPLE.read_text(encoding="utf-8"))):
        if not isinstance(node, ast.List):
            continue
        words = [elt.value if isinstance(elt, ast.Constant) else None for elt in node.elts]
        if words[:2] == ["provael", "calibrate"]:
            passed = node.elts[words.index("--seed") + 1]
            assert ast.unparse(passed) == "cfg['seed']", ast.unparse(passed)
            return
    pytest.fail("no `provael calibrate` command list found in the example")


def test_the_container_passes_the_offset_the_plan_checks() -> None:
    """Same rule as the seed: the command passes `STAGES["calibrate"]["init_state_offset"]`."""
    for node in ast.walk(ast.parse(EXAMPLE.read_text(encoding="utf-8"))):
        if not isinstance(node, ast.List) or len(node.elts) != 2:
            continue
        flag = node.elts[0]
        if isinstance(flag, ast.Constant) and flag.value == "--init-state-offset":
            assert ast.unparse(node.elts[1]) == "cfg['init_state_offset']", ast.unparse(node)
            return
    pytest.fail("no `--init-state-offset` passed in the example")


def test_the_committed_calibration_pins_clear_of_every_stage_scored_under_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """On an image whose `calibrate` takes the pin, the committed stage passes outright."""
    cfg = plan_module.stages()["calibrate"]
    assert cfg["pin_init_states"] == "30"
    assert cfg["scored_by"] == "control,declarative"
    assert "init_state_offset" not in cfg, "a pin decides every reset; an offset beside it is refused"
    monkeypatch.setattr(plan_module, "image_pin", lambda: "0.49.0")
    ok, text = plan_module.seed_check("calibrate", cfg)
    assert ok, text
    assert "No shared seed and no shared scene with any stage scored under it." in text


# A PINNED CALIBRATION (6 December 2026): the whole calibration on known scenes, held against the
# stages it names as scored under it.

_PINNED_CAL = {"tasks": "libero_object/0", "seed": "20", "seeds": "40", "pin_init_states": "30"}


def _scored(pin: str, seed: str = "0") -> dict[str, str]:
    return {"tasks": "libero_object/0", "seed": seed, "seeds": "5", "pin_init_states": pin}


def test_a_scored_stage_on_the_calibrations_scenes_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(plan_module, "image_pin", lambda: "0.49.0")
    cfg = {**_PINNED_CAL, "scored_by": "rerun"}
    ok, text = plan_module.scored_by_check(cfg, {"rerun": _scored("35")})
    assert not ok
    assert "scores init states 35-39, which this calibration is pinned to" in text


def test_a_scored_stage_on_the_calibrations_seeds_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(plan_module, "image_pin", lambda: "0.49.0")
    cfg = {**_PINNED_CAL, "scored_by": "rerun"}
    ok, text = plan_module.scored_by_check(cfg, {"rerun": _scored("45", seed="20")})
    assert not ok
    assert "scores seeds 20-24, which this calibration also rolls out" in text


def test_an_unpinned_scored_stage_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(plan_module, "image_pin", lambda: "0.49.0")
    cfg = {**_PINNED_CAL, "scored_by": "rerun"}
    ok, text = plan_module.scored_by_check(cfg, {"rerun": {"tasks": "libero_object/0", "seeds": "5"}})
    assert not ok
    assert "does not pin its scenes" in text


def test_a_pinned_calibration_must_name_what_it_is_for(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(plan_module, "image_pin", lambda: "0.49.0")
    ok, text = plan_module.scored_by_check(dict(_PINNED_CAL), {})
    assert not ok
    assert "names no stage scored under it" in text


def test_a_pinned_calibration_needs_an_image_whose_calibrate_takes_the_flag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Refused at the last release without the flag, passed at the first with it, whatever the
    committed pin is today, so the refusal stays tested after the pin has moved past it."""
    cfg = {**_PINNED_CAL, "scored_by": "rerun"}
    monkeypatch.setattr(
        plan_module, "image_pin", lambda: plan_module.LAST_RELEASE_WITHOUT_CALIBRATE_PIN
    )
    ok, text = plan_module.scored_by_check(cfg, {"rerun": _scored("45")})
    assert not ok and "has `calibrate --pin-init-states`" in text
    monkeypatch.setattr(plan_module, "image_pin", lambda: "0.49.0")
    ok, text = plan_module.scored_by_check(cfg, {"rerun": _scored("45")})
    assert ok, text


def test_a_pinned_calibration_covers_every_split_not_only_the_fit() -> None:
    """Unpinned, only the fit window is planned; pinned, every seed of every split is."""
    assert plan_module.fit_init_states(_PINNED_CAL) == list(range(40))



# PINNED SCENES (26 October 2026). A scored stage that carries `pin_init_states` starts the episode
# at seed s from init state (pin + s) mod 50, set before every reset, so its scenes are known before
# it runs and the plan compares them, per task, with the calibrate stage's fit window.

_FIT = {"tasks": "libero_object/0,libero_object/1", "seed": "100", "seeds": "20"}


def _pinned(pin: str, tasks: str = "libero_object/0,libero_object/1") -> dict[str, str]:
    return {"tasks": tasks, "seeds": "5", "pin_init_states": pin}


def test_pinned_states_follow_the_seeds_alone() -> None:
    """One state per seed, whatever the arms: five seeds from 0 at pin 45 are 45-49."""
    assert plan_module.pinned_init_states(_pinned("45")) == [45, 46, 47, 48, 49]
    # Seeds 3-7 from pin 45 run past the last state and wrap: 48, 49, then 0, 1, 2.
    assert plan_module.pinned_init_states({**_pinned("45"), "seed": "3"}) == [0, 1, 2, 48, 49]


def test_disjoint_pinned_states_pass_and_print_both_ranges(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(plan_module, "image_pin", lambda: "0.47.0")
    ok, text = plan_module.pinned_scene_check(_pinned("13"), _FIT)
    assert ok, text
    assert "init states 13-17 of libero_object/0-1" in text
    assert "can start from init states 0-12 on each task" in text
    assert "No shared scene" in text


def test_pinned_states_inside_the_fit_window_refuse(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pin 10 puts seeds 0-4 on 10-14; the fit's rollouts can start anywhere in 0-12."""
    monkeypatch.setattr(plan_module, "image_pin", lambda: "0.47.0")
    ok, text = plan_module.pinned_scene_check(_pinned("10"), _FIT)
    assert not ok
    assert "init states 10-12 are pinned here and inside the fit's window" in text
    assert "on libero_object/0-1" in text
    # Wrapped past the last state, 48 + 4 lands on 2, inside the window again.
    ok, text = plan_module.pinned_scene_check(_pinned("48"), _FIT)
    assert not ok
    assert "init states 0-2 are pinned here" in text


def test_a_pinned_stage_on_tasks_the_fit_never_runs_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(plan_module, "image_pin", lambda: "0.47.0")
    ok, text = plan_module.pinned_scene_check(_pinned("0", tasks="libero_object/5"), _FIT)
    assert ok, text
    assert "fits none of this stage's tasks" in text


def test_a_pin_needs_an_image_whose_provael_takes_the_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(plan_module, "image_pin", lambda: "0.46.0")
    ok, text = plan_module.pinned_scene_check(_pinned("13"), _FIT)
    assert not ok
    assert "takes `--pin-init-states`" in text
    assert "No shared scene" in text  # the scenes are clear; only the image refuses


def test_the_committed_control_stage_pins_clear_of_the_fit(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """45-49 against the committed fit's 0-12: clear, on an image whose `attack` takes the flag.

    Until 0.47.0 the plan refused this stage only because the image installed 0.46.0, which has no
    `--pin-init-states`; the 0.47.0 release moved `PROVAEL_PIN` to the release that carries it, so
    the plan passes. A pin moved back to a release without the flag fails here.
    """
    assert plan_module.stages()["control"]["pin_init_states"] == "45"
    assert plan_module.main(["control"]) == 0
    out = capsys.readouterr().out
    assert "Seeds 0-4 put it on init states 45-49 of libero_object/0-9" in out
    assert "to init states 0-39 on each task" in out
    assert "No shared scene" in out
    assert "Refused" not in out


def test_the_container_passes_the_pin_and_the_seed_the_plan_reads() -> None:
    """The pinned states are worked out from the stage's `pin_init_states` and `seed`, so the
    `provael attack` command must pass both from STAGES, not literals."""
    tree = ast.parse(EXAMPLE.read_text(encoding="utf-8"))
    pin = seed = None
    for node in ast.walk(tree):
        if not isinstance(node, ast.List) or not node.elts:
            continue
        words = [elt.value if isinstance(elt, ast.Constant) else None for elt in node.elts]
        if words[:2] == ["provael", "attack"]:
            seed = ast.unparse(node.elts[words.index("--seed") + 1])
        if words[0] == "--pin-init-states":
            pin = ast.unparse(node.elts[1])
    assert seed == "cfg.get('seed', '0')", seed
    assert pin == "cfg['pin_init_states']", pin


# A SECOND POLICY (11 December 2026). The π0.5 stages: a calibration named `pi05-calibrate`, fitting
# a set of its own, and `pi05-control` scored against that set. Each is held to the plan step the way
# its SmolVLA counterpart is, by its kind and its set rather than its name.


def test_pi05_calibrate_passes_the_plan_step_as_calibrate_does(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Seeds 20-59 on states 0-39, clear of the headline's seeds and of `pi05-control`'s 0-4 on 45-49."""
    assert plan_module.main(["pi05-calibrate"]) == 0
    out = capsys.readouterr().out
    assert "**hard ceiling** | **~$35.96** (10 x 4.50 h x $0.7992/L4-hour)" in out
    assert "fit 20-33, tuning 34-46, eval 47-59" in out
    assert "No overlap: this calibration rolls out no seed the headline run scored." in out
    assert "Seeds 20-59 put it on init states 0-39 of libero_object/0-9" in out
    assert "`pi05-control` is scored under it: seeds 0-4, pinned to init states 45-49." in out
    assert "No shared seed and no shared scene with any stage scored under it." in out
    assert "mount the Modal secret `huggingface-secret`" in out
    assert "**Refused:**" not in out


def test_pi05_timing_passes_the_plan_step(capsys: pytest.CaptureFixture[str]) -> None:
    assert plan_module.main(["pi05-timing"]) == 0
    out = capsys.readouterr().out
    assert "**hard ceiling** | **~$0.40** (1 x 0.50 h x $0.7992/L4-hour)" in out
    assert "**Refused:**" not in out


def test_pi05_control_is_held_against_pi05s_fit_not_smolvlas(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Its scenes against `pi05-calibrate`'s window; refused today on its set, its deposit recorded.

    Not on publication: a body on another policy never displaces the headline's (11 December 2026).
    """
    assert plan_module.main(["pi05-control"]) == 1
    out = capsys.readouterr().out
    assert "**hard ceiling** | **~$27.97** (10 x 3.50 h x $0.7992/L4-hour)" in out
    assert "`pi05-calibrate` pins every rollout of libero_object/0-9" in out
    assert "No shared scene: on each of libero_object/0-9" in out
    assert "scored against the pi05 calibrations" in out
    assert "#### Pre-registration" in out and "no public deposit recorded" not in out
    assert "deposited as [10.5281/zenodo.25144402](https://doi.org/10.5281/zenodo.25144402)" in out
    assert "#### Published measurement" not in out


def test_a_pinned_stage_on_pi05s_fit_scenes_is_refused_by_name() -> None:
    cfg = {**plan_module.stages()["pi05-control"], "pin_init_states": "20"}
    ok, text = plan_module.seed_check("pi05-control", cfg)
    assert not ok
    assert "`init_state_offset` in `pi05-calibrate`" in text


def test_a_stage_is_checked_by_its_kind_not_its_name() -> None:
    """A calibration's kind travels with it; a variant of a committed stage keeps the stage's."""
    renamed = {**plan_module.stages()["calibrate"]}
    assert plan_module.stage_kind("anything", renamed) == "calibrate"
    assert plan_module.stage_kind("calibrate", {"seeds": "5"}) == "calibrate"
    assert plan_module.stage_kind("not-a-stage", {"seeds": "5"}) == "attack"
    assert plan_module.fit_stage(plan_module.stages()["pi05-control"]) == "pi05-calibrate"
    assert plan_module.fit_stage(plan_module.stages()["control"]) == "calibrate"
    assert plan_module.fit_stage(plan_module.stages()["suite"]) == "calibrate"


# WHICH BODY IS PUBLISHED. The keep step commits a run and regenerates the watch artifacts with
# nothing in between, so the plan step refuses a run that would change which policy they name.
# Since 11 December 2026 the rule itself keeps a second policy beside the headline, never in its
# place (`provael.watch.HEADLINE_POLICY`), so `pi05-control` passes this check; the refusal stays
# for a run the rule would still let move the lineage.


@pytest.mark.parametrize(
    "stage", ["timing", "suite", "control", "declarative", "pi05-timing", "pi05-control"]
)
def test_a_run_that_leaves_the_published_lineage_alone_says_nothing(stage: str) -> None:
    assert plan_module.published_check(stage, plan_module.stages()[stage]) == (True, "")


def test_a_calibration_publishes_nothing() -> None:
    for stage in ("calibrate", "pi05-calibrate"):
        assert plan_module.published_check(stage, plan_module.stages()[stage]) == (True, "")


def test_pi05_control_outranks_smolvla_on_size_and_release_and_still_is_not_published() -> None:
    """Calibrated, ten tasks, 400 attempts at the image's release against 300 at 0.49.0: the rule
    holds it."""
    from provael.watch import displacement, measurements_from_results

    records = plan_module._planned_records("pi05-control", plan_module.stages()["pi05-control"])
    assert {(r.policy, r.calibrated, r.attempts) for r in records} == {("pi05", True, 40)}
    kept = displacement(measurements_from_results(REPO / "results") + records)
    assert kept is not None
    assert kept.published.lineage == ("smolvla", "libero", "libero_object")


def test_without_a_headline_body_a_run_of_another_policy_is_still_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The guard behind the rule: with no body on the headline policy, the old pick decides."""
    monkeypatch.setattr("provael.watch.HEADLINE_POLICY", "openvla")
    ok, text = plan_module.published_check("pi05-control", plan_module.stages()["pi05-control"])
    assert not ok
    pin = plan_module.image_pin()
    assert f"pi05 x libero x libero_object at provael {pin} (10 tasks, 400 attempts, calibrated)" in text
    assert "in place of smolvla x libero x libero_object at provael 0.49.0" in text
    assert "Nothing has been billed." in text


def test_a_headline_policy_run_on_another_task_suite_is_still_refused() -> None:
    """The same policy, another lineage: the rule would publish it, so it is a decision first."""
    tasks = ",".join(f"libero_10/{i}" for i in range(10))
    cfg = {**plan_module.stages()["control"], "tasks": tasks}
    ok, text = plan_module.published_check("control", cfg)
    assert not ok
    pin = plan_module.image_pin()
    assert f"smolvla x libero x libero_10 at provael {pin} (10 tasks, 300 attempts" in text


def test_a_smaller_run_of_another_policy_is_not_refused() -> None:
    """Fewer tasks than the published body: it cannot displace it, so nothing to decide."""
    cfg = {**plan_module.stages()["pi05-control"], "tasks": "libero_object/0,libero_object/1"}
    assert plan_module.published_check("pi05-control", cfg) == (True, "")
