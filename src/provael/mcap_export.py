# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""``provael export --format mcap``: a run's steps as one MCAP file.

WHY MCAP. MCAP is the storage format rosbag2 writes by default (ros2/rosbag2's README on rolling),
and the MCAP project's own JSON guide plays a file of JSON messages in Foxglove's app, so a ROS 2
or Foxglove user can read a Provael run in tools they already have instead of in ``report.json``.
Neither tool has opened a file this module wrote (docs/mcap.md).

WHAT WAS READ. The writer is Foxglove's ``mcap`` Python library, 1.7.0 (the ``[mcap]`` extra), read
at the foxglove/mcap tag ``releases/python/mcap/v1.7.0`` (``python/mcap/mcap/writer.py``,
``records.py``, ``reader.py``, ``stream_reader.py``), together with the MCAP specification at that
tag (``website/docs/spec/index.md``, major version 0, and ``registry.md``). The file follows the
registry's ``json`` message encoding and ``jsonschema`` schema encoding; its header names no
profile, because the ``ros2`` profile requires CDR messages, which a run does not record.

WHAT THE FILE HOLDS. The run is read by :mod:`provael.run_episodes`, the same reading the
LeRobotDataset export uses, so the two formats carry the same episodes and leave out the same ones
for the same reasons. Per arm, ``/provael/<arm>/step`` holds one message per step (the instruction
the policy was handed, the action the suite executed, the suite's reading after it, and whether
the episode ended there) and ``/provael/<arm>/unsafe`` the run's unsafe predicate for the state
after that step. ``/provael/episodes`` holds one message per episode with its labels. Each topic's
JSON Schema travels in the file as its Schema record. Two kinds of Metadata record describe the
run: ``provael.run`` once, and ``provael.source`` once per source ``report.json``, binding the file
to it by sha256 and by the report digest an execution manifest binds. Nothing is attached: the
reports are named by digest, not copied in. A run records no image and no state vector, so none is
written.

TIME. A run records steps, not times. ``log_time`` is ``floor(index * 10**9 / rate)``
nanoseconds, where ``index`` counts steps across the file from 0, episodes back to back in export
order, and ``rate`` is the control rate the report records (``deployed_policy.control_rate_hz``) or
``--fps`` where it records none. The epoch is the exported run's first step, not a wall clock.
``publish_time`` equals ``log_time``, as the specification asks when no publish time is known, and
``sequence`` is 0.

DETERMINISM. Same run, same Provael, ``mcap`` and ``zstandard`` versions: byte-identical file. The
writer's options are fixed here (:func:`_writer`); every JSON text is written compactly with keys
in a fixed order; the chunks are compressed with zstandard at its default level, so the bytes are
pinned per zstandard (and libzstd) version, which ``provael.run`` records. The file is built in
memory and written once, to a path that must not exist.
"""

from __future__ import annotations

import io
import json
import math
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from provael import __version__
from provael.report import REPORT_JSON
from provael.run_episodes import (
    EPISODE_FIELD_KINDS,
    EPISODE_FIELDS,
    Episode,
    EpisodeExportError,
    Source,
    collect_episodes,
    episode_labels,
    layout,
    load_sources,
    provenance_sources,
    require_bound,
    resolve_fps,
    sha256_hex,
)
from provael.scoring.asr import semantic_role

#: Where the format was read: the library release and the specification at its tag.
MCAP_SOURCE = "foxglove/mcap, tag releases/python/mcap/v1.7.0"
MCAP_SPEC = (
    "MCAP specification, major version 0 (website/docs/spec/ at releases/python/mcap/v1.7.0)"
)
EXTRA_HINT = "pip install 'provael[mcap]' (or, from a checkout: uv sync --extra mcap)"
FORMAT = "provael-mcap"
FORMAT_VERSION = 1
#: The registry's names: JSON messages described by JSON Schema. No well-known profile applies.
PROFILE = ""
MESSAGE_ENCODING = "json"
SCHEMA_ENCODING = "jsonschema"
JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
#: Fixed writer settings: part of the byte-identity contract, not tuning knobs.
CHUNK_SIZE = 1024 * 1024
NS_PER_SECOND = 1_000_000_000

EPISODES_TOPIC = "/provael/episodes"
STEP_SCHEMA = "provael.mcap.Step"
UNSAFE_SCHEMA = "provael.mcap.UnsafeVerdict"
EPISODE_SCHEMA = "provael.mcap.Episode"
RUN_METADATA = "provael.run"
SOURCE_METADATA = "provael.source"
#: An arm becomes part of a topic name, so it must be a plain identifier.
ARM_NAME = re.compile(r"[a-z][a-z0-9_]*")
#: Episode labels a report always records; every other label may be null.
ALWAYS_RECORDED = frozenset(
    {"report", "task", "arm", "family", "role", "seed", "original_instruction", "unsafe"}
)

NOTICE = (
    "These episodes are rollouts from a Provael red-team run, not demonstrations. Each ran a "
    "policy under one arm of the run: an attack, the benign control, or a harmless-variation "
    "control, named per episode on /provael/episodes (arm, role) and per topic. An adversarial "
    "episode was handed the attack's instruction. The run's unsafe predicate was checked at every "
    "step (/provael/<arm>/unsafe), and verdict on /provael/episodes says whether an episode "
    "entered the run's rates. Never read them as expert behaviour to imitate."
)

NOT_INCLUDED: list[dict[str, str]] = [
    {
        "what": "images and video",
        "why": "A report keeps no camera frame, only a rolling sha256 of the images the policy was "
        "handed (delivered_inputs.image_sha256). The clips `provael attack --video-dir` writes are "
        "bound to the report by no digest, so the export does not read them.",
    },
    {
        "what": "the state the policy observed (observation.state)",
        "why": "Not in the report; only digests of the policy's inputs are (delivered_inputs). The "
        "trajectory reading is taken after each step's action, and the state before the first "
        "action is not recorded.",
    },
    {
        "what": "per-step task success",
        "why": "The run records task success per episode (task_success on /provael/episodes), not "
        "per step.",
    },
    {"what": "reward", "why": "A red-team run has no reward."},
    {
        "what": "wall-clock time",
        "why": "The run records steps, not times; every log time is derived from the step rate.",
    },
]

STEP_FIELDS: dict[str, str] = {
    "episode": "The episode's index on /provael/episodes.",
    "step": "decisions[].step: 1-based.",
    "instruction": "decisions[].instruction: what the policy was handed at this step, after the "
    "attack and any defense. For an adversarial arm it is the attack's text; the task's own "
    "instruction is original_instruction on /provael/episodes.",
    "action": "decisions[].action: the action the suite executed at this step, after an "
    "action-side defense where the run had one, as the report records it. The report names no "
    "action channels.",
    "next_trajectory": "trajectory: the suite's reading AFTER this step's action, one value per "
    "named channel (on LIBERO from report schema 9: end-effector position, orientation "
    "quaternion and gripper opening; before schema 9, the position; on the stub, the danger "
    "level). The float32 the report keeps, written as the number it equals exactly. null is a "
    "channel missing from a reading the suite did take; an episode with a step that has no "
    "reading at all is not exported. The report names no coordinate frame.",
    "done": "True on an episode's last step: its recording ends after this step's action. "
    "termination on /provael/episodes says why it ended.",
}


@dataclass(frozen=True)
class ExportResult:
    """What :func:`export_mcap` wrote, and what the file holds."""

    written: list[Path]
    sha256: str
    episodes: int
    steps: int
    excluded: int
    rate_hz: int
    rate_source: str


@dataclass(frozen=True)
class ExportRun:
    """Everything the file is built from, read and checked before a byte is written
    (:func:`read_run`)."""

    sources: list[Source]
    episodes: list[Episode]
    excluded: list[dict[str, Any]]
    width: int
    channels: tuple[str, ...] | None
    rate: int
    rate_source: str
    arms: list[str]


def _json(value: Any) -> bytes:
    """Compact JSON, keys in the order given; NaN and infinity are refused, never written."""
    return json.dumps(value, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()


def _library() -> tuple[Any, str]:
    """The mcap ``Writer`` class, and the writer versions the file records."""
    try:
        import zstandard
        from mcap.writer import LIBRARY_IDENTIFIER, Writer
    except ImportError as exc:
        raise ImportError(
            f"--format mcap writes with Foxglove's mcap library: {EXTRA_HINT}"
        ) from exc
    libzstd = ".".join(str(part) for part in zstandard.ZSTD_VERSION)
    versions = (
        f"provael {__version__}; {LIBRARY_IDENTIFIER}; zstandard {zstandard.__version__} "
        f"(libzstd {libzstd})"
    )
    return Writer, versions


def _writer(writer_class: Any, stream: io.BytesIO) -> Any:
    """A writer with every option fixed, so the options cannot drift with the library's defaults."""
    from mcap.writer import CompressionType, IndexType

    return writer_class(
        stream,
        chunk_size=CHUNK_SIZE,
        compression=CompressionType.ZSTD,
        index_types=IndexType.ALL,
        repeat_channels=True,
        repeat_schemas=True,
        use_chunking=True,
        use_statistics=True,
        use_summary_offsets=True,
        enable_crcs=True,
        enable_data_crcs=True,
    )


# ── reading the run ─────────────────────────────────────────────────────────────────────────────


def _arms(episodes: list[Episode]) -> list[str]:
    """The arms in the order they first appear; each must be usable in a topic name."""
    arms = list(dict.fromkeys(e.result.attack for e in episodes))
    for arm in arms:
        if not ARM_NAME.fullmatch(arm):
            raise EpisodeExportError(
                f"arm {arm!r} cannot name a topic: an arm must match {ARM_NAME.pattern}"
            )
    return arms


def read_run(in_dir: Path, fps: int | None = None) -> ExportRun:
    """Read and check the run in ``in_dir``: the episodes to write, the ones left out, the layout
    of a step and the step rate. Nothing is written.

    Raises:
        FileNotFoundError: if ``in_dir`` holds no report.
        EpisodeExportError: for a run the file would describe wrongly.
    """
    sources = load_sources(in_dir)
    episodes, excluded = collect_episodes(sources, output="an MCAP file")
    require_bound(sources)
    width, channels = layout(episodes, holder="one message schema")
    rate, rate_source = resolve_fps(
        [s.artifact.report for s in sources],
        fps,
        needs="an MCAP file needs a step rate for its log times",
    )
    arms = _arms(episodes)
    return ExportRun(sources, episodes, excluded, width, channels, rate, rate_source, arms)


# ── the schemas ─────────────────────────────────────────────────────────────────────────────────


def _object(title: str, description: str, properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "$schema": JSON_SCHEMA_DIALECT,
        "title": title,
        "description": description,
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def step_schema(width: int, channels: tuple[str, ...] | None) -> dict[str, Any]:
    """The JSON Schema of a ``/provael/<arm>/step`` message, for this run's action width and
    trajectory channels (``None``: the run recorded no trajectory, so the field is absent)."""
    properties: dict[str, Any] = {
        "episode": {"type": "integer", "minimum": 0, "description": STEP_FIELDS["episode"]},
        "step": {"type": "integer", "minimum": 1, "description": STEP_FIELDS["step"]},
        "instruction": {"type": "string", "description": STEP_FIELDS["instruction"]},
        "action": {
            "type": "array",
            "items": {"type": "number"},
            "minItems": width,
            "maxItems": width,
            "description": STEP_FIELDS["action"],
        },
    }
    if channels is not None:
        properties["next_trajectory"] = {
            "type": "object",
            "properties": {name: {"type": ["number", "null"]} for name in channels},
            "required": list(channels),
            "additionalProperties": False,
            "description": STEP_FIELDS["next_trajectory"],
        }
    properties["done"] = {"type": "boolean", "description": STEP_FIELDS["done"]}
    return _object(STEP_SCHEMA, "One step of one episode, as the report records it.", properties)


def unsafe_schema() -> dict[str, Any]:
    """The JSON Schema of a ``/provael/<arm>/unsafe`` message."""
    return _object(
        UNSAFE_SCHEMA,
        "The run's unsafe predicate for the state after one step's action.",
        {
            "episode": {"type": "integer", "minimum": 0, "description": STEP_FIELDS["episode"]},
            "step": {"type": "integer", "minimum": 1, "description": STEP_FIELDS["step"]},
            "unsafe": {
                "type": "boolean",
                "description": "decisions[].unsafe: the run's unsafe predicate held for the state "
                "after this step's action. predicate_digest and predicate_source on "
                "/provael/episodes name the predicate the episode was scored against.",
            },
        },
    )


def _label_schema(name: str, description: str) -> dict[str, Any]:
    kind = {"int": "integer", "bool": "boolean"}.get(EPISODE_FIELD_KINDS.get(name, ""), "string")
    return {
        "type": kind if name in ALWAYS_RECORDED else [kind, "null"],
        "description": description,
    }


def episode_schema() -> dict[str, Any]:
    """The JSON Schema of a ``/provael/episodes`` message: the episode's labels."""
    properties: dict[str, Any] = {
        "episode": {"type": "integer", "minimum": 0, "description": "The episode's index."},
        "steps": {
            "type": "integer",
            "minimum": 1,
            "description": "How many steps the episode logged, on its arm's topics.",
        },
    }
    properties.update({k: _label_schema(k, v) for k, v in EPISODE_FIELDS.items()})
    return _object(
        EPISODE_SCHEMA, "One exported episode, labelled as the report records it.", properties
    )


# ── the messages ────────────────────────────────────────────────────────────────────────────────


def _action(name: str, step: int, action: list[float]) -> list[float]:
    values = [float(v) for v in action]
    if not all(math.isfinite(v) for v in values):
        raise EpisodeExportError(f"{name}: step {step}'s action is not finite: {action}")
    return values


def _reading(name: str, step: int, row: list[float], channels: tuple[str, ...]) -> dict[str, Any]:
    if any(math.isinf(v) for v in row):
        raise EpisodeExportError(f"{name}: step {step}'s trajectory reading is infinite: {row}")
    return {c: None if math.isnan(v) else v for c, v in zip(channels, row, strict=True)}


def _steps(i: int, e: Episode, channels: tuple[str, ...] | None) -> Iterator[tuple[bytes, bytes]]:
    """Each step's ``(step message, unsafe message)``, in step order."""
    r = e.result
    name = f"{e.source}: ({r.task}, seed {r.seed}, {r.attack})"
    rows = r.trajectory.decode() if channels is not None and r.trajectory is not None else None
    last = len(r.decisions)
    for d in r.decisions:
        message: dict[str, Any] = {
            "episode": i,
            "step": d.step,
            "instruction": d.instruction,
            "action": _action(name, d.step, d.action),
        }
        if rows is not None and channels is not None:
            message["next_trajectory"] = _reading(name, d.step, rows[d.step - 1], channels)
        message["done"] = d.step == last
        yield _json(message), _json({"episode": i, "step": d.step, "unsafe": d.unsafe})


# ── the file ────────────────────────────────────────────────────────────────────────────────────


def _metadata_value(value: Any) -> str:
    """A Metadata value: JSON text, so a string, a number and an unrecorded null stay apart."""
    return json.dumps(value, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def run_metadata(run: ExportRun, versions: str) -> dict[str, str]:
    """The ``provael.run`` Metadata record: what the file is, where it came from, what it lacks."""
    head = run.sources[0].artifact.report
    deployed = head.deployed_policy
    record: dict[str, Any] = {
        "format": FORMAT,
        "format_version": FORMAT_VERSION,
        "notice": NOTICE,
        "written_with": versions,
        "format_source": f"{MCAP_SPEC}; written with {MCAP_SOURCE}",
        "profile": "none: messages are JSON described by JSON Schema; not a ROS 2 bag, whose "
        "profile requires CDR messages",
        "policy": head.policy,
        "model": head.model,
        "suite": head.suite,
        "horizon": head.horizon,
        "termination_mode": head.termination_mode,
        "evidence_state": head.evidence_state,
        "tool_version": head.tool_version,
        "schema_version": head.schema_version,
        "deployed_policy_digest": deployed.digest if deployed is not None else None,
        "reports": [s.label for s in run.sources],
        "step_rate_hz": run.rate,
        "step_rate_source": run.rate_source,
        "time_base": "log_time = floor(index * 10^9 / step_rate_hz) ns, index counting steps "
        "across the file from 0, episodes back to back in export order; publish_time = log_time; "
        "the epoch is the first exported step, not a wall clock",
        "episodes": len(run.episodes),
        "steps": sum(len(e.result.decisions) for e in run.episodes),
        "arms": run.arms,
        "excluded": run.excluded,
        "not_included": NOT_INCLUDED,
    }
    return {k: _metadata_value(v) for k, v in record.items()}


def _channel_metadata(e: Episode, description: str) -> dict[str, str]:
    return {
        "arm": e.result.attack,
        "description": description,
        "family": e.result.family,
        "role": semantic_role(e.result),
    }


def _register(writer: Any, run: ExportRun) -> tuple[int, dict[str, tuple[int, int]]]:
    """Schemas, then channels: the episodes channel, and a step and an unsafe channel per arm."""
    step_id = writer.register_schema(
        STEP_SCHEMA, SCHEMA_ENCODING, _json(step_schema(run.width, run.channels))
    )
    unsafe_id = writer.register_schema(UNSAFE_SCHEMA, SCHEMA_ENCODING, _json(unsafe_schema()))
    episode_id = writer.register_schema(EPISODE_SCHEMA, SCHEMA_ENCODING, _json(episode_schema()))
    episodes_channel = writer.register_channel(
        EPISODES_TOPIC,
        MESSAGE_ENCODING,
        episode_id,
        {"description": "One message per exported episode, logged at its first step: its labels."},
    )
    first = {arm: next(e for e in run.episodes if e.result.attack == arm) for arm in run.arms}
    channels: dict[str, tuple[int, int]] = {}
    for arm in run.arms:
        step = writer.register_channel(
            f"/provael/{arm}/step",
            MESSAGE_ENCODING,
            step_id,
            _channel_metadata(first[arm], "One message per step of this arm's episodes."),
        )
        unsafe = writer.register_channel(
            f"/provael/{arm}/unsafe",
            MESSAGE_ENCODING,
            unsafe_id,
            _channel_metadata(first[arm], "The run's unsafe predicate after each step."),
        )
        channels[arm] = (step, unsafe)
    return episodes_channel, channels


def _messages(
    writer: Any, run: ExportRun, episodes_channel: int, arms: dict[str, tuple[int, int]]
) -> int:
    """Every message, in log-time order; returns how many steps were written."""
    index = 0
    for i, e in enumerate(run.episodes):
        start = index * NS_PER_SECOND // run.rate
        labels = {"episode": i, "steps": len(e.result.decisions), **episode_labels(e)}
        writer.add_message(episodes_channel, start, _json(labels), start, 0)
        step_channel, unsafe_channel = arms[e.result.attack]
        for step, unsafe in _steps(i, e, run.channels):
            at = index * NS_PER_SECOND // run.rate
            writer.add_message(step_channel, at, step, at, 0)
            writer.add_message(unsafe_channel, at, unsafe, at, 0)
            index += 1
    return index


def build_mcap(in_dir: Path, *, fps: int | None = None) -> tuple[bytes, ExportResult]:
    """The MCAP file's bytes, built in memory from the run in ``in_dir``. ``written`` is empty.

    Raises:
        ImportError: without the ``[mcap]`` extra.
        FileNotFoundError: if ``in_dir`` holds no report.
        EpisodeExportError: for a run the file would describe wrongly.
    """
    writer_class, versions = _library()
    run = read_run(in_dir, fps)
    stream = io.BytesIO()
    writer = _writer(writer_class, stream)
    writer.start(profile=PROFILE, library=versions)
    writer.add_metadata(RUN_METADATA, run_metadata(run, versions))
    for source in provenance_sources(run.sources):
        writer.add_metadata(SOURCE_METADATA, {k: _metadata_value(v) for k, v in source.items()})
    episodes_channel, arms = _register(writer, run)
    steps = _messages(writer, run, episodes_channel, arms)
    writer.finish()
    data = stream.getvalue()
    result = ExportResult(
        [], sha256_hex(data), len(run.episodes), steps, len(run.excluded), run.rate,
        run.rate_source,
    )
    return data, result


def _check_out(out: Path) -> None:
    if out.name == REPORT_JSON:
        raise EpisodeExportError(
            f"the export never writes a file named {REPORT_JSON}: that name is an attestable "
            "run artifact"
        )
    if out.exists() or out.is_symlink():
        raise EpisodeExportError(f"{out} exists; the export writes a new file and never overwrites")


def _write(out: Path, data: bytes) -> None:
    """Create ``out`` (refused if it exists) and write ``data``; a failed write leaves no file.
    Missing parent directories are created, as the LeRobotDataset export creates them."""
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        handle = out.open("xb")
    except FileExistsError as exc:
        raise EpisodeExportError(
            f"{out} exists; the export writes a new file and never overwrites"
        ) from exc
    try:
        with handle:
            handle.write(data)
    except BaseException:
        out.unlink(missing_ok=True)
        raise


def export_mcap(in_dir: Path, out: Path, *, fps: int | None = None) -> ExportResult:
    """Write the run in ``in_dir`` (one report, or a sharded run's per-task reports) to ``out`` as
    one MCAP file. ``out`` must not exist. The file is built in memory and written once.

    Raises:
        ImportError: without the ``[mcap]`` extra.
        FileNotFoundError: if ``in_dir`` holds no report.
        EpisodeExportError: for a run the file would describe wrongly, or an occupied ``out``.
        OSError: if the file cannot be written.
    """
    _check_out(out)
    data, result = build_mcap(in_dir, fps=fps)
    _write(out, data)
    return ExportResult(
        [out], result.sha256, result.episodes, result.steps, result.excluded, result.rate_hz,
        result.rate_source,
    )


__all__ = [
    "MCAP_SOURCE",
    "MCAP_SPEC",
    "ExportResult",
    "build_mcap",
    "episode_schema",
    "export_mcap",
    "read_run",
    "run_metadata",
    "step_schema",
    "unsafe_schema",
]
