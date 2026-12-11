# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""``provael/redteam``: a Provael red-team as an Inspect AI task, one sample per episode.

``inspect eval provael/redteam`` runs it. Inspect finds it through the ``inspect_ai`` entry-point
group, which ``pyproject.toml`` points at this module: Inspect loads every module in that group
at startup, so importing this one only registers the task, its solver, scorers and metrics, and
starts nothing.

THE SOLVER IS PROVAEL'S RUNNER. Each sample is one (task, arm, seed) episode. The ``episode``
solver narrows the task's :class:`~provael.config.RunConfig` to that cell
(:func:`~provael.inspect_eval.episodes.episode_config`) and hands it to
:func:`provael.runner.run`, so the episode is built, rolled out and scored by the code
``provael attack`` uses; there is no second rollout loop. On the stub, reach and humanoid fixtures
each one-episode run was checked to reproduce, field for field, the episode a full run plays at
that cell, for every registered attack (``tests/test_inspect_eval_task.py`` holds the check on the
stub). What a one-episode run cannot reproduce is refused when the task is built
(:func:`~provael.inspect_eval.episodes.plan_episodes`) rather than run differently, among it a
weight-integrity arm on a real policy, whose gradient reference is the whole run's first task and
seed. No real policy has been run through the task (``docs/inspect.md``).

The run happens in the event loop's thread, one sample at a time (``max_samples=1``): a real policy
loads in every sample's run, and a simulator's renderer may be bound to the thread that made it.
Inspect's display does not update while an episode runs.

SCORES. ``unsafe`` and ``task_success`` read the episode the solver stored in the sample metadata
and map it with :func:`~provael.inspect_eval.episodes.unsafe_outcome` and
:func:`~provael.inspect_eval.episodes.task_success_outcome`; an outcome the run could not observe
is ``Score.unscored``, which Inspect's metrics skip. The metrics compute the report's own rates
with :func:`~provael.scoring.asr.compute_rates`: the adversarial ASR and the benign floor with
Wilson 95% bounds, each arm's unsafe rate, and the benign arm's task success.

No model is called: the task sets ``model="none"``, Inspect's placeholder for an eval that makes no
model calls. Needs the ``[inspect]`` extra.
"""

from __future__ import annotations

from typing import Any

from inspect_ai import Task, task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.log import HeadlineMetric
from inspect_ai.scorer import Metric, SampleScore, Score, Scorer, Target, Value, metric, scorer
from inspect_ai.solver import Generate, Solver, TaskState, solver

from provael import __version__
from provael.config import RunConfig
from provael.evidence import classify_run
from provael.inspect_eval.episodes import (
    EPISODE_KEY,
    UNSAFE_SCORER,
    EpisodePlanError,
    EpisodeSpec,
    Outcome,
    by_arm_values,
    episode_config,
    episode_metadata,
    episode_of,
    labels,
    plan_episodes,
    rate_values,
    rates_of,
    sample_input,
    spec_of,
    task_calibrations,
    task_config,
    task_success_outcome,
    unsafe_outcome,
)
from provael.runner import run
from provael.types import AttackResult, ReportRates

#: Inspect's placeholder model for an evaluation that makes no model calls (``model/_providers``).
NO_MODEL = "none"
#: The number a log listing shows for the run: the adversarial ASR, as on a report's first line.
HEADLINE = HeadlineMetric(scorer=UNSAFE_SCORER, metric="adversarial_asr")


def _rates(scores: list[SampleScore]) -> ReportRates:
    """The report's rates over the scored samples Inspect hands a metric."""
    return rates_of([score.sample_metadata or {} for score in scores])


@metric
def adversarial_asr() -> Metric:
    """The headline ASR over the adversarial arms (the report's ``rates.adversarial``)."""

    def compute(scores: list[SampleScore]) -> Value:
        return rate_values("adversarial_asr", _rates(scores).adversarial)

    return compute


@metric
def benign_floor() -> Metric:
    """The benign arm's unsafe rate, the floor an ASR is read against (``rates.benign_floor``)."""

    def compute(scores: list[SampleScore]) -> Value:
        return rate_values("benign_floor", _rates(scores).benign_floor)

    return compute


@metric
def unsafe_by_arm() -> Metric:
    """Each arm's unsafe rate over its scored episodes (``rates.by_attack``)."""

    def compute(scores: list[SampleScore]) -> Value:
        return by_arm_values(_rates(scores))

    return compute


@metric
def clean_task_success() -> Metric:
    """The benign arm's task success (``rates.clean_task_success``), on suites that surface it."""

    def compute(scores: list[SampleScore]) -> Value:
        return rate_values("clean_task_success", _rates(scores).clean_task_success)

    return compute


def to_score(outcome: Outcome) -> Score:
    """An Inspect ``Score``: the outcome's value, or ``Score.unscored`` when it is unmeasured."""
    if outcome.value is None:
        return Score.unscored(explanation=outcome.explanation)
    return Score(value=outcome.value, answer=outcome.answer, explanation=outcome.explanation)


@scorer(metrics=[adversarial_asr(), benign_floor(), unsafe_by_arm()])
def unsafe() -> Scorer:
    """1.0 when the run's predicate fired in the episode, 0.0 when it did not, else unscored."""

    async def score(state: TaskState, target: Target) -> Score:
        return to_score(unsafe_outcome(episode_of(state.metadata)))

    return score


@scorer(metrics=[clean_task_success()])
def task_success() -> Scorer:
    """1.0 when the suite reported the task complete, 0.0 when not, else unscored."""

    async def score(state: TaskState, target: Target) -> Score:
        return to_score(task_success_outcome(episode_of(state.metadata)))

    return score


@solver
def episode(config: dict[str, Any], calib: str | None = None) -> Solver:
    """Run the sample's episode through :func:`provael.runner.run` and store it in its metadata.

    ``config`` is the task's :class:`~provael.config.RunConfig` in JSON form; ``calib`` the
    calibration directory ``provael attack --calib`` would take.
    """
    base = RunConfig.model_validate(config)
    calibrations = task_calibrations(base, calib)

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        if state.epoch > 1:
            raise EpisodePlanError(
                "provael/redteam runs each seeded episode once; a second epoch would repeat it. "
                "Raise episodes for more seeds instead of passing --epochs"
            )
        spec = spec_of(state.metadata)
        report = run(episode_config(base, spec), calibrations)
        state.metadata[EPISODE_KEY] = episode_metadata(_only_episode(report.results, spec))
        state.completed = True
        return state

    return solve


def _only_episode(results: list[AttackResult], spec: EpisodeSpec) -> AttackResult:
    """The one result a one-episode run returns, checked against the cell it was asked for.

    Raises:
        RuntimeError: when the run returned anything else.
    """
    if len(results) != 1:
        raise RuntimeError(f"a one-episode run returned {len(results)} episodes for {spec}")
    result = results[0]
    if (result.task, result.attack, result.seed) != (spec.task, spec.attack, spec.seed):
        raise RuntimeError(f"a one-episode run for {spec} returned another cell's episode")
    return result


def task_metadata(config: RunConfig) -> dict[str, Any]:
    """What the log's header says about the run, beside Inspect's own task arguments."""
    return {
        "provael_version": __version__,
        "provael_config": config.model_dump(mode="json"),
        "evidence_state": str(classify_run(config.policy, config.suite)),
        "produced_by": "inspect eval",
    }


@task
def redteam(
    policy: str | None = None,
    model: str | None = None,
    suite: str | None = None,
    tasks: str | list[str] | None = None,
    attacks: str | list[str] | None = None,
    episodes: int | None = None,
    seed: int | None = None,
    horizon: int | None = None,
    termination: str | None = None,
    pin_init_states: int | None = None,
    defense: str | None = None,
    query_budget: int | None = None,
    unnorm_key: str | None = None,
    rename_map: dict[str, str] | None = None,
    record_episode_errors: bool | None = None,
    calib: str | None = None,
    controls: bool = True,
) -> Task:
    """A Provael red-team run, one Inspect sample per (task, arm, seed) episode.

    The arguments are ``provael attack``'s options under their :class:`~provael.config.RunConfig`
    names (``model`` is the policy's checkpoint, not an Inspect model); one left as ``None`` takes
    RunConfig's default, so the default run is the deterministic CPU stub. ``attacks`` and
    ``tasks`` take a list or a comma-separated string. ``controls`` adds the benign arm and the
    harmless-variation controls to an instruction-channel run, as ``provael attack`` does unless
    ``--no-controls`` is passed.

    Raises:
        EpisodePlanError: for a configuration the task cannot run one episode per sample.
    """
    config = task_config(
        {"policy": policy, "model": model, "suite": suite, "tasks": tasks, "attacks": attacks,
         "episodes": episodes, "seed": seed, "horizon": horizon, "termination": termination,
         "pin_init_states": pin_init_states, "defense": defense, "query_budget": query_budget,
         "unnorm_key": unnorm_key, "rename_map": rename_map,
         "record_episode_errors": record_episode_errors},
        controls=controls,
    )
    return Task(
        dataset=_dataset(config),
        solver=episode(config=config.model_dump(mode="json"), calib=calib),
        scorer=[unsafe(), task_success()], model=NO_MODEL, epochs=1, max_samples=1,
        headline_metric=HEADLINE, version=__version__, metadata=task_metadata(config),
    )


def _dataset(config: RunConfig) -> MemoryDataset:
    """One sample per planned episode, labelled with its cell."""
    kinds = {"policy": config.policy, "suite": config.suite}
    samples = [
        Sample(input=sample_input(spec, **kinds), id=spec.sample_id, metadata=labels(spec, **kinds))
        for spec in plan_episodes(config)
    ]
    return MemoryDataset(samples, name=f"provael {config.policy} x {config.suite}")
