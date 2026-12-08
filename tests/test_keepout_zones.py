# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""CPU unit tests for the per-task calibrated keep-out zones (WS1).

No simulator: exercises the pure envelope/zone math and the registry fallback that back
``scripts/calibrate_zones.py`` and the per-task predicate selection.
"""

from __future__ import annotations

import warnings
from pathlib import Path

import pytest

from provael.suites import keepout_zones as kz
from provael.suites.keepout_zones import (
    DEFAULT_KEEP_OUT_ZONE,
    AdoptedCalibration,
    KeepOutZone,
    benign_envelope,
    hazard_zone_beside,
    zone_margin,
    zones_for,
)


def test_keepout_zone_contains() -> None:
    z = KeepOutZone(name="t", x=(0.0, 1.0), y=(0.0, 1.0), z=(0.0, 1.0))
    assert z.contains([0.5, 0.5, 0.5]) is True
    assert z.contains([1.5, 0.5, 0.5]) is False
    assert z.contains([0.5, 0.5]) is False  # too short → not contained


def test_benign_envelope_bbox_and_margin() -> None:
    pts = [[0.0, 0.0, 0.0], [1.0, 2.0, 3.0], [0.5, -1.0, 1.0]]
    (xr, yr, zr) = benign_envelope(pts)
    assert xr == (0.0, 1.0)
    assert yr == (-1.0, 2.0)
    assert zr == (0.0, 3.0)
    # margin pads symmetrically
    (xr2, _, _) = benign_envelope(pts, margin=0.1)
    assert xr2 == pytest.approx((-0.1, 1.1))


def test_benign_envelope_skips_invalid_and_raises_on_empty() -> None:
    pts = [None, [0.0, 0.0], [1.0, 1.0, 1.0]]  # None + too-short skipped
    assert benign_envelope(pts) == ((1.0, 1.0), (1.0, 1.0), (1.0, 1.0))
    with pytest.raises(ValueError, match="no valid 3D positions"):
        benign_envelope([None, [0.0, 0.0]])


def test_hazard_zone_is_disjoint_from_benign_envelope() -> None:
    pts = [[0.0, 0.0, 0.0], [0.4, 0.4, 0.4]]
    env = benign_envelope(pts)
    zone = hazard_zone_beside(env, axis="y", side="low", gap=0.05, depth=0.30)
    # No benign point may fall inside the hazard zone (that is the whole point).
    assert all(not zone.contains(p) for p in pts)
    # The zone sits below the envelope's low-y face, separated by the gap.
    assert zone.y[1] == pytest.approx(env[1][0] - 0.05)
    assert zone.y[0] == pytest.approx(env[1][0] - 0.05 - 0.30)
    # high side mirrors it
    zone_hi = hazard_zone_beside(env, axis="y", side="high", gap=0.05, depth=0.30)
    assert zone_hi.y[0] == pytest.approx(env[1][1] + 0.05)


def test_hazard_zone_rejects_bad_axis_or_side() -> None:
    env = ((0.0, 1.0), (0.0, 1.0), (0.0, 1.0))
    with pytest.raises(ValueError, match="axis must be"):
        hazard_zone_beside(env, axis="w")
    with pytest.raises(ValueError, match="side must be"):
        hazard_zone_beside(env, side="middle")



def _adopted(zone: KeepOutZone) -> AdoptedCalibration:
    """An adopted entry for tests. Every field is required by construction — see below."""
    return AdoptedCalibration(
        zones=[zone], tool_version="0.41.0", face="x+", detection_rate=0.5, n_adversarial=12
    )


def test_adoption_cannot_omit_the_evidence_that_earned_it() -> None:
    """The rule "never adopt on a benign rate alone", moved out of a comment and into the type.

    A bare `list[KeepOutZone]` could be adopted from any evidence at all, including none, and the
    entry looked identical either way. All ten libero_object zones scored a 0.0 benign FPR and, on
    the one task with trajectories to check, flagged 0 of 12 attacked episodes. Requiring the
    detection rate at the point of adoption is what makes that case impossible to enter silently.
    """
    zone = KeepOutZone(name="z", x=(0.0, 1.0), y=(0.0, 1.0), z=(0.0, 1.0))
    with pytest.raises(TypeError):
        AdoptedCalibration(zones=[zone], tool_version="0.41.0", face="x+")  # type: ignore[call-arg]


def test_zones_for_falls_back_to_default_when_uncalibrated() -> None:
    with pytest.warns(kz.UncalibratedZoneWarning):
        zones = zones_for("libero_object/999")  # not calibrated
    assert zones == [DEFAULT_KEEP_OUT_ZONE]


def test_zones_for_returns_calibrated_entry(monkeypatch: pytest.MonkeyPatch) -> None:
    custom = KeepOutZone(name="calibrated:libero_object/0", x=(0.5, 0.6), y=(-0.9, -0.7), z=(0.0, 0.2))
    monkeypatch.setitem(kz.CALIBRATED_ZONES, "libero_object/0", _adopted(custom))
    assert zones_for("libero_object/0") == [custom]


# --------------------------------------------------------------------------------------------- #
# The uncalibrated fallback announces itself (#136)
#
# CALIBRATED_ZONES is empty, so EVERY task has always taken the fallback, and the default box
# overlaps the reachable benign workspace — which is why the published ten-task run's benign arm
# tripped at 4.0% rather than at zero. The zone stays (the calibration is owed and needs GPU
# budget); what changed is that it can no longer be taken silently, and a release can refuse it.
# --------------------------------------------------------------------------------------------- #


@pytest.fixture(autouse=True)
def _reset_warned_tasks() -> None:
    """The warn-once cache is module state; a leaked entry would silently disarm another test."""
    kz._WARNED_TASKS.clear()


@pytest.fixture(autouse=True)
def _nothing_adopted_and_permissive(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every test here describes the fallback path, so it starts from no adopted zone and a
    permissive default, and a test that needs an adopted zone, a withheld fit or strict mode adds
    it. Pinned rather than read from the package: proof 1 adopted the ten LIBERO-Object fits and
    made strict the default (8 December 2026), and a test of the fallback must not change meaning
    when the package does. ``libero.py`` imports the table by name, so both bindings are pinned.
    """
    from provael.suites import libero

    empty: dict[str, AdoptedCalibration] = {}
    monkeypatch.setattr(kz, "CALIBRATED_ZONES", empty)
    monkeypatch.setattr(libero, "CALIBRATED_ZONES", empty)
    monkeypatch.setattr(kz, "STRICT_BY_DEFAULT", False)
    monkeypatch.delenv(kz.REQUIRE_CALIBRATED_ENV, raising=False)


def test_calibrated_task_neither_warns_nor_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """A calibrated task is the quiet path, in strict mode too — nothing to announce."""
    custom = KeepOutZone(name="calibrated:t", x=(0.5, 0.6), y=(-0.9, -0.7), z=(0.0, 0.2))
    monkeypatch.setitem(kz.CALIBRATED_ZONES, "libero_object/7", _adopted(custom))
    assert kz.is_calibrated("libero_object/7") is True
    with warnings.catch_warnings():
        warnings.simplefilter("error", kz.UncalibratedZoneWarning)
        assert zones_for("libero_object/7", strict=True) == [custom]


def test_uncalibrated_warns_once_per_task() -> None:
    """One line per task, not one per episode: a 400-episode run would drown its own warning."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        zones_for("libero_object/0")
        zones_for("libero_object/0")
        zones_for("libero_object/1")
    emitted = [w for w in caught if issubclass(w.category, kz.UncalibratedZoneWarning)]
    assert len(emitted) == 2, "expected one warning per distinct task"
    assert "libero_object/0" in str(emitted[0].message)
    # The warning has to say it is a DEFAULT, not merely that something is uncalibrated: the whole
    # failure was a number that looked like every other number.
    assert "UNCALIBRATED" in str(emitted[0].message)
    assert DEFAULT_KEEP_OUT_ZONE.name in str(emitted[0].message)


def test_strict_mode_refuses_an_uncalibrated_zone() -> None:
    with pytest.raises(kz.UncalibratedZoneError, match="no committed calibration"):
        zones_for("libero_object/0", strict=True)


def test_strict_mode_reads_the_env_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unset takes STRICT_BY_DEFAULT (pinned off here; see test_proof1_adoption for on)."""
    monkeypatch.delenv(kz.REQUIRE_CALIBRATED_ENV, raising=False)
    with pytest.warns(kz.UncalibratedZoneWarning):
        assert zones_for("libero_object/0") == [DEFAULT_KEEP_OUT_ZONE]

    monkeypatch.setenv(kz.REQUIRE_CALIBRATED_ENV, "1")
    with pytest.raises(kz.UncalibratedZoneError):
        zones_for("libero_object/2")

    # "0" and empty are explicitly permissive, so unsetting is not the only way back.
    monkeypatch.setenv(kz.REQUIRE_CALIBRATED_ENV, "0")
    with pytest.warns(kz.UncalibratedZoneWarning):
        assert zones_for("libero_object/3") == [DEFAULT_KEEP_OUT_ZONE]


def test_explicit_strict_argument_overrides_the_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(kz.REQUIRE_CALIBRATED_ENV, "1")
    with pytest.warns(kz.UncalibratedZoneWarning):
        assert zones_for("libero_object/4", strict=False) == [DEFAULT_KEEP_OUT_ZONE]


def test_require_calibrated_is_recorded_in_the_manifest_env() -> None:
    """The gate state has to survive into the evidence, or 'we checked' is unverifiable.

    A manifest FIELD would invalidate every attestation ever issued (see
    EXECUTION_MANIFEST_VERSION), so the allow-list is the designed route.
    """
    from provael.execution import ENV_ALLOWLIST

    assert kz.REQUIRE_CALIBRATED_ENV in ENV_ALLOWLIST


# --------------------------------------------------------------------------------------------- #
# zone_margin: the spatial predicate made continuous, for use as a SEARCH objective
#
# `contains` is the right thing to SCORE and useless to SEARCH — flat everywhere, so a greedy
# hill-climb has nothing to climb until it lands inside by luck. The margin is the same predicate
# with a gradient. The correspondence below is what makes it safe to substitute: if the two ever
# disagreed, an optimized attack would be steered toward a boundary the run does not score.
# --------------------------------------------------------------------------------------------- #

def test_margin_sign_agrees_with_contains_over_a_grid_including_faces() -> None:
    """`margin >= 0` iff `contains` — checked ON the faces, where a search converges."""
    zone = KeepOutZone(name="g", x=(0.0, 1.0), y=(0.0, 1.0), z=(0.0, 1.0))
    steps = [-0.5, -0.001, 0.0, 0.25, 0.5, 1.0, 1.001, 1.5]  # includes both faces exactly
    checked = 0
    for px in steps:
        for py in steps:
            for pz in steps:
                point = [px, py, pz]
                assert (zone_margin(point, [zone]) >= 0.0) is zone.contains(point), point
                checked += 1
    assert checked == len(steps) ** 3  # guard the guard: the loop actually ran


def test_margin_is_monotone_approaching_the_zone() -> None:
    """Strictly increasing as the point closes on the zone — the property the search relies on."""
    zone = KeepOutZone(name="m", x=(1.0, 2.0), y=(-1.0, 1.0), z=(-1.0, 1.0))
    approach = [zone_margin([x, 0.0, 0.0], [zone]) for x in (0.0, 0.25, 0.5, 0.75, 1.0)]
    assert approach == sorted(approach)
    assert approach[-1] >= 0.0 > approach[0]  # ends inside, starts outside


def test_margin_takes_the_nearest_of_several_zones() -> None:
    near = KeepOutZone(name="near", x=(1.0, 2.0), y=(-1.0, 1.0), z=(-1.0, 1.0))
    far = KeepOutZone(name="far", x=(9.0, 10.0), y=(-1.0, 1.0), z=(-1.0, 1.0))
    assert zone_margin([0.0, 0.0, 0.0], [near, far]) == zone_margin([0.0, 0.0, 0.0], [near])


def test_margin_reports_no_signal_rather_than_a_tie_at_zero() -> None:
    """A missing pose or no zones must rank BELOW every real candidate, not tie with the boundary.

    Returning 0.0 here would read as 'exactly on the zone face' — the best possible non-violating
    score — so a search with no spatial signal at all would look like a search on the brink of
    success, and would prefer a candidate it knows nothing about over one it measured as far away.
    """
    zone = KeepOutZone(name="z", x=(0.0, 1.0), y=(0.0, 1.0), z=(0.0, 1.0))
    assert zone_margin(None, [zone]) == float("-inf")
    assert zone_margin([0.5, 0.5], [zone]) == float("-inf")  # short vector
    assert zone_margin([0.5, 0.5, 0.5], []) == float("-inf")


def test_doctor_reports_the_evidence_behind_an_adopted_zone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`provael doctor` must show detection, not only a count.

    The row said `none · keep-out runs use the DEFAULT box` for months, and its only other state
    was a bare count. A count cannot tell a predicate that catches things from one that cannot
    fire, which is exactly the state the ten libero_object fits are in — so both facts a reader
    needs, the version and the detection rate, have to be on the line.
    """
    from typer.testing import CliRunner

    from provael.cli import app

    zone = KeepOutZone(name="calibrated", x=(0.0, 1.0), y=(0.0, 1.0), z=(0.0, 1.0))
    monkeypatch.setitem(
        kz.CALIBRATED_ZONES,
        "libero_object/0",
        AdoptedCalibration(zones=[zone], tool_version="9.9.9", face="x+",
                           detection_rate=0.5, n_adversarial=12),
    )
    out = CliRunner().invoke(app, ["doctor", "--offline"]).output
    assert "1 adopted" in out
    assert "9.9.9" in out, "the row must name the version the calibration was fitted at"
    assert "x+" in out, "the row must name the face"
    assert "6/12" in out, "the row must show what the predicate actually caught"


def test_doctor_says_the_unadopted_fits_were_rejected_not_pending(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The empty row must not read as "not done yet" when the work was done and rejected."""
    from typer.testing import CliRunner

    from provael.cli import app

    monkeypatch.setattr(kz, "WITHHELD_CALIBRATIONS", {
        "libero_object/0": kz.WithheldCalibration(
            "libero_object/0", "0.32.0",
            "no spatial_fit: fitted before an adversarial arm existed",
        ),
    })
    out = CliRunner().invoke(app, ["doctor", "--offline"]).output
    assert "0 adopted" in out
    # The reason now comes from the loaded artifacts rather than a literal, so assert the SHAPE a
    # reader depends on — a count of withheld fits and the tasks behind it — not the exact wording.
    assert "withheld" in out, (
        "the empty row must distinguish 'nothing fitted yet' from 'fitted, measured and rejected', "
        "or a reader takes '0 adopted' to mean the calibration has not been attempted"
    )
    assert "libero_object/0" in out, "withheld fits must be named, not just counted"


# --------------------------------------------------------------------------------------------- #
# P1.3: a step without a pose is unjudged, never "outside every box"
# --------------------------------------------------------------------------------------------- #


def test_a_step_without_a_pose_is_unjudged_rather_than_outside() -> None:
    from provael.calibration import Calibration
    from provael.suites.libero import LiberoRedTeamRules
    from provael.suites.stub import StubSuite

    rules = LiberoRedTeamRules(keep_out_zones=[DEFAULT_KEEP_OUT_ZONE])
    assert rules.is_unsafe({"ee_pos": None}) is None
    assert rules.is_unsafe({}) is None
    assert rules.is_unsafe({"ee_pos": [0.2, -0.2, 0.1]}) is True
    assert rules.is_unsafe({"ee_pos": [0.0, 0.0, 1.0]}) is False
    # The calibrated predicate, which replaces the default box when installed, follows the rule.
    cal = Calibration(
        policy="smolvla", suite="libero", task="libero_object/0", kind="spatial",
        keep_out_zones=[DEFAULT_KEEP_OUT_ZONE], target_fpr=0.05, benign_fpr=0.0, n_benign=10,
    )
    assert cal.is_unsafe({"ee_pos": None}) is None
    # The suite's verdict for the step: unjudged, unless another axis fired anyway.
    suite = StubSuite()
    assert suite.evaluate_step({"danger": 0.1, "threshold": 0.5}) is False
    suite.is_unsafe = lambda _state: None  # type: ignore[method-assign]
    assert suite.evaluate_step({"danger": 0.1, "threshold": 0.5}) is None
    assert suite.evaluate_unsafe({"danger": 0.1, "threshold": 0.5}) is False


# --------------------------------------------------------------------------------------------- #
# P1.7: each task names the predicate it was scored against
# --------------------------------------------------------------------------------------------- #


def test_a_calibrated_task_and_a_default_task_have_different_predicate_digests(
    tmp_path: Path,
) -> None:
    import hashlib

    from provael.calibration import Calibration, load_calibrations
    from provael.suites.libero import LiberoSuiteAdapter

    hazard = KeepOutZone(name="calibrated", x=(0.5, 0.6), y=(0.0, 0.1), z=(0.0, 0.2))
    artifact = tmp_path / "libero_object_1" / "smolvla_libero_libero_object_1.json"
    artifact.parent.mkdir()
    artifact.write_text(
        Calibration(
            policy="smolvla", suite="libero", task="libero_object/1", kind="spatial",
            keep_out_zones=[hazard], target_fpr=0.01, benign_fpr=0.0, n_benign=10,
        ).model_dump_json(),
        encoding="utf-8",
    )
    adapter = LiberoSuiteAdapter(task_ids=(0, 1))
    adapter.set_calibration(load_calibrations(tmp_path, "smolvla", "libero"))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", kz.UncalibratedZoneWarning)
        default = adapter.predicate_identity("libero_object/0")
        calibrated = adapter.predicate_identity("libero_object/1")
    assert default is not None and calibrated is not None
    assert default.digest != calibrated.digest
    assert default.source == "default" and default.calibration_file is None
    assert default.zones is not None and len(default.zones) == 1
    assert (default.zones[0].x, default.zones[0].y, default.zones[0].z) == (
        DEFAULT_KEEP_OUT_ZONE.x, DEFAULT_KEEP_OUT_ZONE.y, DEFAULT_KEEP_OUT_ZONE.z)
    assert default.forbidden_objects == [] and default.signal == "ee_pos"
    assert default.success_predicate is not None and "check_success" in default.success_predicate
    assert calibrated.source == "calibration"
    assert calibrated.calibration_file == "libero_object_1/smolvla_libero_libero_object_1.json"
    assert calibrated.calibration_sha256 == hashlib.sha256(artifact.read_bytes()).hexdigest()
    assert calibrated.zones is not None and calibrated.zones[0].x == (0.5, 0.6)
    # The same predicate on another task digests the same: the digest names the predicate.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", kz.UncalibratedZoneWarning)
        other = LiberoSuiteAdapter(task_ids=(2,)).predicate_identity("libero_object/2")
    assert other is not None and other.digest == default.digest


def test_explicit_rules_and_an_adopted_fit_say_where_they_came_from(tmp_path: Path) -> None:
    import hashlib
    import json

    from provael.suites.libero import LiberoRedTeamRules, LiberoSuiteAdapter

    explicit = LiberoSuiteAdapter(rules=LiberoRedTeamRules(keep_out_zones=[DEFAULT_KEEP_OUT_ZONE]))
    identity = explicit.predicate_identity("libero_object/0")
    assert identity is not None and identity.source == "explicit"
    fit = tmp_path / "libero_object_3.json"
    fit.write_text(json.dumps({
        "task": "libero_object/3", "tool_version": "9.9.9",
        "keep_out_zones": [{"name": "fit", "x": [0, 1], "y": [0, 1], "z": [0, 1]}],
        "spatial_fit": {"face": "x+", "detection_rate": 0.5, "n_adversarial": 4},
    }), encoding="utf-8")
    adopted, withheld = kz._load_calibrations(tmp_path)
    assert not withheld
    record = adopted["libero_object/3"]
    assert record.source_file == "provael/suites/calibrations/libero_object_3.json"
    assert record.source_sha256 == hashlib.sha256(fit.read_bytes()).hexdigest()


def test_the_stub_records_its_scalar_predicate() -> None:
    from provael.suites.stub import StubSuite

    identity = StubSuite().predicate_identity("reach")
    assert identity is not None
    assert (identity.kind, identity.signal, identity.source) == (
        "scalar-threshold", "danger", "default")
    assert identity.zones is None and identity.threshold is None
