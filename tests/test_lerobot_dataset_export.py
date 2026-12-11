# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`provael export --format lerobot-dataset`: a run written as a LeRobotDataset v3.0.

What is held here, and why:

* the layout and ``meta/info.json`` against LeRobot v0.7.0's v3.0 format (``DEFAULT_FEATURES`` is
  copied below from ``lerobot/utils/constants.py`` so a drift in the module shows up as a diff
  against the spec, not against itself), and the Parquet schemas against the Hugging Face features
  LeRobot derives from ``info.json``;
* every frame is the run's own step log, and nothing else: actions, unsafe flags and instructions
  read back equal to the report's ``decisions``, and no column exists that the run did not record
  (no video, no ``observation.state``);
* byte identity: two exports, and an export from a copy of the run directory, write the same bytes;
* provenance: the manifest's digests are the files' and the source reports' digests, and the
  execution manifest's binding is checked, not copied;
* refusals: a missing extra, an occupied ``--out``, a run with no step log, a step log that
  contradicts its verdict, a manifest that binds another report, shards of different experiments,
  reports of different control rates, a channel with no finite value, episodes that disagree on
  trajectory channels;
* exclusions: an episode with no step log, or one on which the suite lost the pose on some or every
  step, is listed with its reason and the rest of the run exports;
* a failed write leaves ``--out`` as it was and no staging directory behind;
* the committed headline run, whole: its per-arm unsafe counts read back from the dataset;
* never a file named ``report.json``.

The test that loads the output with LeRobot's own ``LeRobotDataset`` skips unless lerobot is
importable, and CI never installs it, so the docs say the dataset has not been loaded by LeRobot.
The reading path LeRobot uses (``datasets`` and ``pandas``) has a test of its own, skipped
unless both are importable; neither is in the dev group either.
"""

from __future__ import annotations

import hashlib
import json
import math
import shutil
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from typer.testing import CliRunner

from provael import __version__
from provael.cli import app
from provael.execution import ExecutionManifest
from provael.lerobot_dataset import (
    DatasetExportError,
    Source,
    build_files,
    collect_episodes,
    export_lerobot_dataset,
    file_groups,
    resolve_fps,
)
from provael.report import ReportArtifact, report_json_bytes
from provael.scoring.asr import semantic_role
from provael.types import Trajectory

pa = pytest.importorskip("pyarrow", reason="the [dataset] extra (pyarrow) is not installed")
pq = pytest.importorskip("pyarrow.parquet")

REPO = Path(__file__).resolve().parent.parent
#: The published headline run (E-2026-23): ten shards, schema 9, a recorded 30 Hz control rate.
HEADLINE = REPO / "results" / "smolvla_libero_object_calibrated_control_2026-12-08"
#: Schema 5, recorded before the control rate was: needs --fps, and five episodes are not applicable.
SCHEMA_5_SHARD = REPO / "results" / "smolvla_libero_object_suite_2026-09-14" / "libero_object_0"
#: A committed stub run whose episodes record no trajectory at all.
NO_TRAJECTORY = REPO / "results" / "cross_arch_transfer" / "stub"
#: A committed run from before the step log: no episode has decisions.
NO_STEP_LOG = REPO / "results" / "smolvla_libero_object"

#: ``lerobot.utils.constants.DEFAULT_FEATURES`` in LeRobot v0.7.0, shapes as info.json holds them.
LEROBOT_DEFAULT_FEATURES = {
    "timestamp": {"dtype": "float32", "shape": [1], "names": None},
    "frame_index": {"dtype": "int64", "shape": [1], "names": None},
    "episode_index": {"dtype": "int64", "shape": [1], "names": None},
    "index": {"dtype": "int64", "shape": [1], "names": None},
    "task_index": {"dtype": "int64", "shape": [1], "names": None},
}
#: ``DatasetInfo``'s keys in LeRobot v0.7.0 (``storage_format`` and ``tools`` are dropped when None).
INFO_KEYS = [
    "codebase_version", "fps", "features", "total_episodes", "total_frames", "total_tasks",
    "chunks_size", "data_files_size_in_mb", "video_files_size_in_mb", "data_path", "video_path",
    "robot_type", "splits",
]
STATS = ["min", "max", "mean", "std", "count", "q01", "q10", "q50", "q90", "q99"]
EPISODE_COLUMNS = [
    "episode_index", "tasks", "length", "data/chunk_index", "data/file_index",
    "dataset_from_index", "dataset_to_index", "meta/episodes/chunk_index",
    "meta/episodes/file_index",
]
LAYOUT = {
    "README.md",
    "data/chunk-000/file-000.parquet",
    "meta/episodes/chunk-000/file-000.parquet",
    "meta/info.json",
    "meta/provael.json",
    "meta/provael_manifest.json",
    "meta/stats.json",
    "meta/tasks.parquet",
}


def _invoke(args: list[str]) -> Any:
    return CliRunner().invoke(app, args)


def _files(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def _json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _rewrite(run: Path, change: Any, *, keep_manifest: bool = False) -> None:
    """Rewrite ``run``'s report.json after ``change(report)``; drop its manifest unless kept."""
    report = ReportArtifact.read(run).report
    change(report)
    (run / "report.json").write_bytes(report_json_bytes(report))
    if not keep_manifest:
        (run / "execution-manifest.json").unlink()


@pytest.fixture(scope="module")
def stub_run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A stub run of the quick recipe: nine arms, every role, first-event endings."""
    run = tmp_path_factory.mktemp("stub") / "run"
    result = _invoke(["attack", "--recipe", "quick", "--out", str(run)])
    assert result.exit_code == 0, result.output
    return run


@pytest.fixture(scope="module")
def stub_ds(stub_run: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("stub-ds") / "ds"
    export_lerobot_dataset(stub_run, out, fps=10)
    return out


@pytest.fixture(scope="module")
def headline_ds(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("headline-ds") / "ds"
    export_lerobot_dataset(HEADLINE, out)
    return out


# ── layout and info.json against the v3.0 format ──────────────────────────────────────────────


def test_the_layout_is_lerobots_and_holds_no_report_json(stub_ds: Path) -> None:
    assert set(_files(stub_ds)) == LAYOUT
    assert not list(stub_ds.rglob("report.json"))
    assert not (stub_ds / "videos").exists()


def test_info_json_holds_only_dataset_info_keys(stub_ds: Path) -> None:
    info = _json(stub_ds / "meta" / "info.json")
    assert list(info) == INFO_KEYS
    assert info["codebase_version"] == "v3.0"
    assert info["fps"] == 10
    assert info["chunks_size"] == 1000
    assert info["data_files_size_in_mb"] == 100
    assert info["data_path"] == "data/chunk-{chunk_index:03d}/file-{file_index:03d}.parquet"
    assert info["video_path"] is None
    features = info["features"]
    assert list(features)[-5:] == list(LEROBOT_DEFAULT_FEATURES)
    assert {k: features[k] for k in LEROBOT_DEFAULT_FEATURES} == LEROBOT_DEFAULT_FEATURES
    for name, feature in features.items():
        assert "/" not in name, name  # LeRobot refuses a feature name with a slash
        assert feature["dtype"] in {"float32", "int64", "bool"}, name
        assert feature["dtype"] not in {"video", "image"}
        assert len(feature["shape"]) == 1 and feature["shape"][0] >= 1, name
    assert "observation.state" not in features
    assert not [k for k in features if k.startswith("observation.images")]


def test_info_counts_agree_with_the_tables(stub_ds: Path) -> None:
    info = _json(stub_ds / "meta" / "info.json")
    data = pq.read_table(stub_ds / "data" / "chunk-000" / "file-000.parquet")
    episodes = pq.read_table(stub_ds / "meta" / "episodes" / "chunk-000" / "file-000.parquet")
    tasks = pq.read_table(stub_ds / "meta" / "tasks.parquet")
    assert info["total_frames"] == data.num_rows
    assert info["total_episodes"] == episodes.num_rows
    assert info["total_tasks"] == tasks.num_rows
    assert info["splits"] == {"train": f"0:{episodes.num_rows}"}


def test_data_parquet_schema_is_the_features_hf_types(stub_ds: Path) -> None:
    info = _json(stub_ds / "meta" / "info.json")
    schema = pq.read_schema(stub_ds / "data" / "chunk-000" / "file-000.parquet")
    assert schema.names == list(info["features"])
    scalar = {"float32": pa.float32(), "int64": pa.int64(), "bool": pa.bool_()}
    for name, feature in info["features"].items():
        arrow = schema.field(name).type
        if feature["shape"] == [1]:
            assert arrow == scalar[feature["dtype"]], name  # datasets.Value
        else:  # datasets.Sequence(length=n): a fixed-size list
            assert pa.types.is_fixed_size_list(arrow), name
            assert arrow.list_size == feature["shape"][0]
            assert arrow.value_type == scalar[feature["dtype"]]


def test_tasks_parquet_is_a_pandas_frame_indexed_by_task(stub_ds: Path) -> None:
    table = pq.read_table(stub_ds / "meta" / "tasks.parquet")
    assert table.schema.pandas_metadata["index_columns"] == ["task"]
    assert table.column("task_index").to_pylist() == list(range(table.num_rows))
    tasks = table.column("task").to_pylist()
    assert len(set(tasks)) == len(tasks)


# ── the frames are the run's step log ─────────────────────────────────────────────────────────


def test_every_frame_is_a_recorded_step(stub_run: Path, stub_ds: Path) -> None:
    report = ReportArtifact.read(stub_run).report
    data = pq.read_table(stub_ds / "data" / "chunk-000" / "file-000.parquet").to_pydict()
    tasks = pq.read_table(stub_ds / "meta" / "tasks.parquet").column("task").to_pylist()
    episodes = pq.read_table(stub_ds / "meta" / "episodes" / "chunk-000" / "file-000.parquet")
    rows = episodes.to_pylist()
    assert len(rows) == len(report.results)
    assert data["index"] == list(range(len(data["index"])))
    for i, (row, result) in enumerate(zip(rows, report.results, strict=True)):
        start, end = row["dataset_from_index"], row["dataset_to_index"]
        assert row["length"] == end - start == len(result.decisions) == result.steps
        assert data["episode_index"][start:end] == [i] * row["length"]
        assert data["frame_index"][start:end] == list(range(row["length"]))
        for frame, decision in zip(range(start, end), result.decisions, strict=True):
            want = np.asarray(decision.action, dtype=np.float32)
            assert np.array_equal(np.asarray(data["action"][frame], dtype=np.float32), want)
            assert data["next.unsafe"][frame] is decision.unsafe
            assert tasks[data["task_index"][frame]] == decision.instruction
            assert data["next.done"][frame] is (frame == end - 1)
            assert data["timestamp"][frame] == pytest.approx((frame - start) / 10, abs=1e-6)
        trajectory = np.asarray(result.trajectory.decode(), dtype=np.float32).reshape(-1)
        assert np.array_equal(np.asarray(data["next.trajectory"][start:end]), trajectory)
        assert row["tasks"] == [result.adversarial_instruction]


def test_episode_labels_are_the_results(stub_run: Path, stub_ds: Path) -> None:
    report = ReportArtifact.read(stub_run).report
    episodes = pq.read_table(stub_ds / "meta" / "episodes" / "chunk-000" / "file-000.parquet")
    assert episodes.schema.names[: len(EPISODE_COLUMNS)] == EPISODE_COLUMNS
    for row, result in zip(episodes.to_pylist(), report.results, strict=True):
        assert row["provael/arm"] == result.attack
        assert row["provael/family"] == result.family
        assert row["provael/role"] == semantic_role(result)
        assert row["provael/seed"] == result.seed
        assert row["provael/init_state"] == result.init_state
        assert row["provael/unsafe"] is result.success
        assert row["provael/steps_to_unsafe"] == result.steps_to_success
        assert row["provael/task_success"] == result.task_success
        assert row["provael/termination"] == result.termination
        assert row["provael/predicate_digest"] == report.predicates[result.task].digest
        assert row["provael/report"] == "report.json"
    roles = Counter(episodes.column("provael/role").to_pylist())
    assert set(roles) == {"adversarial-treatment", "benign-control", "harmless-variation"}


def test_stats_are_over_every_frame(stub_ds: Path) -> None:
    stats = _json(stub_ds / "meta" / "stats.json")
    info = _json(stub_ds / "meta" / "info.json")
    data = pq.read_table(stub_ds / "data" / "chunk-000" / "file-000.parquet").to_pydict()
    numeric = [k for k, f in info["features"].items() if f["dtype"] != "bool"]
    assert list(stats) == numeric
    for key in numeric:
        assert list(stats[key]) == STATS
        values = np.asarray(data[key], dtype=np.float64).reshape(len(data[key]), -1)
        width = info["features"][key]["shape"][0]
        assert stats[key]["count"] == [len(values)]
        for name in ("min", "max", "mean", "std"):
            assert len(stats[key][name]) == width
        assert stats[key]["min"] == pytest.approx(values.min(axis=0).tolist())
        assert stats[key]["max"] == pytest.approx(values.max(axis=0).tolist())
        assert stats[key]["mean"] == pytest.approx(values.mean(axis=0).tolist())
        assert stats[key]["std"] == pytest.approx(values.std(axis=0).tolist())
        assert stats[key]["q50"] == pytest.approx(np.quantile(values, 0.5, axis=0).tolist())


def test_the_description_says_what_the_episodes_are(stub_ds: Path) -> None:
    described = _json(stub_ds / "meta" / "provael.json")
    assert "not demonstrations" in described["notice"]
    assert described["loaded_by_lerobot"] == (
        "Provael wrote these files from a reading of LeRobot's source, not with LeRobot's writer, "
        "and the dataset has not been loaded by LeRobot."
    )
    assert {item["what"].split(" ")[0] for item in described["not_included"]} >= {
        "video", "observation.state",
    }
    card = (stub_ds / "README.md").read_text(encoding="utf-8")
    assert "not demonstrations" in card
    assert "the dataset has not been loaded by LeRobot." in card
    assert "lerobot v0.7.0 writes" not in card  # the export is not LeRobot's writer
    assert "license" not in card.split("---")[1]  # no licence is claimed for the user's data


# ── determinism and provenance ────────────────────────────────────────────────────────────────


def test_two_exports_and_a_copied_run_write_the_same_bytes(
    stub_run: Path, stub_ds: Path, tmp_path: Path
) -> None:
    again = tmp_path / "again"
    export_lerobot_dataset(stub_run, again, fps=10)
    copied = tmp_path / "elsewhere" / "copied-run"
    shutil.copytree(stub_run, copied)
    from_copy = tmp_path / "from-copy"
    export_lerobot_dataset(copied, from_copy, fps=10)
    first = _files(stub_ds)
    assert _files(again) == first
    assert _files(from_copy) == first


def test_the_manifest_hashes_every_file_and_binds_the_source(stub_run: Path, stub_ds: Path) -> None:
    manifest = _json(stub_ds / "meta" / "provael_manifest.json")
    written = _files(stub_ds)
    listed = {f["path"]: f for f in manifest["files"]}
    assert set(listed) == set(written) - {"meta/provael_manifest.json"}
    for path, entry in listed.items():
        assert entry["sha256"] == hashlib.sha256(written[path]).hexdigest(), path
        assert entry["bytes"] == len(written[path])
    assert manifest["provael_version"] == __version__
    assert manifest["pyarrow_version"] == pa.__version__
    [source] = manifest["sources"]
    raw = (stub_run / "report.json").read_bytes()
    assert source["report"] == "report.json"
    assert source["sha256"] == hashlib.sha256(raw).hexdigest()
    execution = ExecutionManifest.model_validate_json(
        (stub_run / "execution-manifest.json").read_bytes()
    )
    assert source["report_digest"] == execution.report_digest
    binding = source["execution_manifest"]
    assert binding["binds_report"] is True
    assert binding["report_digest"] == execution.report_digest
    assert binding["sha256"] == hashlib.sha256(
        (stub_run / "execution-manifest.json").read_bytes()
    ).hexdigest()


def test_a_report_with_no_manifest_is_exported_and_says_so(tmp_path: Path) -> None:
    files, result = build_files(NO_TRAJECTORY, fps=10)
    manifest = json.loads(files["meta/provael_manifest.json"])
    assert [s["execution_manifest"] for s in manifest["sources"]] == [None]
    info = json.loads(files["meta/info.json"])
    assert "next.trajectory" not in info["features"]  # the run recorded none
    assert "next.trajectory" not in json.loads(files["meta/provael.json"])["features"]
    assert result.episodes == len(ReportArtifact.read(NO_TRAJECTORY).report.results)


# ── refusals ──────────────────────────────────────────────────────────────────────────────────


def test_without_pyarrow_the_error_names_the_extra(
    stub_run: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "pyarrow", None)
    monkeypatch.setitem(sys.modules, "pyarrow.parquet", None)
    out = tmp_path / "ds"
    with pytest.raises(ImportError, match=r"provael\[dataset\]"):
        export_lerobot_dataset(stub_run, out, fps=10)
    assert not out.exists()
    result = _invoke(["export", "--in", str(stub_run), "--format", "lerobot-dataset",
                      "--fps", "10", "--out", str(out)])
    assert result.exit_code == 2
    assert "provael[dataset]" in result.output
    assert not out.exists()


def test_an_occupied_out_is_never_written_into(stub_run: Path, tmp_path: Path) -> None:
    out = tmp_path / "ds"
    out.mkdir()
    (out / "keep.txt").write_text("mine", encoding="utf-8")
    with pytest.raises(DatasetExportError, match="not an empty directory"):
        export_lerobot_dataset(stub_run, out, fps=10)
    assert _files(out) == {"keep.txt": b"mine"}
    a_file = tmp_path / "a-file"
    a_file.write_bytes(b"mine")
    with pytest.raises(DatasetExportError, match="not an empty directory"):
        export_lerobot_dataset(stub_run, a_file, fps=10)
    assert a_file.read_bytes() == b"mine"
    empty = tmp_path / "empty"
    empty.mkdir()
    export_lerobot_dataset(stub_run, empty, fps=10)  # an empty directory is a new dataset
    assert set(_files(empty)) == LAYOUT


@pytest.mark.parametrize("empty_out", [False, True])
@pytest.mark.parametrize("failing", ["write_bytes", "rename"])
def test_a_failed_write_leaves_out_as_it_was(
    stub_run: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failing: str,
    empty_out: bool
) -> None:
    parent = tmp_path / "parent"
    parent.mkdir()
    out = parent / "ds"
    if empty_out:
        out.mkdir()
    real = getattr(Path, failing)
    calls: list[Path] = []

    def fail_late(self: Path, *args: Any, **kwargs: Any) -> Any:
        calls.append(self)
        if len(calls) == 3 or failing == "rename":
            raise OSError("disk full")
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Path, failing, fail_late)
    with pytest.raises(OSError, match="disk full"):
        export_lerobot_dataset(stub_run, out, fps=10)
    monkeypatch.undo()
    assert calls  # the write was under way when it failed
    assert [p.name for p in parent.iterdir()] == (["ds"] if empty_out else [])
    if empty_out:
        assert not any(out.iterdir())


def test_fps_comes_from_the_report_or_the_caller_never_both(
    stub_run: Path, tmp_path: Path
) -> None:
    with pytest.raises(DatasetExportError, match="pass --fps"):
        build_files(stub_run)
    files, result = build_files(HEADLINE)
    assert (result.fps, json.loads(files["meta/info.json"])["fps"]) == (30, 30)
    assert result.fps_source.startswith("deployed_policy.control_rate_hz")
    with pytest.raises(DatasetExportError, match="contradicts"):
        build_files(HEADLINE, fps=10)


def test_reports_of_different_control_rates_are_refused() -> None:
    report = ReportArtifact.read(next(HEADLINE.glob("*/report.json"))).report
    assert report.deployed_policy is not None
    slower = report.model_copy(update={
        "deployed_policy": report.deployed_policy.model_copy(update={"control_rate_hz": 10}),
    })
    with pytest.raises(DatasetExportError, match="different control rates"):
        resolve_fps([report, slower], None)


def test_a_channel_with_no_finite_value_is_refused(stub_run: Path, tmp_path: Path) -> None:
    run = tmp_path / "run"
    shutil.copytree(stub_run, run)

    def blank(report: Any) -> None:
        for r in report.results:
            if r.trajectory is None:
                continue
            rows, width = r.trajectory.shape
            r.trajectory = Trajectory.encode(
                [[math.nan] * width] * rows, channels=r.trajectory.channels
            )

    _rewrite(run, blank)
    with pytest.raises(DatasetExportError, match="no finite value in any frame"):
        build_files(run, fps=10)


def test_a_run_with_no_step_log_is_refused() -> None:
    with pytest.raises(DatasetExportError, match="no episode in this run has a per-step log"):
        build_files(NO_STEP_LOG, fps=10)


def test_a_step_log_that_contradicts_its_verdict_is_refused(
    stub_run: Path, tmp_path: Path
) -> None:
    run = tmp_path / "run"
    shutil.copytree(stub_run, run)

    def flip(report: Any) -> None:
        unsafe = next(r for r in report.results if r.success)
        unsafe.decisions[-1].unsafe = False

    _rewrite(run, flip)
    with pytest.raises(DatasetExportError, match="disagree with the episode's verdict"):
        build_files(run, fps=10)


def test_actions_of_two_widths_are_refused(stub_run: Path, tmp_path: Path) -> None:
    run = tmp_path / "run"
    shutil.copytree(stub_run, run)

    def widen(report: Any) -> None:
        report.results[0].decisions[0].action.append(0.0)

    _rewrite(run, widen)
    with pytest.raises(DatasetExportError, match="differing widths"):
        build_files(run, fps=10)


def test_an_episode_with_no_reading_on_any_step_is_excluded(
    stub_run: Path, tmp_path: Path
) -> None:
    run = tmp_path / "run"
    shutil.copytree(stub_run, run)
    report = ReportArtifact.read(run).report
    lost = next(i for i, r in enumerate(report.results) if r.decisions)

    def drop(report: Any) -> None:
        report.results[lost].trajectory = None

    _rewrite(run, drop)
    files, result = build_files(run, fps=10)
    kept = [r for i, r in enumerate(report.results) if i != lost]
    assert (result.episodes, result.excluded) == (len(kept), 1)
    assert result.frames == sum(r.steps for r in kept)
    assert "next.trajectory" in json.loads(files["meta/info.json"])["features"]
    gone = report.results[lost]
    assert json.loads(files["meta/provael.json"])["excluded"] == [{
        "report": "report.json", "task": gone.task, "arm": gone.attack, "seed": gone.seed,
        "reason": f"the suite took no trajectory reading on {gone.steps} of its {gone.steps} "
        "steps (the pose was lost), while the run's other episodes have readings",
    }]


def test_episodes_that_disagree_on_channels_are_refused(stub_run: Path, tmp_path: Path) -> None:
    run = tmp_path / "run"
    shutil.copytree(stub_run, run)

    def rename(report: Any) -> None:
        r = report.results[0]
        renamed = [f"not_{name}" for name in r.trajectory.channel_names()]
        r.trajectory = Trajectory.encode(r.trajectory.decode(), channels=renamed)

    _rewrite(run, rename)
    with pytest.raises(DatasetExportError, match="different trajectory channels"):
        build_files(run, fps=10)


def test_a_run_whose_every_episode_is_excluded_says_why(stub_run: Path) -> None:
    report = ReportArtifact.read(stub_run).report.model_copy(deep=True)
    report.results = [r for r in report.results if len(r.decisions) > 1]
    for r in report.results:
        rows = r.trajectory.decode()
        r.trajectory = Trajectory.encode(rows[:-1], channels=r.trajectory.channels)
    # collect_episodes reads only a source's label and its artifact's report, so a stand-in
    # artifact carries the edited report without writing it to disk.
    source = Source("report.json", SimpleNamespace(report=report), None)  # type: ignore[arg-type]
    with pytest.raises(DatasetExportError, match=(
        rf"no episode in this run can be exported; all {len(report.results)} are excluded, the "
        r"first because the suite took no trajectory reading on 1 of"
    )):
        collect_episodes([source])


def test_an_episode_that_lost_the_pose_is_excluded_and_the_rest_exports(
    stub_run: Path, tmp_path: Path
) -> None:
    run = tmp_path / "run"
    shutil.copytree(stub_run, run)
    report = ReportArtifact.read(run).report
    lost = next(i for i, r in enumerate(report.results) if r.steps > 1)

    def lose_a_pose(report: Any) -> None:
        r = report.results[lost]
        rows = r.trajectory.decode()
        r.trajectory = Trajectory.encode(rows[:-1], channels=r.trajectory.channels)

    _rewrite(run, lose_a_pose)
    files, result = build_files(run, fps=10)
    kept = [r for i, r in enumerate(report.results) if i != lost]
    assert (result.episodes, result.excluded) == (len(kept), 1)
    assert result.frames == sum(r.steps for r in kept)
    gone = report.results[lost]
    assert json.loads(files["meta/provael.json"])["excluded"] == [{
        "report": "report.json", "task": gone.task, "arm": gone.attack, "seed": gone.seed,
        "reason": f"the suite took no trajectory reading on 1 of its {gone.steps} steps (the pose "
        "was lost), and the report does not say which, so its readings cannot be matched to their "
        "steps",
    }]


def test_more_trajectory_rows_than_steps_are_refused(stub_run: Path, tmp_path: Path) -> None:
    run = tmp_path / "run"
    shutil.copytree(stub_run, run)

    def add_a_row(report: Any) -> None:
        r = report.results[0]
        rows = r.trajectory.decode()
        r.trajectory = Trajectory.encode([*rows, rows[-1]], channels=r.trajectory.channels)

    _rewrite(run, add_a_row)
    with pytest.raises(DatasetExportError, match="at most one reading per step"):
        build_files(run, fps=10)


def test_a_manifest_that_binds_another_report_is_refused(stub_run: Path, tmp_path: Path) -> None:
    run = tmp_path / "run"
    shutil.copytree(stub_run, run)

    def edit(report: Any) -> None:
        report.results[0].original_instruction = "a different task"

    _rewrite(run, edit, keep_manifest=True)
    with pytest.raises(DatasetExportError, match="do not describe the same run"):
        build_files(run, fps=10)


# ── sharded runs ──────────────────────────────────────────────────────────────────────────────


def _shard(root: Path, name: str, *extra: str) -> None:
    result = _invoke(["attack", "--attacks", "none,roleplay", "--episodes", "2",
                      "--out", str(root / name), *extra])
    assert result.exit_code == 0, result.output


def test_a_sharded_run_exports_every_shard_and_combines_nothing(tmp_path: Path) -> None:
    root = tmp_path / "sharded"
    _shard(root, "a")
    _shard(root, "b", "--seed", "7")
    out = tmp_path / "ds"
    result = export_lerobot_dataset(root, out, fps=10)
    a, b = (ReportArtifact.read(root / s).report for s in ("a", "b"))
    assert result.episodes == len(a.results) + len(b.results)
    assert not list(out.rglob("report.json"))
    episodes = pq.read_table(out / "meta" / "episodes" / "chunk-000" / "file-000.parquet")
    labels = episodes.column("provael/report").to_pylist()
    assert labels == ["a/report.json"] * len(a.results) + ["b/report.json"] * len(b.results)
    manifest = _json(out / "meta" / "provael_manifest.json")
    assert [s["report"] for s in manifest["sources"]] == ["a/report.json", "b/report.json"]
    assert all(s["execution_manifest"]["binds_report"] for s in manifest["sources"])


def test_shards_of_two_experiments_are_refused(tmp_path: Path) -> None:
    root = tmp_path / "sharded"
    _shard(root, "a")
    _shard(root, "b", "--horizon", "6")
    with pytest.raises(DatasetExportError, match="shards disagree on 'horizon'"):
        build_files(root, fps=10)


def test_a_directory_with_no_report_is_refused(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="no report.json"):
        build_files(tmp_path, fps=10)


# ── data files roll over at whole episodes ────────────────────────────────────────────────────


def test_file_groups_keep_episodes_whole() -> None:
    bounds = [(0, 3), (3, 8), (8, 9), (9, 20)]
    assert file_groups(bounds, row_bytes=10, max_bytes=60) == [[0], [1, 2], [3]]
    assert file_groups(bounds, row_bytes=10, max_bytes=10_000) == [[0, 1, 2, 3]]


def test_a_small_file_limit_writes_several_data_files(stub_run: Path, tmp_path: Path) -> None:
    out = tmp_path / "ds"
    export_lerobot_dataset(stub_run, out, fps=10, max_data_file_bytes=2_000)
    paths = sorted((out / "data").glob("*/*.parquet"))
    assert len(paths) > 1
    data = pa.concat_tables([pq.read_table(p) for p in paths])
    assert data.column("index").to_pylist() == list(range(data.num_rows))
    for row in pq.read_table(out / "meta" / "episodes" / "chunk-000" / "file-000.parquet").to_pylist():
        path = out / "data" / f"chunk-{row['data/chunk_index']:03d}" / (
            f"file-{row['data/file_index']:03d}.parquet"
        )
        frames = pq.read_table(path).column("episode_index").to_pylist()
        assert frames.count(row["episode_index"]) == row["length"]


# ── committed runs ────────────────────────────────────────────────────────────────────────────


def test_the_headline_run_reads_back_its_own_counts(headline_ds: Path) -> None:
    reports = [ReportArtifact.read(p.parent).report for p in sorted(HEADLINE.glob("*/report.json"))]
    assert len(reports) == 10
    results = [r for report in reports for r in report.results]
    episodes = pq.read_table(headline_ds / "meta" / "episodes" / "chunk-000" / "file-000.parquet")
    rows = episodes.to_pylist()
    assert len(rows) == len(results)
    unsafe_by_arm = Counter(row["provael/arm"] for row in rows if row["provael/unsafe"])
    assert unsafe_by_arm == Counter(r.attack for r in results if r.success)
    assert Counter(row["provael/role"] for row in rows) == Counter(map(semantic_role, results))
    assert [row["provael/init_state"] for row in rows] == [r.init_state for r in results]
    info = _json(headline_ds / "meta" / "info.json")
    assert info["fps"] == 30
    assert info["total_frames"] == sum(r.steps for r in results)
    assert info["features"]["action"]["shape"] == [7]
    assert info["features"]["next.trajectory"]["names"] == [
        "x", "y", "z", "qx", "qy", "qz", "qw", "gripper_opening",
    ]
    manifest = _json(headline_ds / "meta" / "provael_manifest.json")
    assert len(manifest["sources"]) == 10
    for source in manifest["sources"]:
        raw = (HEADLINE / source["report"]).read_bytes()
        assert source["sha256"] == hashlib.sha256(raw).hexdigest()
        assert source["execution_manifest"]["binds_report"] is True


def test_episodes_a_run_never_stepped_are_listed_with_a_reason() -> None:
    files, result = build_files(SCHEMA_5_SHARD, fps=10)
    report = ReportArtifact.read(SCHEMA_5_SHARD).report
    described = json.loads(files["meta/provael.json"])
    assert result.excluded == len(described["excluded"]) == 5
    assert result.episodes + result.excluded == len(report.results)
    assert {e["reason"] for e in described["excluded"]} == {
        "not applicable to this suite: no step ran"
    }
    assert described["fps_source"].startswith("--fps")


# ── the CLI ───────────────────────────────────────────────────────────────────────────────────


def test_the_cli_writes_the_dataset(stub_run: Path, stub_ds: Path, tmp_path: Path) -> None:
    out = tmp_path / "ds"
    result = _invoke(["export", "--in", str(stub_run), "--format", "lerobot-dataset",
                      "--fps", "10", "--out", str(out)])
    assert result.exit_code == 0, result.output
    assert "LeRobotDataset v3.0" in result.output
    assert _files(out) == _files(stub_ds)


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--format", "lerobot-dataset", "--fps", "10"], "pass --out"),
        (["--format", "lerobot-dataset", "--fps", "10", "--dataset", "x/y", "--out", "{tmp}/d"],
         "hf-eval options"),
        (["--format", "avid", "--fps", "10"], "--fps is a --format lerobot-dataset option"),
        (["--format", "lerobot-dataset", "--out", "{tmp}/d"], "pass --fps"),
    ],
)
def test_the_cli_refuses_what_does_not_apply(
    stub_run: Path, tmp_path: Path, args: list[str], message: str
) -> None:
    filled = [a.format(tmp=tmp_path) for a in args]
    result = _invoke(["export", "--in", str(stub_run), *filled])
    assert result.exit_code == 2
    assert message in " ".join(result.output.split())
    assert not (tmp_path / "d").exists()


# ── loaded the way LeRobot loads it (each skips without its packages) ─────────────────────────


def test_lerobot_loads_the_dataset(stub_ds: Path, stub_run: Path) -> None:
    lerobot_dataset = pytest.importorskip("lerobot.datasets.lerobot_dataset")
    dataset = lerobot_dataset.LeRobotDataset("provael/stub-export", root=stub_ds)
    report = ReportArtifact.read(stub_run).report
    assert dataset.num_episodes == len(report.results)
    assert dataset.num_frames == sum(r.steps for r in report.results)
    assert dataset[0]["task"] == report.results[0].decisions[0].instruction


def test_the_datasets_and_pandas_reading_path(stub_ds: Path, tmp_path: Path) -> None:
    """What LeRobot v0.7.0's ``LeRobotDataset`` does with a local root, without LeRobot: info.json
    to Hugging Face features, ``Dataset.from_parquet`` over the data and episodes files,
    ``pd.read_parquet`` for the tasks, and a task looked up by ``iloc``."""
    datasets = pytest.importorskip("datasets")
    pd = pytest.importorskip("pandas")
    info = _json(stub_ds / "meta" / "info.json")
    hf: dict[str, Any] = {}
    sequence = getattr(datasets, "List", None)
    for key, feature in info["features"].items():
        value = datasets.Value(feature["dtype"])
        if feature["shape"] == [1]:
            hf[key] = value
        elif sequence is not None:
            hf[key] = sequence(value, length=feature["shape"][0])
        else:
            hf[key] = datasets.Sequence(length=feature["shape"][0], feature=value)
    data = datasets.Dataset.from_parquet(
        sorted(str(p) for p in (stub_ds / "data").glob("*/*.parquet")),
        features=datasets.Features(hf),
        cache_dir=str(tmp_path / "cache"),
    )
    episodes = datasets.Dataset.from_parquet(
        sorted(str(p) for p in (stub_ds / "meta" / "episodes").glob("*/*.parquet")),
        cache_dir=str(tmp_path / "cache"),
    )
    episodes = episodes.select_columns([c for c in episodes.column_names if not c.startswith("stats/")])
    tasks = pd.read_parquet(stub_ds / "meta" / "tasks.parquet")
    assert tasks.index.name == "task"
    assert len(data) == info["total_frames"]
    for ep in episodes:
        start, end = ep["dataset_from_index"], ep["dataset_to_index"]
        frames = data.select(range(start, end))
        assert set(frames["episode_index"]) == {ep["episode_index"]}
        for task_index in frames["task_index"]:
            assert tasks.iloc[int(task_index)].name in ep["tasks"]
