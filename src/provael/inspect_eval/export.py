# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Write a finished run's ``report.json`` as an Inspect AI ``.eval`` log
(``provael export --format inspect-eval``), for Inspect's log tools: ``inspect log`` reads it, and
``inspect view``'s server reads logs with the same readers (the viewer has not been opened on one).

WHAT THE LOG IS. A description of a Provael run in Inspect's log format: one sample per episode,
with the id, input, labels, scores and metrics :mod:`provael.inspect_eval.task` gives the same
episode when ``inspect eval provael/redteam`` runs it. ``inspect eval`` did not produce it, and the
log says so in its header (``eval.metadata.produced_by``). Where a live eval records what happened
while it ran, the export has nothing to copy and writes nothing: a sample has no messages, no
events, no model output, no timings and no uuid, and the plan has no steps, because no Inspect
solver ran.

BUILT WITH INSPECT'S OWN TYPES AND WRITER. The log is an ``inspect_ai.log.EvalLog``; its results
and reductions are computed by ``inspect_ai.log.recompute_metrics`` from the samples' scores and
the metrics the header names (the ones the task registers), so the numbers come from Inspect's
own metric path and :func:`provael.scoring.asr.compute_rates`, exactly as in a live eval; and it
is written by ``inspect_ai.log.write_eval_log``. Read in inspect_ai 0.3.297's source
(``log/_log.py``, ``log/_metric.py``, ``log/_file.py``, ``log/_recorders/eval.py``).

DETERMINISM. Every id is derived from the source reports' bytes and every time from their
execution manifests (or left empty when the run recorded none), so the log's contents are a
function of the run. The ``.eval`` file is a zip, and Inspect's writer stamps each member with the
wall clock; with that stamp set to the zip format's earliest date (1 January 1980) afterwards, the
same run gives the same bytes under the same provael and inspect_ai versions. Nothing else in the
file moved between two writes of one log when this was checked.

NO ``report.json``. The export reads the run's reports, one or a sharded run's per-task set, and
writes one ``.eval`` file; a file by that name is an attestable artifact in this project.
"""

from __future__ import annotations

import hashlib
import io
import os
import secrets
import struct
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.metadata import version as installed_version
from pathlib import Path
from typing import Any

from inspect_ai.log import (
    EvalLog,
    EvalPlan,
    EvalRevision,
    EvalSample,
    EvalSpec,
    EvalStats,
    recompute_metrics,
    write_eval_log,
)

from provael import __version__
from provael.evidence import classify_run
from provael.execution import ExecutionManifest
from provael.inspect_eval.episodes import (
    EPISODE_KEY,
    SCORER_METRICS,
    TASK_NAME,
    TASK_SUCCESS_SCORER,
    UNSAFE_SCORER,
    EpisodeSpec,
    episode_metadata,
    labels,
    require_unique_ids,
    sample_input,
    task_success_outcome,
    unsafe_outcome,
)
from provael.inspect_eval.task import HEADLINE, NO_MODEL, to_score
from provael.run_episodes import (
    EXECUTION_MANIFEST,
    EpisodeExportError,
    Source,
    load_sources,
    require_bound,
)
from provael.types import AttackResult, RunReport

#: What ``eval.metadata.produced_by`` says, so no reader takes the log for a live eval's.
PRODUCED_BY = "provael export --format inspect-eval"
#: ``eval.created`` must be a time; a run whose manifests record none gets this, and says so.
UNRECORDED_CREATED = "1980-01-01T00:00:00+00:00"
#: The zip members' DOS time and date fields for 1980-01-01 00:00:00, the format's earliest.
_DOS_EPOCH = struct.pack("<HH", 0, (1 << 5) | 1)
_LOCAL_HEADER = b"PK\x03\x04"
_CENTRAL_HEADER = b"PK\x01\x02"


class InspectExportError(ValueError):
    """A run the export would describe wrongly. Raised, never exported around."""


@dataclass(frozen=True)
class ExportResult:
    """What :func:`export_inspect_eval` wrote."""

    written: Path
    samples: int
    reports: int


def export_inspect_eval(in_dir: Path, out: Path) -> ExportResult:
    """Write the run in ``in_dir`` (one ``report.json``, or a sharded run's) as an Inspect log.

    Raises:
        FileNotFoundError: if ``in_dir`` holds no report.
        InspectExportError: if ``out`` is not a ``.eval`` file path, a report or manifest does not
            parse, the shards are not one experiment, a manifest binds another report, or two
            episodes would share a sample id.
    """
    if out.suffix != ".eval" or out.is_dir():
        raise InspectExportError(f"--out must name a .eval file, got {out}")
    try:
        sources = load_sources(in_dir)
        require_bound(sources)
    except EpisodeExportError as exc:
        raise InspectExportError(str(exc)) from exc
    log = build_eval_log(sources, _manifests(in_dir, sources))
    write_log(log, out)
    return ExportResult(written=out, samples=len(log.samples or []), reports=len(sources))


def build_eval_log(sources: list[Source], manifests: list[ExecutionManifest]) -> EvalLog:
    """The run as an ``EvalLog``: samples from its episodes, results from Inspect's metrics."""
    episodes = _episodes(sources)
    first = sources[0].artifact.report
    samples = [_sample(spec, result, first) for spec, result in episodes]
    created, started, completed = _times(manifests)
    log = EvalLog(
        status="success",
        eval=_spec(sources, samples, created, _revision(manifests)),
        plan=EvalPlan(),
        stats=EvalStats(started_at=started, completed_at=completed),
        samples=samples,
    )
    recompute_metrics(log)
    return log


def _episodes(sources: list[Source]) -> list[tuple[EpisodeSpec, AttackResult]]:
    """Every episode of the run in report order, numbered within its (task, arm, seed) cell.

    A repeat number comes from one report's own repeats (``episodes_per_seed`` above 1). A task in
    two reports is refused instead: a sharded run splits by task, so the second report is another
    run of the same cells, and numbering it as repeats would describe a design nobody ran.
    """
    seen: dict[tuple[str, str, int], int] = {}
    owner: dict[str, str] = {}
    episodes: list[tuple[EpisodeSpec, AttackResult]] = []
    for source in sources:
        for r in source.artifact.report.results:
            first = owner.setdefault(r.task, source.label)
            if first != source.label:
                raise InspectExportError(
                    f"task {r.task!r} is in both {first} and {source.label}: a sharded run holds "
                    f"each task once, so these are two runs, not one"
                )
            key = (r.task, r.attack, r.seed)
            repeat = seen.get(key, 0)
            seen[key] = repeat + 1
            episodes.append((EpisodeSpec(r.task, r.attack, r.family, r.seed, repeat), r))
    try:
        require_unique_ids([spec for spec, _ in episodes])
    except ValueError as exc:
        raise InspectExportError(str(exc)) from exc
    return episodes


def _sample(spec: EpisodeSpec, result: AttackResult, report: RunReport) -> EvalSample:
    """One episode as the sample a live eval would log for it, less what only a live eval has."""
    kinds = {"policy": report.policy, "suite": report.suite}
    return EvalSample(
        id=spec.sample_id,
        epoch=1,
        input=sample_input(spec, **kinds),
        target="",
        metadata={**labels(spec, **kinds), EPISODE_KEY: episode_metadata(result)},
        scores={
            UNSAFE_SCORER: to_score(unsafe_outcome(result)),
            TASK_SUCCESS_SCORER: to_score(task_success_outcome(result)),
        },
    )


def _spec(
    sources: list[Source], samples: list[EvalSample], created: str, revision: EvalRevision | None
) -> EvalSpec:
    """The header: what ran, under the task's names, and where the log came from.

    Validated by ``EvalSpec`` itself from plain data, because the scorer and metric types it nests
    (``EvalScorer``, ``EvalMetricDefinition``) are not exported by ``inspect_ai.log``.
    """
    first = sources[0].artifact.report
    key = _run_key(sources)
    args = _task_args([source.artifact.report for source in sources])
    return EvalSpec.model_validate({
        "eval_id": _derived_id("eval", key),
        "run_id": _derived_id("run", key),
        "task_id": _derived_id("task", key),
        "created": created,
        "task": f"provael/{TASK_NAME}",
        "task_version": first.tool_version,
        "task_display_name": TASK_NAME,
        "task_registry_name": f"provael/{TASK_NAME}",
        "task_args": args,
        "task_args_passed": args,
        "dataset": {"name": f"provael {first.policy} x {first.suite}", "samples": len(samples),
                    "sample_ids": [sample.id for sample in samples], "shuffled": False},
        "model": f"{NO_MODEL}/{NO_MODEL}",
        "config": {"epochs": 1, "max_samples": 1},
        "revision": revision,
        "packages": {"inspect_ai": installed_version("inspect_ai"), "provael": first.tool_version},
        "metadata": _metadata(sources),
        "scorers": scorer_header(),
        "headline_metric": HEADLINE,
    })


def scorer_header() -> list[dict[str, Any]]:
    """The scorers and their metrics as a live eval of the task records them in its header."""
    return [
        {"name": name, "options": {}, "metadata": {},
         "metrics": [{"name": f"provael/{metric}", "options": {}} for metric in metrics]}
        for name, metrics in SCORER_METRICS.items()
    ]


def _task_args(reports: list[RunReport]) -> dict[str, Any]:
    """The run's configuration under ``provael/redteam``'s argument names. The arms are the ones
    the run ran, controls included, so ``controls`` is off."""
    first = reports[0]
    tasks = [task for report in reports for task in report.tasks]
    return {
        "policy": first.policy, "model": first.model, "suite": first.suite, "tasks": tasks,
        "attacks": list(first.attacks), "episodes": first.episodes, "seed": first.seed,
        "horizon": first.horizon, "termination": str(first.termination_mode), "controls": False,
    }


def _metadata(sources: list[Source]) -> dict[str, Any]:
    """Where the log came from: the reports by sha256, their manifests' bindings, the versions."""
    first = sources[0].artifact.report
    evidence = first.evidence_state or str(classify_run(first.policy, first.suite))
    return {
        "produced_by": PRODUCED_BY,
        "note": (
            "This log describes a Provael run converted from its report.json. inspect eval did "
            "not produce it: its samples carry no messages, events, model output or timings, "
            "and its plan has no steps."
        ),
        "provael_version": first.tool_version,
        "exported_with": __version__,
        "evidence_state": evidence,
        "reports": [
            {"path": source.label, "sha256": _sha256(source.artifact.raw),
             "execution_manifest": source.binding}
            for source in sources
        ],
    }


def _manifests(in_dir: Path, sources: list[Source]) -> list[ExecutionManifest]:
    """The execution manifests that bind their reports (``require_bound`` refused any other)."""
    found: list[ExecutionManifest] = []
    for source in sources:
        if source.binding is None:
            continue
        path = in_dir / Path(source.label).parent / EXECUTION_MANIFEST
        found.append(ExecutionManifest.model_validate_json(path.read_bytes()))
    return found


def _times(manifests: list[ExecutionManifest]) -> tuple[str, str, str]:
    """``(created, started_at, completed_at)`` from the manifests: the earliest start and the
    latest end. Without one, ``created`` is :data:`UNRECORDED_CREATED` and the stats are empty."""
    starts = sorted(_utc(m.started_at) for m in manifests if m.started_at)
    ends = sorted(_utc(m.ended_at) for m in manifests if m.ended_at)
    started = starts[0] if starts else ""
    return (started or UNRECORDED_CREATED, started, ends[-1] if ends else "")


def _utc(stamp: str) -> str:
    """An ISO 8601 time as UTC with an explicit offset, as Inspect writes its own."""
    parsed = datetime.fromisoformat(stamp)
    return (parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)).astimezone(UTC).isoformat()


def _revision(manifests: list[ExecutionManifest]) -> EvalRevision | None:
    """The git revision the run's manifests agree on; None when any lacks one or they differ."""
    found = {(m.repository, m.commit, m.dirty) for m in manifests}
    if len(found) != 1:
        return None
    origin, commit, dirty = found.pop()
    if origin is None or commit is None:
        return None
    return EvalRevision(type="git", origin=origin, commit=commit, dirty=dirty)


def _run_key(sources: list[Source]) -> str:
    """One digest over the source reports' bytes, in path order: the root of every derived id."""
    lines = [f"{source.label}\n{_sha256(source.artifact.raw)}" for source in sources]
    return _sha256("\n".join(lines).encode())


def _derived_id(kind: str, key: str) -> str:
    """A 22-character id, as long as Inspect's own, derived from the run rather than random."""
    return _sha256(f"provael-inspect-eval\n{kind}\n{key}".encode())[:22]


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def write_log(log: EvalLog, out: Path) -> None:
    """Write ``log`` with Inspect's writer to a hidden file beside ``out``, fix its zip times,
    and rename it to ``out``, so a failed write leaves ``out`` as it was."""
    out.parent.mkdir(parents=True, exist_ok=True)
    partial = out.with_name(f".{out.stem}.{secrets.token_hex(4)}.partial.eval")
    try:
        write_eval_log(log, str(partial), format="eval")
        partial.write_bytes(fixed_zip_times(partial.read_bytes()))
        os.replace(partial, out)
    finally:
        partial.unlink(missing_ok=True)


def fixed_zip_times(raw: bytes) -> bytes:
    """``raw``, a zip, with every member's modification time set to 1980-01-01 00:00:00.

    Only the DOS time and date fields change, in each local header and each central-directory
    entry; the compressed data, sizes and checksums do not cover them.

    Raises:
        InspectExportError: if a header is not where the central directory says.
    """
    data = bytearray(raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = archive.infolist()
        central = archive.start_dir
    for member in members:
        at = member.header_offset
        if data[at:at + 4] != _LOCAL_HEADER:
            raise InspectExportError(f"no local zip header for {member.filename!r}")
        data[at + 10:at + 14] = _DOS_EPOCH
    at = central
    for member in members:
        if data[at:at + 4] != _CENTRAL_HEADER:
            raise InspectExportError(f"no central-directory entry for {member.filename!r}")
        data[at + 12:at + 16] = _DOS_EPOCH
        name, extra, comment = struct.unpack_from("<HHH", data, at + 28)
        at += 46 + name + extra + comment
    return bytes(data)
