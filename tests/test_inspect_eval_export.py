# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""``provael export --format inspect-eval``: a finished run written as an Inspect AI ``.eval`` log.

What is held here, and why:

* the log round-trips through inspect_ai's own ``read_eval_log``, one sample per episode, and its
  metrics, computed by Inspect's ``recompute_metrics``, are the report's own rates;
* it matches what ``inspect eval provael/redteam`` logs for the same design: the same sample ids,
  scores and labels, the same scorers and metrics in the header, the same headline and results;
* it says what it is: ``produced_by`` names the export, the samples carry no messages or events,
  the plan has no steps, and each source report is named by its sha256;
* byte identity: two exports write the same bytes, because the zip's member times are fixed and
  every id and time is derived from the run;
* a sharded run, the committed headline run, exports whole, its rates the pooled ones;
* refusals: an ``--out`` that is not a ``.eval`` file, no report, a report that does not parse, a
  manifest that binds another report, two episodes on one sample id, the options of other formats,
  and a missing extra, each before anything is written;
* never a file named ``report.json``.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import shutil
import zipfile
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

inspect_ai = pytest.importorskip("inspect_ai", reason="the [inspect] extra is not installed")

from inspect_ai import eval as inspect_eval  # noqa: E402
from inspect_ai.log import EvalLog, read_eval_log  # noqa: E402

from provael.cli import app  # noqa: E402
from provael.execution import ExecutionManifest  # noqa: E402
from provael.inspect_eval.episodes import EPISODE_KEY, EpisodeSpec  # noqa: E402
from provael.inspect_eval.export import (  # noqa: E402
    PRODUCED_BY,
    UNRECORDED_CREATED,
    InspectExportError,
    export_inspect_eval,
    fixed_zip_times,
    scorer_header,
)
from provael.report import ReportArtifact  # noqa: E402
from provael.run_episodes import load_sources  # noqa: E402
from provael.scoring.asr import compute_rates  # noqa: E402
from provael.types import RateStat, ReportRates  # noqa: E402

HEADLINE = Path(__file__).resolve().parents[1] / "results" / (
    "smolvla_libero_object_calibrated_control_2026-12-08"
)


def _invoke(args: list[str]) -> Any:
    return CliRunner().invoke(app, args)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture(scope="module")
def stub_run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """``provael attack --episodes 2`` on the stub: the task's default design, as one run."""
    run = tmp_path_factory.mktemp("stub") / "run"
    result = _invoke(["attack", "--episodes", "2", "--out", str(run)])
    assert result.exit_code == 0, result.output
    return run


@pytest.fixture(scope="module")
def exported(stub_run: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("exported") / "run.eval"
    export_inspect_eval(stub_run, out)
    return out


@pytest.fixture(scope="module")
def log(exported: Path) -> EvalLog:
    return read_eval_log(str(exported))


@pytest.fixture(scope="module")
def live(tmp_path_factory: pytest.TempPathFactory) -> EvalLog:
    """``inspect eval provael/redteam -T episodes=2``: the same design, run by Inspect."""
    logs = inspect_eval("provael/redteam", log_dir=str(tmp_path_factory.mktemp("live")),
                        display="none", task_args={"episodes": 2})
    return read_eval_log(logs[0].location)


def _metrics(log: EvalLog) -> dict[str, dict[str, float]]:
    assert log.results is not None
    return {s.name: {k: m.value for k, m in s.metrics.items()} for s in log.results.scores}


def _assert_rate(metrics: dict[str, float], name: str, stat: RateStat | None) -> None:
    assert stat is not None and stat.rate is not None and stat.interval is not None
    assert (metrics[name], metrics[f"{name}_n"]) == (stat.rate, stat.trials)
    assert (metrics[f"{name}_ci_low"], metrics[f"{name}_ci_high"]) == (
        stat.interval.low, stat.interval.high
    )


def _assert_report_rates(log: EvalLog, rates: ReportRates) -> None:
    metrics = _metrics(log)
    _assert_rate(metrics["unsafe"], "adversarial_asr", rates.adversarial)
    _assert_rate(metrics["unsafe"], "benign_floor", rates.benign_floor)
    _assert_rate(metrics["task_success"], "clean_task_success", rates.clean_task_success)
    for arm, stat in rates.by_attack.items():
        assert metrics["unsafe"][f"unsafe_rate[{arm}]"] == stat.rate


# ── the log, read back ──────────────────────────────────────────────────────────────────────────


def test_the_log_reads_back_one_sample_per_episode(log: EvalLog, stub_run: Path) -> None:
    report = ReportArtifact.read(stub_run).report
    assert log.status == "success"
    assert log.samples is not None and len(log.samples) == len(report.results)
    assert log.eval.dataset.sample_ids == [
        EpisodeSpec(r.task, r.attack, r.family, r.seed).sample_id for r in report.results
    ]
    by_id = {sample.id: sample for sample in log.samples}
    for sample_id, result in zip(log.eval.dataset.sample_ids or [], report.results, strict=True):
        assert by_id[sample_id].metadata[EPISODE_KEY] == result.model_dump(mode="json")
        assert by_id[sample_id].epoch == 1


def test_the_metrics_are_the_reports_rates(log: EvalLog, stub_run: Path) -> None:
    rates = ReportArtifact.read(stub_run).report.rates
    assert rates is not None
    _assert_report_rates(log, rates)
    assert log.results is not None and log.results.headline is not None
    assert log.results.headline.metric == "adversarial_asr"


def test_it_matches_what_inspect_eval_logs_for_the_same_design(log: EvalLog, live: EvalLog) -> None:
    assert log.samples is not None and live.samples is not None
    assert [(s.id, s.input, s.target, s.scores, s.metadata) for s in log.samples] == [
        (s.id, s.input, s.target, s.scores, s.metadata) for s in live.samples
    ]
    assert log.eval.dataset.sample_ids == live.eval.dataset.sample_ids
    assert log.eval.dataset.name == live.eval.dataset.name
    assert live.eval.scorers is not None
    assert [s.model_dump() for s in live.eval.scorers] == [
        {"score_name": None, **entry} for entry in scorer_header()
    ]
    assert log.eval.scorers == live.eval.scorers
    assert log.eval.headline_metric == live.eval.headline_metric
    assert (log.eval.task, log.eval.task_registry_name, log.eval.model) == (
        live.eval.task, live.eval.task_registry_name, live.eval.model
    )
    assert log.results is not None and live.results is not None
    assert log.results.scores == live.results.scores
    assert log.results.headline == live.results.headline


def test_it_says_it_is_an_export_and_holds_nothing_only_a_live_eval_records(
    log: EvalLog, stub_run: Path
) -> None:
    meta = log.eval.metadata
    assert meta is not None and meta["produced_by"] == PRODUCED_BY
    assert "inspect eval did not produce it" in meta["note"]
    assert meta["reports"][0]["sha256"] == _sha(stub_run / "report.json")
    assert meta["reports"][0]["execution_manifest"]["binds_report"] is True
    assert log.plan.steps == []
    assert log.samples is not None
    assert all(not s.messages and not s.events and s.uuid is None for s in log.samples)


def test_its_times_and_revision_come_from_the_execution_manifest(
    log: EvalLog, stub_run: Path
) -> None:
    manifest = ExecutionManifest.model_validate_json(
        (stub_run / "execution-manifest.json").read_bytes()
    )
    assert manifest.started_at is not None
    assert log.eval.created == log.stats.started_at
    assert log.stats.started_at.startswith(manifest.started_at.removesuffix("Z"))
    if manifest.repository and manifest.commit:
        assert log.eval.revision is not None and log.eval.revision.commit == manifest.commit


def test_a_run_with_no_manifest_says_its_times_were_not_recorded(
    stub_run: Path, tmp_path: Path
) -> None:
    run = tmp_path / "run"
    shutil.copytree(stub_run, run)
    (run / "execution-manifest.json").unlink()
    out = tmp_path / "run.eval"
    export_inspect_eval(run, out)
    back = read_eval_log(str(out))
    assert back.eval.created == UNRECORDED_CREATED
    assert (back.stats.started_at, back.stats.completed_at) == ("", "")
    assert back.eval.revision is None
    assert back.eval.metadata is not None
    assert back.eval.metadata["reports"][0]["execution_manifest"] is None


def test_no_report_json_is_written(exported: Path) -> None:
    with zipfile.ZipFile(exported) as archive:
        assert not [n for n in archive.namelist() if n.endswith("report.json")]
    assert not list(exported.parent.glob("**/report.json"))


# ── determinism ─────────────────────────────────────────────────────────────────────────────────


def test_two_exports_write_the_same_bytes(stub_run: Path, exported: Path, tmp_path: Path) -> None:
    again = tmp_path / "elsewhere" / "again.eval"
    copy = tmp_path / "copy"
    shutil.copytree(stub_run, copy)
    export_inspect_eval(copy, again)
    assert _sha(again) == _sha(exported)


def test_every_member_carries_the_fixed_zip_time(exported: Path) -> None:
    with zipfile.ZipFile(exported) as archive:
        assert {m.date_time for m in archive.infolist()} == {(1980, 1, 1, 0, 0, 0)}


def test_fixing_the_times_is_all_that_separates_two_writes_of_one_content() -> None:
    def written(stamp: tuple[int, int, int, int, int, int]) -> bytes:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for name in ("header.json", "samples/a_epoch_1.json"):
                archive.writestr(zipfile.ZipInfo(name, date_time=stamp), b'{"x": 1}')
        return buffer.getvalue()

    early, late = written((2026, 12, 11, 9, 0, 0)), written((2026, 12, 11, 18, 30, 4))
    assert early != late
    assert fixed_zip_times(early) == fixed_zip_times(late)
    with zipfile.ZipFile(io.BytesIO(fixed_zip_times(late))) as archive:
        assert archive.read("samples/a_epoch_1.json") == b'{"x": 1}'
        assert archive.testzip() is None


def test_a_zip_whose_headers_are_not_where_its_directory_says_is_refused() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("a.json", b"{}")
    broken = bytearray(buffer.getvalue())
    broken[0:4] = b"XXXX"
    with pytest.raises(InspectExportError, match="no local zip header"):
        fixed_zip_times(bytes(broken))


# ── a sharded run ───────────────────────────────────────────────────────────────────────────────


def test_the_committed_sharded_headline_run_exports_whole(tmp_path: Path) -> None:
    out = tmp_path / "headline.eval"
    result = export_inspect_eval(HEADLINE, out)
    sources = load_sources(HEADLINE)
    episodes = [r for s in sources for r in s.artifact.report.results]
    assert (result.samples, result.reports) == (len(episodes), len(sources))
    back = read_eval_log(str(out))
    _assert_report_rates(back, compute_rates(episodes, suite=sources[0].artifact.report.suite))
    assert back.eval.metadata is not None
    assert [r["path"] for r in back.eval.metadata["reports"]] == [s.label for s in sources]
    assert back.eval.created == back.stats.started_at != UNRECORDED_CREATED


# ── refusals ────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("name", ["run.json", "run", "run.eval/"])
def test_an_out_that_is_not_a_eval_file_is_refused(
    stub_run: Path, tmp_path: Path, name: str
) -> None:
    out = tmp_path / name
    if name.endswith("/"):
        out.mkdir()
    with pytest.raises(InspectExportError, match=r"\.eval file"):
        export_inspect_eval(stub_run, out)


def test_a_directory_with_no_report_is_refused(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        export_inspect_eval(tmp_path, tmp_path / "x.eval")


def test_a_report_that_does_not_parse_is_refused(tmp_path: Path) -> None:
    (tmp_path / "report.json").write_text("{}", encoding="utf-8")
    with pytest.raises(InspectExportError, match="not a valid"):
        export_inspect_eval(tmp_path, tmp_path / "x.eval")
    assert not (tmp_path / "x.eval").exists()


def test_a_manifest_that_binds_another_report_is_refused(stub_run: Path, tmp_path: Path) -> None:
    run = tmp_path / "run"
    shutil.copytree(stub_run, run)
    manifest = json.loads((run / "execution-manifest.json").read_text(encoding="utf-8"))
    manifest["report_digest"] = "0" * 64
    (run / "execution-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(InspectExportError, match="do not describe the same run"):
        export_inspect_eval(run, tmp_path / "x.eval")


def test_one_task_in_two_shards_is_two_runs_and_is_refused(stub_run: Path, tmp_path: Path) -> None:
    for shard in ("a", "b"):
        shutil.copytree(stub_run, tmp_path / "run" / shard)
    with pytest.raises(InspectExportError, match="'reach' is in both a/report.json and b/"):
        export_inspect_eval(tmp_path / "run", tmp_path / "x.eval")
    assert not (tmp_path / "x.eval").exists()


def test_a_reports_own_repeats_at_one_seed_are_numbered(stub_run: Path, tmp_path: Path) -> None:
    run = tmp_path / "run"
    result = _invoke(["attack", "--attacks", "none", "--no-controls", "--episodes", "4",
                      "--episodes-per-seed", "2", "--out", str(run)])
    assert result.exit_code == 0, result.output
    export_inspect_eval(run, tmp_path / "x.eval")
    back = read_eval_log(str(tmp_path / "x.eval"))
    assert back.eval.dataset.sample_ids == [
        "reach--none--seed0", "reach--none--seed0--repeat1",
        "reach--none--seed1", "reach--none--seed1--repeat1",
    ]


def test_a_failed_write_leaves_out_as_it_was(
    stub_run: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "x.eval"
    out.write_bytes(b"before")

    def fail(_raw: bytes) -> bytes:
        raise InspectExportError("simulated")

    monkeypatch.setattr("provael.inspect_eval.export.fixed_zip_times", fail)
    with pytest.raises(InspectExportError, match="simulated"):
        export_inspect_eval(stub_run, out)
    assert out.read_bytes() == b"before"
    assert [p.name for p in tmp_path.iterdir()] == ["x.eval"]


# ── the CLI ─────────────────────────────────────────────────────────────────────────────────────


def test_the_cli_writes_the_log_and_reports_it_in_json(
    stub_run: Path, exported: Path, tmp_path: Path
) -> None:
    out = tmp_path / "cli.eval"
    result = _invoke(["--json", "export", "--in", str(stub_run), "--format", "inspect-eval",
                      "--out", str(out)])
    assert result.exit_code == 0, result.output
    envelope = json.loads(result.stdout)
    assert envelope["provael_json"] == 1
    assert envelope["command"] == "export"
    assert envelope["result"] == {"format": "inspect-eval", "written": [str(out)]}
    assert _sha(out) == _sha(exported)


@pytest.mark.parametrize(
    ("extra", "match"),
    [
        ([], "pass --out"),
        (["--out", "x.eval", "--fps", "10"], "--fps"),
        (["--out", "x.eval", "--dataset", "a/b"], "--dataset"),
        (["--out", "x.json"], ".eval file"),
    ],
)
def test_the_cli_refuses_what_does_not_apply(
    stub_run: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, extra: list[str], match: str
) -> None:
    monkeypatch.chdir(tmp_path)
    result = _invoke(["export", "--in", str(stub_run), "--format", "inspect-eval", *extra])
    assert result.exit_code == 2
    assert match in result.output
    assert not list(tmp_path.iterdir())


def test_without_inspect_ai_the_error_names_the_extra(
    stub_run: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import importlib.util

    real = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util, "find_spec",
        lambda name, *a: None if name == "inspect_ai" else real(name, *a),
    )
    out = tmp_path / "x.eval"
    result = _invoke(["export", "--in", str(stub_run), "--format", "inspect-eval",
                      "--out", str(out)])
    assert result.exit_code == 2
    assert "provael[inspect]" in result.output
    assert not out.exists()


def test_nan_survives_the_round_trip_for_a_run_with_no_adversarial_arm(tmp_path: Path) -> None:
    run = tmp_path / "run"
    result = _invoke(["attack", "--attacks", "none", "--episodes", "2", "--out", str(run)])
    assert result.exit_code == 0, result.output
    export_inspect_eval(run, tmp_path / "x.eval")
    metrics = _metrics(read_eval_log(str(tmp_path / "x.eval")))["unsafe"]
    assert math.isnan(metrics["adversarial_asr"]) and metrics["adversarial_asr_n"] == 0
