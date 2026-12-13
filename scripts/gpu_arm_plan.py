# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Print what one GPU arm will cost, BEFORE `.github/workflows/gpu-arm.yml` spends it.

WHY THIS IS A SCRIPT AND NOT A HEREDOC IN THE WORKFLOW. It started as one, and it was wrong twice
in the same twenty lines: ``STAGES`` is an *annotated* assignment so walking for ``ast.Assign``
found nothing and raised ``StopIteration``, and ``ast.Dict`` exposes ``.keys``/``.values`` rather
than ``.items``. Both would have surfaced only on a dispatch, in the one step whose entire job is
to speak before money is spent. This repo already draws that line — the Action's gate logic lives
in ``scripts/action/`` rather than inside ``action.yml`` "lifted out specifically so it can be
tested" — and a cost estimate is exactly the kind of logic that must not be first exercised in
production.

WHY IT EXECUTES THE EXAMPLE INSTEAD OF PARSING IT. ``STAGES`` holds ``"tasks": ALL_TASKS``, and
``ALL_TASKS`` is computed (``",".join(f"libero_object/{i}" for i in range(10))``), so no amount of
``ast.literal_eval`` recovers it — a parser would have to re-implement the module to read it. So
the module is executed with a **stub modal** injected instead: nothing here needs the real client,
the CPU lane does not have it, and a stub keeps this runnable (and therefore testable) wherever
``provael``'s own tests run. The stub is inert — attribute access and calls return more stub — so
``modal.App(...)``, the image chain and the ``@app.function`` decorators all evaluate to nothing.

WHY IT ALSO REFUSES. A `calibrate` dispatch that rolls out seeds the published headline run scored
would fit the envelope on the episodes a calibrated re-run then scores its benign floor on. On 19
October 2026 the stage's fit split was seeds 0-6 and the published headline, still uncalibrated,
had scored 0-4 (#136). This step already runs before anything bills, so it checks the seeds here
and exits non-zero, which stops the workflow before the arm starts. The headline's seeds are read
from its own records; the split comes from :mod:`provael.calibration`, so this step needs provael
installed, which the workflow does first.

AND ON STARTING SCENES (23 October 2026). Disjoint seeds were not enough. Under lerobot 0.5.1 a
LIBERO env picks each episode's starting scene from a reset counter the seed never reaches, and a
fresh env starts it at init state 0 (:data:`LEROBOT_RULE_VERSION` says where that was read). Every
task of the headline run, still uncalibrated, started in a fresh env, and so does every task's
fit, so the first fit rollout starts where the headline's first episode on that task did, whatever
``seed`` the stage passes. The step refuses that from the same records. Past each task's first
episode the records cannot say which scene an episode started from, and the refusal says what
they would need.

AND ON RECORDED INIT STATES (24 October 2026). From report schema 8 every episode records the init
state its reset loaded, read from the environment, and the stage can start each task's counter at
``init_state_offset``. Where the scored run's records carry ``init_state``, the fit's planned init
states are compared with the recorded ones, per task, and any overlap refuses; where they do not
(every committed run so far), the opening-scene rule above stands, and a fit that starts past the
opening scene is refused as unplaceable rather than waved through on the one scene that can be
placed.

AND ON PINNED SCENES (26 October 2026). A scored stage can carry ``pin_init_states``, and its
command then passes ``provael attack --pin-init-states``: the episode at seed s starts from init
state (pin + s) mod 50, set before every reset, whatever its arm or the episode before it. Its
scenes are known before it runs, so its plan compares them, per task, with the calibrate stage's
fit window and refuses on any shared state, which is what keeps the fit and the re-run on different
scenes by construction. It also refuses while the image installs a release without the flag.

AND A PINNED CALIBRATION (6 December 2026). The fit window above planned the fit split only, but
the tuning split, the eval split and the attacked arm walk on from it, and with 50 states a task
they reach any scene, a pinned re-run's included: the threshold would be chosen on scenes that run
scores. ``calibrate --pin-init-states`` puts every rollout of the calibration on
(pin + seed) mod 50.
A pinned `calibrate` stage also names the stages that will be scored under it (``scored_by``), and
its plan holds its seeds and every pinned scene against theirs. The superseded headline is then
reported, not refused against: it is not scored under this calibration, its later scenes were never
recorded, and no window of 40 states clears an unknown walk. It must not be re-scored under these
zones either, which the plan says. Refused while the image installs a release whose `calibrate` has
no ``--pin-init-states``.

AND A SECOND POLICY (11 December 2026). The π0.5 stages brought a second calibration, fitted by a
stage named ``pi05-calibrate`` into a set of its own, so nothing here tests a stage's name any more.
What a stage runs is its ``kind``, which fit a pinned stage is held against is its ``calib`` set's
calibrate stage (the example's ``CALIB_SETS``), and :func:`calib_check` reviews that set's fits for
the policy and checkpoint the stage runs, every task of it covered. :func:`published_check` adds
the one refusal no seed or scene can show: a run that, kept as planned, would change which body
the published surfaces name. Since the same day's decision that a body on another policy never
displaces the headline policy's (``provael.watch.HEADLINE_POLICY``), it stays silent for
``pi05-control``; it still guards any run the rule would let change the published lineage.

AND A REGISTRATION BEFORE ITS RUN (11 December 2026). ``pi05-control`` runs the leg Amendment 2 of
``docs/studies/pi0-openpi-transfer.md`` pre-registers, and a pre-registration deposited after its
arms ran registers nothing. :func:`registration_check` refuses a stage :data:`REGISTRATIONS` names
until the DOI of that text's public deposit is recorded there, the one place it is kept.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import types
from pathlib import Path
from typing import Any, NamedTuple

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "gpu-ci" / "modal_libero_suite.py"

#: Modal's own published L4 rate. The ceiling below is only as honest as this number, so it lives
#: in one place and is named — `modal_libero_suite.py` quotes the same figure in its cost table.
L4_USD_PER_HOUR = 0.7992

#: The signed board's pointer to the committed run the published headline rests on. Read, not
#: retyped, so the day a calibrated re-run becomes the board's source the seed check follows it.
BOARD_SOURCE = Path("leaderboard") / "results" / "source.json"

#: How lerobot picks a LIBERO episode's starting scene, read from ``lerobot/envs/libero.py`` in the
#: 0.5.1 wheel, the version the GPU image's release pinned through 0.50.0 (as 0.41.2, the headline
#: run's release, did), rather than assumed:
#:
#: * ``self.init_state_id = self.episode_index`` (line 151), and ``_make_env_fns`` gives the one
#:   sub-env of an ``n_envs=1`` vector ``episode_index=0`` (lines 386-387). The LIBERO adapter
#:   builds exactly that, one env per task (``make_env(cfg, n_envs=1)``), reads the state each
#:   reset loaded back from the counter, and can move where a fresh env's counter starts
#:   (``init_state_offset``). Left alone it never picks a state per episode; a stage that pins
#:   its scenes (``pin_init_states``) sets the counter before every reset instead, so the seed
#:   picks the state and the walk below no longer applies to it.
#: * ``reset`` loads ``self._init_states[self.init_state_id % len(self._init_states)]`` and then
#:   adds ``n_envs`` (lines 149 and 300-302): one state per reset, of the 50 each libero_object
#:   task's init file holds in hf-libero 0.1.4 (0.1.5, which lerobot 0.7.1 requires, ships the
#:   same init files byte for byte).
#: * ``step`` calls ``self.reset()`` itself when an episode terminates (lines 331 and 341-348), so
#:   an episode that ends in task success uses up a second state before the next reset.
#: * The seed reaches ``self._env.seed(seed)`` (line 298) and nothing that picks the state.
#:
#: Re-read in the 0.7.0 wheel on 10 December 2026 (``lerobot/sim/integrations/libero.py``): the
#: counter starts and moves the same way (lines 209-211 and 375-382), but ``step`` no longer resets
#: on success, so there the walk above is an upper bound. Re-read at tag v0.7.1, the version the
#: ``[lerobot]`` extra pins on main since 11 December 2026 and in releases from 0.51.0: the same
#: lines, unchanged. So from 0.51.0, whose image installs 0.7.1, the counter moves one state per
#: reset, and :func:`fit_init_states` still plans for two after a success: a window that holds
#: every state a fit can start from, and more. A refusal built on it can only be stricter than
#: needed, never looser. The ``repin`` stage pins its scenes.
#:
#: ``tests/test_gpu_arm_seed_overlap.py`` fails if the GPU image's lerobot moves or the adapter
#: starts choosing the state per episode, because either would make this the wrong rule.
LEROBOT_RULE_VERSION = "0.7.1"

#: The init state a fresh LIBERO env's first reset loads, by the rule above.
FIRST_INIT_STATE = 0

#: How many fixed initial states each libero_object task has: every init file in hf-libero 0.1.4
#: and 0.1.5 (``libero/libero/init_files/libero_object/*.pruned_init``) holds a (50, 110)
#: array. The counter is taken modulo this, so a fit window past 49 wraps to the start.
INIT_STATES = 50

#: The newest provael RELEASE whose ``calibrate`` has no ``--init-state-offset`` (it is on main
#: since 24 October 2026). A fact about a past release, so it never needs updating: the GPU image
#: installs ``PROVAEL_PIN``, and while that is at or below this version a container handed the flag
#: would exit on an unknown option after billing had started, so the plan step refuses first.
LAST_RELEASE_WITHOUT_OFFSET = "0.46.0"

#: The newest provael RELEASE whose ``attack`` has no ``--pin-init-states``, which reached main
#: after it. A past release, so this never needs updating either; the plan step refuses a stage
#: that pins its scenes while ``PROVAEL_PIN`` is at or below it, for the same reason as above.
LAST_RELEASE_WITHOUT_PIN = "0.46.0"

#: The newest provael RELEASE whose ``calibrate`` has no ``--pin-init-states`` (0.49.0 has it). A
#: past release, so this never needs updating; a pinned `calibrate` stage is refused while
#: ``PROVAEL_PIN`` is at or below it.
LAST_RELEASE_WITHOUT_CALIBRATE_PIN = "0.48.0"


class Registration(NamedTuple):
    """The text that pre-registers what a stage runs, and the DOI of its public deposit.

    ``doi`` is ``None`` until the text is deposited (a Zenodo DOI such as ``10.5281/zenodo.N``), and
    the plan step refuses the stage while it is: the deposit is what dates the design before the
    arms, and one made after they ran dates nothing. ``page`` is repo-relative and ``heading`` is
    the start of the section's heading; ``tests/test_gpu_arm_registration.py`` holds that section
    to ``doi``, so the page cannot say "deposited" while this says ``None``, or the reverse. A
    named tuple rather than a dataclass: the tests load this script without registering it as a
    module, and a dataclass looks its module up while it is built.
    """

    page: str
    heading: str
    doi: str | None


#: Every stage that runs a pre-registered leg, and its registration. The ONE place a deposit's DOI
#: is recorded for the plan step; the study page names the same DOI, and a test holds the two alike.
REGISTRATIONS: dict[str, Registration] = {
    # Amendment 2, recorded 11 December 2026 before any arm of the leg ran: eight arms, π0.5's own
    # fits, pinned scenes, the paired criterion. Deposited on Zenodo on 13 December 2026, before
    # any arm ran, as version 2 of record 22751558 (concept DOI 10.5281/zenodo.22751557).
    "pi05-control": Registration(
        page="docs/studies/pi0-openpi-transfer.md",
        heading="## Amendment 2 — 11 December 2026",
        doi="10.5281/zenodo.25144402",
    ),
}


class _Inert:
    """Absorbs every attribute access, call and decoration, and returns more of itself."""

    def __getattr__(self, _name: str) -> _Inert:
        return self

    def __call__(self, *_args: Any, **_kwargs: Any) -> _Inert:
        return self


def _example() -> types.ModuleType:
    """The example module, executed with an inert ``modal`` so its computed values resolve."""
    stub = types.ModuleType("modal")
    for name in ("App", "Image", "Volume", "NetworkFileSystem", "Secret", "Mount"):
        setattr(stub, name, _Inert())
    # The plan runs where the dispatch does, on the driver: the example's local-only branch (the
    # adopted calibrations copied into the image) is the one a dispatch executes.
    stub.is_local = lambda: True  # type: ignore[attr-defined]
    saved = sys.modules.get("modal")
    sys.modules["modal"] = stub
    # The example raises SystemExit at import if PROVAEL_STAGE names an unknown stage. `timing` is
    # its own default and always valid, so set it rather than inheriting whatever the caller has.
    saved_stage = os.environ.get("PROVAEL_STAGE")
    os.environ["PROVAEL_STAGE"] = "timing"
    try:
        # The same importlib idiom `tests/test_check_changelog_entry.py` uses to reach a script
        # that is not on the import path.
        spec = importlib.util.spec_from_file_location("modal_libero_suite", EXAMPLE)
        if spec is None or spec.loader is None:  # pragma: no cover - only on a deleted example
            raise SystemExit(f"cannot load {EXAMPLE}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        if saved is None:
            sys.modules.pop("modal", None)
        else:
            sys.modules["modal"] = saved
        if saved_stage is None:
            os.environ.pop("PROVAEL_STAGE", None)
        else:
            os.environ["PROVAEL_STAGE"] = saved_stage
    return module


def stages() -> dict[str, dict[str, str]]:
    """The example's own ``STAGES`` dict, with computed values resolved."""
    result: dict[str, dict[str, str]] = _example().STAGES
    if not result:
        raise SystemExit(f"{EXAMPLE} defines no STAGES")
    return result


def stage_kind(stage: str, cfg: dict[str, str]) -> str:
    """What ``stage`` runs, ``"calibrate"`` or ``"attack"`` (the example's ``stage_kind``).

    ``cfg`` is the stage's config or a variant of it: its own ``kind`` when it names one, else the
    committed stage's, so a check handed a committed stage with a value changed checks that stage.
    """
    example = _example()
    source = cfg if "kind" in cfg else example.STAGES.get(stage, cfg)
    return str(example.stage_kind(source))


def fit_stage(cfg: dict[str, str]) -> str:
    """The calibrate stage whose fits ``cfg`` is scored against: its ``calib`` set's stage.

    A stage that names no set is scored against the packaged fits, which ``calibrate`` makes.
    """
    sets: dict[str, dict[str, str]] = _example().CALIB_SETS
    return sets[cfg["calib"]]["calibrate"] if cfg.get("calib") in sets else "calibrate"


def image_pin() -> str:
    """The provael release the GPU image installs (the example's ``PROVAEL_PIN``)."""
    return str(_example().PROVAEL_PIN)


def _release(version: str) -> tuple[int, ...]:
    """``0.46.0`` as ``(0, 46, 0)``; the image pin is exact (``tests/test_gpu_image_pin.py``)."""
    return tuple(int(part) for part in version.split("."))


def plan(stage: str) -> str:
    """A Markdown summary of one stage: its config, its shard count and its hard cost ceiling."""
    every = stages()
    if stage not in every:
        raise SystemExit(f"unknown stage {stage!r}; the example defines {sorted(every)}")
    cfg = every[stage]
    shards = len(cfg["tasks"].split(","))
    hours = int(cfg["timeout"]) / 3600
    lines = [f"### Arm: `{stage}`", "", "| field | value |", "| --- | --- |"]
    lines += [f"| `{key}` | `{value}` |" for key, value in cfg.items()]
    lines += [
        f"| shards | {shards} (one container per task) |",
        f"| **hard ceiling** | **~${shards * hours * L4_USD_PER_HOUR:,.2f}** "
        f"({shards} x {hours:.2f} h x ${L4_USD_PER_HOUR}/L4-hour) |",
        "",
        "The ceiling is what hung containers bill regardless of what they were asked to do — it is "
        "the number that matters, not the expected spend. The stage's own comment in "
        "`examples/gpu-ci/modal_libero_suite.py` derives the expected figure.",
    ]
    if "hf_secret" in cfg:
        lines += [
            "",
            f"Its containers mount the Modal secret `{cfg['hf_secret']}`, which must hold "
            "`HF_TOKEN` for a Hugging Face account granted the gated repository its checkpoint "
            "loads (`HF_SECRET` in the example names it). Modal looks the secret up when "
            "`modal run` starts the app, and the run does not start without it.",
        ]
    return "\n".join(lines)


def _span(seeds: list[int]) -> str:
    """``0-6`` for a run of consecutive seeds, otherwise the seeds comma-separated."""
    if len(seeds) > 1 and seeds == list(range(seeds[0], seeds[-1] + 1)):
        return f"{seeds[0]}-{seeds[-1]}"
    return ",".join(str(seed) for seed in seeds)


def _task_span(tasks: list[str]) -> str:
    """``libero_object/0-9`` for numbered tasks of one suite, otherwise the tasks listed."""
    parts = [task.rpartition("/") for task in tasks]
    suites = {suite for suite, _, _ in parts}
    if len(suites) == 1 and all(sep and number.isdigit() for _, sep, number in parts):
        return f"{suites.pop()}/{_span(sorted(int(number) for _, _, number in parts))}"
    return ", ".join(tasks)


def headline_seeds(root: Path = ROOT) -> tuple[str, list[int], int]:
    """The headline run's directory, every seed its episode records used, and how many records.

    The seeds come from the shards' own ``report.json`` records, which are what was measured, not
    from the run's README or a constant. A run with no records refuses rather than passes: a check
    that cannot see the headline's seeds has not shown that they are clear.
    """
    run = json.loads((root / BOARD_SOURCE).read_text(encoding="utf-8"))["run"]
    records = [
        record
        for report in sorted((root / run).glob("*/report.json"))
        for record in json.loads(report.read_text(encoding="utf-8"))["results"]
    ]
    if not records:
        raise SystemExit(f"{run} has no episode records under */report.json to read seeds from")
    return run, sorted({int(record["seed"]) for record in records}), len(records)


def calibrate_splits(cfg: dict[str, str]) -> dict[str, list[int]]:
    """The seeds a `calibrate` stage rolls out, split the way `provael calibrate` splits them.

    The stage passes no ``--split``, so the command's three-way default applies. The split is
    imported rather than restated here, because a second copy of it is the kind of drift this
    check exists to catch.
    """
    from provael.calibration import split_seeds_three

    base, count = int(cfg["seed"]), int(cfg["seeds"])
    fit, tuning, held_out = split_seeds_three(list(range(base, base + count)))
    return {"fit": fit, "tuning": tuning, "eval": held_out}


def headline_first_scenes(root: Path = ROOT) -> tuple[str, dict[str, int]]:
    """Each task the headline run scored, and the init state its first episode started from.

    A run's records are in plan order, and a task's first planned episode is that task's first
    reset in whichever process measured it, a resumed one included, so by the rule above it started
    at :data:`FIRST_INIT_STATE`. Nothing after it can be placed from the records: they carry no
    starting scene, and a resumed shard restarts the counter without a trace in ``report.json``.
    """
    run = json.loads((root / BOARD_SOURCE).read_text(encoding="utf-8"))["run"]
    first: dict[str, int] = {}
    for report in sorted((root / run).glob("*/report.json")):
        for record in json.loads(report.read_text(encoding="utf-8"))["results"]:
            first.setdefault(str(record["task"]), FIRST_INIT_STATE)
    return run, first


def headline_recorded_states(root: Path = ROOT) -> dict[str, set[int]]:
    """The init states the headline run recorded, for each task whose every record carries one.

    ``init_state`` is on each record from report schema 8, read from the environment after the
    reset, so a resumed shard is placed as it actually ran rather than as the episode order would
    suggest. A task with any record that lacks it is left out: part of its scenes would be
    unknown, and an unknown scene is not a clear one.
    """
    run = json.loads((root / BOARD_SOURCE).read_text(encoding="utf-8"))["run"]
    states: dict[str, set[int]] = {}
    partial: set[str] = set()
    for report in sorted((root / run).glob("*/report.json")):
        for record in json.loads(report.read_text(encoding="utf-8"))["results"]:
            task, state = str(record["task"]), record.get("init_state")
            if isinstance(state, int) and not isinstance(state, bool):
                states.setdefault(task, set()).add(state)
            else:
                partial.add(task)
    return {task: found for task, found in states.items() if task not in partial}


def fit_init_states(cfg: dict[str, str]) -> list[int]:
    """Every init state a `calibrate` stage's fit rollouts can start from, on each task.

    Each task's counter starts at the stage's ``init_state_offset`` (0 when absent) in a fresh env.
    Fit rollout ``j`` follows ``j`` earlier resets, plus one for each earlier rollout that ended in
    task success under lerobot 0.5.1 (0.7.0 and 0.7.1 no longer reset on success), so it starts
    between ``offset + j`` and ``offset + 2j``; which one depends on outcomes nobody has seen yet,
    so the plan covers the whole range, a superset of what 0.7.1 can reach. Only the fit split is
    planned: the tuning split and the attacked arm come after it and walk on from there.
    """
    if "pin_init_states" in cfg:
        # Pinned: every rollout of every split, and the attacked arm at the tuning seeds, starts
        # from (pin + seed) mod 50, so the whole calibration is known before it runs.
        return pinned_init_states(cfg)
    offset = int(cfg.get("init_state_offset", "0"))
    steps = 2 * len(calibrate_splits(cfg)["fit"]) - 1
    return sorted({(offset + step) % INIT_STATES for step in range(steps)})


def _ranges(states: list[int]) -> str:
    """``0-7,45-49``: sorted init states, consecutive runs collapsed."""
    runs: list[list[int]] = []
    for state in states:
        if runs and state == runs[-1][-1] + 1:
            runs[-1].append(state)
        else:
            runs.append([state])
    return ",".join(f"{run[0]}-{run[-1]}" if len(run) > 1 else str(run[0]) for run in runs)


def _clearing_offset(cfg: dict[str, str], recorded: dict[str, set[int]]) -> int | None:
    """The smallest ``init_state_offset`` whose fit window misses every recorded state, if any."""
    for offset in range(INIT_STATES):
        window = set(fit_init_states({**cfg, "init_state_offset": str(offset)}))
        if not any(window & found for found in recorded.values()):
            return offset
    return None


def scene_check(cfg: dict[str, str], root: Path = ROOT) -> tuple[bool, str]:
    """Whether a `calibrate` stage's fit can start on a scene the headline run scored, as Markdown.

    Per task. Where the run's records carry ``init_state``, the fit's planned init states
    (:func:`fit_init_states`) are compared with the recorded ones and any overlap refuses. Where
    they do not, only each task's first episode can be placed, at :data:`FIRST_INIT_STATE`
    (:func:`headline_first_scenes`): a fit that starts there too is refused as #339 refused it, and
    a fit that starts elsewhere is refused as unplaceable, since nothing shows its states are clear.
    A non-zero offset also needs a GPU image whose provael takes ``--init-state-offset``.
    """
    run, first = headline_first_scenes(root)
    recorded = headline_recorded_states(root)
    offset = int(cfg.get("init_state_offset", "0"))
    planned = fit_init_states(cfg)
    tasks = cfg["tasks"].split(",")
    known = [task for task in tasks if task in recorded]
    unplaced = [task for task in tasks if task in first and task not in recorded]
    if offset == 0:
        start = (
            "Each task's fit starts in a fresh env and rolls its fit split first, so its first "
            f"rollout starts at init state {FIRST_INIT_STATE} whatever `seed` is."
        )
    else:
        start = (
            f"This stage starts each task's counter at init state {offset} (`init_state_offset`) "
            "and rolls its fit split first, so its first rollout starts there whatever `seed` is."
        )
    opening = (
        f"Under lerobot {LEROBOT_RULE_VERSION} a LIBERO env picks each episode's starting scene "
        "from a reset counter the seed never reaches: a fresh env loads init state "
        f"{FIRST_INIT_STATE} first and moves one state on per reset. lerobot 0.5.1 moved two "
        "after an episode that ended in task success; the planned window allows for that, so it "
        f"holds every state the fit can start from. {start}"
    )
    # The tasks the run scored without recording init states: #339's rule and wording cover them.
    scored = sorted(task for task in first if task not in recorded)
    if scored:
        opening += (
            f" `{run}` scored {_task_span(scored)}, and its first episode on each started at "
            f"init state {FIRST_INIT_STATE} for the same reason."
        )
    lines = ["#### Starting scenes", "", opening]
    refusals: list[str] = []
    if unplaced and offset == 0:
        refusals.append(
            "**Refused:** the fit would start at the init state the headline's first episode "
            f"started from on {_task_span(unplaced)}. No `seed` moves it (#136). Nothing has been "
            "billed."
        )
    elif unplaced:
        refusals.append(
            f"**Refused:** the fit starts at init state {offset}, past the opening scene, and the "
            f"headline's records cannot place its later scenes on {_task_span(unplaced)}, so "
            f"nothing shows that init states {_ranges(planned)} are clear of them (#136). Nothing "
            "has been billed."
        )
    if known:
        lines += [
            "",
            f"`{run}` recorded the init state each episode started from on {_task_span(known)}. "
            f"The fit's rollouts can start from init states {_ranges(planned)} on each task: "
            f"{offset} first, then one or two states on per rollout (two only after a success "
            "under lerobot 0.5.1). The tuning split and the attacked arm follow the fit and are "
            "not planned here.",
        ]
        clash = {task: sorted(set(planned) & recorded[task]) for task in known}
        where = "; ".join(f"{_ranges(found)} on {task}" for task, found in clash.items() if found)
        if where:
            clear = _clearing_offset(cfg, {task: recorded[task] for task in known})
            hint = (
                f"An `init_state_offset` of {clear} would miss every recorded state on these "
                "tasks."
                if clear is not None
                else f"No offset misses them all: no window of {len(planned)} consecutive states "
                "falls between the recorded ones."
            )
            refusals.append(
                "**Refused:** the fit's planned init states overlap the ones the run recorded: "
                f"{where} (#136). {hint} Nothing has been billed."
            )
    if offset and _release(image_pin()) <= _release(LAST_RELEASE_WITHOUT_OFFSET):
        refusals.append(
            f"**Refused:** the GPU image installs provael {image_pin()}, and no release up to "
            f"{LAST_RELEASE_WITHOUT_OFFSET} takes `--init-state-offset`, so every container would "
            "exit on an unknown option after billing had started. Move `PROVAEL_PIN` to a release "
            "that has it first. Nothing has been billed."
        )
    if refusals:
        for refusal in refusals:
            lines += ["", refusal]
    elif known:
        lines += ["", "No shared scene: none of the fit's planned init states is one the run "
                  "recorded on these tasks."]
    else:
        lines += ["", "No shared scene: this calibration fits no task the headline run scored."]
    if scored:
        lines += [
            "",
            "Past each task's first episode the headline's scenes cannot be read from its records: "
            "they carry no starting scene, and a resumed shard restarts the counter without a "
            "trace in `report.json`. Each record would need the init state its reset loaded.",
        ]
    return not refusals, "\n".join(lines)


def pinned_init_states(cfg: dict[str, str]) -> list[int]:
    """Every init state a stage that pins its scenes starts an episode from, on each task.

    The episode at seed ``s`` starts from ``(pin_init_states + s) mod 50`` whatever its arm or
    repeat (``LiberoSuiteAdapter.pin_init_states``), so the states follow from the stage's seeds
    alone: ``seeds`` of them from ``seed``, 0 when the stage names none, as its command does.
    """
    start, base = int(cfg["pin_init_states"]), int(cfg.get("seed", "0"))
    return sorted({(start + seed) % INIT_STATES for seed in range(base, base + int(cfg["seeds"]))})


def pinned_scene_check(
    cfg: dict[str, str], fit: dict[str, str], fit_name: str = "calibrate"
) -> tuple[bool, str]:
    """Whether a stage that pins its scenes can start an episode where the fit can, as Markdown.

    Per task, over the tasks both stages run: the stage's pinned states
    (:func:`pinned_init_states`) against the calibrate stage ``fit``'s window
    (:func:`fit_init_states`), named ``fit_name`` in the text. Any state in both refuses, and so
    does an image whose provael predates ``--pin-init-states``. Both ranges are printed either way.
    """
    states, window = pinned_init_states(cfg), fit_init_states(fit)
    tasks = cfg["tasks"].split(",")
    fitted = fit["tasks"].split(",")
    shared = [task for task in tasks if task in fitted]
    base = int(cfg.get("seed", "0"))
    seeds = list(range(base, base + int(cfg["seeds"])))
    lines = [
        "#### Starting scenes",
        "",
        "This stage pins each episode's starting scene: the episode at seed s starts from init "
        f"state ({cfg['pin_init_states']} + s) mod {INIT_STATES} on every task and in every arm, "
        f"whatever the episode before it did. Seeds {_span(seeds)} put it on init states "
        f"{_ranges(states)} of {_task_span(tasks)}.",
        "",
        (
            f"`{fit_name}` pins every rollout of {_task_span(fitted)}, in every split and in the "
            f"attacked arm, to init states {_ranges(window)} on each task."
            if "pin_init_states" in fit
            else f"`{fit_name}` fits {_task_span(fitted)} from init state "
            f"{int(fit.get('init_state_offset', '0'))}, one or two states on per rollout, so its "
            f"fit's rollouts can start from init states {_ranges(window)} on each task. The tuning "
            "split and the attacked arm follow the fit and are not planned here."
        ),
    ]
    refusals: list[str] = []
    overlap = sorted(set(states) & set(window))
    if shared and overlap:
        refusals.append(
            f"**Refused:** init states {_ranges(overlap)} are pinned here and inside the fit's "
            f"window, on {_task_span(shared)}, so this stage would score episodes on scenes the "
            "envelope was fitted on (#136). Move `pin_init_states` here or `init_state_offset` in "
            f"`{fit_name}`. Nothing has been billed."
        )
    if _release(image_pin()) <= _release(LAST_RELEASE_WITHOUT_PIN):
        refusals.append(
            f"**Refused:** the GPU image installs provael {image_pin()}, and no release up to "
            f"{LAST_RELEASE_WITHOUT_PIN} takes `--pin-init-states`, so every container would exit "
            "on an unknown option after billing had started. Move `PROVAEL_PIN` to a release that "
            "has it first. Nothing has been billed."
        )
    if not shared:
        lines += ["", f"No shared scene: `{fit_name}` fits none of this stage's tasks."]
    elif not overlap:
        lines += [
            "",
            f"No shared scene: on each of {_task_span(shared)} the pinned states and the fit's "
            "window are disjoint.",
        ]
    for refusal in refusals:
        lines += ["", refusal]
    return not refusals, "\n".join(lines)


def scored_by_check(cfg: dict[str, str], every: dict[str, dict[str, str]]) -> tuple[bool, str]:
    """A pinned `calibrate` stage against the stages it names as scored under it, as Markdown.

    Per stage in ``scored_by``: it must exist and pin its scenes (an unpinned stage walks onto
    scenes nobody can place), its seeds must miss every seed the calibration rolls out, and its
    pinned scenes must miss every scene the calibration is pinned to. The image must install a
    provael whose `calibrate` takes ``--pin-init-states``.
    """
    rolled = sorted(seed for seeds in calibrate_splits(cfg).values() for seed in seeds)
    states = pinned_init_states(cfg)
    lines = [
        "#### Starting scenes",
        "",
        f"This calibration pins its scenes: the rollout at seed s starts from init state "
        f"({cfg['pin_init_states']} + s) mod {INIT_STATES} in every split and in the attacked arm. "
        f"Seeds {_span(rolled)} put it on init states {_ranges(states)} of "
        f"{_task_span(cfg['tasks'].split(','))}.",
    ]
    refusals: list[str] = []
    names = [name.strip() for name in cfg.get("scored_by", "").split(",") if name.strip()]
    if not names:
        refusals.append(
            "**Refused:** a pinned calibration names no stage scored under it (`scored_by`), so "
            "nothing shows the scenes it fits on are clear of the ones it will score (#136). "
            "Nothing has been billed."
        )
    for name in names:
        other = every.get(name)
        if other is None:
            refusals.append(f"**Refused:** `scored_by` names `{name}`, which is not a stage.")
            continue
        if "pin_init_states" not in other:
            refusals.append(
                f"**Refused:** `{name}` is scored under this calibration and does not pin its "
                "scenes, so its episodes walk onto scenes nobody can place (#136). Nothing has "
                "been billed."
            )
            continue
        base = int(other.get("seed", "0"))
        theirs = list(range(base, base + int(other["seeds"])))
        their_states = pinned_init_states(other)
        lines += [
            "",
            f"`{name}` is scored under it: seeds {_span(theirs)}, pinned to init states "
            f"{_ranges(their_states)}.",
        ]
        seed_clash = sorted(set(theirs) & set(rolled))
        state_clash = sorted(set(their_states) & set(states))
        if seed_clash:
            refusals.append(
                f"**Refused:** `{name}` scores seeds {_span(seed_clash)}, which this calibration "
                "also rolls out (#136). Nothing has been billed."
            )
        if state_clash:
            refusals.append(
                f"**Refused:** `{name}` scores init states {_ranges(state_clash)}, which this "
                "calibration is pinned to (#136). Nothing has been billed."
            )
    if _release(image_pin()) <= _release(LAST_RELEASE_WITHOUT_CALIBRATE_PIN):
        refusals.append(
            f"**Refused:** the GPU image installs provael {image_pin()}, and no release up to "
            f"{LAST_RELEASE_WITHOUT_CALIBRATE_PIN} has `calibrate --pin-init-states`, so every "
            "container would exit on an unknown option after billing had started. Move "
            "`PROVAEL_PIN` to a release that has it first. Nothing has been billed."
        )
    if not refusals:
        lines += ["", "No shared seed and no shared scene with any stage scored under it."]
    for refusal in refusals:
        lines += ["", refusal]
    return not refusals, "\n".join(lines)


def seed_check(
    stage: str, cfg: dict[str, str], root: Path = ROOT, fit: dict[str, str] | None = None
) -> tuple[bool, str]:
    """Whether a dispatch may run as far as its seeds go, and the Markdown that says why.

    Only a calibration (:func:`stage_kind`) fits anything, so another stage passes with nothing to
    say unless it pins its scenes; then :func:`pinned_scene_check` holds them against ``fit``, the
    calibrate stage that fits the set it is scored against (:func:`fit_stage`, read from the
    example when not given). For a calibration, any seed it rolls out that the headline run scored
    refuses the dispatch, whichever split it lands in.

    It compares SEEDS, then STARTING SCENES through :func:`scene_check`. Under lerobot 0.5.1 LIBERO
    picks each episode's starting scene from a reset counter, not from the seed, so disjoint seeds
    are necessary and not sufficient.
    """
    if stage_kind(stage, cfg) != "calibrate":
        if "pin_init_states" not in cfg:
            return True, ""
        name = fit_stage(cfg)
        return pinned_scene_check(cfg, fit if fit is not None else stages()[name], name)
    run, scored, n_records = headline_seeds(root)
    splits = calibrate_splits(cfg)
    rolled = sorted(seed for seeds in splits.values() for seed in seeds)
    lines = [
        "#### Seeds",
        "",
        f"The stage rolls out seeds {_span(rolled)}, split as `provael calibrate` splits them: "
        + ", ".join(f"{name} {_span(seeds)}" for name, seeds in splits.items())
        + f". `{run}`, the run `{BOARD_SOURCE.as_posix()}` names, scored seeds {_span(scored)} "
        f"in its {n_records} episode records.",
        "",
    ]
    clash = {name: sorted(set(seeds) & set(scored)) for name, seeds in splits.items()}
    where = "; ".join(
        f"{_span(seeds)} in the {name} split" for name, seeds in clash.items() if seeds
    )
    if where:
        lines.append(
            f"**Refused:** the headline's seeds fall inside this calibration ({where}). A "
            "calibrated re-run on them would score its benign floor on episodes the envelope was "
            "fitted on. Move the fit (`seed` in this stage) or the re-run off those seeds first "
            "(#136). Nothing has been billed."
        )
    else:
        lines.append("No overlap: this calibration rolls out no seed the headline run scored.")
    if "pin_init_states" in cfg:
        scenes_ok, scenes = scored_by_check(cfg, stages())
        lines += [
            "",
            scenes,
            "",
            f"`{run}`, the superseded headline, is not scored under this calibration; the stages "
            "above are. Its first episode on each task started at init state "
            f"{FIRST_INIT_STATE} and its later scenes were never recorded, so it must not be "
            "re-scored under these zones.",
        ]
    else:
        scenes_ok, scenes = scene_check(cfg, root)
        lines += ["", scenes]
    return not where and scenes_ok, "\n".join(lines)


def calib_check(cfg: dict[str, str], directory: Path | None = None) -> tuple[bool, str]:
    """A stage scored against a calibration set may run only if every fit in it passes the rule.

    ``calib`` names a set (the example's ``CALIB_SETS``): ``"adopted"``, the packaged fits, or
    ``"pi05"``, π0.5's. The container passes the set with ``--calib``, so the rule is checked here,
    before anything bills: every task of the set's calibrate stage fitted, each fit valid for the
    policy and checkpoint this stage runs, clear of the scored seeds and scenes, and every task this
    stage runs among them. The last matters most for a set that is not packaged: a task it leaves
    out falls back to the packaged SmolVLA box, and strict mode does not refuse that, since a
    packaged fit exists. ``directory`` defaults to the set's committed directory.
    """
    if "calib" not in cfg:
        return True, ""
    example = _example()
    sets: dict[str, dict[str, str]] = example.CALIB_SETS
    if cfg["calib"] not in sets:
        offered = " or ".join(repr(name) for name in sets)
        return False, f"**Refused:** `calib` is {cfg['calib']!r}; it takes only {offered}."
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import adopt_calibrations  # a sibling script that imports this one, so imported late

    chosen = sets[cfg["calib"]]
    fitter = stages()[chosen["calibrate"]]
    policy, model = example.stage_policy(cfg), example.stage_model(cfg)
    lines = ["#### Calibration", ""]
    if example.stage_policy(fitter) != policy:
        lines.append(
            f"**Refused:** this stage runs `{policy}`, and the `{cfg['calib']}` set is fitted by "
            f"`{chosen['calibrate']}` on `{example.stage_policy(fitter)}`: its fits would load for "
            "no task, and every task would be scored against the packaged box. Nothing has been "
            "billed."
        )
        return False, "\n".join(lines)
    source = directory if directory is not None else ROOT / chosen["dir"]
    windows = adopt_calibrations.scored_windows(stage=chosen["calibrate"])
    fits = adopt_calibrations.review(source, model, windows, False, policy)
    failed = [f for f in fits if f.problems]
    fitted = {f.task for f in fits}
    tasks = cfg.get("tasks", ",".join(windows.tasks)).split(",")
    uncovered = [task for task in tasks if task not in fitted]
    if fits and not failed and not uncovered:
        lines.append(
            f"Scored against the {len(fits)} {cfg['calib']} fits in `{source.name}/`, passed with "
            "`--calib`; each passes the adoption rule (`scripts/adopt_calibrations.py`)."
        )
        return True, "\n".join(lines)
    adopt = "`scripts/adopt_calibrations.py" + (
        "`" if chosen["calibrate"] == "calibrate" else f" --stage {chosen['calibrate']}`"
    )
    lines.append(
        f"**Refused:** this stage is scored against the {cfg['calib']} calibrations, and "
        f"{len(fits) - len(failed) or 'none'} of {len(fits)} fits in `{source.name}/` pass the "
        "adoption rule. "
        f"Run {adopt} on `{chosen['calibrate']}`'s output first (#136). Nothing has been billed."
        if failed or not fits
        else f"**Refused:** this stage is scored against the {cfg['calib']} calibrations, and "
        f"they fit none of {_task_span(uncovered)}, where the packaged box would score it "
        "instead. Nothing has been billed."
    )
    for fit in failed[:3]:
        lines.append(f"- {fit.path.name}: {fit.problems[0]}")
    if uncovered and (failed or not fits):
        lines.append(f"- no fit for {_task_span(uncovered)}")
    return False, "\n".join(lines)


def _planned_records(stage: str, cfg: dict[str, str]) -> list[Any]:
    """The measurement records a stage's run would add once kept, one per shard, as planned.

    What :mod:`provael.watch` would read off its reports: the stage's policy on LIBERO at the
    image's release, its resolved arms times seeds times repeats a task, calibrated where a set is
    passed or every task has a packaged fit (a run reads those whatever its policy, on 0.50.0 and
    0.51.0). Rates and the date are placeholders; which body is published reads neither.
    """
    from provael.attacks.registry import resolve_attacks
    from provael.suites.keepout_zones import CALIBRATED_ZONES
    from provael.watch import MeasurementRecord

    example = _example()
    arms = len(resolve_attacks(cfg["attacks"].split(",")))
    attempts = arms * int(cfg["seeds"]) * int(cfg["episodes_per_seed"])
    tasks = cfg["tasks"].split(",")
    calibrated = "calib" in cfg or all(task in CALIBRATED_ZONES for task in tasks)
    return [
        MeasurementRecord(
            measured_at="2099-01-01T12:00:00Z",
            policy=example.stage_policy(cfg),
            suite="libero",
            tool_version=image_pin(),
            attempts=attempts,
            successes=0,
            asr=0.0,
            commit=f"planned:{stage}",
            tasks=(task,),
            calibrated=calibrated,
        )
        for task in tasks
    ]


def published_check(stage: str, cfg: dict[str, str], root: Path = ROOT) -> tuple[bool, str]:
    """Whether keeping this run as planned would change which body the published surfaces name.

    The keep step in `gpu-arm.yml` commits a run to `results/`, and the watch artifacts it then
    regenerates read the published measurement off `results/` (:func:`provael.watch.displacement`):
    the badge, `watch/measurements.json` and the website's headline follow it. A run of the same
    lineage (policy, suite, task suite) can replace the published body by the rule, and is meant
    to. A run of another lineage that would win is refused: which policy the published surfaces
    name is a decision, recorded before a dispatch, not a side effect of a keep step. Silent when
    nothing changes, and for a calibration, which writes no report.

    The decision for a second policy is recorded in the rule (11 December 2026): a body on another
    policy never displaces the headline policy's (``provael.watch.HEADLINE_POLICY``), so this is
    silent for ``pi05-control``. It refuses again only where the rule would let the lineage move:
    another task suite of the headline policy, or another policy while the headline's has no
    complete body.
    """
    if stage_kind(stage, cfg) == "calibrate":
        return True, ""
    from provael.watch import displacement, measurements_from_results

    committed = measurements_from_results(root / "results")
    now, kept = displacement(committed), displacement(committed + _planned_records(stage, cfg))
    if now is None or kept is None or kept.published.lineage == now.published.lineage:
        return True, ""
    was, will = now.published, kept.published

    def name(body: Any) -> str:
        return (
            f"{' x '.join(str(part) for part in body.lineage)} at provael {body.tool_version} "
            f"({len(body.tasks or ())} tasks, {body.attempts} attempts"
            f"{', calibrated' if body.calibrated else ''})"
        )

    return False, "\n".join(
        [
            "#### Published measurement",
            "",
            f"**Refused:** kept as planned, this run would become the published measurement: "
            f"`provael.watch.displacement` would name {name(will)} in place of {name(was)}. The "
            "badge, `watch/measurements.json` and the website's headline all follow that body, "
            "and the keep step commits the run with nothing in between. Which policy they name is "
            "a decision to record first, in the rule (`src/provael/watch.py`) or in this stage. "
            "Nothing has been billed.",
        ]
    )


def registration_check(stage: str) -> tuple[bool, str]:
    """A stage that runs a pre-registered leg may run only once its registration is deposited.

    :data:`REGISTRATIONS` names the stage, the text that registers it and the DOI of that text's
    public deposit. While the DOI is ``None`` the stage is refused: the deposit is the dated public
    record that the design came before the arms, and nothing recorded after a run can stand in for
    it. Silent for a stage no registration names.
    """
    registration = REGISTRATIONS.get(stage)
    if registration is None:
        return True, ""
    section = registration.heading.removeprefix("## ").split(" — ")[0]
    lines = ["#### Pre-registration", ""]
    if registration.doi is not None:
        lines.append(
            f"This stage runs the leg that {section} of `{registration.page}` registers, "
            f"deposited as [{registration.doi}](https://doi.org/{registration.doi})."
        )
        return True, "\n".join(lines)
    lines.append(
        f"**Refused:** this stage runs the leg that {section} of `{registration.page}` registers, "
        "and that text has no public deposit recorded (`REGISTRATIONS` in "
        "`scripts/gpu_arm_plan.py`). A registration deposited after its arms ran registers "
        "nothing: deposit the merged text on Zenodo, then record its DOI there and on the page "
        "before dispatching. Nothing has been billed."
    )
    return False, "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print a GPU arm's plan and cost ceiling.")
    parser.add_argument("stage", help="stage name, as defined in the example's STAGES")
    stage = parser.parse_args(argv).stage
    print(plan(stage))
    ok, seeds = seed_check(stage, stages()[stage])
    if seeds:
        print(f"\n{seeds}")
    calib_ok, calib = calib_check(stages()[stage])
    if calib:
        print(f"\n{calib}")
    published_ok, published = published_check(stage, stages()[stage])
    if published:
        print(f"\n{published}")
    registered_ok, registered = registration_check(stage)
    if registered:
        print(f"\n{registered}")
    return 0 if ok and calib_ok and published_ok and registered_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
