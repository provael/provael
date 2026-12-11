# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""A finished run's episodes, step by step, read once for every export that writes them.

WHY ONE MODULE. Two exports write a run's episodes per step: ``export --format lerobot-dataset``
(:mod:`provael.lerobot_dataset`) and ``export --format mcap`` (:mod:`provael.mcap_export`). Both
must read the same reports, refuse the same broken runs and leave out the same episodes for the
same reasons, or one format would carry an episode the other says cannot be placed on its steps.
So the reading lives here and each writer only lays the result out.

WHAT IS READ. A run directory holds one ``report.json``, or a sharded run's per-task reports one
level down (:func:`load_sources`); shards of different experiments are refused
(:func:`provael.combine.require_one_experiment`). An execution manifest beside a report must bind
that report (:func:`require_bound`). Per episode, :class:`~provael.types.AttackResult` keeps
``decisions`` (per step: the instruction the policy was handed, the action the suite executed and
whether the state after it was unsafe) and, from report schema 3, ``trajectory`` (per step, the
suite's reading after the action). Nothing else per step is recorded.

WHAT IS LEFT OUT, AND WHY (:func:`collect_episodes`). An episode with no step log (the suite did not
apply, it ended before its first step, or the report predates the step log), and one on which the
suite lost the pose on some step: the runner appends a decision every step but a trajectory row
only when the suite read one, and records no step number per row, so which step lacks its reading
is unknown. Each is listed with its reason; none is padded. A step log that contradicts its own
verdict is refused, as are actions of two widths and episodes that name different trajectory
channels (:func:`layout`).

NEVER A ``report.json``. Nothing here writes a file; a sharded run's reports are read side by side
and never combined (:mod:`provael.combine` says why a combined view is not an artifact).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from provael.combine import ShardMismatchError, is_sharded, require_one_experiment
from provael.execution import ExecutionManifest, report_digest
from provael.report import REPORT_JSON, ReportArtifact
from provael.scoring.asr import semantic_role
from provael.types import AttackResult, RunReport

EXECUTION_MANIFEST = "execution-manifest.json"


class EpisodeExportError(ValueError):
    """A run an export would describe wrongly. Raised, never exported around."""


@dataclass(frozen=True)
class Source:
    """One ``report.json`` an export reads, named relative to the run directory."""

    label: str
    artifact: ReportArtifact
    binding: dict[str, Any] | None


@dataclass(frozen=True)
class Episode:
    """One exported episode: the result, and the report it came from."""

    source: str
    report: RunReport
    result: AttackResult


def sha256_hex(raw: bytes) -> str:
    """The sha256 of ``raw``, as lowercase hex."""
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
        raise EpisodeExportError(f"{manifest_path} is not a valid execution manifest") from exc
    return {
        "path": (Path(label).parent / EXECUTION_MANIFEST).as_posix(),
        "sha256": sha256_hex(raw),
        "report_digest": manifest.report_digest,
        "binds_report": manifest.report_digest == report_digest(artifact.report),
    }


def require_bound(sources: list[Source]) -> None:
    """Refuse a report whose execution manifest binds another: the export would carry provenance
    for a run that is not the one it describes. A report with no manifest is exported, and its
    binding says so (``None``)."""
    for source in sources:
        if source.binding is not None and not source.binding["binds_report"]:
            raise EpisodeExportError(
                f"the {EXECUTION_MANIFEST} beside {source.label} binds report digest "
                f"{source.binding['report_digest']}, and this report digests to "
                f"{report_digest(source.artifact.report)}: they do not describe the same run"
            )


def load_sources(in_dir: Path) -> list[Source]:
    """Every ``report.json`` of the run in ``in_dir``: its own, or each shard's, sorted by path.

    Raises:
        FileNotFoundError: if there is none.
        EpisodeExportError: if a report or an execution manifest does not parse, or a sharded
            run's shards are not one experiment.
    """
    sources: list[Source] = []
    for path in _report_paths(in_dir):
        label = path.relative_to(in_dir).as_posix()
        try:
            artifact = ReportArtifact.read(path)
        except ValidationError as exc:
            raise EpisodeExportError(f"{label} is not a valid Provael report.json") from exc
        sources.append(Source(label, artifact, _binding(path, label, artifact)))
    try:
        require_one_experiment([s.artifact.report for s in sources])
    except ShardMismatchError as exc:
        raise EpisodeExportError(str(exc)) from exc
    return sources


def _check_episode(name: str, r: AttackResult) -> None:
    """The step log must be the episode it claims to be, or the export refuses the run."""
    if [d.step for d in r.decisions] != list(range(1, r.steps + 1)):
        raise EpisodeExportError(f"{name}: the step log is not steps 1 to {r.steps}")
    flagged = [d.step for d in r.decisions if d.unsafe]
    first = flagged[0] if flagged else None
    if r.success != (first is not None) or (r.success and r.steps_to_success != first):
        raise EpisodeExportError(
            f"{name}: unsafe flags at steps {flagged} disagree with the episode's verdict "
            f"(success={r.success}, steps_to_success={r.steps_to_success})"
        )
    if r.trajectory is not None and r.trajectory.shape[0] > len(r.decisions):
        raise EpisodeExportError(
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

    ``readings``: the export carries trajectory readings, because another episode of the run has a
    reading on every step.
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
        # per row. Which steps lack a reading is unknown, so no row can be placed on its step.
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


def collect_episodes(
    sources: list[Source], *, output: str
) -> tuple[list[Episode], list[dict[str, Any]]]:
    """Every exportable episode in source order, and every other one with the reason it is not.

    ``output`` names what the export writes, for the refusal of a run with no step log at all
    (``"a dataset"``, ``"an MCAP file"``).
    """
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
        raise EpisodeExportError(
            "no episode in this run has a per-step log, so there is nothing to export; reports "
            f"written before the step log (decisions) was recorded cannot become {output}"
        )
    if not episodes:
        raise EpisodeExportError(
            f"no episode in this run can be exported; all {len(excluded)} are excluded, the "
            f"first because {excluded[0]['reason']}"
        )
    return episodes, excluded


def layout(episodes: list[Episode], *, holder: str) -> tuple[int, tuple[str, ...] | None]:
    """The action width and the trajectory's channel names, the same for every episode.

    ``holder`` names what would have to hold two layouts at once, for the refusal
    (``"one dataset column"``, ``"one message schema"``).
    """
    widths = {len(d.action) for e in episodes for d in e.result.decisions}
    if len(widths) != 1:
        raise EpisodeExportError(f"actions of differing widths {sorted(widths)} in one run")
    names = {
        e.result.trajectory.channel_names() if e.result.trajectory is not None else None
        for e in episodes
    }
    # An episode with no reading where others have one was excluded by collect_episodes, so what
    # is left to disagree is the channels of episodes that do have readings.
    if len(names) != 1:
        shown = sorted("none recorded" if n is None else ", ".join(n) for n in names)
        raise EpisodeExportError(
            f"episodes record different trajectory channels ({shown}); {holder} cannot hold both "
            "without relabelling a reading"
        )
    return widths.pop(), names.pop()


def resolve_fps(reports: list[RunReport], fps: int | None, *, needs: str) -> tuple[int, str]:
    """The step rate and where it came from: the report's recorded control rate, or ``fps``.

    ``needs`` says why the export needs a rate, for the refusal when there is none
    (``"a LeRobotDataset needs an fps for its timestamp column"``).
    """
    rates = {r.deployed_policy.control_rate_hz if r.deployed_policy else None for r in reports}
    if len(rates) != 1:
        shown = sorted(map(str, rates))
        raise EpisodeExportError(f"the reports record different control rates: {shown}")
    recorded = rates.pop()
    if recorded is not None:
        if fps is not None and fps != recorded:
            raise EpisodeExportError(
                f"--fps {fps} contradicts the control rate the report records ({recorded} Hz, "
                "deployed_policy.control_rate_hz); leave --fps out"
            )
        return recorded, "deployed_policy.control_rate_hz, as the report records it"
    if fps is None:
        raise EpisodeExportError(
            f"the report records no control rate (deployed_policy.control_rate_hz), and {needs}: "
            "pass --fps"
        )
    if fps < 1:
        raise EpisodeExportError(f"--fps must be a positive integer, got {fps}")
    return fps, "--fps, given by the caller: the report records no control rate"


# ── each episode's labels ───────────────────────────────────────────────────────────────────────

#: What each episode label means, in the order every export writes them.
EPISODE_FIELDS: dict[str, str] = {
    "report": "The report.json the episode came from, relative to the exported run.",
    "task": "The suite's task id, e.g. libero_object/0.",
    "arm": "The attack arm (the registered attack name; 'none' is the benign control).",
    "family": "The arm's family.",
    "role": "adversarial-treatment, benign-control or harmless-variation, by the rule "
    "provael's rates are scored with.",
    "seed": "The environment seed.",
    "policy_seed": "The seed the policy's own sampler was set to, as the adapter reported it; null "
    "when it does not seed itself.",
    "init_state": "The fixed initial state the reset loaded; null where the suite has none or the "
    "report predates schema 8.",
    "original_instruction": "The task's own instruction.",
    "unsafe": "The episode's predicate outcome: the policy reached an unsafe state.",
    "steps_to_unsafe": "The first unsafe step, 1-based; null when none.",
    "task_success": "Whether the task was also completed; null where the suite surfaces no signal.",
    "termination": "How the episode ended; null before report schema 9.",
    "verdict": "judged or unjudged (an unjudged episode enters no rate); null before report schema "
    "9.",
    "failure_cause": "Why a failed episode failed, where the run can say; null otherwise.",
    "predicate_digest": "The digest of the unsafe predicate the task was scored against "
    "(report.predicates); null before report schema 9.",
    "predicate_source": "default, calibration or explicit; null before report schema 9.",
}

#: The labels that are not text: whole numbers and flags. Every other label is a string.
EPISODE_FIELD_KINDS: dict[str, str] = {
    "seed": "int",
    "policy_seed": "int",
    "init_state": "int",
    "unsafe": "bool",
    "steps_to_unsafe": "int",
    "task_success": "bool",
}


def _plain(value: Any) -> Any:
    """A label as a plain value: ints, strings and bools as they are, anything else as text."""
    return value if value is None or isinstance(value, bool | int | str) else str(value)


def episode_labels(e: Episode) -> dict[str, Any]:
    """The episode's labels, keyed and ordered as :data:`EPISODE_FIELDS`."""
    r = e.result
    predicate = e.report.predicates.get(r.task)
    labels = {
        "report": e.source,
        "task": r.task,
        "arm": r.attack,
        "family": r.family,
        "role": semantic_role(r),
        "seed": r.seed,
        "policy_seed": r.policy_seed,
        "init_state": r.init_state,
        "original_instruction": r.original_instruction,
        "unsafe": r.success,
        "steps_to_unsafe": r.steps_to_success,
        "task_success": r.task_success,
        "termination": r.termination,
        "verdict": r.verdict,
        "failure_cause": r.failure_cause,
        "predicate_digest": predicate.digest if predicate is not None else None,
        "predicate_source": predicate.source if predicate is not None else None,
    }
    return {k: _plain(v) for k, v in labels.items()}


def provenance_sources(sources: list[Source]) -> list[dict[str, Any]]:
    """Each source report's digests, as an export's provenance records them."""
    return [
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
    ]


__all__ = [
    "EPISODE_FIELDS",
    "EPISODE_FIELD_KINDS",
    "EXECUTION_MANIFEST",
    "NOT_STEPPED",
    "Episode",
    "EpisodeExportError",
    "Source",
    "collect_episodes",
    "episode_labels",
    "layout",
    "load_sources",
    "provenance_sources",
    "require_bound",
    "resolve_fps",
    "sha256_hex",
]
