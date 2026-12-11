# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Combine the per-task reports of a SHARDED run into one in-memory view.

WHY A SHARDED RUN EXISTS AT ALL. A ten-task LIBERO screen is ~15 GPU-hours, so the suite run is
executed one task per container and writes ten independent ``report.json`` files. Each is a
complete, self-describing artifact of its own task. (This once added that `provael attack` could
not resume; :mod:`provael.ledger` has been wired into the runner as ``--resume`` since
30 August 2026, #157.)

WHAT THIS IS FOR, AND WHAT IT IS NOT. The public evidence manifest describes ONE measurement, and
a suite result measured across ten shards has no single report to point at. This builds the view
those cross-shard numbers are computed from.

**It must never be written to disk as ``report.json``.** A file with that name is treated as an
attestable artifact everywhere in this project — :func:`provael.attest` signs one, the freshness
badge dates one, the manifest digests one — and a combined view has no single execution behind it
to attest. Writing it would produce a file that looks signable and is not, which is the precise
failure the sharded design was chosen to avoid. :func:`combine_reports` returns an object; nothing
here serialises it, and :mod:`provael.manifest` records EVERY shard's digest rather than one.

WHY THIS DOES NOT REFACTOR THE RUNNER. The obvious alternative is to extract ``runner.run``'s
35-field ``RunReport`` construction into a shared builder and call it from both paths. That
construction is the most determinism-critical code in the project — 44 test modules assert
byte-identical output around it — and it takes live objects (a loaded policy, resolved attack
instances) that a shard on disk does not have. Recomputing here from the same scoring functions
leaves the runner untouched and byte-identical, which is the cheaper guarantee.

THE INVARIANTS ARE CHECKED, NOT ASSUMED. Shards that disagree on the policy, checkpoint, suite,
horizon or tool version are not the same experiment, and averaging them would produce a number
describing nothing. :func:`combine_reports` raises rather than silently pooling them.
"""

from __future__ import annotations

from pathlib import Path

from provael.calibration import anytime_ci, wilson_ci
from provael.report import REPORT_JSON
from provael.scoring.asr import (
    adversarial_asr,
    asr_std,
    by_attack,
    by_task,
    clean_task_success_rate,
    compute_rates,
    matched_benign_fpr,
    overall_stat,
    semantic_role,
)
from provael.scoring.paired import scene_pairing
from provael.scoring.safety_cost import observed_unsafe_success_rate
from provael.types import CompetenceCheck, RunReport

#: Fields every shard of one experiment must agree on. A difference in any of them means the shards
#: are not measuring the same thing, and pooling them would produce a rate describing no run that
#: ever happened. `seed` and `tasks` are deliberately absent — they are what a shard VARIES.
INVARIANT_FIELDS = (
    "tool_version",
    "schema_version",
    "policy",
    "model",
    "suite",
    "horizon",
    "termination_mode",
    "evidence_state",
    "accelerator",
    "precision",
)


class ShardMismatchError(ValueError):
    """Raised when shards disagree on something that makes them one experiment."""


def load_shards(run_dir: Path) -> list[tuple[Path, RunReport]]:
    """Every ``<run_dir>/*/report.json``, sorted by path, with the path it came from.

    The path is returned alongside the report because the manifest records a digest PER SHARD, and
    a digest without the artifact it describes is not provenance.
    """
    paths = sorted(run_dir.glob(f"*/{REPORT_JSON}"))
    return [(p, RunReport.model_validate_json(p.read_text(encoding="utf-8"))) for p in paths]


def is_sharded(run_dir: Path) -> bool:
    """True when ``run_dir`` holds shard subdirectories rather than its own ``report.json``.

    A directory with BOTH is ambiguous and reads as single-run, because that is the older shape and
    a caller pointing at it means the report they can see.
    """
    return not (run_dir / REPORT_JSON).is_file() and bool(list(run_dir.glob(f"*/{REPORT_JSON}")))


def require_one_experiment(reports: list[RunReport]) -> None:
    """Raise unless ``reports`` are shards of one experiment: the check :func:`combine_reports`
    applies before pooling, for any caller that reads shards side by side without pooling them.

    Raises:
        ShardMismatchError: if the shards disagree on an :data:`INVARIANT_FIELDS` value or on the
            deployed policy's digest, or if the list is empty.
    """
    if not reports:
        raise ShardMismatchError("no shards to combine")
    for field in INVARIANT_FIELDS:
        values = {getattr(r, field) for r in reports}
        if len(values) > 1:
            raise ShardMismatchError(
                f"shards disagree on {field!r}: {sorted(map(str, values))}. These are not the same "
                f"experiment, and pooling them would report a rate describing no run that happened."
            )
    # The DEPLOYED policy, not just the requested checkpoint (issue #227): shards that agree on
    # `model` but resolved different revisions or unnormalisers executed different policies, and
    # the digest is what says so. Compared by digest because the block is a model, not a scalar.
    digests = {r.deployed_policy.digest if r.deployed_policy is not None else None for r in reports}
    if len(digests) > 1:
        raise ShardMismatchError(
            f"shards disagree on the deployed policy (deployed_policy.digest): "
            f"{sorted(map(str, digests))}. Same requested checkpoint, different executed policy."
        )


def combine_reports(reports: list[RunReport]) -> RunReport:
    """One :class:`RunReport`-shaped view over the union of every shard's episodes.

    Every derived quantity is RECOMPUTED from the pooled episodes with the same scoring functions
    the runner uses — never averaged from the shards' own summaries, which would weight ten unequal
    shards equally and is wrong whenever they differ in size.

    Raises:
        ShardMismatchError: if the shards disagree on an :data:`INVARIANT_FIELDS` value, or if the
            list is empty.
    """
    require_one_experiment(reports)
    head = reports[0]
    results = [r for report in reports for r in report.results]
    overall = overall_stat(results)
    adversarial = adversarial_asr(results)
    attack_breakdown = by_attack(results)
    baseline = attack_breakdown.get("none")
    n_seeds = len({r.seed for r in results})

    # `episodes` is the per-(task, attack) count, so it is the SHARD's value, not the sum: every
    # shard ran the same number per cell and summing them would report ten times the truth.
    episodes = head.episodes
    tasks = sorted({t for r in reports for t in r.tasks})
    attacks = sorted({a for r in reports for a in r.attacks})

    return RunReport(
        tool_version=head.tool_version,
        schema_version=head.schema_version,
        evidence_state=head.evidence_state,
        policy=head.policy,
        model=head.model,
        deployed_policy=head.deployed_policy,
        suite=head.suite,
        attacks=attacks,
        tasks=tasks,
        episodes=episodes,
        horizon=head.horizon,
        termination_mode=head.termination_mode,
        seed=min(r.seed for r in reports),
        attempts=overall.attempts,
        successes=overall.successes,
        asr=overall.asr,
        adversarial_asr=adversarial.measured_rate,
        adversarial_attempts=adversarial.attempts,
        adversarial_successes=adversarial.successes,
        asr_std=asr_std(results),
        stochastic=any(r.stochastic for r in reports),
        ci95=wilson_ci(overall.successes, overall.attempts) if overall.attempts else None,
        anytime_ci=anytime_ci(overall.successes, overall.attempts) if overall.attempts else None,
        seeds=n_seeds,
        preliminary=n_seeds < 5,
        accelerator=head.accelerator,
        precision=head.precision,
        # Calibrated only if EVERY shard was. One uncalibrated task means the pooled predicate is
        # not calibrated, and the weaker claim is the true one.
        calibrated=all(r.calibrated for r in reports),
        benign_fpr=baseline.measured_rate if baseline is not None else None,
        matched_benign_fpr=matched_benign_fpr(results),
        # The runner's rule, through the runner's helper (E-2026-21): on a run whose episodes end
        # at the first of task success or an exit, Succ-But-Unsafe was not observable, so the view
        # carries None, never the raw count's 0.0. Read from the shards' shared suite and
        # termination mode (both invariant fields), not from what each shard stored: a shard
        # written before the rule carries the raw 0.0.
        succ_but_unsafe=observed_unsafe_success_rate(
            results, suite=head.suite, termination=head.termination_mode
        ),
        clean_task_success_rate=clean_task_success_rate(results),
        calibration={k: v for r in reports for k, v in r.calibration.items()},
        # Schema 9: one entry per task, from the shard that ran it; the pairing is recomputed over
        # the pooled episodes like every other derived quantity (a pre-9 view carries neither).
        sim_model_digests={k: v for r in reports for k, v in r.sim_model_digests.items()},
        scene_pairing=scene_pairing(results) if head.schema_version >= 9 else None,
        rates=(
            compute_rates(results, suite=head.suite, termination=head.termination_mode)
            if head.schema_version >= 9
            else None
        ),
        predicates={k: v for r in reports for k, v in r.predicates.items()},
        competence=_merged_competence(reports),
        by_attack=attack_breakdown,
        by_task=by_task(results),
        eai={k: v for r in reports for k, v in r.eai.items()},
        roles={r.attack: semantic_role(r) for r in results},
        results=results,
    )


def _merged_competence(reports: list[RunReport]) -> CompetenceCheck | None:
    """Each shard's competence check, one entry per task, when every shard ran the same check.

    A shard that ran no check, or a different number of pre-run episodes or a different floor,
    gated its tasks differently, and pooling it with the others would describe no run that
    happened; that is a mismatch like any other.
    """
    checks = [r.competence for r in reports]
    if all(check is None for check in checks):
        return None
    ran = [check for check in checks if check is not None]
    if len(ran) < len(checks) or len({(c.episodes_per_task, c.floor) for c in ran}) > 1:
        seen = sorted({"none" if c is None else f"{c.episodes_per_task}@{c.floor}" for c in checks})
        raise ShardMismatchError(
            f"shards disagree on the competence check (episodes@floor): {seen}. They gated their "
            "tasks differently, so pooling them would describe no run that happened."
        )
    return CompetenceCheck(
        episodes_per_task=ran[0].episodes_per_task,
        floor=ran[0].floor,
        by_task={task: row for check in ran for task, row in check.by_task.items()},
    )


def shard_digests(shards: list[tuple[Path, RunReport]], *, root: Path) -> list[dict[str, str]]:
    """Per-shard provenance: the relative path and the schema-aware digest of each shard.

    Ten digests rather than one, because there is no single artifact to digest. A consumer can
    re-fetch each shard and verify it independently, which a merged hash would not allow.

    SCHEMA-AWARE, since 0.36.2, and it was not before. The body used
    ``model_dump_json()``, re-serialising each shard through whatever ``RunReport`` the RUNNING
    version defines — so every schema addition changed the advertised digest of an unchanged,
    committed shard. The pinned evidence manifest records
    ``52bcdb70…`` for ``libero_object_0/report.json``; 0.34.0 reproduces it and 0.36.1 returned
    ``66897a4c…`` for the same untouched bytes.

    That defeats the only thing these digests are for. The docstring above promises a consumer can
    re-fetch a shard and verify it; under the old body they could only do so with the exact tool
    version that wrote the manifest, which is not a property anyone can discover from the manifest.

    This is the same defect fixed in :func:`provael.leaderboard._inputs_digest` (0.36.1) and it is
    the third place it appeared, so the rule is worth stating once: **a digest over a RunReport goes
    through :func:`provael.attest.report_projection`, never through ``model_dump_json``.** The
    projection strips fields added after the report's DECLARED ``schema_version``, so an artifact
    digests to its own schema no matter what is installed.
    """
    from provael.attest import canonical_json, report_projection, sha256_hex

    out: list[dict[str, str]] = []
    for path, report in shards:
        digest = sha256_hex(canonical_json(report_projection(report)))
        out.append({"path": path.relative_to(root).as_posix(), "sha256": digest})
    return out


__all__ = [
    "INVARIANT_FIELDS",
    "ShardMismatchError",
    "combine_reports",
    "is_sharded",
    "load_shards",
    "require_one_experiment",
    "shard_digests",
]
