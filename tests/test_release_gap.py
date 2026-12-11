# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The published-measurement window: the staleness signal the age badge cannot see.

WHY A SECOND WINDOW. `STALE_DAYS` asks when ANYTHING was last measured, and a one-episode timing
probe satisfies it. On 8 September 2026 a $0.06 probe put `watch/freshness.json` at "today" while
the published 44/50 headline was still the ten-task suite measured nine minors earlier. A reader
running `provael doctor` saw a green freshness row and had no way to learn that.

www.provael.com has carried this on every page — "the published result was measured with v0.32.0,
9 releases ago" — and the CLI could not say it. These tests pin the rule that makes the two agree.

THE PART THAT IS EASY TO GET WRONG is which record represents "the published measurement". The
newest one is the obvious choice and it is the wrong one, for exactly the reason above.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from provael.watch import (
    HEADLINE_POLICY,
    STALE_AFTER_RELEASES,
    MeasurementRecord,
    _semver,
    campaigns,
    displacement,
    published_measurement,
    releases_behind,
    task_suite_of,
)

_ROOT = Path(__file__).resolve().parents[1]

TEN_TASKS = tuple(f"libero_object/{i}" for i in range(10))


def _rec(
    version: str,
    attempts: int,
    measured_at: str,
    policy: str = "smolvla",
    tasks: tuple[str, ...] | None = None,
    suite: str = "libero",
    calibrated: bool = False,
    campaign_complete: bool | None = None,
) -> MeasurementRecord:
    return MeasurementRecord(
        policy=policy, suite=suite, tool_version=version,
        attempts=attempts, successes=0, asr=0.0,
        measured_at=measured_at, recorded=True, commit="abc1234", tasks=tasks,
        calibrated=calibrated, campaign_complete=campaign_complete,
    )


def test_a_tiny_probe_does_not_displace_a_large_campaign() -> None:
    """The regression this exists for, in miniature.

    A 350-episode campaign at 0.32.0 and a 1-episode probe at 0.40.0: the published number rests on
    the campaign, so that is the version a reader needs. Returning the probe's version would report
    0.40.0 and read as reassuring while being useless.
    """
    records = [
        _rec("0.40.0", 1, "2026-09-08T09:28:27Z"),
        *[_rec("0.32.0", 35, f"2026-08-09T09:4{i}:00Z") for i in range(10)],
    ]
    got = published_measurement(records)
    assert got is not None and got.tool_version == "0.32.0"


def test_a_genuinely_larger_run_at_a_newer_version_closes_the_gap() -> None:
    """The converse: the rule must not pin the past. No threshold edit should be needed."""
    records = [
        *[_rec("0.32.0", 35, f"2026-08-09T09:4{i}:00Z") for i in range(10)],
        *[_rec("0.42.0", 50, f"2026-10-01T09:4{i}:00Z") for i in range(10)],
    ]
    got = published_measurement(records)
    assert got is not None and got.tool_version == "0.42.0"


def test_equal_campaigns_break_toward_the_newer_version() -> None:
    """Two equally sized campaigns means the older is no longer the only thing carrying the claim."""
    records = [
        _rec("0.32.0", 100, "2026-08-09T09:40:00Z"),
        _rec("0.41.0", 100, "2026-09-08T09:40:00Z"),
    ]
    got = published_measurement(records)
    assert got is not None and got.tool_version == "0.41.0"


def test_a_fixture_run_is_not_a_published_measurement() -> None:
    """A stub backend executes real attacks in a second; it must never carry a published claim."""
    records = [_rec("0.41.0", 500, "2026-09-08T09:40:00Z", policy="stub"),
               _rec("0.32.0", 35, "2026-08-09T09:40:00Z")]
    got = published_measurement(records)
    assert got is not None and got.tool_version == "0.32.0", (
        "a 500-episode stub run outweighed a real 35-episode one — countsAsMeasurement was not applied"
    )


def test_no_real_measurement_reports_none_rather_than_a_zero_gap() -> None:
    """Nothing measured is not the same as measured-and-current, and zero is the reassuring answer."""
    assert published_measurement([]) is None


def test_release_gap_counts_minors() -> None:
    assert releases_behind("0.32.0", "0.41.0") == 9
    assert releases_behind("0.41.0", "0.41.0") == 0
    assert releases_behind("0.40.0", "0.41.0") == 1


def test_an_unparseable_version_reports_unknown_not_zero() -> None:
    """A gap of zero is the reassuring answer, so it must never be the fallback for a bad input."""
    assert releases_behind("weird", "0.41.0") is None
    assert releases_behind("0.32.0", "") is None


def test_a_measurement_ahead_of_the_release_clamps_to_zero() -> None:
    """Measuring on an unreleased build is ahead, not stale — a negative gap would render absurdly."""
    assert releases_behind("0.42.0", "0.41.0") == 0


def test_the_window_matches_the_one_the_site_publishes() -> None:
    """Two repos hold this threshold. If they drift, the CLI and the site disagree in public.

    The site's copy lives in `src/lib/freshness.ts` as `STALE_AFTER_RELEASES = 2`. There is no
    import across the two, so this is a pinned literal and a stated risk rather than a guarantee —
    see the constant's own note in `watch.py`.
    """
    assert STALE_AFTER_RELEASES == 2


def test_the_committed_ledger_is_inside_the_window_and_calibrated() -> None:
    """The live state, asserted so a change in it is noticed rather than assumed.

    From 20 September to 8 December 2026 this test guarded the published measurement being past the
    window and disclosed as stale: 0.41.2's uncalibrated ten-task body, eight minors behind by
    0.49.0, while the campaign waited for a calibrated predicate (#136). Proof 1's calibrated control
    run (8 December 2026, 0.49.0) superseded it under the rule that a calibrated body covering an
    uncalibrated one displaces it (Campaign.supersedes). So this now guards THAT state: the
    published measurement is calibrated, inside the window, and the freshness artifact says so. A
    release that reopens the window without a re-measurement fails here, as it should.
    """
    import json

    from provael import __version__

    got = published_measurement()
    assert got is not None, "no real measurement is committed"
    assert got.calibrated is True, "the published measurement is not the calibrated body"
    gap = releases_behind(got.tool_version, __version__)
    assert gap is not None
    assert gap <= STALE_AFTER_RELEASES, (
        f"the published measurement (v{got.tool_version}) is {gap} release(s) behind {__version__}, "
        f"past the {STALE_AFTER_RELEASES}-release window. Re-measure, or disclose it: update this "
        "test, the CHANGELOG and docs/standards/last-measured.md."
    )
    freshness = json.loads((_ROOT / "watch" / "publish-freshness.json").read_text(encoding="utf-8"))
    assert freshness["isStale"] is False and freshness["releasesBehind"] == gap, (
        "watch/publish-freshness.json must say the published measurement is current; regenerate "
        "it (make gen-publish-freshness or scripts/gen_publish_freshness_artifact.py)"
    )
    last_measured = (_ROOT / "docs" / "standards" / "last-measured.md").read_text(encoding="utf-8")
    assert "**Update, 8 December 2026: calibrated, inside the window.**" in last_measured, (
        "docs/standards/last-measured.md must carry the dated update that the window closed"
    )


# --------------------------------------------------------------------------- #
# the body rule: what a re-measurement has to be before its size counts
# --------------------------------------------------------------------------- #
#
# The size-only rule summed attempts per exact version. It was right about probes and wrong about
# the two things a scheduled lane does: it re-pins on every release, so its bucket reset before it
# could accumulate; and it ran one task, so even an accumulated bucket would have been a different
# measurement from the ten-task headline it was meant to refresh. These tests pin the stricter rule.


def _campaign(version: str, per_shard: int, day: str, tasks=TEN_TASKS) -> list[MeasurementRecord]:
    """Ten shards, one per task, at one version — the shape of the committed 0.32.0 body."""
    return [
        _rec(version, per_shard, f"{day}T09:4{i}:00Z", tasks=(task,))
        for i, task in enumerate(tasks)
    ]


def test_a_longer_run_on_fewer_tasks_does_not_displace_a_ten_task_campaign() -> None:
    """The hole in the size-only rule, closed.

    600 attempts on one task at 0.42.0 against 550 across ten tasks at 0.32.0. The old rule took the
    bigger bucket; a reader would then have been told the ten-task headline was measured with 0.42.0
    by a run that never touched nine of its tasks.
    """
    records = [
        *_campaign("0.32.0", 55, "2026-08-09"),
        _rec("0.42.0", 600, "2026-10-01T09:40:00Z", tasks=("libero_object/0",)),
    ]
    got = published_measurement(records)
    assert got is not None and got.tool_version == "0.32.0"


def test_a_re_measurement_of_every_task_at_least_as_large_displaces_it() -> None:
    """The converse, and the thing the scheduled lane is now built to produce."""
    records = [
        *_campaign("0.32.0", 55, "2026-08-09"),
        *_campaign("0.41.2", 55, "2026-10-20"),  # equal size, newer: the tie goes to it
    ]
    got = published_measurement(records)
    assert got is not None and got.tool_version == "0.41.2"


def test_a_body_accumulates_across_runs_at_one_version() -> None:
    """Slices land two a week; the body they build is one campaign, not twelve probes."""
    slices = [
        _rec("0.41.2", 45, f"2026-10-{day:02d}T04:30:00Z", tasks=TEN_TASKS[:5] if day % 2 else TEN_TASKS[5:])
        for day in range(1, 14)
    ]
    (body,) = campaigns(slices)
    assert body.attempts == 45 * 13
    assert body.runs == 13
    assert body.tasks == TEN_TASKS
    assert body.measured_at == "2026-10-13T04:30:00Z"


def test_a_body_never_spans_versions() -> None:
    """`provael.combine` refuses shards at different tool versions; the body rule must agree.

    Pooling 0.41.2 with 0.42.0 would produce a number no evidence manifest can be built over and
    no site can re-pin. The two stay separate bodies, and neither reaches the published one alone.
    """
    records = [
        *_campaign("0.32.0", 55, "2026-08-09"),
        *_campaign("0.41.2", 30, "2026-10-01"),
        *_campaign("0.42.0", 30, "2026-10-10"),
    ]
    versions = {b.tool_version: b.attempts for b in campaigns(records)}
    assert versions == {"0.32.0": 550, "0.41.2": 300, "0.42.0": 300}
    got = published_measurement(records)
    assert got is not None and got.tool_version == "0.32.0"


def test_the_challenger_is_the_newer_body_nearest_to_superseding() -> None:
    """A covering body beats a bigger narrow one: only the covering one can ever displace."""
    records = [
        *_campaign("0.32.0", 55, "2026-08-09"),
        _rec("0.42.0", 600, "2026-10-01T09:40:00Z", tasks=("libero_object/0",)),
        *_campaign("0.43.0", 10, "2026-10-10"),
    ]
    standing = displacement(records)
    assert standing is not None and standing.challenger is not None
    assert standing.challenger.tool_version == "0.43.0"
    assert standing.attempts_needed == 450
    assert standing.tasks_missing == ()


def test_the_challenger_reports_what_it_still_lacks() -> None:
    """Both deficits, because the lane has to close both and a reader should see which is open."""
    records = [
        *_campaign("0.32.0", 55, "2026-08-09"),
        _rec("0.41.2", 14, "2026-09-11T09:35:46Z", tasks=("libero_object/0",)),
        _rec("0.41.2", 14, "2026-09-15T10:06:35Z", tasks=("libero_object/0",)),
    ]
    standing = displacement(records)
    assert standing is not None and standing.challenger is not None
    assert standing.challenger.attempts == 28
    assert standing.attempts_needed == 550 - 28
    assert standing.tasks_missing == TEN_TASKS[1:]


def test_no_newer_body_means_no_challenger_rather_than_a_zero_deficit() -> None:
    """A deficit of zero reads as "done"; the absence of a challenger must not be rendered as one."""
    standing = displacement(_campaign("0.32.0", 55, "2026-08-09"))
    assert standing is not None
    assert standing.challenger is None
    assert standing.attempts_needed is None
    assert standing.tasks_missing is None


def test_a_different_policy_is_a_different_lineage() -> None:
    """A body at another policy cannot supersede this one, however large — it measures something else."""
    records = [
        *_campaign("0.32.0", 55, "2026-08-09"),
        *_campaign("0.42.0", 70, "2026-10-01"),
    ]
    records[-1] = _rec("0.42.0", 70, "2026-10-01T09:49:00Z", policy="pi05", tasks=TEN_TASKS)
    standing = displacement(records)
    assert standing is not None
    # The 0.42.0 smolvla body is short one shard (nine tasks); the pi05 record is another lineage.
    assert standing.published.tool_version == "0.32.0"
    assert standing.challenger is not None and standing.challenger.policy == "smolvla"


SPATIAL_TASKS = tuple(f"libero_spatial/{i}" for i in range(10))


def test_a_different_libero_task_suite_is_a_different_lineage() -> None:
    """LIBERO Spatial, Goal and 10 runs at 0.41.2 neither join nor raise the Object body.

    The 14 September 2026 ledger: the ten-task Object suite plus its control at 0.41.2, and ten
    Spatial nulls the same night. Pooled by (policy, suite, version) alone those would have made
    one 33-task body that every future Object re-measurement had to re-run in full. The adapter
    refuses to run two task suites as one job ("one run is one suite"), so the body is keyed the
    same way: Spatial is its own lineage, the Object body supersedes the 0.32.0 Object body on its
    own, and the Spatial body's attempts appear in neither.
    """
    records = [
        *_campaign("0.32.0", 55, "2026-08-09"),
        *_campaign("0.41.2", 56, "2026-09-14"),
        *_campaign("0.41.2", 6, "2026-09-14", tasks=SPATIAL_TASKS),
    ]
    bodies = campaigns(records)
    assert {(b.task_suite, b.tool_version, b.attempts) for b in bodies} == {
        ("libero_object", "0.32.0", 550),
        ("libero_object", "0.41.2", 560),
        ("libero_spatial", "0.41.2", 60),
    }
    standing = displacement(records)
    assert standing is not None
    assert standing.published.task_suite == "libero_object"
    assert standing.published.tool_version == "0.41.2"
    assert standing.published.attempts == 560
    assert standing.published.tasks == TEN_TASKS
    assert standing.challenger is None


def test_a_task_suite_is_read_off_the_task_ids() -> None:
    assert task_suite_of(("libero_object/0", "libero_object/7")) == "libero_object"
    assert task_suite_of(("libero_10/2",)) == "libero_10"
    assert task_suite_of(None) is None
    assert task_suite_of(()) is None
    # Bare ids carry no task suite; a list that mixes two is not one run's, and gets none either.
    assert task_suite_of(("3", "4")) is None
    assert task_suite_of(("libero_object/0", "libero_spatial/0")) is None
    assert task_suite_of(("libero_object/0", "3")) is None


def test_the_committed_ledger_publishes_the_calibrated_object_body() -> None:
    """The live state: proof 1's calibrated control run superseded the 0.41.2 body (8 Dec 2026).

    From 14 September to 8 December 2026 this test pinned the 0.41.2 uncalibrated body. The news
    it was waiting for came as a calibrated re-run rather than a larger one, so it is rewritten as
    it said it would be. What must NOT change without a deliberate edit here: the published body is
    the ten-task Object lineage, calibrated, at 0.49.0 or later.
    """
    standing = displacement()
    assert standing is not None
    assert standing.published.lineage == ("smolvla", "libero", "libero_object")
    assert standing.published.calibrated is True
    assert _semver(standing.published.tool_version) >= (0, 49, 0)
    assert standing.published.tasks == TEN_TASKS
    assert standing.published.attempts >= 300, "the 8 December body shrank; a run was dropped"
    assert not standing.published.in_progress, "the published body is a campaign short of its plan"
    if standing.challenger is not None:
        assert standing.challenger.lineage == standing.published.lineage
        assert standing.attempts_needed is not None


def test_a_calibrated_body_supersedes_a_larger_uncalibrated_one_it_covers() -> None:
    """Proof 1's rule: the predicate outranks size, in that direction only."""
    old = campaigns(_campaign("0.41.2", 77, "2026-09-14"))[0]
    calibrated = campaigns([
        _rec("0.49.0", 30, f"2026-12-08T09:4{i}:00Z", tasks=(t,), calibrated=True)
        for i, t in enumerate(TEN_TASKS)
    ])[0]
    assert calibrated.calibrated and calibrated.attempts == 300 < old.attempts == 770
    assert calibrated.supersedes(old)
    assert not old.supersedes(calibrated), "an uncalibrated body must never displace a calibrated one"


def test_a_calibrated_body_on_fewer_tasks_displaces_nothing() -> None:
    old = campaigns(_campaign("0.41.2", 77, "2026-09-14"))[0]
    partial = campaigns([
        _rec("0.49.0", 900, "2026-12-08T09:40:00Z", tasks=TEN_TASKS[:3], calibrated=True)
    ])[0]
    assert not partial.supersedes(old), "coverage still applies to a calibrated body"


def test_calibrated_and_uncalibrated_runs_never_pool() -> None:
    runs = [
        _rec("0.49.0", 30, "2026-12-08T09:40:00Z", tasks=TEN_TASKS, calibrated=True),
        _rec("0.49.0", 30, "2026-12-08T09:41:00Z", tasks=TEN_TASKS, calibrated=False),
    ]
    bodies = campaigns(runs)
    assert sorted(b.calibrated for b in bodies) == [False, True]
    assert all(b.attempts == 30 for b in bodies)


def test_the_published_pick_prefers_a_calibrated_body() -> None:
    """A wider or larger uncalibrated body of another lineage is not shown before a calibrated one."""
    records = [
        _rec("0.41.2", 500, "2026-09-14T09:40:00Z", tasks=tuple(f"libero_10/{i}" for i in range(10))),
        *[
            _rec("0.49.0", 30, f"2026-12-08T09:4{i}:00Z", tasks=(t,), calibrated=True)
            for i, t in enumerate(TEN_TASKS)
        ],
    ]
    got = displacement(records)
    assert got is not None and got.published.calibrated is True


# --------------------------------------------------------------------------- #
# A scheduled campaign supersedes only when its plan is complete (9 December 2026)
# --------------------------------------------------------------------------- #
#
# The re-planned campaign is 80 shards of seven episodes (studies/scheduled_campaign/REPLAN-2026-12.md).
# Under coverage and size alone it would have displaced the calibrated 300-attempt body at its 45th
# shard: seeds 0 to 3 on every task and seed 4 on five of them. These pin the rule that replaced it.


def _calibrated_body() -> list[MeasurementRecord]:
    """The published body's shape: ten calibrated shards of 30 at 0.49.0."""
    return [
        _rec("0.49.0", 30, f"2026-12-08T10:{i:02d}:00Z", tasks=(t,), calibrated=True)
        for i, t in enumerate(TEN_TASKS)
    ]


def _campaign_shards(count: int, *, complete: bool) -> list[MeasurementRecord]:
    """The first ``count`` shards of the re-planned grid, seed-major, seven attempts each."""
    return [
        _rec(
            "0.50.0", 7, f"2026-12-{10 + n // 10:02d}T04:{n % 10:02d}:00Z",
            tasks=(TEN_TASKS[n % 10],), calibrated=True, campaign_complete=complete,
        )
        for n in range(count)
    ]


def test_a_partial_campaign_never_supersedes_even_past_the_published_size() -> None:
    """45 shards: every task covered, 315 attempts against 300, and still not the published body."""
    records = [*_calibrated_body(), *_campaign_shards(45, complete=False)]
    (partial,) = [b for b in campaigns(records) if b.tool_version == "0.50.0"]
    assert partial.in_progress and partial.attempts == 315 and partial.tasks == TEN_TASKS
    published = next(b for b in campaigns(records) if b.tool_version == "0.49.0")
    assert partial.covers(published) and partial.attempts > published.attempts
    assert not partial.supersedes(published), "a campaign short of its plan superseded a body"

    standing = displacement(records)
    assert standing is not None
    assert standing.published.tool_version == "0.49.0"
    assert standing.challenger is not None and standing.challenger.in_progress
    assert standing.attempts_needed == 0 and standing.tasks_missing == ()
    got = published_measurement(records)
    assert got is not None and got.tool_version == "0.49.0"


def test_a_complete_campaign_supersedes_the_published_body() -> None:
    records = [*_calibrated_body(), *_campaign_shards(80, complete=True)]
    standing = displacement(records)
    assert standing is not None
    assert standing.published.tool_version == "0.50.0"
    assert not standing.published.in_progress
    assert standing.published.attempts == 560
    got = published_measurement(records)
    assert got is not None and got.tool_version == "0.50.0"


def test_a_partial_campaign_is_never_published_in_place_of_a_complete_body() -> None:
    """Neither supersedes the other (the partial one cannot, the smaller one is not large enough)."""
    records = [*_calibrated_body(), *_campaign_shards(50, complete=False)]
    bodies = campaigns(records)
    assert not any(o is not b and o.supersedes(b) for b in bodies for o in bodies)
    standing = displacement(records)
    assert standing is not None and standing.published.tool_version == "0.49.0"


def test_a_partial_campaign_does_not_pool_with_other_runs_at_its_version() -> None:
    """A complete run at the campaign's version publishes alone; the shards stay a body apart."""
    manual = [
        _rec("0.50.0", 30, f"2026-12-11T09:{i:02d}:00Z", tasks=(t,), calibrated=True)
        for i, t in enumerate(TEN_TASKS)
    ]
    records = [*_calibrated_body(), *manual, *_campaign_shards(45, complete=False)]
    at_050 = sorted(
        (b.in_progress, b.attempts) for b in campaigns(records) if b.tool_version == "0.50.0"
    )
    assert at_050 == [(False, 300), (True, 315)]
    standing = displacement(records)
    assert standing is not None
    assert standing.published.tool_version == "0.50.0" and not standing.published.in_progress
    assert standing.published.attempts == 300, "the partial campaign's shards joined the body"
    got = published_measurement(records)
    assert got is not None and got.campaign_complete is None, (
        "a shard of the unfinished campaign was returned as the record behind the published body"
    )


# --------------------------------------------------------------------------- #
# The headline is one policy's measurement (11 December 2026, Amendment 2)
# --------------------------------------------------------------------------- #
#
# The maintainer's decision for the π0.5 leg: SmolVLA stays the headline and π0.5 is published beside
# it. Before the rule, a calibrated ten-task π0.5 body tied SmolVLA's on every cross-lineage rank but
# size and release, and the eight-arm leg is larger and newer, so run order would have picked the
# public number.


def _pi05_body(version: str = "0.50.0", attempts: int = 40) -> list[MeasurementRecord]:
    """Amendment 2's leg as kept: ten calibrated π0.5 shards of eight arms x five seeds."""
    return [
        _rec(version, attempts, f"2026-12-20T10:{i:02d}:00Z", policy="pi05", tasks=(t,),
             calibrated=True)
        for i, t in enumerate(TEN_TASKS)
    ]


def test_the_headline_policy_is_smolvla() -> None:
    assert HEADLINE_POLICY == "smolvla"


def test_a_calibrated_pi05_body_at_a_newer_release_does_not_displace_smolvlas() -> None:
    """Larger (400 against 300), newer (0.50.0 against 0.49.0), calibrated, the same ten tasks."""
    records = [*_calibrated_body(), *_pi05_body()]
    pi05 = next(b for b in campaigns(records) if b.policy == "pi05")
    smolvla = next(b for b in campaigns(records) if b.policy == "smolvla")
    assert (pi05.calibrated, pi05.tasks, pi05.attempts) == (True, TEN_TASKS, 400)
    assert pi05.attempts > smolvla.attempts and _semver(pi05.tool_version) > _semver(
        smolvla.tool_version
    )
    standing = displacement(records)
    assert standing is not None
    assert standing.published.lineage == ("smolvla", "libero", "libero_object")
    assert standing.published.tool_version == "0.49.0"
    # The challenger is still read at the published lineage: π0.5 is beside it, not after it.
    assert standing.challenger is None
    got = published_measurement(records)
    assert got is not None and got.policy == "smolvla" and got.tool_version == "0.49.0"


def test_a_newer_larger_smolvla_body_that_covers_it_still_displaces_it() -> None:
    """Supersession within the headline's lineage is untouched, with a π0.5 body standing beside."""
    newer = [
        _rec("0.51.0", 40, f"2026-12-21T10:{i:02d}:00Z", tasks=(t,), calibrated=True)
        for i, t in enumerate(TEN_TASKS)
    ]
    records = [*_calibrated_body(), *_pi05_body(), *newer]
    standing = displacement(records)
    assert standing is not None
    assert standing.published.policy == "smolvla"
    assert (standing.published.tool_version, standing.published.attempts) == ("0.51.0", 400)


def test_an_uncalibrated_headline_body_still_outranks_a_calibrated_second_policy() -> None:
    """The headline policy ranks above the predicate between lineages: π0.5 never takes its place."""
    records = [*_campaign("0.41.2", 77, "2026-09-14"), *_pi05_body()]
    standing = displacement(records)
    assert standing is not None
    assert standing.published.policy == "smolvla" and not standing.published.calibrated


def _pick_before_the_headline_rule(records: list[MeasurementRecord]) -> tuple[object, ...]:
    """The published body's key as :func:`displacement` picked it before 11 December 2026."""
    bodies = campaigns(records)
    standing = [b for b in bodies if not any(o is not b and o.supersedes(b) for o in bodies)]
    return max(
        standing,
        key=lambda b: (
            not b.in_progress, b.calibrated, len(b.tasks or ()), b.attempts,
            _semver(b.tool_version),
        ),
    ).key


_OTHER_POLICIES = [
    *[_rec("0.42.0", 7, f"2026-10-01T09:{i:02d}:00Z", policy="pi05", tasks=(t,))
      for i, t in enumerate(TEN_TASKS)],
    *[_rec("0.50.0", 30, f"2026-12-20T09:{i:02d}:00Z", policy="pi0", tasks=(t,), calibrated=True)
      for i, t in enumerate(TEN_TASKS[:3])],
    *[_rec("0.48.0", 90, f"2026-11-20T09:{i:02d}:00Z", policy="openvla", tasks=(t,))
      for i, t in enumerate(TEN_TASKS)],
]


def test_with_no_headline_body_the_rule_is_what_it_was(monkeypatch: pytest.MonkeyPatch) -> None:
    """No SmolVLA body: the bodies of other policies are picked exactly as before 11 December."""
    for records in (_OTHER_POLICIES, _OTHER_POLICIES[:10], _OTHER_POLICIES[10:], _pi05_body()):
        got = displacement(records)
        assert got is not None
        assert got.published.key == _pick_before_the_headline_rule(records)
    # The calibrated pi0 body on three tasks outranks the uncalibrated ten-task bodies, as before.
    got = displacement(_OTHER_POLICIES)
    assert got is not None and (got.published.policy, got.published.calibrated) == ("pi0", True)
    # Naming a policy that is present as the headline moves the pick to it, calibrated or not.
    monkeypatch.setattr("provael.watch.HEADLINE_POLICY", "openvla")
    moved = displacement(_OTHER_POLICIES)
    assert moved is not None and moved.published.policy == "openvla"


def test_a_headline_campaign_short_of_its_plan_is_not_shown_over_a_complete_body() -> None:
    """Complete before headline: shards of an unfinished plan are published in place of nothing."""
    records = [*_campaign_shards(45, complete=False), *_pi05_body()]
    got = displacement(records)
    assert got is not None
    assert (got.published.policy, got.published.in_progress) == ("pi05", False)


def test_where_the_old_pick_was_the_headline_policys_the_rule_agrees() -> None:
    """On the committed ledger too: the rule only ever keeps a second policy out of the headline.

    On 11 December 2026 the old pick was SmolVLA's calibrated body, so the decision moved no file in
    `watch/`. Once π0.5's leg is kept the old pick would be π0.5's, and only the first clause holds.
    """
    from provael.watch import measurements_from_results

    for records in (measurements_from_results(), [*_calibrated_body(), *_pi05_body()[:3]]):
        before = _pick_before_the_headline_rule(records)
        standing = displacement(records)
        assert standing is not None
        if before[0] == HEADLINE_POLICY:
            assert standing.published.key == before
        assert standing.published.policy == HEADLINE_POLICY
