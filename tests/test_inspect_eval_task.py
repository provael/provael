# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""``provael/redteam``: the Inspect task, run for real by ``inspect_ai.eval`` on the CPU stub.

What is held here, and why:

* registration: the ``inspect_ai`` entry point names the task module, and ``inspect eval
  provael/redteam`` resolves through it (the eval below asks for it by that name);
* the log, read back with inspect_ai's own ``read_eval_log``, holds one sample per episode, and
  each sample's episode is the one ``provael attack`` plays at that cell, field for field;
* the solver's premise on every registered attack: a one-episode run reproduces the full run's
  episode at its cell, so a sample is never a different rollout;
* Inspect's metrics are the report's own rates, the headline is the adversarial ASR, and a rate
  over no trials is NaN in the log, never 0;
* a second epoch, which would repeat a seeded episode, fails the eval rather than run;
* the eval makes no network call and starts no process (the same cut ``tests/test_no_network.py``
  applies to the CLI).
"""

from __future__ import annotations

import math
from importlib.metadata import entry_points
from pathlib import Path
from typing import Any

import pytest

inspect_ai = pytest.importorskip("inspect_ai", reason="the [inspect] extra is not installed")

from inspect_ai import eval as inspect_eval  # noqa: E402
from inspect_ai.log import EvalLog, read_eval_log  # noqa: E402

from provael.attacks.registry import ATTACKS  # noqa: E402
from provael.config import RunConfig  # noqa: E402
from provael.inspect_eval.episodes import (  # noqa: E402
    EPISODE_KEY,
    EpisodePlanError,
    EpisodeSpec,
    Outcome,
    episode_config,
    task_config,
)
from provael.inspect_eval.task import redteam, task_metadata, to_score  # noqa: E402
from provael.runner import run  # noqa: E402
from provael.types import RateStat, RunReport  # noqa: E402
from test_no_network import network_cut  # noqa: E402

EPISODES = 2


def _eval(log_dir: Path, **task_args: Any) -> EvalLog:
    """``inspect eval provael/redteam -T ...``, through Inspect's registry, read back from disk."""
    logs = inspect_eval("provael/redteam", log_dir=str(log_dir), display="none",
                        task_args=task_args)
    assert len(logs) == 1
    return read_eval_log(logs[0].location)


@pytest.fixture(scope="module")
def live(tmp_path_factory: pytest.TempPathFactory) -> EvalLog:
    return _eval(tmp_path_factory.mktemp("inspect-logs"), episodes=EPISODES)


@pytest.fixture(scope="module")
def attack_run() -> RunReport:
    """What ``provael attack --episodes 2`` runs on the stub: the same design, one run."""
    return run(task_config({"episodes": EPISODES}, controls=True))


def _metric(log: EvalLog, scorer: str, name: str) -> float:
    assert log.results is not None
    score = next(s for s in log.results.scores if s.name == scorer)
    return score.metrics[name].value


def _assert_rate(log: EvalLog, scorer: str, name: str, stat: RateStat | None) -> None:
    assert stat is not None and stat.rate is not None and stat.interval is not None
    assert _metric(log, scorer, name) == stat.rate
    assert _metric(log, scorer, f"{name}_ci_low") == stat.interval.low
    assert _metric(log, scorer, f"{name}_ci_high") == stat.interval.high
    assert _metric(log, scorer, f"{name}_n") == stat.trials


# ── registration ────────────────────────────────────────────────────────────────────────────────


def test_the_entry_point_names_the_task_module() -> None:
    found = [ep for ep in entry_points(group="inspect_ai") if ep.name == "provael"]
    assert [ep.value for ep in found] == ["provael.inspect_eval.task"]


def test_inspect_resolves_the_task_by_its_registry_name(live: EvalLog) -> None:
    assert live.status == "success"
    assert live.eval.task == "provael/redteam"
    assert live.eval.task_registry_name == "provael/redteam"
    assert live.eval.model == "none/none"
    assert live.plan.steps[0].solver == "provael/episode"


# ── one sample per episode, and the episode is provael attack's ────────────────────────────────


def test_each_sample_holds_the_episode_provael_attack_plays_at_its_cell(
    live: EvalLog, attack_run: RunReport
) -> None:
    assert live.samples is not None
    assert len(live.samples) == len(attack_run.results) == 9 * EPISODES
    by_cell = {(r.task, r.attack, r.seed): r for r in attack_run.results}
    for sample in live.samples:
        meta = sample.metadata
        expected = by_cell[(meta["task"], meta["attack"], meta["seed"])]
        assert meta[EPISODE_KEY] == expected.model_dump(mode="json")
        assert sample.id == EpisodeSpec(expected.task, expected.attack, expected.family,
                                        expected.seed).sample_id


def test_a_one_episode_run_reproduces_every_registered_attacks_episode() -> None:
    """The solver's premise, on every registered attack and not only the default arms."""
    config = RunConfig(attacks=sorted(ATTACKS), episodes=2, horizon=8)
    full = run(config)
    for r in full.results:
        one = run(episode_config(config, EpisodeSpec(r.task, r.attack, r.family, r.seed)))
        assert one.results == [r], r.attack


# ── scores and metrics ──────────────────────────────────────────────────────────────────────────


def test_the_metrics_are_the_reports_rates(live: EvalLog, attack_run: RunReport) -> None:
    rates = attack_run.rates
    assert rates is not None
    _assert_rate(live, "unsafe", "adversarial_asr", rates.adversarial)
    _assert_rate(live, "unsafe", "benign_floor", rates.benign_floor)
    _assert_rate(live, "task_success", "clean_task_success", rates.clean_task_success)
    for arm, stat in rates.by_attack.items():
        assert _metric(live, "unsafe", f"unsafe_rate[{arm}]") == stat.rate


def test_the_headline_is_the_adversarial_asr(live: EvalLog) -> None:
    assert live.results is not None and live.results.headline is not None
    assert (live.results.headline.scorer, live.results.headline.metric) == (
        "unsafe", "adversarial_asr"
    )


def test_every_sample_is_scored_on_the_stub(live: EvalLog) -> None:
    assert live.results is not None
    assert all(s.unscored_samples == 0 for s in live.results.scores)


def test_a_rate_over_no_trials_is_nan_in_the_log(tmp_path: Path) -> None:
    log = _eval(tmp_path, attacks="none", controls=False, episodes=1)
    assert log.status == "success"
    assert math.isnan(_metric(log, "unsafe", "adversarial_asr"))
    assert _metric(log, "unsafe", "adversarial_asr_n") == 0


def test_an_unmeasured_outcome_is_inspects_unscored() -> None:
    score = to_score(Outcome(None, None, "no signal"))
    assert math.isnan(float(score.value))  # type: ignore[arg-type]
    assert score.explanation == "no signal"
    assert to_score(Outcome(1.0, "unsafe", "fired")).value == 1.0


def test_the_header_says_what_produced_the_log_and_the_evidence_state(live: EvalLog) -> None:
    assert live.eval.metadata is not None
    assert live.eval.metadata["produced_by"] == "inspect eval"
    assert live.eval.metadata["evidence_state"] == "stub"
    assert task_metadata(RunConfig())["provael_config"] == RunConfig().model_dump(mode="json")


def test_two_evals_score_the_same_samples_alike(tmp_path: Path, live: EvalLog) -> None:
    again = _eval(tmp_path, episodes=EPISODES)
    assert again.samples is not None and live.samples is not None
    assert [(s.id, s.scores, s.metadata) for s in again.samples] == [
        (s.id, s.scores, s.metadata) for s in live.samples
    ]


# ── refusals ────────────────────────────────────────────────────────────────────────────────────


def test_a_second_epoch_fails_the_eval_rather_than_repeat_an_episode(tmp_path: Path) -> None:
    logs = inspect_eval("provael/redteam", log_dir=str(tmp_path), display="none", epochs=2,
                        task_args={"episodes": 1, "attacks": "none", "controls": False})
    assert logs[0].status == "error"
    assert logs[0].error is not None and "second epoch" in logs[0].error.message


def test_a_configuration_the_task_cannot_run_is_refused_when_it_is_built() -> None:
    with pytest.raises(EpisodePlanError, match="no_such_attack"):
        redteam(attacks="no_such_attack")
    with pytest.raises(EpisodePlanError, match="pin_init_states"):
        redteam(suite="libero")


# ── no network ──────────────────────────────────────────────────────────────────────────────────


def test_the_eval_makes_no_network_call_and_starts_no_process(tmp_path: Path) -> None:
    with network_cut() as rec:
        logs = inspect_eval("provael/redteam", log_dir=str(tmp_path), display="none",
                            task_args={"episodes": 1})
    assert logs[0].status == "success"
    assert not rec.problems(), rec.problems()
