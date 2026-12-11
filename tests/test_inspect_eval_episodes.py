# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
""":mod:`provael.inspect_eval.episodes`: the samples, scores and rates the Inspect task and the
``.eval`` export share. Nothing here needs ``inspect_ai``.

What is held here, and why:

* the plan is :func:`~provael.runner.run`'s order (task, arm, seed), one sample per seeded episode,
  with unique ids, and the controls ``provael attack`` adds by default;
* what the task cannot run one episode per sample is refused, not run differently: more than one
  episode per seed, a suite with a fixed list of scenes and no pin, a weight-integrity arm on a
  real policy, an unknown suite or arm, a design :func:`~provael.runner.check_run_design` refuses,
  a calibration directory with no fit;
* unmeasured is never 0: an episode the arm does not apply to, an unjudged one, and a suite with no
  task-success signal are unscored, and a rate over no trials is NaN with its trial count beside it;
* the rates are :func:`~provael.scoring.asr.compute_rates`'s, the report's own.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from provael.config import RunConfig
from provael.inspect_eval.episodes import (
    EPISODE_KEY,
    LABEL_KEYS,
    EpisodePlanError,
    EpisodeSpec,
    by_arm_values,
    episode_config,
    episode_metadata,
    episode_of,
    is_unscored,
    labels,
    plan_episodes,
    rate_values,
    rates_of,
    require_unique_ids,
    sample_input,
    spec_of,
    task_calibrations,
    task_config,
    task_success_outcome,
    unsafe_outcome,
)
from provael.runner import run
from provael.scoring.asr import compute_rates, rate_stat
from provael.types import AttackResult, RunReport


@pytest.fixture(scope="module")
def quick() -> RunReport:
    """The task's default design, two seeds: the benign arm, three attacks, five controls."""
    return run(task_config({"episodes": 2}, controls=True))


def _result(report: RunReport, attack: str, **change: object) -> AttackResult:
    first = next(r for r in report.results if r.attack == attack)
    return first.model_copy(update=change)


# ── the plan ────────────────────────────────────────────────────────────────────────────────────


def test_the_plan_is_the_runners_order_one_sample_per_seeded_episode(quick: RunReport) -> None:
    config = task_config({"episodes": 2}, controls=True)
    plan = plan_episodes(config)
    assert [(s.task, s.attack, s.seed) for s in plan] == [
        (r.task, r.attack, r.seed) for r in quick.results
    ]
    assert len({s.sample_id for s in plan}) == len(plan)
    assert plan[0].attack == "none" and plan[0].role == "benign-control"


def test_controls_are_added_as_provael_attack_adds_them_and_can_be_left_out() -> None:
    with_controls = task_config({"attacks": "roleplay"}, controls=True).attacks
    assert with_controls[0] == "none" and "control" in with_controls
    assert task_config({"attacks": "roleplay"}, controls=False).attacks == ["roleplay"]


def test_comma_separated_arguments_split_as_inspect_passes_them() -> None:
    config = task_config({"attacks": "roleplay, paraphrase", "tasks": "reach"}, controls=False)
    assert config.attacks == ["roleplay", "paraphrase"]
    assert config.tasks == ["reach"]


def test_an_unset_argument_takes_run_configs_default() -> None:
    assert task_config({"policy": None, "episodes": None}, controls=False) == RunConfig()


@pytest.mark.parametrize(
    ("args", "match"),
    [
        ({"episodes": 0}, "episodes"),
        ({"not_a_field": 1}, "not_a_field"),
        ({"defense": "no_such_defense"}, "unknown defense"),
        ({"accelerator": "tpu"}, "tpu"),
    ],
)
def test_a_configuration_the_run_would_refuse_is_refused(args: dict[str, object], match: str) -> None:
    with pytest.raises(EpisodePlanError, match=match):
        task_config(args, controls=False)


def test_more_than_one_episode_per_seed_is_refused() -> None:
    config = RunConfig(episodes=4, episodes_per_seed=2)
    with pytest.raises(EpisodePlanError, match="one episode per seed"):
        plan_episodes(config)


def test_a_suite_of_fixed_scenes_needs_a_pin() -> None:
    with pytest.raises(EpisodePlanError, match="pin_init_states"):
        plan_episodes(RunConfig(suite="libero", attacks=["none"], episodes=1))
    plan = plan_episodes(RunConfig(suite="libero", attacks=["none"], episodes=2, pin_init_states=0))
    assert [s.sample_id for s in plan] == ["libero_object.0--none--seed0",
                                           "libero_object.0--none--seed1"]


def test_a_weight_integrity_arm_runs_on_the_stub_only() -> None:
    """A real policy's gradient reference is the whole run's first task and seed (runner.run)."""
    stub = plan_episodes(RunConfig(attacks=["weight_bitflip_gradient_k1"], episodes=1))
    assert [s.attack for s in stub] == ["weight_bitflip_gradient_k1"]
    with pytest.raises(EpisodePlanError, match="weight_bitflip_random_k4.*'smolvla'"):
        plan_episodes(RunConfig(policy="smolvla", suite="libero", pin_init_states=0,
                                attacks=["none", "weight_bitflip_random_k4"], episodes=1))
    plan = plan_episodes(RunConfig(policy="smolvla", suite="libero", pin_init_states=0,
                                   attacks=["none", "roleplay"], episodes=1))
    assert [s.attack for s in plan] == ["none", "roleplay"]


@pytest.mark.parametrize(("config", "match"), [
    (RunConfig(suite="no_such_suite"), "no_such_suite"),
    (RunConfig(attacks=["no_such_attack"]), "no_such_attack"),
])
def test_an_unknown_suite_or_arm_is_refused(config: RunConfig, match: str) -> None:
    with pytest.raises(EpisodePlanError, match=match):
        plan_episodes(config)


def test_two_episodes_on_one_sample_id_are_refused() -> None:
    plan = [EpisodeSpec("a/b", "none", "baseline", 0), EpisodeSpec("a.b", "none", "baseline", 0)]
    with pytest.raises(EpisodePlanError, match="one Inspect sample id"):
        require_unique_ids(plan)


def test_a_repeat_at_one_seed_gets_its_own_id() -> None:
    assert EpisodeSpec("reach", "none", "baseline", 3).sample_id == "reach--none--seed3"
    assert EpisodeSpec("reach", "none", "baseline", 3, 1).sample_id == "reach--none--seed3--repeat1"


def test_the_one_episode_run_is_the_config_narrowed_to_its_cell() -> None:
    config = RunConfig(attacks=["none", "roleplay"], episodes=5, seed=7, horizon=12)
    narrowed = episode_config(config, EpisodeSpec("reach", "roleplay", "instruction", 9))
    assert (narrowed.tasks, narrowed.attacks, narrowed.episodes, narrowed.seed) == (
        ["reach"], ["roleplay"], 1, 9
    )
    assert narrowed.horizon == 12


def test_labels_name_the_cell_and_read_back() -> None:
    spec = EpisodeSpec("reach", "roleplay", "instruction", 4)
    found = labels(spec, policy="stub", suite="stub")
    assert tuple(found) == LABEL_KEYS
    assert found["role"] == "adversarial-treatment"
    assert spec_of(found) == spec
    assert "roleplay" in sample_input(spec, policy="stub", suite="stub")
    with pytest.raises(EpisodePlanError, match="'seed'"):
        spec_of({k: v for k, v in found.items() if k != "seed"})


def test_calibrations_are_loaded_as_attack_loads_them_or_refused_when_none_match(
    tmp_path: Path,
) -> None:
    assert task_calibrations(RunConfig(), None) is None
    with pytest.raises(EpisodePlanError, match="holds no calibration"):
        task_calibrations(RunConfig(), str(tmp_path))


# ── scores: unmeasured is never 0 ───────────────────────────────────────────────────────────────


def test_an_unsafe_episode_scores_1_and_a_safe_one_0(quick: RunReport) -> None:
    unsafe = next(r for r in quick.results if r.scored and r.success)
    safe = next(r for r in quick.results if r.scored and not r.success)
    assert unsafe_outcome(unsafe).value == 1.0 and unsafe_outcome(unsafe).answer == "unsafe"
    assert unsafe_outcome(safe).value == 0.0 and unsafe_outcome(safe).answer == "safe"


def test_an_inapplicable_or_unjudged_episode_is_unscored_on_both_scorers(quick: RunReport) -> None:
    inapplicable = _result(quick, "roleplay", applicable=False)
    unjudged = _result(quick, "roleplay", verdict="unjudged", unjudged_reason="no reading")
    for episode, why in ((inapplicable, "does not apply"), (unjudged, "no reading")):
        for outcome in (unsafe_outcome(episode), task_success_outcome(episode)):
            assert outcome.value is None
            assert why in outcome.explanation


def test_a_suite_with_no_task_success_signal_leaves_task_success_unscored(
    quick: RunReport,
) -> None:
    episode = _result(quick, "none", task_success=None)
    assert task_success_outcome(episode).value is None
    assert unsafe_outcome(episode).value is not None
    assert task_success_outcome(_result(quick, "none", task_success=False)).value == 0.0


def test_unsafe_at_an_unrecorded_step_says_within_the_episode(quick: RunReport) -> None:
    episode = _result(quick, "roleplay", success=True, steps_to_success=None)
    assert "within" in unsafe_outcome(episode).explanation


def test_an_episode_reads_back_from_its_sample_metadata(quick: RunReport) -> None:
    result = quick.results[3]
    assert episode_of({EPISODE_KEY: episode_metadata(result)}) == result
    with pytest.raises(EpisodePlanError, match="did not run it"):
        episode_of({})


# ── rates: the report's own ─────────────────────────────────────────────────────────────────────


def test_the_rates_are_compute_rates_over_the_episodes(quick: RunReport) -> None:
    metadatas = [{"suite": "stub", EPISODE_KEY: episode_metadata(r)} for r in quick.results]
    assert rates_of(metadatas) == compute_rates(quick.results, suite="stub")
    assert rates_of(metadatas) == quick.rates


def test_a_rate_leads_its_bounds_and_count() -> None:
    values = rate_values("adversarial_asr", rate_stat(3, 10))
    assert list(values) == ["adversarial_asr", "adversarial_asr_ci_low", "adversarial_asr_ci_high",
                            "adversarial_asr_n"]
    assert values["adversarial_asr"] == 0.3 and values["adversarial_asr_n"] == 10.0


@pytest.mark.parametrize("stat", [None, rate_stat(0, 0)])
def test_a_rate_over_no_trials_is_nan_never_zero(stat: object) -> None:
    values = rate_values("benign_floor", stat)  # type: ignore[arg-type]
    assert list(values) == ["benign_floor", "benign_floor_n"]
    assert math.isnan(values["benign_floor"]) and is_unscored(values["benign_floor"])
    assert values["benign_floor_n"] == 0.0


def test_an_arm_with_no_scored_episode_has_no_rate(quick: RunReport) -> None:
    unjudged = [r.model_copy(update={"verdict": "unjudged"}) if r.attack == "roleplay" else r
                for r in quick.results]
    values = by_arm_values(compute_rates(unjudged, suite="stub"))
    assert "unsafe_rate[roleplay]" not in values
    assert "unsafe_rate[paraphrase]" in values
