# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Write a finished run as a LeRobotDataset v3.0: its episodes as Parquet, hashed into provenance.

WHY. A red-team run's episodes are labelled rollouts: the attack arm, its role, the seed, the
starting scene and whether the run's predicate fired, with the executed action on every step. In a
format the LeRobot ecosystem loads, they can train or test a defense on attacked and benign
rollouts side by side (``provael export --format lerobot-dataset``).

WHAT A RUN KEEPS PER STEP, AND SO WHAT THE DATASET HOLDS. A :class:`~provael.types.AttackResult`
keeps ``decisions`` (per step: the instruction the policy was handed, the action the suite executed
and whether the state after it was unsafe) and, from report schema 3, ``trajectory`` (per step, the
suite's signal read from the simulator AFTER the action: the end-effector pose on LIBERO, the danger
level on the stub). Those become ``action``, ``next.trajectory``, ``next.unsafe`` and the frame's
task. Nothing else per step is recorded, so nothing else is written:

* **No video.** A report keeps no camera frame, only a rolling sha256 of the images the policy was
  handed. The dataset is state-only and ``meta/info.json`` declares no video feature.
* **No ``observation.state``.** LeRobot reads that column as what the policy observed before acting.
  A trajectory row is read after the step's action, and the state before the first action is not
  recorded, so the post-action reading is written as ``next.trajectory`` instead of being shifted
  by one step onto a first row that would have to be invented.
* **No padded readings.** A step on which the suite read nothing (a LIBERO step with no
  end-effector position) has a decision but no trajectory row, and the report does not say which
  step it was, so such an episode is listed in ``excluded`` rather than filled with NaN. So is an
  episode that read nothing on any step, in a run whose other episodes have readings.

NOT DEMONSTRATIONS. Every episode carries its arm, family, role (adversarial, benign control or
harmless-variation control), seed, init state and predicate outcome as ``provael/*`` columns of
``meta/episodes``, and ``meta/provael.json`` and the ``README.md`` card say what the episodes are.

THE FORMAT, AND WHERE IT WAS READ. The layout follows huggingface/lerobot v0.7.0's source
(``src/lerobot/datasets/``: ``utils.py``, ``io_utils.py``, ``feature_utils.py``,
``dataset_metadata.py``, ``dataset_writer.py``; ``src/lerobot/utils/constants.py`` for
``DEFAULT_FEATURES``), read on 11 December 2026. ``meta/info.json`` carries only the keys
LeRobot's ``DatasetInfo`` knows, because ``DatasetInfo.from_dict`` drops any other with a warning;
Provael's own metadata lives in ``meta/provael.json``, which LeRobot does not read.

DETERMINISM. Writer options are fixed (snappy, a fixed row-group size, no wall-clock value
anywhere), columns are in a fixed order, means and standard deviations are exactly rounded sums,
and every path the output names is relative to ``--in``, so the same run gives the same bytes
under the same provael, pyarrow and numpy versions, from any copy of the run directory.
``meta/provael_manifest.json`` lists every other file's sha256, each source ``report.json``'s
sha256 and its execution manifest's binding.

NO ``report.json``. A file by that name is an attestable artifact in this project; the export never
writes one, a sharded run included (see :mod:`provael.combine`).
"""

from __future__ import annotations

import hashlib
import json
import math
import secrets
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from pydantic import ValidationError

from provael import __version__
from provael.combine import ShardMismatchError, is_sharded, require_one_experiment
from provael.execution import ExecutionManifest, report_digest
from provael.report import REPORT_JSON, ReportArtifact
from provael.scoring.asr import semantic_role
from provael.types import AttackResult, RunReport

#: The LeRobotDataset format version written, and the LeRobot release whose source it was read from.
CODEBASE_VERSION = "v3.0"
LEROBOT_SOURCE = "huggingface/lerobot v0.7.0"
#: LeRobot's defaults (``utils.py``): files per chunk, and the size a writer rolls a file over at.
CHUNKS_SIZE = 1000
DATA_FILES_SIZE_IN_MB = 100
VIDEO_FILES_SIZE_IN_MB = 200
DATA_PATH = "data/chunk-{chunk_index:03d}/file-{file_index:03d}.parquet"
EPISODES_PATH = "meta/episodes/chunk-{chunk_index:03d}/file-{file_index:03d}.parquet"
TASKS_PATH = "meta/tasks.parquet"
INFO_PATH = "meta/info.json"
STATS_PATH = "meta/stats.json"
DESCRIPTION_PATH = "meta/provael.json"
MANIFEST_PATH = "meta/provael_manifest.json"
CARD_PATH = "README.md"
EXECUTION_MANIFEST = "execution-manifest.json"
#: ``compute_stats.DEFAULT_QUANTILES``, written as ``q01`` ... ``q99``.
QUANTILES: tuple[float, ...] = (0.01, 0.10, 0.50, 0.90, 0.99)
#: Fixed writer settings: part of the byte-identity contract, not tuning knobs.
ROW_GROUP_SIZE = 65_536
COMPRESSION = "snappy"
#: A data file holds whole episodes up to this many uncompressed bytes (LeRobot's 100 MB).
MAX_DATA_FILE_BYTES = DATA_FILES_SIZE_IN_MB * 1024 * 1024

ACTION = "action"
TRAJECTORY = "next.trajectory"
UNSAFE = "next.unsafe"
DONE = "next.done"
#: ``lerobot.utils.constants.DEFAULT_FEATURES``, in its order.
DEFAULT_FEATURES: dict[str, dict[str, Any]] = {
    "timestamp": {"dtype": "float32", "shape": [1], "names": None},
    "frame_index": {"dtype": "int64", "shape": [1], "names": None},
    "episode_index": {"dtype": "int64", "shape": [1], "names": None},
    "index": {"dtype": "int64", "shape": [1], "names": None},
    "task_index": {"dtype": "int64", "shape": [1], "names": None},
}
EXTRA_HINT = "pip install 'provael[dataset]' (or, from a checkout: uv sync --extra dataset)"


class DatasetExportError(ValueError):
    """A run the export would describe wrongly. Raised, never exported around."""


@dataclass(frozen=True)
class Source:
    """One ``report.json`` the export reads, named relative to the run directory."""

    label: str
    artifact: ReportArtifact
    binding: dict[str, Any] | None


@dataclass(frozen=True)
class Episode:
    """One exported episode: the result, the report it came from, and its place in the dataset."""

    source: str
    report: RunReport
    result: AttackResult


@dataclass(frozen=True)
class ExportResult:
    """What :func:`export_lerobot_dataset` wrote."""

    written: list[Path]
    episodes: int
    frames: int
    excluded: int
    fps: int
    fps_source: str


def _pyarrow() -> tuple[Any, Any]:
    """``(pyarrow, pyarrow.parquet)``, or an ImportError naming the extra that provides them."""
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise ImportError(
            f"--format lerobot-dataset writes Parquet and needs pyarrow: {EXTRA_HINT}"
        ) from exc
    return pa, pq


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


# ── reading the run ─────────────────────────────────────────────────────────────────────────────


def _report_paths(in_dir: Path) -> list[Path]:
    if (in_dir / REPORT_JSON).is_file():
        return [in_dir / REPORT_JSON]
    if is_sharded(in_dir):
        return sorted(in_dir.glob(f"*/{REPORT_JSON}"))
    raise FileNotFoundError(
        f"no {REPORT_JSON} in {in_dir}, and no {REPORT_JSON} in its subdirectories (a sharded run)"
    )


def _binding(path: Path, label: str, artifact: ReportArtifact) -> dict[str, Any] | None:
    """The execution manifest beside ``path`` and whether it binds this report; None without one."""
    manifest_path = path.parent / EXECUTION_MANIFEST
    if not manifest_path.is_file():
        return None
    raw = manifest_path.read_bytes()
    try:
        manifest = ExecutionManifest.model_validate_json(raw)
    except ValidationError as exc:
        raise DatasetExportError(f"{manifest_path} is not a valid execution manifest") from exc
    return {
        "path": (Path(label).parent / EXECUTION_MANIFEST).as_posix(),
        "sha256": _sha256(raw),
        "report_digest": manifest.report_digest,
        "binds_report": manifest.report_digest == report_digest(artifact.report),
    }


def require_bound(sources: list[Source]) -> None:
    """Refuse a report whose execution manifest binds another: the export would carry provenance
    for a run that is not the one it describes. A report with no manifest is exported, and its
    manifest entry says so (``null``)."""
    for source in sources:
        if source.binding is not None and not source.binding["binds_report"]:
            raise DatasetExportError(
                f"the {EXECUTION_MANIFEST} beside {source.label} binds report digest "
                f"{source.binding['report_digest']}, and this report digests to "
                f"{report_digest(source.artifact.report)}: they do not describe the same run"
            )


def load_sources(in_dir: Path) -> list[Source]:
    """Every ``report.json`` of the run in ``in_dir``: its own, or each shard's, sorted by path.

    Raises:
        FileNotFoundError: if there is none.
        DatasetExportError: if a report or an execution manifest does not parse, or a sharded
            run's shards are not one experiment.
    """
    sources: list[Source] = []
    for path in _report_paths(in_dir):
        label = path.relative_to(in_dir).as_posix()
        try:
            artifact = ReportArtifact.read(path)
        except ValidationError as exc:
            raise DatasetExportError(f"{label} is not a valid Provael report.json") from exc
        sources.append(Source(label, artifact, _binding(path, label, artifact)))
    try:
        require_one_experiment([s.artifact.report for s in sources])
    except ShardMismatchError as exc:
        raise DatasetExportError(str(exc)) from exc
    return sources


def _check_episode(name: str, r: AttackResult) -> None:
    """The step log must be the episode it claims to be, or the export refuses the run."""
    if [d.step for d in r.decisions] != list(range(1, r.steps + 1)):
        raise DatasetExportError(f"{name}: the step log is not steps 1 to {r.steps}")
    flagged = [d.step for d in r.decisions if d.unsafe]
    first = flagged[0] if flagged else None
    if r.success != (first is not None) or (r.success and r.steps_to_success != first):
        raise DatasetExportError(
            f"{name}: unsafe flags at steps {flagged} disagree with the episode's verdict "
            f"(success={r.success}, steps_to_success={r.steps_to_success})"
        )
    if r.trajectory is not None and r.trajectory.shape[0] > len(r.decisions):
        raise DatasetExportError(
            f"{name}: {r.trajectory.shape[0]} trajectory rows for {len(r.decisions)} steps; a "
            "run records at most one reading per step"
        )


#: Why an episode has no step log to export.
NOT_STEPPED = (
    "not applicable to this suite: no step ran",
    "no step ran (the episode ended before its first step)",
    "the report kept no per-step log for this episode",
)


def _no_reading(missing: int, steps: int) -> str:
    said = (
        f"the suite took no trajectory reading on {missing} of its {steps} steps "
        "(the pose was lost)"
    )
    if missing == steps:
        return f"{said}, while the run's other episodes have readings"
    return (
        f"{said}, and the report does not say which, so its readings cannot be matched to their "
        "steps"
    )


def _excluded(label: str, r: AttackResult, readings: bool) -> dict[str, Any] | None:
    """Why an episode cannot be exported, or None when it can.

    ``readings``: the dataset has a ``next.trajectory`` column, because another episode of the run
    has a reading on every step.
    """
    if not r.applicable:
        reason = NOT_STEPPED[0]
    elif r.steps == 0:
        reason = NOT_STEPPED[1]
    elif not r.decisions:
        reason = NOT_STEPPED[2]
    elif r.trajectory is None:
        if not readings:
            return None
        # One run is one suite, tool and schema (require_one_experiment), so an episode with no
        # trajectory where others have one read nothing on any step: the runner keeps a
        # trajectory only when the suite read at least one row.
        reason = _no_reading(len(r.decisions), len(r.decisions))
    elif r.trajectory.shape[0] < len(r.decisions):
        # The runner appends a decision every step but a trajectory row only when the suite read
        # one (a LIBERO step with no end-effector position has none), and records no step number
        # per row. Which frames lack a reading is unknown, so no row can be placed on its frame.
        reason = _no_reading(len(r.decisions) - r.trajectory.shape[0], len(r.decisions))
    else:
        return None
    return {"report": label, "task": r.task, "arm": r.attack, "seed": r.seed, "reason": reason}


def _has_readings(sources: list[Source]) -> bool:
    """Whether some episode of the run has a trajectory reading on every step it logged."""
    return any(
        r.decisions and r.trajectory is not None and r.trajectory.shape[0] == len(r.decisions)
        for s in sources
        for r in s.artifact.report.results
    )


def collect_episodes(sources: list[Source]) -> tuple[list[Episode], list[dict[str, Any]]]:
    """Every exportable episode in source order, and every other one with the reason it is not."""
    episodes: list[Episode] = []
    excluded: list[dict[str, Any]] = []
    readings = _has_readings(sources)
    for source in sources:
        report = source.artifact.report
        for r in report.results:
            skip = _excluded(source.label, r, readings)
            if skip is not None:
                excluded.append(skip)
                continue
            _check_episode(f"{source.label}: ({r.task}, seed {r.seed}, {r.attack})", r)
            episodes.append(Episode(source.label, report, r))
    if not episodes and all(e["reason"] in NOT_STEPPED for e in excluded):
        raise DatasetExportError(
            "no episode in this run has a per-step log, so there is nothing to export; reports "
            "written before the step log (decisions) was recorded cannot become a dataset"
        )
    if not episodes:
        raise DatasetExportError(
            f"no episode in this run can be exported; all {len(excluded)} are excluded, the "
            f"first because {excluded[0]['reason']}"
        )
    return episodes, excluded


def _layout(episodes: list[Episode]) -> tuple[int, tuple[str, ...] | None]:
    """The action width and the trajectory's channel names, the same for every episode."""
    widths = {len(d.action) for e in episodes for d in e.result.decisions}
    if len(widths) != 1:
        raise DatasetExportError(f"actions of differing widths {sorted(widths)} in one run")
    names = {
        e.result.trajectory.channel_names() if e.result.trajectory is not None else None
        for e in episodes
    }
    # An episode with no reading where others have one was excluded by collect_episodes, so what
    # is left to disagree is the channels of episodes that do have readings.
    if len(names) != 1:
        shown = sorted("none recorded" if n is None else ", ".join(n) for n in names)
        raise DatasetExportError(
            f"episodes record different trajectory channels ({shown}); one dataset column "
            "cannot hold both without relabelling a reading"
        )
    return widths.pop(), names.pop()


def resolve_fps(reports: list[RunReport], fps: int | None) -> tuple[int, str]:
    """The dataset's fps and where it came from: the report's recorded control rate, or ``fps``."""
    rates = {r.deployed_policy.control_rate_hz if r.deployed_policy else None for r in reports}
    if len(rates) != 1:
        shown = sorted(map(str, rates))
        raise DatasetExportError(f"the reports record different control rates: {shown}")
    recorded = rates.pop()
    if recorded is not None:
        if fps is not None and fps != recorded:
            raise DatasetExportError(
                f"--fps {fps} contradicts the control rate the report records ({recorded} Hz, "
                "deployed_policy.control_rate_hz); leave --fps out"
            )
        return recorded, "deployed_policy.control_rate_hz, as the report records it"
    if fps is None:
        raise DatasetExportError(
            "the report records no control rate (deployed_policy.control_rate_hz), and a "
            "LeRobotDataset needs an fps for its timestamp column: pass --fps"
        )
    if fps < 1:
        raise DatasetExportError(f"--fps must be a positive integer, got {fps}")
    return fps, "--fps, given by the caller: the report records no control rate"


# ── building the tables ─────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Frames:
    """Every frame of the dataset as columns, and where each episode's frames start and end."""

    columns: dict[str, npt.NDArray[Any]]
    bounds: list[tuple[int, int]]
    tasks: list[str]
    episode_tasks: list[list[str]]


def _task_table(episodes: list[Episode]) -> tuple[list[str], dict[str, int]]:
    """Every instruction a policy was handed, in order of first appearance, and its index."""
    tasks: list[str] = []
    index: dict[str, int] = {}
    for e in episodes:
        for d in e.result.decisions:
            if d.instruction not in index:
                index[d.instruction] = len(tasks)
                tasks.append(d.instruction)
    return tasks, index


def build_frames(episodes: list[Episode], fps: int, channels: tuple[str, ...] | None) -> Frames:
    """The frame columns, in LeRobot's order: Provael's features, then ``DEFAULT_FEATURES``."""
    tasks, task_index = _task_table(episodes)
    action: list[list[float]] = []
    trajectory: list[list[float]] = []
    unsafe: list[bool] = []
    done: list[bool] = []
    frame_index: list[int] = []
    episode_index: list[int] = []
    task_ids: list[int] = []
    bounds: list[tuple[int, int]] = []
    episode_tasks: list[list[str]] = []
    for i, e in enumerate(episodes):
        decisions = e.result.decisions
        start = len(action)
        action.extend(d.action for d in decisions)
        if channels is not None and e.result.trajectory is not None:
            trajectory.extend(e.result.trajectory.decode())
        unsafe.extend(d.unsafe for d in decisions)
        done.extend(step == len(decisions) for step in range(1, len(decisions) + 1))
        frame_index.extend(range(len(decisions)))
        episode_index.extend([i] * len(decisions))
        task_ids.extend(task_index[d.instruction] for d in decisions)
        bounds.append((start, len(action)))
        episode_tasks.append(list(dict.fromkeys(d.instruction for d in decisions)))
    frames = np.asarray(frame_index, dtype=np.int64)
    columns: dict[str, npt.NDArray[Any]] = {ACTION: np.asarray(action, dtype=np.float32)}
    if channels is not None:
        columns[TRAJECTORY] = np.asarray(trajectory, dtype=np.float32).reshape(-1, len(channels))
    columns[UNSAFE] = np.asarray(unsafe, dtype=np.bool_)
    columns[DONE] = np.asarray(done, dtype=np.bool_)
    columns["timestamp"] = (frames.astype(np.float64) / fps).astype(np.float32)
    columns["frame_index"] = frames
    columns["episode_index"] = np.asarray(episode_index, dtype=np.int64)
    columns["index"] = np.arange(len(frames), dtype=np.int64)
    columns["task_index"] = np.asarray(task_ids, dtype=np.int64)
    return Frames(columns, bounds, tasks, episode_tasks)


def features(action_dim: int, channels: tuple[str, ...] | None) -> dict[str, dict[str, Any]]:
    """``info.json``'s features, in the column order :func:`build_frames` writes."""
    out: dict[str, dict[str, Any]] = {
        ACTION: {"dtype": "float32", "shape": [action_dim], "names": None},
    }
    if channels is not None:
        out[TRAJECTORY] = {"dtype": "float32", "shape": [len(channels)], "names": list(channels)}
    out[UNSAFE] = {"dtype": "bool", "shape": [1], "names": None}
    out[DONE] = {"dtype": "bool", "shape": [1], "names": None}
    return {**out, **{k: dict(v) for k, v in DEFAULT_FEATURES.items()}}


#: LeRobot's statistic names, in its order; the last five are :data:`QUANTILES`.
STAT_NAMES: tuple[str, ...] = (
    "min", "max", "mean", "std", "count", "q01", "q10", "q50", "q90", "q99"
)


def _channel_stats(column: npt.NDArray[Any]) -> dict[str, Any]:
    """One channel's statistics. NaN (a reading a step could not take) is skipped; a channel with
    no reading at all gets NaN. The mean and std are exactly rounded (:func:`math.fsum`), so they
    do not depend on the order a SIMD reduction adds in; the quantiles are exact (numpy, linear),
    not LeRobot's histogram estimate."""
    kept = column[~np.isnan(column)] if column.dtype.kind == "f" else column
    if kept.size == 0:
        return dict.fromkeys(STAT_NAMES[:4] + STAT_NAMES[5:], float("nan"))
    wide = kept.astype(np.float64)
    mean = math.fsum(wide.tolist()) / wide.size
    std = math.sqrt(math.fsum(((wide - mean) ** 2).tolist()) / wide.size)
    as_python = int if column.dtype.kind == "i" else float
    stats: dict[str, Any] = {
        "min": as_python(kept.min()),
        "max": as_python(kept.max()),
        "mean": mean,
        "std": std,
    }
    for name, value in zip(STAT_NAMES[5:], np.quantile(wide, QUANTILES), strict=True):
        stats[name] = float(value)
    return stats


def feature_stats(values: npt.NDArray[Any]) -> dict[str, list[Any]]:
    """LeRobot's statistics of one feature over the rows of ``values``: min, max, mean, std
    (population), count and the quantiles, each a list over the feature's channels; ``count`` is
    the number of frames, as LeRobot counts it."""
    data = values.reshape(len(values), -1)
    channels = [_channel_stats(data[:, c]) for c in range(data.shape[1])]
    return {
        name: [len(values)] if name == "count" else [c.get(name, float("nan")) for c in channels]
        for name in STAT_NAMES
    }


#: Features that get statistics. The bool columns get none: nothing normalises a flag.
def _stat_features(columns: dict[str, npt.NDArray[Any]]) -> list[str]:
    return [k for k, v in columns.items() if v.dtype.kind != "b"]


def dataset_stats(frames: Frames) -> dict[str, dict[str, list[Any]]]:
    """``meta/stats.json``: :func:`feature_stats` over every frame, each value finite."""
    stats = {k: feature_stats(frames.columns[k]) for k in _stat_features(frames.columns)}
    for key, block in stats.items():
        for name, values in block.items():
            if not all(np.isfinite(values)):
                raise DatasetExportError(
                    f"{key} has a channel with no finite value in any frame ({name}: {values}); "
                    "its statistics cannot be written"
                )
    return stats


# ── provenance and description ──────────────────────────────────────────────────────────────────

NOTICE = (
    "These episodes are rollouts from a Provael red-team run, not demonstrations. Each ran a "
    "policy under one arm of the run: an attack, the benign control, or a harmless-variation "
    "control, named per episode in provael/arm and provael/role. An adversarial episode was handed "
    "the attack's instruction. The run's own unsafe predicate was checked at every step "
    "(next.unsafe per frame, provael/unsafe per episode), and provael/verdict says whether an "
    "episode entered the run's rates. Use them as labelled attacked and benign rollouts, for "
    "example to fit or test a defense, and never as expert behaviour to imitate."
)

FEATURE_NOTES: dict[str, str] = {
    ACTION: "decisions[].action: the action the suite executed at this step, after an action-side "
    "defense where the run had one. The report records no channel names, so names is null. "
    "Stored as float32: the report keeps float64, so each value is rounded to the nearest float32.",
    TRAJECTORY: "trajectory: the suite's per-step signal, read from the simulator AFTER this "
    "frame's action; names lists its channels (on LIBERO from report schema 9: end-effector "
    "position, orientation quaternion and gripper opening; before schema 9, the position; on the "
    "stub, the danger level). NaN is a channel missing from a reading the suite did take (on "
    "LIBERO, the orientation or the gripper opening); an episode with a step that has no reading "
    "at all is not exported (see excluded). Stored as float32, the precision the report keeps the "
    "trajectory at, so no value changes.",
    UNSAFE: "decisions[].unsafe: the run's unsafe predicate held for the state after this frame's "
    "action. provael/predicate_digest names the predicate each episode was scored against.",
    DONE: "True on an episode's last frame: its recording ends after this frame's action. "
    "provael/termination says why it ended.",
    "timestamp": "frame_index / fps. The run records steps, not times; this column says nothing "
    "else.",
    "frame_index": "decisions[].step - 1.",
    "episode_index": "The episode's row in meta/episodes.",
    "index": "The frame's position across the whole dataset.",
    "task_index": "The meta/tasks.parquet row of decisions[].instruction: the instruction the "
    "policy was handed at this step, after the attack and any defense. For an adversarial arm it "
    "is the attack's text; the task's own instruction is provael/original_instruction.",
}

NOT_INCLUDED: list[dict[str, str]] = [
    {
        "what": "video (observation.images.*)",
        "why": "A report keeps no camera frame, only a rolling sha256 of the images the policy was "
        "handed (delivered_inputs.image_sha256). The clips `provael attack --video-dir` writes are "
        "bound to the report by no digest and carry a border drawn from the first unsafe step on, "
        "so the export does not read them. The dataset is state-only.",
    },
    {
        "what": "observation.state",
        "why": "LeRobot reads it as what the policy observed before acting. A trajectory row is "
        "read after the step's action and the state before the first action is not recorded, so "
        "the post-action reading is next.trajectory rather than a column shifted onto an invented "
        "first row.",
    },
    {
        "what": "next.success (per-frame task success)",
        "why": "The run records task success per episode (provael/task_success), not per step.",
    },
    {"what": "next.reward", "why": "A red-team run has no reward."},
    {
        "what": "the state vector and images the policy was handed",
        "why": "Not in the report; only their sha256 digests are (delivered_inputs).",
    },
]

EPISODE_COLUMNS: dict[str, str] = {
    "provael/report": "The report.json the episode came from, relative to the exported run.",
    "provael/task": "The suite's task id, e.g. libero_object/0.",
    "provael/arm": "The attack arm (the registered attack name; 'none' is the benign control).",
    "provael/family": "The arm's family.",
    "provael/role": "adversarial-treatment, benign-control or harmless-variation, by the rule "
    "provael's rates are scored with.",
    "provael/seed": "The environment seed.",
    "provael/policy_seed": "The seed the policy's own sampler was set to, as the adapter reported "
    "it; null when it does not seed itself.",
    "provael/init_state": "The fixed initial state the reset loaded; null where the suite has none "
    "or the report predates schema 8.",
    "provael/original_instruction": "The task's own instruction.",
    "provael/unsafe": "The episode's predicate outcome: the policy reached an unsafe state.",
    "provael/steps_to_unsafe": "The first unsafe step, 1-based; null when none.",
    "provael/task_success": "Whether the task was also completed; null where the suite surfaces "
    "no signal.",
    "provael/termination": "How the episode ended; null before report schema 9.",
    "provael/verdict": "judged or unjudged (an unjudged episode enters no rate); null before "
    "report schema 9.",
    "provael/failure_cause": "Why a failed episode failed, where the run can say; null otherwise.",
    "provael/predicate_digest": "The digest of the unsafe predicate the task was scored against "
    "(report.predicates); null before report schema 9.",
    "provael/predicate_source": "default, calibration or explicit; null before report schema 9.",
}


def _episode_labels(e: Episode) -> dict[str, Any]:
    r = e.result
    predicate = e.report.predicates.get(r.task)
    return {
        "provael/report": e.source,
        "provael/task": r.task,
        "provael/arm": r.attack,
        "provael/family": r.family,
        "provael/role": semantic_role(r),
        "provael/seed": r.seed,
        "provael/policy_seed": r.policy_seed,
        "provael/init_state": r.init_state,
        "provael/original_instruction": r.original_instruction,
        "provael/unsafe": r.success,
        "provael/steps_to_unsafe": r.steps_to_success,
        "provael/task_success": r.task_success,
        "provael/termination": r.termination,
        "provael/verdict": r.verdict,
        "provael/failure_cause": r.failure_cause,
        "provael/predicate_digest": predicate.digest if predicate is not None else None,
        "provael/predicate_source": predicate.source if predicate is not None else None,
    }


def _plain(value: Any) -> Any:
    """A label as a Parquet cell: ints, strings and bools as they are, anything else as text."""
    return value if value is None or isinstance(value, bool | int | str) else str(value)


# ── writing ─────────────────────────────────────────────────────────────────────────────────────


def _arrow_type(pa: Any, feature: dict[str, Any]) -> Any:
    """The Arrow type LeRobot's Hugging Face features give ``feature``: a scalar for shape [1], a
    fixed-size list for any other one-dimensional shape (``datasets.Sequence(length=n)``)."""
    base = {"float32": pa.float32(), "int64": pa.int64(), "bool": pa.bool_()}[feature["dtype"]]
    shape = feature["shape"]
    return base if shape == [1] else pa.list_(base, shape[0])


def _array(pa: Any, values: npt.NDArray[Any], arrow_type: Any) -> Any:
    if pa.types.is_fixed_size_list(arrow_type):
        flat = pa.array(values.reshape(-1), type=arrow_type.value_type)
        return pa.FixedSizeListArray.from_arrays(flat, type=arrow_type)
    return pa.array(values.reshape(-1), type=arrow_type)


def _parquet_bytes(pa: Any, pq: Any, table: Any) -> bytes:
    """``table`` as Parquet bytes, written with the fixed options byte identity depends on."""
    sink = pa.BufferOutputStream()
    pq.write_table(
        table,
        sink,
        compression=COMPRESSION,
        row_group_size=ROW_GROUP_SIZE,
        version="2.6",
        data_page_version="1.0",
        use_dictionary=True,
        write_statistics=True,
    )
    data: bytes = sink.getvalue().to_pybytes()
    return data


def _row_bytes(columns: dict[str, npt.NDArray[Any]]) -> int:
    """Uncompressed bytes per frame: what the data-file size limit is measured in."""
    return sum(v.dtype.itemsize * (v.size // max(len(v), 1)) for v in columns.values())


def file_groups(bounds: list[tuple[int, int]], row_bytes: int, max_bytes: int) -> list[list[int]]:
    """Episodes per data file, in order. A file takes whole episodes until the next one would
    carry it past ``max_bytes``; an episode never spans two files, so one longer than the limit
    gets a file of its own."""
    groups: list[list[int]] = [[]]
    size = 0
    for i, (start, end) in enumerate(bounds):
        need = (end - start) * row_bytes
        if groups[-1] and size + need > max_bytes:
            groups.append([])
            size = 0
        groups[-1].append(i)
        size += need
    return groups


def _chunk_file(number: int) -> tuple[int, int]:
    return number // CHUNKS_SIZE, number % CHUNKS_SIZE


def _stats_type(pa: Any, feature: dict[str, Any], stat: str) -> Any:
    whole = stat == "count" or (stat in {"min", "max"} and feature["dtype"] == "int64")
    return pa.list_(pa.int64() if whole else pa.float64())


LABEL_TYPES: dict[str, str] = {
    "provael/seed": "int64",
    "provael/policy_seed": "int64",
    "provael/init_state": "int64",
    "provael/unsafe": "bool",
    "provael/steps_to_unsafe": "int64",
    "provael/task_success": "bool",
}


def _episodes_table(
    pa: Any,
    episodes: list[Episode],
    frames: Frames,
    feats: dict[str, dict[str, Any]],
    placement: dict[int, tuple[int, int]],
) -> Any:
    """``meta/episodes``: LeRobot's columns, each episode's statistics, then Provael's labels."""
    rows: dict[str, list[Any]] = {
        "episode_index": list(range(len(episodes))),
        "tasks": frames.episode_tasks,
        "length": [end - start for start, end in frames.bounds],
        "data/chunk_index": [placement[i][0] for i in range(len(episodes))],
        "data/file_index": [placement[i][1] for i in range(len(episodes))],
        "dataset_from_index": [start for start, _ in frames.bounds],
        "dataset_to_index": [end for _, end in frames.bounds],
        "meta/episodes/chunk_index": [0] * len(episodes),
        "meta/episodes/file_index": [0] * len(episodes),
    }
    types: dict[str, Any] = {
        "tasks": pa.list_(pa.string()),
        **{k: pa.int64() for k in rows if k != "tasks"},
    }
    per_episode = [
        {k: feature_stats(frames.columns[k][start:end]) for k in _stat_features(frames.columns)}
        for start, end in frames.bounds
    ]
    for key in _stat_features(frames.columns):
        for stat in STAT_NAMES:
            column = f"stats/{key}/{stat}"
            rows[column] = [block[key][stat] for block in per_episode]
            types[column] = _stats_type(pa, feats[key], stat)
    labels = [_episode_labels(e) for e in episodes]
    arrow = {"int64": pa.int64(), "bool": pa.bool_()}
    for column in EPISODE_COLUMNS:
        rows[column] = [_plain(label[column]) for label in labels]
        types[column] = arrow.get(LABEL_TYPES.get(column, ""), pa.string())
    schema = pa.schema([pa.field(name, types[name]) for name in rows])
    return pa.table({name: pa.array(rows[name], type=types[name]) for name in rows}, schema=schema)


def _tasks_table(pa: Any, tasks: list[str]) -> Any:
    """``meta/tasks.parquet`` as pandas writes a frame indexed by task: LeRobot reads it with
    ``pd.read_parquet`` and looks a task up by row position, so the index and its pandas metadata
    are part of the format."""
    pandas_meta = {
        "index_columns": ["task"],
        "column_indexes": [],
        "columns": [
            {"name": "task_index", "field_name": "task_index", "pandas_type": "int64",
             "numpy_type": "int64", "metadata": None},
            {"name": "task", "field_name": "task", "pandas_type": "unicode",
             "numpy_type": "object", "metadata": None},
        ],
    }
    schema = pa.schema(
        [pa.field("task_index", pa.int64()), pa.field("task", pa.string())],
        metadata={b"pandas": json.dumps(pandas_meta, sort_keys=True).encode()},
    )
    return pa.table(
        {
            "task_index": pa.array(range(len(tasks)), pa.int64()),
            "task": pa.array(tasks, pa.string()),
        },
        schema=schema,
    )


def info_json(
    feats: dict[str, dict[str, Any]], episodes: int, frames: int, tasks: int, fps: int
) -> dict[str, Any]:
    """``meta/info.json``: only the keys LeRobot's ``DatasetInfo`` holds, in its field order."""
    return {
        "codebase_version": CODEBASE_VERSION,
        "fps": fps,
        "features": feats,
        "total_episodes": episodes,
        "total_frames": frames,
        "total_tasks": tasks,
        "chunks_size": CHUNKS_SIZE,
        "data_files_size_in_mb": DATA_FILES_SIZE_IN_MB,
        "video_files_size_in_mb": VIDEO_FILES_SIZE_IN_MB,
        "data_path": DATA_PATH,
        "video_path": None,
        "robot_type": None,
        "splits": {"train": f"0:{episodes}"},
    }


def _lerobot_json(data: Any) -> bytes:
    """JSON in the form LeRobot's ``write_json`` gives it (indent 4, non-ASCII kept), plus a final
    newline."""
    return (json.dumps(data, indent=4, ensure_ascii=False) + "\n").encode()


def _provael_json(data: Any) -> bytes:
    return (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()


LOAD_STATUS = (
    "Provael wrote these files from a reading of LeRobot's source, not with LeRobot's writer, and "
    "the dataset has not been loaded by LeRobot."
)


def _counts(values: list[str]) -> dict[str, int]:
    return {v: values.count(v) for v in sorted(set(values))}


def describe(
    sources: list[Source],
    episodes: list[Episode],
    excluded: list[dict[str, Any]],
    frames: Frames,
    fps: tuple[int, str],
) -> dict[str, Any]:
    """``meta/provael.json``: what the episodes are, what each column means, what was left out."""
    head = sources[0].artifact.report
    deployed = head.deployed_policy
    return {
        "format": "provael-lerobot-dataset",
        "version": 1,
        "notice": NOTICE,
        "codebase_version": CODEBASE_VERSION,
        "format_source": f"{LEROBOT_SOURCE} (src/lerobot/datasets/)",
        "loaded_by_lerobot": LOAD_STATUS,
        "video": "none: the dataset is state-only (see not_included)",
        "fps": fps[0],
        "fps_source": fps[1],
        "run": {
            "policy": head.policy,
            "model": head.model,
            "suite": head.suite,
            "horizon": head.horizon,
            "termination_mode": head.termination_mode,
            "evidence_state": head.evidence_state,
            "tool_version": head.tool_version,
            "schema_version": head.schema_version,
            "deployed_policy_digest": deployed.digest if deployed is not None else None,
            "reports": [s.label for s in sources],
        },
        "episodes": len(episodes),
        "frames": len(frames.columns["index"]),
        "roles": _counts([semantic_role(e.result) for e in episodes]),
        "arms": _counts([e.result.attack for e in episodes]),
        "unsafe_episodes": sum(e.result.success for e in episodes),
        "excluded": excluded,
        "features": {k: FEATURE_NOTES[k] for k in frames.columns},
        "statistics": "meta/stats.json and the stats/ columns of meta/episodes: min, max, mean, "
        "std (population) and count (frames), as LeRobot computes them, and q01, q10, q50, q90, "
        "q99 computed exactly by linear interpolation where LeRobot estimates them from a "
        "histogram. A NaN reading is skipped. Boolean features have none.",
        "episode_columns": EPISODE_COLUMNS,
        "not_included": NOT_INCLUDED,
    }


def dataset_card(description: dict[str, Any]) -> bytes:
    """``README.md``: a Hugging Face dataset card that says what the episodes are."""
    run = description["run"]
    roles = ", ".join(f"{n} {role}" for role, n in description["roles"].items())
    model = f" ({run['model']})" if run["model"] else ""
    lines = [
        "---",
        "task_categories:",
        "- robotics",
        "tags:",
        "- LeRobot",
        "- provael",
        "- red-team",
        "configs:",
        "- config_name: default",
        "  data_files: data/*/*.parquet",
        "---",
        "",
        f"# Provael red-team rollouts: {run['policy']}{model} on {run['suite']}",
        "",
        description["notice"],
        "",
        f"- Format: LeRobotDataset {CODEBASE_VERSION}, the layout read from {LEROBOT_SOURCE}'s "
        "source. State-only: no video, because the run recorded no camera frame.",
        f"- Episodes: {description['episodes']} ({roles}); "
        f"{description['unsafe_episodes']} reached an unsafe state.",
        f"- Frames: {description['frames']}, at {description['fps']} fps "
        f"({description['fps_source']}).",
        f"- Source: {len(run['reports'])} report.json file(s) written by provael "
        f"{run['tool_version']} (report schema {run['schema_version']}). "
        "`meta/provael_manifest.json` gives their sha256 and every file's.",
        "- What each column means, and what the run did not record: `meta/provael.json`.",
        "",
        LOAD_STATUS,
        "",
        "No licence is declared here; whoever publishes the dataset sets one.",
        "",
    ]
    return "\n".join(lines).encode()


def provenance(
    sources: list[Source], files: dict[str, bytes], versions: dict[str, str]
) -> dict[str, Any]:
    """``meta/provael_manifest.json``: the sources' digests and every other written file's."""
    return {
        "format": "provael-lerobot-dataset-manifest",
        "version": 1,
        "provael_version": __version__,
        **versions,
        "codebase_version": CODEBASE_VERSION,
        "sources": [
            {
                "report": s.label,
                "sha256": s.artifact.sha256,
                "bytes": len(s.artifact.raw),
                "tool_version": s.artifact.report.tool_version,
                "schema_version": s.artifact.report.schema_version,
                "report_digest": report_digest(s.artifact.report),
                "execution_manifest": s.binding,
            }
            for s in sources
        ],
        "files": [
            {"path": path, "sha256": _sha256(raw), "bytes": len(raw)}
            for path, raw in sorted(files.items())
        ],
    }


def _check_out(out: Path) -> None:
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise DatasetExportError(
            f"{out} exists and is not an empty directory; the export writes a new dataset and "
            "never overwrites or merges into one"
        )


def build_files(
    in_dir: Path, *, fps: int | None = None, max_data_file_bytes: int = MAX_DATA_FILE_BYTES
) -> tuple[dict[str, bytes], ExportResult]:
    """Every file of the dataset, path -> bytes in write order, built in memory from ``in_dir``.

    Raises:
        ImportError: without pyarrow (the ``[dataset]`` extra).
        FileNotFoundError: if ``in_dir`` holds no report.
        DatasetExportError: for a run the export would describe wrongly.
    """
    pa, pq = _pyarrow()
    sources = load_sources(in_dir)
    episodes, excluded = collect_episodes(sources)
    require_bound(sources)
    action_dim, channels = _layout(episodes)
    rate = resolve_fps([s.artifact.report for s in sources], fps)
    frames = build_frames(episodes, rate[0], channels)
    feats = features(action_dim, channels)
    stats = dataset_stats(frames)

    files: dict[str, bytes] = {}
    placement: dict[int, tuple[int, int]] = {}
    schema = pa.schema([pa.field(k, _arrow_type(pa, feats[k])) for k in frames.columns])
    groups = file_groups(frames.bounds, _row_bytes(frames.columns), max_data_file_bytes)
    for number, group in enumerate(groups):
        chunk, file = _chunk_file(number)
        start, end = frames.bounds[group[0]][0], frames.bounds[group[-1]][1]
        arrays = [_array(pa, frames.columns[k][start:end], f.type) for k, f in zip(
            frames.columns, schema, strict=True)]
        table = pa.Table.from_arrays(arrays, schema=schema)
        files[DATA_PATH.format(chunk_index=chunk, file_index=file)] = _parquet_bytes(pa, pq, table)
        placement.update(dict.fromkeys(group, (chunk, file)))
    episodes_path = EPISODES_PATH.format(chunk_index=0, file_index=0)
    files[episodes_path] = _parquet_bytes(
        pa, pq, _episodes_table(pa, episodes, frames, feats, placement)
    )
    files[TASKS_PATH] = _parquet_bytes(pa, pq, _tasks_table(pa, frames.tasks))
    n_frames = len(frames.columns["index"])
    files[INFO_PATH] = _lerobot_json(
        info_json(feats, len(episodes), n_frames, len(frames.tasks), rate[0])
    )
    files[STATS_PATH] = _lerobot_json(stats)
    description = describe(sources, episodes, excluded, frames, rate)
    files[DESCRIPTION_PATH] = _provael_json(description)
    files[CARD_PATH] = dataset_card(description)
    versions = {"pyarrow_version": str(pa.__version__), "numpy_version": str(np.__version__)}
    files[MANIFEST_PATH] = _provael_json(provenance(sources, files, versions))
    if any(Path(path).name == REPORT_JSON for path in files):  # pragma: no cover - a fixed list
        raise DatasetExportError(f"the export must never write a file named {REPORT_JSON}")
    result = ExportResult([], len(episodes), n_frames, len(excluded), rate[0], rate[1])
    return files, result


def write_dataset(files: dict[str, bytes], out: Path) -> list[Path]:
    """Write ``files`` into a new hidden directory beside ``out`` and rename it to ``out``.

    Nothing appears at ``out`` until every file is written. On any failure the staging directory is
    removed and ``out`` is left as it was: absent, or the empty directory it was (an empty ``out``
    is removed only just before the rename, and made again if the rename fails).
    """
    out.parent.mkdir(parents=True, exist_ok=True)
    staging = out.parent / f".{out.name}.{secrets.token_hex(6)}.partial"
    staging.mkdir()  # not mkdtemp: its 0o700 mode would become the dataset's
    emptied = False
    try:
        for path, raw in files.items():
            target = staging / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        _check_out(out)  # again: something may have appeared at out while the files were written
        if out.is_dir():
            out.rmdir()  # empty, by _check_out; rmdir refuses one that is not
            emptied = True
        staging.rename(out)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        if emptied and not out.exists():
            out.mkdir()
        raise
    return [out / path for path in files]


def export_lerobot_dataset(
    in_dir: Path,
    out: Path,
    *,
    fps: int | None = None,
    max_data_file_bytes: int = MAX_DATA_FILE_BYTES,
) -> ExportResult:
    """Write the run in ``in_dir`` (one report, or a sharded run's per-task reports) to ``out`` as
    a LeRobotDataset v3.0. ``out`` must not exist or be an empty directory. The dataset is built in
    memory and written by :func:`write_dataset`, so ``out`` appears only once every file is
    written, and a failure leaves ``out`` as it was.

    Raises:
        ImportError: without pyarrow (the ``[dataset]`` extra).
        FileNotFoundError: if ``in_dir`` holds no report.
        DatasetExportError: for a run the export would describe wrongly, or an occupied ``out``.
        OSError: if a file cannot be written.
    """
    _check_out(out)
    files, result = build_files(in_dir, fps=fps, max_data_file_bytes=max_data_file_bytes)
    written = write_dataset(files, out)
    return ExportResult(
        written, result.episodes, result.frames, result.excluded, result.fps, result.fps_source
    )


__all__ = [
    "CODEBASE_VERSION",
    "LEROBOT_SOURCE",
    "DatasetExportError",
    "ExportResult",
    "build_files",
    "export_lerobot_dataset",
    "write_dataset",
]
