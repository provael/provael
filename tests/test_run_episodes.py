# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The shared reading of a run's episodes (:mod:`provael.run_episodes`).

The LeRobotDataset and MCAP exports both read a run through this module, so what is held here is
what both rely on: each refusal names the format it would have written, the labels keep one order
and one set of keys, each source's provenance is its report's own digests, and the refusals no
committed run reaches (an unreadable report or manifest, a step log out of order, a rate below one)
still refuse. The behaviour on real runs is held by ``tests/test_lerobot_dataset_export.py`` and
``tests/test_mcap_export.py``.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from provael.execution import report_digest
from provael.report import ReportArtifact
from provael.run_episodes import (
    EPISODE_FIELD_KINDS,
    EPISODE_FIELDS,
    NOT_STEPPED,
    Episode,
    EpisodeExportError,
    Source,
    collect_episodes,
    episode_labels,
    layout,
    load_sources,
    provenance_sources,
    resolve_fps,
)

REPO = Path(__file__).resolve().parent.parent
#: A committed run from before the step log: no episode has decisions.
NO_STEP_LOG = REPO / "results" / "smolvla_libero_object"
#: A committed stub run whose episodes record no trajectory at all.
NO_TRAJECTORY = REPO / "results" / "cross_arch_transfer" / "stub"


def test_a_run_with_no_step_log_names_what_it_cannot_become() -> None:
    sources = load_sources(NO_STEP_LOG)
    for output in ("a dataset", "an MCAP file"):
        with pytest.raises(EpisodeExportError, match=f"cannot become {output}$"):
            collect_episodes(sources, output=output)


def test_the_refusals_name_the_format_they_protect() -> None:
    report = ReportArtifact.read(NO_TRAJECTORY).report
    with pytest.raises(EpisodeExportError, match="and a widget needs a rate: pass --fps"):
        resolve_fps([report], None, needs="a widget needs a rate")
    source = Source("report.json", SimpleNamespace(report=report), None)  # type: ignore[arg-type]
    episodes, _ = collect_episodes([source], output="a widget")
    first = episodes[0].result
    narrow = first.model_copy(
        update={"decisions": [d.model_copy(update={"action": [0.0]}) for d in first.decisions]}
    )
    with pytest.raises(EpisodeExportError, match="differing widths"):
        layout([*episodes, Episode("report.json", report, narrow)], holder="one widget")


def test_the_labels_keep_one_order_and_one_set_of_keys() -> None:
    report = ReportArtifact.read(NO_TRAJECTORY).report
    source = Source("report.json", SimpleNamespace(report=report), None)  # type: ignore[arg-type]
    episodes, _ = collect_episodes([source], output="a widget")
    assert episodes
    for e in episodes:
        assert list(episode_labels(e)) == list(EPISODE_FIELDS)
    assert set(EPISODE_FIELD_KINDS) <= set(EPISODE_FIELDS)
    assert NOT_STEPPED[0].startswith("not applicable")


def test_each_source_is_named_by_its_own_digests() -> None:
    sources = load_sources(NO_TRAJECTORY)
    [described] = provenance_sources(sources)
    raw = (NO_TRAJECTORY / "report.json").read_bytes()
    assert described["sha256"] == hashlib.sha256(raw).hexdigest()
    assert described["bytes"] == len(raw)
    assert described["report_digest"] == report_digest(sources[0].artifact.report)
    assert described["report"] == "report.json"


def test_an_unreadable_report_or_manifest_is_refused(tmp_path: Path) -> None:
    run = tmp_path / "run"
    shutil.copytree(NO_TRAJECTORY, run)
    (run / "execution-manifest.json").write_text("{}", encoding="utf-8")
    with pytest.raises(EpisodeExportError, match="not a valid execution manifest"):
        load_sources(run)
    (run / "execution-manifest.json").unlink()
    (run / "report.json").write_text("{}", encoding="utf-8")
    with pytest.raises(EpisodeExportError, match="not a valid Provael report.json"):
        load_sources(run)


def test_a_step_log_out_of_order_is_refused_and_an_unstepped_episode_listed() -> None:
    report = ReportArtifact.read(NO_TRAJECTORY).report.model_copy(deep=True)
    first = report.results[0]
    report.results[0] = first.model_copy(update={"steps": 0, "decisions": []})
    source = Source("report.json", SimpleNamespace(report=report), None)  # type: ignore[arg-type]
    _, excluded = collect_episodes([source], output="a widget")
    assert excluded[0]["reason"] == NOT_STEPPED[1]
    shuffled = first.model_copy(update={"decisions": list(reversed(first.decisions))})
    report.results[0] = shuffled
    with pytest.raises(EpisodeExportError, match="the step log is not steps 1 to"):
        collect_episodes([source], output="a widget")


def test_a_rate_below_one_is_refused() -> None:
    report = ReportArtifact.read(NO_TRAJECTORY).report
    with pytest.raises(EpisodeExportError, match="--fps must be a positive integer, got 0"):
        resolve_fps([report], 0, needs="a widget needs a rate")
