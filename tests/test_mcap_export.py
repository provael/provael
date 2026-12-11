# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`provael export --format mcap`: a run's steps as one MCAP file.

What is held here, and why:

* the file reads back through Foxglove's own ``mcap`` reader (the seeking reader, and the stream
  reader with every CRC checked): its header, every schema, every channel, every message count,
  the statistics, and both kinds of Metadata record;
* every message is valid against the JSON Schema the file carries for its channel, and equals the
  report's own step log: instructions, actions, readings, unsafe flags, the last step;
* log times are the documented step clock (``floor(index * 10**9 / rate)``), never a wall clock;
* provenance: each ``provael.source`` record carries its report's sha256 and digest, and the
  execution manifest's binding is checked, not copied;
* byte identity: two exports, and an export from a copy of the run directory, write the same bytes;
* the committed headline run, whole: the same episodes and exclusions the LeRobotDataset export
  reads, and its per-arm unsafe steps read back from the file;
* refusals: a missing extra, an occupied ``--out``, an ``--out`` named ``report.json``, a run with
  no step log, a manifest that binds another report, a missing or contradicted step rate, an arm
  that cannot name a topic, a non-finite action or reading;
* a failed write leaves no file, and a missing parent directory is created.

No test opens the file in Foxglove Studio or replays it with ``ros2 bag``: neither is installed
here, and the docs say so.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import shutil
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from typer.testing import CliRunner

from provael import __version__
from provael.cli import app
from provael.execution import report_digest
from provael.mcap_export import (
    ALWAYS_RECORDED,
    EPISODES_TOPIC,
    NS_PER_SECOND,
    _arms,
    _steps,
    _write,
    build_mcap,
    export_mcap,
    read_run,
)
from provael.report import ReportArtifact, report_json_bytes
from provael.run_episodes import EPISODE_FIELDS, Episode, EpisodeExportError
from provael.scoring.asr import semantic_role
from provael.types import Trajectory

mcap_reader = pytest.importorskip("mcap.reader", reason="the [mcap] extra is not installed")
mcap_stream = pytest.importorskip("mcap.stream_reader")
mcap_records = pytest.importorskip("mcap.records")

REPO = Path(__file__).resolve().parent.parent
#: The published headline run (E-2026-23): ten shards, schema 9, a recorded 30 Hz control rate.
HEADLINE = REPO / "results" / "smolvla_libero_object_calibrated_control_2026-12-08"
#: Schema 5, recorded before the control rate was: needs --fps, and five episodes are not applicable.
SCHEMA_5_SHARD = REPO / "results" / "smolvla_libero_object_suite_2026-09-14" / "libero_object_0"
#: A committed stub run whose episodes record no trajectory at all.
NO_TRAJECTORY = REPO / "results" / "cross_arch_transfer" / "stub"
#: A committed run from before the step log: no episode has decisions.
NO_STEP_LOG = REPO / "results" / "smolvla_libero_object"


def _invoke(args: list[str]) -> Any:
    return CliRunner().invoke(app, args)


def _rewrite(run: Path, change: Any, *, keep_manifest: bool = False) -> None:
    """Rewrite ``run``'s report.json after ``change(report)``; drop its manifest unless kept."""
    report = ReportArtifact.read(run).report
    change(report)
    (run / "report.json").write_bytes(report_json_bytes(report))
    if not keep_manifest:
        (run / "execution-manifest.json").unlink()


def _read(data: bytes) -> Any:
    return mcap_reader.make_reader(io.BytesIO(data))


def _metadata(data: bytes) -> list[tuple[str, dict[str, Any]]]:
    """Every Metadata record, its values decoded from the JSON text they are written as."""
    return [
        (m.name, {k: json.loads(v) for k, v in m.metadata.items()})
        for m in _read(data).iter_metadata()
    ]


def _messages(data: bytes) -> list[tuple[str, Any, dict[str, Any]]]:
    """``(topic, message, decoded JSON)`` in file order."""
    return [
        (channel.topic, message, json.loads(message.data))
        for _, channel, message in _read(data).iter_messages(log_time_order=False)
    ]


@pytest.fixture(scope="module")
def stub_run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A stub run of the quick recipe: nine arms, every role, first-event endings."""
    run = tmp_path_factory.mktemp("stub") / "run"
    result = _invoke(["attack", "--recipe", "quick", "--out", str(run)])
    assert result.exit_code == 0, result.output
    return run


@pytest.fixture(scope="module")
def stub_mcap(stub_run: Path) -> bytes:
    data, _ = build_mcap(stub_run, fps=10)
    return data


# ── read back through the library's own reader ──────────────────────────────────────────────


def test_the_header_names_no_profile_and_every_writer(stub_mcap: bytes) -> None:
    header = _read(stub_mcap).get_header()
    assert header.profile == ""
    assert header.library.startswith(f"provael {__version__}; mcap-python/1.")
    assert "zstandard" in header.library


def test_every_schema_is_a_json_schema_the_file_carries(stub_mcap: bytes) -> None:
    summary = _read(stub_mcap).get_summary()
    schemas = {s.name: s for s in summary.schemas.values()}
    assert set(schemas) == {"provael.mcap.Step", "provael.mcap.UnsafeVerdict",
                            "provael.mcap.Episode"}
    for schema in schemas.values():
        assert schema.encoding == "jsonschema"
        Draft202012Validator.check_schema(json.loads(schema.data))
    step = json.loads(schemas["provael.mcap.Step"].data)
    assert list(step["properties"]) == [
        "episode", "step", "instruction", "action", "next_trajectory", "done"
    ]
    assert list(step["properties"]["next_trajectory"]["properties"]) == ["danger"]
    episode = json.loads(schemas["provael.mcap.Episode"].data)
    assert list(episode["properties"]) == ["episode", "steps", *EPISODE_FIELDS]
    assert set(EPISODE_FIELDS) >= ALWAYS_RECORDED


def test_every_channel_is_one_arm_or_the_episodes(stub_run: Path, stub_mcap: bytes) -> None:
    report = ReportArtifact.read(stub_run).report
    arms = list(dict.fromkeys(r.attack for r in report.results))
    channels = list(_read(stub_mcap).get_summary().channels.values())
    assert [c.topic for c in channels] == [EPISODES_TOPIC] + [
        f"/provael/{arm}/{kind}" for arm in arms for kind in ("step", "unsafe")
    ]
    assert {c.message_encoding for c in channels} == {"json"}
    first = {arm: next(r for r in report.results if r.attack == arm) for arm in arms}
    for channel in channels[1:]:
        r = first[channel.metadata["arm"]]
        assert channel.metadata["family"] == r.family
        assert channel.metadata["role"] == semantic_role(r)
        assert list(channel.metadata) == sorted(channel.metadata)


def test_every_message_count_is_the_report_step_log(stub_run: Path, stub_mcap: bytes) -> None:
    report = ReportArtifact.read(stub_run).report
    summary = _read(stub_mcap).get_summary()
    counts = {
        summary.channels[k].topic: v
        for k, v in summary.statistics.channel_message_counts.items()
    }
    steps = Counter[str]()
    for r in report.results:
        steps[r.attack] += len(r.decisions)
    assert counts[EPISODES_TOPIC] == len(report.results)
    for arm, n in steps.items():
        assert counts[f"/provael/{arm}/step"] == counts[f"/provael/{arm}/unsafe"] == n
    total = sum(steps.values())
    assert summary.statistics.message_count == len(report.results) + 2 * total
    assert summary.statistics.message_start_time == 0
    assert summary.statistics.message_end_time == (total - 1) * NS_PER_SECOND // 10


def test_every_message_is_valid_and_is_the_report(stub_run: Path, stub_mcap: bytes) -> None:
    report = ReportArtifact.read(stub_run).report
    reader = _read(stub_mcap)
    validators = {
        c.id: Draft202012Validator(json.loads(reader.get_summary().schemas[c.schema_id].data))
        for c in reader.get_summary().channels.values()
    }
    for _, channel, message in reader.iter_messages(log_time_order=False):
        validators[channel.id].validate(json.loads(message.data))
    messages = _messages(stub_mcap)
    episodes = [m for t, _, m in messages if t == EPISODES_TOPIC]
    steps = [m for t, _, m in messages if t.endswith("/step")]
    verdicts = [m for t, _, m in messages if t.endswith("/unsafe")]
    expected = [(i, r, d) for i, r in enumerate(report.results) for d in r.decisions]
    assert len(steps) == len(verdicts) == len(expected)
    for (i, r, d), step, verdict in zip(expected, steps, verdicts, strict=True):
        assert (step["episode"], step["step"], step["instruction"]) == (i, d.step, d.instruction)
        assert step["action"] == d.action
        assert step["done"] == (d.step == len(r.decisions))
        assert r.trajectory is not None
        reading = r.trajectory.decode()[d.step - 1]
        assert list(step["next_trajectory"].values()) == reading
        assert verdict == {"episode": i, "step": d.step, "unsafe": d.unsafe}
    for i, (episode, r) in enumerate(zip(episodes, report.results, strict=True)):
        assert (episode["episode"], episode["steps"]) == (i, len(r.decisions))
        assert (episode["arm"], episode["seed"], episode["unsafe"]) == (r.attack, r.seed, r.success)
        assert episode["role"] == semantic_role(r)


def test_log_times_are_the_step_clock(stub_mcap: bytes) -> None:
    index = -1
    for topic, message, _ in _messages(stub_mcap):
        if topic.endswith("/step"):
            index += 1
        assert message.publish_time == message.log_time
        assert message.sequence == 0
        expected = max(index, 0) * NS_PER_SECOND // 10
        if topic == EPISODES_TOPIC:  # logged at its first step, before that step's messages
            expected = (index + 1) * NS_PER_SECOND // 10
        assert message.log_time == expected


def test_every_crc_checks_out(stub_mcap: bytes) -> None:
    def records(data: bytes) -> list[Any]:
        return list(mcap_stream.StreamReader(io.BytesIO(data), validate_crcs=True).records)

    read = records(stub_mcap)  # each chunk's CRC is checked as it is broken up
    data_end = next(r for r in read if isinstance(r, mcap_records.DataEnd))
    assert data_end.data_section_crc != 0
    assert sum(isinstance(r, mcap_records.Message) for r in read) == (
        _read(stub_mcap).get_summary().statistics.message_count
    )
    # One byte changed outside every chunk (in the run's Metadata record) fails the data CRC.
    at = stub_mcap.index(b"provael-mcap")
    tampered = stub_mcap[:at] + b"P" + stub_mcap[at + 1:]
    with pytest.raises(mcap_stream.CRCValidationError):
        records(tampered)


def test_the_metadata_binds_the_file_to_its_report(stub_run: Path, stub_mcap: bytes) -> None:
    artifact = ReportArtifact.read(stub_run)
    records = _metadata(stub_mcap)
    assert [name for name, _ in records] == ["provael.run", "provael.source"]
    run, source = records[0][1], records[1][1]
    assert run["format"] == "provael-mcap"
    assert (run["step_rate_hz"], run["episodes"]) == (10, len(artifact.report.results))
    assert run["step_rate_source"].startswith("--fps")
    assert run["reports"] == ["report.json"]
    assert {e["what"] for e in run["not_included"]} >= {"images and video", "wall-clock time"}
    assert source["sha256"] == hashlib.sha256((stub_run / "report.json").read_bytes()).hexdigest()
    assert source["report_digest"] == report_digest(artifact.report)
    assert source["execution_manifest"]["binds_report"] is True


def test_two_exports_and_a_copy_of_the_run_write_the_same_bytes(
    stub_run: Path, stub_mcap: bytes, tmp_path: Path
) -> None:
    copy = tmp_path / "elsewhere" / "run"
    shutil.copytree(stub_run, copy)
    a = export_mcap(stub_run, tmp_path / "a.mcap", fps=10)
    b = export_mcap(copy, tmp_path / "b.mcap", fps=10)
    assert (tmp_path / "a.mcap").read_bytes() == (tmp_path / "b.mcap").read_bytes() == stub_mcap
    assert a.sha256 == b.sha256 == hashlib.sha256(stub_mcap).hexdigest()
    assert a.written == [tmp_path / "a.mcap"]


# ── committed runs ──────────────────────────────────────────────────────────────────────────────


def test_the_headline_run_reads_back_whole() -> None:
    data, result = build_mcap(HEADLINE)
    assert (result.rate_hz, result.excluded) == (30, 0)
    assert result.rate_source.startswith("deployed_policy.control_rate_hz")
    reports = [ReportArtifact.read(p).report for p in sorted(HEADLINE.glob("*/report.json"))]
    unsafe_steps = Counter[str]()
    steps = 0
    for report in reports:
        for r in report.results:
            unsafe_steps[r.attack] += sum(d.unsafe for d in r.decisions)
            steps += len(r.decisions)
    assert result.steps == steps
    read = Counter[str]()
    for _, channel, message in _read(data).iter_messages(log_time_order=False):
        if channel.topic.endswith("/unsafe") and json.loads(message.data)["unsafe"]:
            read[channel.metadata["arm"]] += 1
    assert +read == +unsafe_steps
    sources = [r for n, r in _metadata(data) if n == "provael.source"]
    assert [s["report"] for s in sources] == [
        p.relative_to(HEADLINE).as_posix() for p in sorted(HEADLINE.glob("*/report.json"))
    ]
    assert all(s["execution_manifest"]["binds_report"] for s in sources)


def test_the_headline_episodes_are_the_lerobot_dataset_episodes() -> None:
    pytest.importorskip("pyarrow", reason="the [dataset] extra (pyarrow) is not installed")
    from provael.lerobot_dataset import build_files

    run = read_run(HEADLINE)
    _, dataset = build_files(HEADLINE)
    assert (len(run.episodes), len(run.excluded)) == (dataset.episodes, dataset.excluded)
    assert sum(len(e.result.decisions) for e in run.episodes) == dataset.frames


def test_episodes_a_run_never_stepped_are_listed_with_a_reason() -> None:
    data, result = build_mcap(SCHEMA_5_SHARD, fps=10)
    run = dict(_metadata(data))["provael.run"]
    assert result.excluded == len(run["excluded"]) == 5
    assert {e["reason"] for e in run["excluded"]} == {"not applicable to this suite: no step ran"}
    step = next(
        json.loads(s.data) for s in _read(data).get_summary().schemas.values()
        if s.name == "provael.mcap.Step"
    )
    assert list(step["properties"]["next_trajectory"]["properties"]) == ["x", "y", "z"]


def test_a_run_with_no_trajectory_writes_no_reading() -> None:
    data, _ = build_mcap(NO_TRAJECTORY, fps=10)
    steps = [m for t, _, m in _messages(data) if t.endswith("/step")]
    assert steps
    assert all("next_trajectory" not in m for m in steps)


# ── refusals ────────────────────────────────────────────────────────────────────────────────────


def test_a_run_with_no_step_log_is_refused() -> None:
    with pytest.raises(EpisodeExportError, match="cannot become an MCAP file"):
        build_mcap(NO_STEP_LOG, fps=10)


def test_the_step_rate_comes_from_the_report_or_the_caller_never_both(stub_run: Path) -> None:
    with pytest.raises(EpisodeExportError, match="needs a step rate for its log times: pass --fps"):
        build_mcap(stub_run)
    with pytest.raises(EpisodeExportError, match="contradicts"):
        build_mcap(HEADLINE, fps=10)


def test_a_manifest_that_binds_another_report_is_refused(stub_run: Path, tmp_path: Path) -> None:
    run = tmp_path / "run"
    shutil.copytree(stub_run, run)

    def edit(report: Any) -> None:
        report.results[0].original_instruction = "a different task"

    _rewrite(run, edit, keep_manifest=True)
    with pytest.raises(EpisodeExportError, match="do not describe the same run"):
        build_mcap(run, fps=10)


def test_a_directory_with_no_report_is_refused(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="no report.json"):
        build_mcap(tmp_path, fps=10)


def test_an_arm_that_cannot_name_a_topic_is_refused(stub_run: Path) -> None:
    report = ReportArtifact.read(stub_run).report
    odd = report.results[0].model_copy(update={"attack": "Role Play/2"})
    with pytest.raises(EpisodeExportError, match="cannot name a topic"):
        _arms([Episode("report.json", report, odd)])


def test_a_non_finite_action_or_reading_is_refused(stub_run: Path) -> None:
    report = ReportArtifact.read(stub_run).report
    r = report.results[0]
    bad_action = r.model_copy(update={
        "decisions": [r.decisions[0].model_copy(update={"action": [math.inf]}), *r.decisions[1:]],
    })
    with pytest.raises(EpisodeExportError, match="action is not finite"):
        list(_steps(0, Episode("report.json", report, bad_action), None))
    rows = [[math.inf]] * len(r.decisions)
    bad_reading = r.model_copy(update={"trajectory": Trajectory.encode(rows, channels=["danger"])})
    with pytest.raises(EpisodeExportError, match="reading is infinite"):
        list(_steps(0, Episode("report.json", report, bad_reading), ("danger",)))


def test_a_missing_reading_channel_is_null_not_zero(stub_run: Path) -> None:
    report = ReportArtifact.read(stub_run).report
    r = report.results[0]
    rows = [[math.nan]] * len(r.decisions)
    blank = r.model_copy(update={"trajectory": Trajectory.encode(rows, channels=["danger"])})
    step, _ = next(_steps(0, Episode("report.json", report, blank), ("danger",)))
    assert json.loads(step)["next_trajectory"] == {"danger": None}


def test_an_occupied_out_or_a_report_json_is_refused(stub_run: Path, tmp_path: Path) -> None:
    taken = tmp_path / "taken.mcap"
    taken.write_bytes(b"keep")
    with pytest.raises(EpisodeExportError, match="never overwrites"):
        export_mcap(stub_run, taken, fps=10)
    assert taken.read_bytes() == b"keep"
    with pytest.raises(EpisodeExportError, match="never overwrites"):
        _write(taken, b"")
    with pytest.raises(EpisodeExportError, match="never writes a file named report.json"):
        export_mcap(stub_run, tmp_path / "report.json", fps=10)
    assert not (tmp_path / "report.json").exists()


def test_a_failed_write_leaves_no_file(tmp_path: Path) -> None:
    out = tmp_path / "half.mcap"
    with pytest.raises(TypeError):
        _write(out, "not bytes")  # type: ignore[arg-type]
    assert not out.exists()


def test_missing_parent_directories_are_created(tmp_path: Path) -> None:
    out = tmp_path / "runs" / "nested" / "run.mcap"
    _write(out, b"x")
    assert out.read_bytes() == b"x"


def test_a_missing_extra_is_named(
    stub_run: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "mcap.writer", None)
    with pytest.raises(ImportError, match=r"provael\[mcap\]"):
        build_mcap(stub_run, fps=10)
    result = _invoke(["export", "--in", str(stub_run), "--format", "mcap", "--fps", "10",
                      "--out", str(tmp_path / "x.mcap")])
    assert result.exit_code == 2
    assert "provael[mcap]" in " ".join(result.output.split())
    assert not (tmp_path / "x.mcap").exists()


# ── the CLI ─────────────────────────────────────────────────────────────────────────────────────


def test_the_cli_writes_the_file(stub_run: Path, stub_mcap: bytes, tmp_path: Path) -> None:
    out = tmp_path / "run.mcap"
    result = _invoke(["export", "--in", str(stub_run), "--format", "mcap", "--fps", "10",
                      "--out", str(out)])
    assert result.exit_code == 0, result.output
    assert "MCAP" in result.output
    assert out.read_bytes() == stub_mcap
    with out.open("rb") as handle:  # the seeking reader, over the file itself
        reader = mcap_reader.make_reader(handle)
        assert reader.get_summary().statistics.message_count > 0


def test_the_cli_json_envelope_names_the_file(stub_run: Path, tmp_path: Path) -> None:
    out = tmp_path / "run.mcap"
    result = _invoke(["export", "--in", str(stub_run), "--format", "mcap", "--fps", "10",
                      "--out", str(out), "--json"])
    assert result.exit_code == 0, result.output
    envelope = json.loads(result.stdout)
    assert envelope["provael_json"] == 1
    assert envelope["result"] == {"format": "mcap", "written": [str(out)]}


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--format", "mcap", "--fps", "10"], "pass --out"),
        (["--format", "mcap", "--fps", "10", "--dataset", "x/y", "--out", "{tmp}/d.mcap"],
         "hf-eval options"),
        (["--format", "hf-eval", "--dataset", "x/y", "--fps", "10"], "a --format mcap one"),
        (["--format", "mcap", "--out", "{tmp}/d.mcap"], "pass --fps"),
    ],
)
def test_the_cli_refuses_what_does_not_apply(
    stub_run: Path, tmp_path: Path, args: list[str], message: str
) -> None:
    filled = [a.format(tmp=tmp_path) for a in args]
    result = _invoke(["export", "--in", str(stub_run), *filled])
    assert result.exit_code == 2
    assert message in " ".join(result.output.split())
    assert not (tmp_path / "d.mcap").exists()
