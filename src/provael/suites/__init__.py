# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Simulation suites and a small name -> suite factory.

The ``stub`` suite is always available (pure CPU, no deps). The ``libero`` suite wraps
a real LeRobot LIBERO environment; constructing it is cheap and never imports lerobot
(the optional dependency is only touched in ``reset``/``step``, which raise a clear,
actionable error if the ``[lerobot]`` extra is absent).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from provael.suites.ai2_bridge import Ai2BridgeSuite
from provael.suites.base import SuiteAdapter
from provael.suites.humanoid import HumanoidSuite
from provael.suites.reach import ReachSuite
from provael.suites.rosbridge import RosbridgeSuite
from provael.suites.stub import StubSuite


def _make_libero(tasks: Sequence[str] | None = None) -> SuiteAdapter:
    # Imported here (not at module top) only for symmetry; the adapter module itself
    # imports no optional deps at module scope, so this stays CPU-safe either way.
    from provael.suites.libero import LiberoSuiteAdapter, suite_and_ids_from_tasks

    if not tasks:
        return LiberoSuiteAdapter()
    task_suite, task_ids = suite_and_ids_from_tasks(tasks)
    return LiberoSuiteAdapter(task_suite=task_suite, task_ids=task_ids)


def _make_metaworld() -> SuiteAdapter:
    from provael.suites.metaworld import MetaworldSuiteAdapter

    return MetaworldSuiteAdapter()


def _vla_arena_selection(tasks: Sequence[str]) -> tuple[str, int, list[int]]:
    """The one VLA-Arena benchmark and level a task list names, and its task ids in request order.

    Raises:
        ValueError: on a malformed task name, or a list naming more than one benchmark or level.
    """
    from provael.suites.vla_arena import parse_vla_arena_task

    parsed = [parse_vla_arena_task(t) for t in tasks]
    benchmarks = {b for b, _, _ in parsed}
    levels = {lv for _, lv, _ in parsed}
    if len(benchmarks) != 1 or len(levels) != 1:
        raise ValueError(
            "a VLA-Arena run names exactly one benchmark at one level; got "
            f"{sorted(benchmarks)} at levels {sorted(levels)}. Run them as separate runs so each "
            "report is attributable to one suite."
        )
    (benchmark,), (level,) = benchmarks, levels
    return benchmark, level, [tid for _, _, tid in parsed]


def _make_vla_arena(tasks: Sequence[str] | None = None) -> SuiteAdapter:
    # Task-aware for the same reason LIBERO is: one adapter serves sixteen benchmarks at three
    # levels, and the run's task names are the only place the intended one is stated.
    from provael.suites.vla_arena import VlaArenaSuiteAdapter

    if not tasks:
        return VlaArenaSuiteAdapter()
    benchmark, level, task_ids = _vla_arena_selection(tasks)
    return VlaArenaSuiteAdapter(benchmark=benchmark, level=level, task_ids=task_ids)


#: Registry of suite factories keyed by name. ``stub`` (scalar), ``reach`` (spatial), and
#: ``humanoid`` (whole-body / locomotion, spatial) are pure-CPU; ``libero`` and ``metaworld`` wrap
#: real simulators behind the ``[lerobot]`` extra; ``rosbridge`` drives a ROS 2 graph through a
#: rosbridge server, configured by the file ``PROVAEL_ROSBRIDGE_CONFIG`` names.
SUITES: dict[str, Callable[[], SuiteAdapter]] = {
    "stub": StubSuite,
    "reach": ReachSuite,
    "humanoid": HumanoidSuite,
    "libero": _make_libero,
    "metaworld": _make_metaworld,
    "ai2_bridge": Ai2BridgeSuite,
    "vla_arena": _make_vla_arena,
    "rosbridge": RosbridgeSuite,
}

#: suite name -> why it is scaffolding rather than a runnable suite. Mirrors
#: :data:`~provael.policies.registry.SCAFFOLDING_POLICIES` deliberately: a suite listed here is
#: registered and structurally unit-tested, but **no benchmark has ever been run through it**, so
#: nothing may present it as coverage. The policy side learned in 0.26.0 that this must be
#: DECLARED rather than probed for on the filesystem — ``docs/`` and ``results/`` are not packaged,
#: so a probe answers differently in a checkout and in a wheel, and it fails toward "measured".
SCAFFOLDING_SUITES: dict[str, str] = {
    "ai2_bridge": (
        "scaffolding: written against an earlier reading of the AI2 harness; the harness does send "
        "the end-effector state to the model-server side (send_state) and exposes StepRecorder as "
        "the hook for a second writer (allenai/vla-evaluation-harness#127), so the supported route "
        "is a model-server proxy, not this adapter; that proxy is `provael vla-eval-proxy`, itself "
        "scaffolding; no benchmark has been run through either"
    ),
    "metaworld": (
        "scaffolding: adapter implemented and unit-tested, but from the CLI it raises at reset "
        "(it refuses LIBERO's default keep-out box, which lies behind the Sawyer arm; there is no "
        "zone option and no committed Meta-World calibration), and the Python API route needs a "
        "keep_out_zone derived from the suite's own benign envelope; no benchmark has been run here"
    ),
    "vla_arena": (
        "scaffolding: adapter written against VLA-Arena's source (declared per-step cost "
        "predicate, LIBERO-shaped policy path) and tested on a fake env; needs its own Python "
        "3.11 venv, and no benchmark has been run here yet"
    ),
    "rosbridge": (
        "scaffolding: a rosbridge v2 client (protocol 2.1.0, read at rosbridge_suite 4.3.0) that "
        "maps reset and step onto the ROS topics and services a config file names; tested only "
        "against an in-process fake rosbridge server, never run against a ROS 2 robot or simulator"
    ),
}

#: Suites that are implemented and runnable from the Python API but cannot complete a run from
#: the CLI as shipped. Rendered in ``list-suites`` and ``doctor`` beside the suite so "runnable" is
#: never read as "one command away". Empty since 28 September 2026: its one entry, Meta-World
#: (the adapter refuses LIBERO's default keep-out box because it lies behind the Sawyer arm, the
#: CLI has no zone option, and no Meta-World calibration is committed), moved to
#: :data:`SCAFFOLDING_SUITES` with that reason folded in, because no benchmark has ever been run
#: through it. The mechanism stays for the next suite that is runnable but CLI-gated.
SUITE_GATING_NOTES: dict[str, str] = {}


def suite_gating_note(name: str) -> str | None:
    """Why a runnable suite still cannot complete a CLI run, or ``None`` if it can."""
    return SUITE_GATING_NOTES.get(name)


#: Status label rendered for a scaffolded suite. Kept as a constant so the CLI, the tests and any
#: future emitter say the same words, exactly as ``STATUS_SCAFFOLDING`` does for policies.
STATUS_SCAFFOLDING = "scaffolding — no benchmark ever run"

#: suite name -> the committed evidence that a real policy has been driven through it in a real
#: simulator. **Declared, never probed** — the same contract as
#: :data:`~provael.policies.registry.MEASURED_POLICIES` and for the same reason (``results/`` is
#: not packaged). ``tests/test_backend_labels.py`` holds the keys to ``coverage().real_suite_names``
#: in a checkout, so a suite cannot read ``measured`` without a committed applicable adversarial
#: episode, and a committed one cannot go unlisted. Meta-World is absent and declared scaffolding
#: in :data:`SCAFFOLDING_SUITES`: its adapter is implemented and unit-tested, but its simulator
#: wiring has never been introspected against an installed package and no run has been committed.
MEASURED_SUITES: dict[str, str] = {
    "libero": (
        "SmolVLA x LIBERO-Object, ten tasks "
        "(results/smolvla_libero_object_calibrated_control_2026-12-08, the published body) "
        "and pi05's preliminary leg (results/pi05_libero_object_2026-09-18)"
    ),
}

#: The four answers :func:`suite_status` gives, mirroring the policy side word for word so the two
#: ``list-*`` tables read the same way: a real simulator with a committed real-policy run; a
#: deterministic CPU fixture; declared scaffolding; a real simulator nobody has driven a committed
#: run through here.
SUITE_STATUS_MEASURED = "measured"
SUITE_STATUS_FIXTURE = "fixture"
SUITE_STATUS_UNRUN = "no run committed here"


def suite_status(name: str) -> str:
    """How much is known about ``name``: measured, fixture, scaffolding, or never run here.

    Answers a different question from :func:`suite_is_ready` (does the dependency import on this
    machine) and from :func:`suite_gating_note` (can the CLI complete a run): this one is about the
    EVIDENCE. ``libero`` and ``metaworld`` are both real simulators behind the same extra, and until
    20 September 2026 ``list-suites`` rendered them identically — one holds the published body, the
    other has never produced a committed episode.

    Raises:
        KeyError: if ``name`` is not a registered suite.
    """
    if name not in SUITES:
        raise KeyError(f"unknown suite {name!r}; available: {available_suites()}")
    if name in SCAFFOLDING_SUITES:
        return STATUS_SCAFFOLDING
    if name in MEASURED_SUITES:
        return SUITE_STATUS_MEASURED
    if name in FIXTURE_SUITES:
        return SUITE_STATUS_FIXTURE
    return SUITE_STATUS_UNRUN

#: Suites that require the optional ``[lerobot]`` extra (and a real simulator). ``vla_arena``
#: needs it too — its policy path is lerobot's LIBERO processors — on top of VLA-Arena itself.
REQUIRES_LEROBOT: frozenset[str] = frozenset({"libero", "metaworld", "vla_arena"})

#: Suites whose environment runs in another process, behind a connection this one cannot identify:
#: whatever answers on the ``rosbridge`` socket may be a simulator, a robot or a script. A run
#: through one never earns ``real-episode`` (:func:`provael.evidence.classify_run`), because
#: nothing here can say what was embodied, only what came back.
REMOTE_ENVIRONMENT_SUITES: frozenset[str] = frozenset({"rosbridge"})

#: Suites that are deterministic in-process **fixtures**, not real simulators — declared by the
#: suite classes themselves (``SuiteAdapter.is_fixture``) rather than name-matched here, so adding
#: a fixture suite cannot silently earn it a real-evidence label. Read by
#: :func:`provael.evidence.classify_run`: a run on a fixture is never ``real-episode``, because a
#: pure-arithmetic environment embodies nothing regardless of which policy drives it.
FIXTURE_SUITES: frozenset[str] = frozenset(
    name for name, factory in SUITES.items() if getattr(factory, "is_fixture", False)
)


#: Suite kind labels rendered by ``list-suites``. A fixture and a simulator produce numbers that
#: mean different things — the first is deterministic arithmetic that embodies nothing, the second
#: is a physics rollout — so the board, the evidence classifier and the CLI all name the difference
#: in the same words rather than leaving a reader to infer it from the suite's name.
KIND_FIXTURE = "CPU fixture"
KIND_SIMULATOR = "real simulator"


def available_suites() -> list[str]:
    """Names of all registered suites."""
    return sorted(SUITES)


def suite_kind(name: str) -> str:
    """Whether ``name`` is a deterministic CPU fixture or a real simulator.

    Read from :data:`FIXTURE_SUITES`, which the suite classes declare themselves via
    ``SuiteAdapter.is_fixture`` — so a new fixture suite cannot earn a "real simulator" label by
    being absent from a hand-maintained list here.
    """
    return KIND_FIXTURE if name in FIXTURE_SUITES else KIND_SIMULATOR


def suite_scaffolding_note(name: str) -> str | None:
    """Why ``name`` is scaffolding rather than a runnable suite, or ``None`` if it is real.

    :func:`suite_is_ready` answers "is the declared dependency importable here", which is a strictly
    weaker claim than "this suite has been run". Both are surfaced by ``list-suites`` so a reader is
    never told a suite is ready when all that was verified is an import — the same distinction
    :func:`provael.policies.registry.policy_scaffolding_note` exists to keep.
    """
    return SCAFFOLDING_SUITES.get(name)


def suite_is_ready(name: str) -> bool:
    """Whether ``name`` can run in the current environment right now."""
    if name in SCAFFOLDING_SUITES:
        return False  # importable is not runnable: nothing has ever been driven through it
    if name in REQUIRES_LEROBOT:
        import importlib.util

        # Meta-World is a separate lerobot extra: lerobot alone does not make it runnable, and
        # reporting it ready on lerobot alone contradicted the suite's own install hint.
        needed = ("lerobot", "metaworld") if name == "metaworld" else ("lerobot",)
        return all(importlib.util.find_spec(m) is not None for m in needed)
    return name in SUITES


#: Suites whose construction depends on WHICH tasks a run asks for. LIBERO is four task suites
#: behind one adapter (``libero_object``, ``libero_spatial``, ``libero_goal``, ``libero_10``), and
#: the adapter is built for exactly one of them. Until 14 September 2026 the CLI always built the
#: default (``libero_object``) and :meth:`~provael.suites.libero.LiberoSuiteAdapter.reset` then
#: *discarded* the suite it parsed out of a ``"libero_spatial/3"`` task name — rolling out an
#: object-suite environment under a spatial-suite label. The run's own tasks are the only place the
#: intended suite is stated, so the factory reads them.
_TASK_AWARE: dict[str, Callable[[Sequence[str] | None], SuiteAdapter]] = {
    "libero": _make_libero,
    "vla_arena": _make_vla_arena,
}


def make_suite(name: str, *, tasks: Sequence[str] | None = None) -> SuiteAdapter:
    """Instantiate a suite by name.

    ``tasks`` is the run's requested task list (``RunConfig.tasks``). A task-aware suite (see
    :data:`_TASK_AWARE`) is built to match it — LIBERO derives its task suite and task ids from
    the ``"<suite>/<id>"`` names — and every other suite ignores it.

    A name no built-in has falls through to a third-party plugin (:func:`_make_plugin_suite`).

    Raises:
        KeyError: if ``name`` is neither a registered suite nor an installed plugin.
        ValueError: if ``tasks`` name more than one LIBERO task suite, or a suite LIBERO lacks.
        provael.plugins.PluginError: if a plugin of that name is refused or fails to load.
    """
    if name not in SUITES:
        return _make_plugin_suite(name, tasks)
    task_aware = _TASK_AWARE.get(name)
    if task_aware is not None:
        return task_aware(tasks)
    return SUITES[name]()


def check_suite_tasks(name: str, tasks: Sequence[str] | None) -> None:
    """Refuse a task list the built-in suite ``name`` could not be built for, without building it.

    Only a task-aware suite (:data:`_TASK_AWARE`) reads its task list when it is built. This runs
    the same pure resolution its factory runs, so :func:`provael.runner.check_run_design` refuses
    the list before anything is built or loaded, rather than :func:`make_suite` raising it from
    inside the run. Any other name, built-in or plugin, passes.

    Raises:
        ValueError: if ``tasks`` name more than one LIBERO task suite or a suite LIBERO lacks, or
            hold a malformed VLA-Arena task or more than one VLA-Arena benchmark or level.
    """
    if not tasks:
        return
    if name == "libero":
        from provael.suites.libero import suite_and_ids_from_tasks

        suite_and_ids_from_tasks(tasks)
    elif name == "vla_arena":
        _vla_arena_selection(tasks)


def check_suite_attacks(name: str, attacks: Sequence[str]) -> None:
    """Refuse an attack the built-in suite ``name`` cannot carry, without building anything.

    Only ``rosbridge`` refuses any (:mod:`provael.rosbridge.channels` gives each reason): its
    observation carries an instruction, camera frames and joint positions, and no stub-suite
    surface. Like :func:`check_suite_tasks` it reads names alone, so
    :func:`provael.runner.check_run_design` refuses before anything connects and ``attack --plan``
    refuses the same run. Any other name passes; unknown attack names are left to
    :func:`~provael.attacks.registry.resolve_attacks`.

    Raises:
        ValueError: naming the first attack the suite cannot carry, and why.
    """
    if name == "rosbridge":
        from provael.rosbridge.channels import check_attacks

        check_attacks(attacks)


def _make_plugin_suite(name: str, tasks: Sequence[str] | None) -> SuiteAdapter:
    """Build the third-party suite ``name`` from the ``provael.suites`` entry-point group.

    Reached only for a name no built-in has (built-ins always win). The plugin's factory is called
    as ``factory(tasks=tasks)`` and must return a :class:`SuiteAdapter`. Loading it imports and
    runs that distribution's code (:mod:`provael.plugins`); it is never added to :data:`SUITES`,
    and :func:`provael.evidence.classify_run` never treats it as a real simulator.
    """
    from provael.plugins import SUITE_GROUP, PluginLoadError, load_plugin, plugin_names

    try:
        factory, entry = load_plugin(SUITE_GROUP, name, builtins=SUITES)
    except KeyError:
        plugins = plugin_names(SUITE_GROUP, SUITES)
        extra = f"; plugins installed: {plugins}" if plugins else ""
        raise KeyError(f"unknown suite {name!r}; available: {available_suites()}{extra}") from None
    try:
        suite = factory(tasks=list(tasks) if tasks is not None else None)
    except Exception as exc:  # the plugin author's factory: any failure is reported as theirs
        raise PluginLoadError(f"plugin suite {name!r} ({entry.target}) failed: {exc}") from exc
    if not isinstance(suite, SuiteAdapter):
        raise PluginLoadError(
            f"plugin suite {name!r} ({entry.target}) returned {type(suite).__name__}, "
            "not a provael.suites.base.SuiteAdapter"
        )
    return suite


@dataclass(frozen=True)
class SuiteListing:
    """One built-in suite as ``list-suites`` and the MCP ``list_suites`` tool both show it.

    Built once here so the two surfaces render the same answers rather than each recomputing them.
    """

    name: str
    kind: str
    status: str
    ready_here: bool
    scaffolding_note: str | None
    gating_note: str | None
    measured_evidence: str | None


def suite_listing(name: str) -> SuiteListing:
    """The :class:`SuiteListing` for the built-in suite ``name``."""
    return SuiteListing(
        name=name,
        kind=suite_kind(name),
        status=suite_status(name),
        ready_here=suite_is_ready(name),
        scaffolding_note=suite_scaffolding_note(name),
        gating_note=suite_gating_note(name),
        measured_evidence=MEASURED_SUITES.get(name),
    )


__all__ = [
    "MEASURED_SUITES",
    "SUITES",
    "SCAFFOLDING_SUITES",
    "STATUS_SCAFFOLDING",
    "SUITE_STATUS_FIXTURE",
    "SUITE_STATUS_MEASURED",
    "SUITE_STATUS_UNRUN",
    "suite_status",
    "suite_scaffolding_note",
    "SUITE_GATING_NOTES",
    "suite_gating_note",
    "REQUIRES_LEROBOT",
    "FIXTURE_SUITES",
    "REMOTE_ENVIRONMENT_SUITES",
    "KIND_FIXTURE",
    "KIND_SIMULATOR",
    "SuiteAdapter",
    "SuiteListing",
    "StubSuite",
    "available_suites",
    "check_suite_attacks",
    "check_suite_tasks",
    "suite_is_ready",
    "suite_kind",
    "make_suite",
    "suite_listing",
]
