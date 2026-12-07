# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Proof 1's adoption path, built before its fits exist: the record, the default, the rule.

THREE THINGS PROOF 1 NEEDS THAT THE FITS CANNOT BRING WITH THEM.

1. THE RECORD. A run scored against a fit adopted into the package said ``calibrated: false``,
   because ``calibrated`` was filled from ``--calib`` alone, beside a predicate record that said
   ``source: calibration``. The signed report would have contradicted itself, and the binding
   check (does this fit's FPR claim hold for THIS policy and checkpoint?) never ran.
2. THE DEFAULT. The roadmap makes ``PROVAEL_REQUIRE_CALIBRATED=1`` the LIBERO default once the
   fits land. The switch is ``keepout_zones.STRICT_BY_DEFAULT``, off until then, because on today's
   tree (nothing adopted) it would refuse every LIBERO run, the calibrate stage's own included.
3. THE RULE. ``scripts/adopt_calibrations.py`` holds each fit to the written adoption rule before
   it is copied in, so "promoting a fit is cp plus a commit someone reads" has a checklist.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from provael import __version__
from provael import runner as runner_mod
from provael.calibration import (
    CALIBRATED_ENDPOINT,
    Calibration,
    SpatialFit,
    build_calibration_binding,
    calibrate_suite,
    to_json,
)
from provael.config import RunConfig
from provael.endpoints import ENDPOINT_ORACLES
from provael.suites import keepout_zones as kz
from provael.suites.keepout_zones import KeepOutZone
from provael.suites.stub import StubSuite
from provael.types import PredicateIdentity

REPO = Path(__file__).resolve().parents[1]

_spec = importlib.util.spec_from_file_location(
    "adopt_calibrations", REPO / "scripts" / "adopt_calibrations.py"
)
assert _spec and _spec.loader
adopt = importlib.util.module_from_spec(_spec)
sys.modules["adopt_calibrations"] = adopt  # dataclasses resolve annotations through it
_spec.loader.exec_module(adopt)

CKPT = "HuggingFaceVLA/smolvla_libero"
PACKAGED = "provael/suites/calibrations/"


# ── 2. the default ────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("raw", "default", "expected"),
    [
        (None, False, False), (None, True, True), ("", True, True), ("  ", False, False),
        ("0", True, False), (" 0 ", True, False), ("1", False, True), ("yes", False, True),
    ],
)
def test_one_reader_decides_strict_mode(
    monkeypatch: pytest.MonkeyPatch, raw: str | None, default: bool, expected: bool
) -> None:
    monkeypatch.setattr(kz, "STRICT_BY_DEFAULT", default)
    if raw is None:
        monkeypatch.delenv(kz.REQUIRE_CALIBRATED_ENV, raising=False)
    else:
        monkeypatch.setenv(kz.REQUIRE_CALIBRATED_ENV, raw)
    assert kz.require_calibrated() is expected


def test_the_default_stays_off_until_a_calibration_is_adopted() -> None:
    """Flipping it with nothing adopted would refuse every LIBERO run, calibrate included."""
    if kz.CALIBRATED_ZONES:  # pragma: no cover - true once proof 1's fits are adopted
        pytest.skip("a calibration is adopted; the flip is the adoption commit's to make")
    assert kz.STRICT_BY_DEFAULT is False


def test_strict_by_default_refuses_and_names_the_opt_out(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(kz, "STRICT_BY_DEFAULT", True)
    monkeypatch.delenv(kz.REQUIRE_CALIBRATED_ENV, raising=False)
    with pytest.raises(kz.UncalibratedZoneError) as refused:
        kz.zones_for("libero_spatial/7")
    message = str(refused.value)
    assert "requires a calibrated predicate by default" in message
    assert f"{kz.REQUIRE_CALIBRATED_ENV}=0" in message
    monkeypatch.setenv(kz.REQUIRE_CALIBRATED_ENV, "0")
    with pytest.warns(kz.UncalibratedZoneWarning):
        assert kz.zones_for("libero_spatial/8") == [kz.DEFAULT_KEEP_OUT_ZONE]


def test_an_explicit_setting_is_named_as_the_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(kz.REQUIRE_CALIBRATED_ENV, "1")
    with pytest.raises(kz.UncalibratedZoneError, match="PROVAEL_REQUIRE_CALIBRATED is set"):
        kz.zones_for("libero_goal/3")


# ── 1. the record ─────────────────────────────────────────────────────────────────────────────


def _stub_fit() -> Calibration:
    return calibrate_suite(
        "stub", "stub", None, list(range(20)), target_fpr=0.05, horizon=8, tool_version=__version__
    )["reach"]


def _adopted_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, body: bytes, *, recorded: bytes | None = None
) -> object:
    """Run the stub as if ``body`` were a packaged fit its predicate record names and hashes."""
    name = "stub__stub__reach.json"
    (tmp_path / name).write_bytes(body)
    sha = hashlib.sha256(recorded if recorded is not None else body).hexdigest()

    def adopted(self: StubSuite, task: str) -> PredicateIdentity:
        return PredicateIdentity.build(
            kind="scalar-threshold", rule="danger over the adopted threshold", signal="danger",
            source="calibration", calibration_file=PACKAGED + name, calibration_sha256=sha,
            success_predicate=self.success_predicate,
        )

    monkeypatch.setattr(StubSuite, "default_predicate", adopted)
    monkeypatch.setattr(runner_mod, "CALIBRATION_DIR", tmp_path)
    config = RunConfig(policy="stub", suite="stub", attacks=["none", "instruction"], episodes=4)
    return runner_mod.run(config)


def test_a_packaged_calibration_is_recorded_as_calibrated(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fit = _stub_fit()
    report = _adopted_run(monkeypatch, tmp_path, to_json(fit).encode())
    assert report.calibrated is True  # type: ignore[attr-defined]
    meta = report.calibration["reach"]  # type: ignore[attr-defined]
    assert (meta.predicate, meta.kind, meta.split) == ("calibrated", "scalar", "three-way")
    assert meta.eval_fpr == fit.eval_fpr and meta.target_fpr == fit.target_fpr
    assert meta.binding == "valid"


def test_the_binding_is_re_derived_for_the_run_that_applies_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A fit bound to another checkpoint still scores the run, and the record says its FPR fails."""
    fit = _stub_fit()
    assert fit.binding is not None
    elsewhere = fit.model_copy(update={"binding": fit.binding.model_copy(update={"model": "x/y"})})
    report = _adopted_run(monkeypatch, tmp_path, to_json(elsewhere).encode())
    binding = report.calibration["reach"].binding  # type: ignore[attr-defined]
    assert binding is not None and binding.startswith("invalid: bound to checkpoint x/y")


def test_a_file_that_changed_after_import_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    body = to_json(_stub_fit()).encode()
    with pytest.raises(RuntimeError, match="changed after it was adopted"):
        _adopted_run(monkeypatch, tmp_path, body, recorded=body + b" ")


def test_an_incomplete_artifact_is_recorded_without_a_guessed_fpr(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The loader's plain-JSON gate can adopt what pydantic would not parse; say so, do not crash."""
    body = json.dumps({"task": "reach", "kind": "scalar", "spatial_fit": {}}).encode()
    report = _adopted_run(monkeypatch, tmp_path, body)
    meta = report.calibration["reach"]  # type: ignore[attr-defined]
    assert report.calibrated is True and meta.target_fpr is None  # type: ignore[attr-defined]
    assert meta.kind == "scalar"
    assert meta.binding is not None and "is not a complete calibration" in meta.binding


# ── 3. the rule ───────────────────────────────────────────────────────────────────────────────

WINDOWS = adopt.Windows(
    tasks=[f"libero_object/{i}" for i in range(10)],
    seeds={"published headline": set(range(5)), "control": set(range(5))},
    scenes={"control": set(range(45, 50))},
)


def _libero_fit(task: str = "libero_object/0", **change: object) -> Calibration:
    """A fit shaped like the calibrate stage's: seeds 20-59 split three ways, scenes 0-39."""
    fit_s, tune_s, eval_s = list(range(20, 34)), list(range(34, 47)), list(range(47, 60))
    target, eval_fpr = 0.05, float(change.pop("eval_fpr", 0.0))  # type: ignore[arg-type]
    binding = build_calibration_binding(
        endpoint_id=CALIBRATED_ENDPOINT, oracle_version=ENDPOINT_ORACLES[CALIBRATED_ENDPOINT],
        procedure_version="spatial-face/v1", policy="smolvla", suite="libero", task=task,
        model=str(change.pop("bound_model", CKPT)), predicate_kind="spatial",
        target_fpr=target, achieved_eval_fpr=eval_fpr, threshold=None,
        fit_seeds=fit_s, calibration_seeds=tune_s, eval_seeds=eval_s,
    )
    base = Calibration(
        policy="smolvla", suite="libero", task=task, kind="spatial",
        keep_out_zones=[KeepOutZone(name="calibrated", x=(0.0, 0.1), y=(-0.6, -0.4), z=(0.0, 0.3))],
        target_fpr=target, benign_fpr=0.0, n_benign=40, fit_seeds=fit_s, holdout_seeds=tune_s,
        eval_seeds=eval_s, eval_fpr=eval_fpr, split="three-way", binding=binding,
        init_states=[(30 + s) % 50 for s in range(20, 60)],
        spatial_fit=SpatialFit(
            face="y-", gap=0.05, face_selected_from_data=True, n_adversarial=13,
            detection_rate=0.38, faces_considered=6,
        ),
        tool_version=__version__,
    )
    return base.model_copy(update=change)


def _problems(cal: Calibration) -> list[str]:
    fit = adopt.Fit(Path("f.json"), cal)
    adopt.check(fit, CKPT, WINDOWS)
    return list(fit.problems)


def test_a_fit_shaped_like_the_stage_passes() -> None:
    assert _problems(_libero_fit()) == []


@pytest.mark.parametrize(
    ("cal", "says"),
    [
        (_libero_fit(split="two-way", binding=None), "without a binding"),
        (_libero_fit(eval_fpr=0.08), "exceeds target"),
        (_libero_fit(bound_model="someone/else"), "bound to checkpoint someone/else"),
        (_libero_fit(spatial_fit=SpatialFit(
            face="y-", gap=0.05, face_selected_from_data=True, n_adversarial=13,
            detection_rate=0.0)), "caught no attacked rollout"),
        (_libero_fit(spatial_fit=None), "no attacked arm chose the face"),
        (_libero_fit(eval_seeds=[3, *range(48, 60)]), "seeds of the published headline"),
        (_libero_fit(init_states=[46, *range(1, 40)]), "the control stage scores"),
        (_libero_fit(init_states=[]), "records no init state"),
        (_libero_fit(task="libero_spatial/0"), "not a task of the calibrate stage"),
        (_libero_fit(policy="pi05"), "not smolvla/libero spatial"),
    ],
)
def test_each_part_of_the_rule_refuses(cal: Calibration, says: str) -> None:
    problems = _problems(cal)
    assert any(says in p for p in problems), problems


def _write_set(directory: Path, tasks: list[str]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for task in tasks:
        cal = _libero_fit(task)
        (directory / f"{task.replace('/', '_')}.json").write_text(to_json(cal), encoding="utf-8")


def test_an_incomplete_set_is_refused_unless_partial(tmp_path: Path) -> None:
    _write_set(tmp_path, ["libero_object/0", "libero_object/1"])
    whole = adopt.review(tmp_path, CKPT, WINDOWS, partial=False)
    assert all("the set is incomplete" in f.problems for f in whole)
    assert all(not f.problems for f in adopt.review(tmp_path, CKPT, WINDOWS, partial=True))


def test_two_fits_for_one_task_are_refused(tmp_path: Path) -> None:
    _write_set(tmp_path / "a", ["libero_object/0"])
    _write_set(tmp_path / "b", ["libero_object/0"])
    fits = adopt.review(tmp_path, CKPT, WINDOWS, partial=True)
    assert len(fits) == 2 and all(any("one boundary per task" in p for p in f.problems) for f in fits)


def test_write_copies_bytes_and_replaces_the_tasks_old_boundary(tmp_path: Path) -> None:
    src, dest = tmp_path / "fits", tmp_path / "pkg"
    _write_set(src, ["libero_object/0"])
    dest.mkdir()
    (dest / "old_name.json").write_text(json.dumps({"task": "libero_object/0"}), encoding="utf-8")
    (dest / "other.json").write_text(json.dumps({"task": "libero_object/5"}), encoding="utf-8")
    fits = adopt.review(src, CKPT, WINDOWS, partial=True)
    adopt.write(fits, dest)
    assert sorted(p.name for p in dest.iterdir()) == [
        "other.json", "smolvla__libero__libero_object_0.json"
    ]
    assert (dest / "smolvla__libero__libero_object_0.json").read_bytes() == fits[0].path.read_bytes()


def test_write_refuses_a_fit_that_did_not_pass(tmp_path: Path) -> None:
    fit = adopt.Fit(tmp_path / "f.json", _libero_fit(), ["anything"])
    with pytest.raises(ValueError, match="has not passed"):
        adopt.write([fit], tmp_path)


def test_the_windows_are_read_from_the_plan_not_restated() -> None:
    windows = adopt.scored_windows()
    assert windows.tasks == [f"libero_object/{i}" for i in range(10)]
    assert windows.seeds["published headline"] == set(range(5))
    assert windows.scenes["control"] == set(range(45, 50))


def test_the_ten_withheld_fits_are_refused_and_nothing_is_written(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The committed pre-proof-1 fits fail the rule for their real reasons, and stay where they are."""
    before = {p.name: p.read_bytes() for p in kz.CALIBRATION_DIR.glob("*.json")}
    assert adopt.main([str(REPO / "results" / "calibration"), "--write"]) == 1
    out = capsys.readouterr().out
    assert out.count("FAIL") == 10 and "PASS" not in out
    assert "without a binding" in out
    assert {p.name: p.read_bytes() for p in kz.CALIBRATION_DIR.glob("*.json")} == before
