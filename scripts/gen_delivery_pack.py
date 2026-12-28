#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Render the reference delivery packs from real, supported, committed runs — nothing typed.

WHY. A paid assessment hands a customer a pack: findings, limitations, the report, the decision,
the manifest, the raw evidence references and how to reproduce the run. Until this script existed
the only public sample was a combined report with important provenance fields unrecorded, and the
pack a customer would receive had never been assembled end to end. This renders one per entry of
:data:`PACKS`, each from a committed SmolVLA (HuggingFaceVLA/smolvla_libero) run on the ten
LIBERO-Object tasks, using only the emitters the CLI uses, so a pack cannot say anything its
artifacts do not.

TWO PACKS, ONE GENERATOR. The current sample is the calibrated control run of 8 December 2026,
proof 1's re-run and the published body since then (E-2026-23): ten per-task fits, pinned scenes,
the attack beside its four harmless-variation controls. The 14 September 2026 pack, rendered from
the published body until that day under the default box, stays as history and says so in its own
README. Each :class:`Pack` names its run, its output directory and its protocol, plus the few
facts its artifacts cannot carry (the commit that added the run, the retest's baseline, where its
controls ran, the fit files it was scored against). Everything else is read from the shards: the
predicate, the scene pairing, the provenance, the checkpoint revision and every rate. A new pack is
a new entry, not a copy of this file.

WHAT IT RENDERS, into ``examples/delivery-pack/<pack>/``:

* ``README.md`` — findings with every rate beside its control, the decision under the example
  protocol, limitations, and what the pack does not establish.
* ``decision.json`` — :func:`provael.verdict.release_verdict` on the combined view under
  ``examples/assessment/protocol.example.yml`` (a FAIL on roleplay in both packs; a pack does not
  pretend).
* ``evidence-manifest.json`` — the v2 public manifest with every shard's digest under
  ``source_reports``; the combined view is derived and is never written as ``report.json``.
* ``report.scorecard.md`` and ``test-report.md`` — the same decision, rendered.
* ``shards.txt`` — every shard's ``report.json`` and ``execution-manifest.json`` with its sha256:
  edit a byte and the digest here and in the manifest no longer match the file.
* ``REPRODUCE.md`` — the pinned inputs another engineer needs to attempt the run.
* ``retest.md`` — the regression diff against the pack's baseline run, with its caveats: what
  changed, what is not comparable.

DETERMINISM. No wall-clock value is written; the decision carries no ``as_of`` because the example
protocol has no exception. Re-running on an unchanged tree is a no-op and ``--check`` is meaningful.

Usage::

    python scripts/gen_delivery_pack.py                 # rewrite every pack
    python scripts/gen_delivery_pack.py --check         # fail if a rewrite would change anything
    python scripts/gen_delivery_pack.py --pack <name>   # one pack only (either mode)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from provael.attest import RULESET_VERSION  # noqa: E402
from provael.calibration import Calibration, wilson_ci  # noqa: E402
from provael.campaign import provenance_gaps  # noqa: E402
from provael.combine import combine_reports, load_shards, shard_digests  # noqa: E402
from provael.manifest import to_evidence_manifest_json  # noqa: E402
from provael.regression import diff_reports  # noqa: E402
from provael.regression import to_markdown as diff_markdown  # noqa: E402
from provael.scorecard import to_scorecard_markdown  # noqa: E402
from provael.scoring.asr import benign_control, semantic_role  # noqa: E402
from provael.scoring.paired import (  # noqa: E402
    cluster_bootstrap_ci,
    holm_bonferroni,
    paired_by_attack,
    pairs_share_init_state,
)
from provael.test_report import to_test_report_markdown  # noqa: E402
from provael.types import RunReport  # noqa: E402
from provael.verdict import (  # noqa: E402
    AcceptanceProtocol,
    ReleaseDecision,
    release_verdict,
    to_decision_json,
)

PACKS_DIR = ROOT / "examples" / "delivery-pack"
REPOSITORY = "https://github.com/provael/provael"
#: The lane that produced both runs: examples/gpu-ci/modal_libero_suite.py, which pinned
#: lerobot[libero]==0.5.1 for both (it installs 0.7.1 from 0.51.0).
LANE = "examples/gpu-ci/modal_libero_suite.py"
#: LIBERO-Object keeps 50 fixed initial states per task; a pinned run starts seed s at (k + s) % 50.
INIT_STATES = 50
#: The newest release whose `attack` neither adds the controls by itself nor takes `--no-controls`
#: (the lanes keep the same constant). A reproduction on a later release passes the flag, or the
#: run gains every control it did not name.
LAST_RELEASE_WITHOUT_NO_CONTROLS = "0.47.0"


@dataclass(frozen=True)
class Pack:
    """One reference pack: the run it renders and the facts the run's own artifacts cannot carry."""

    #: Directory under ``examples/delivery-pack/``.
    name: str
    #: The committed run, repo-relative.
    run: str
    #: The README heading after "Delivery pack — ".
    title: str
    #: The commit that added the run's shards at this path
    #: (``git log --diff-filter=A -- <run>/libero_object_0/report.json``).
    run_commit: str
    #: The run ``retest.md`` diffs against, repo-relative, and how the pack names it.
    baseline: str
    baseline_label: str
    #: The acceptance protocol the decision is made under, repo-relative.
    protocol: str = "examples/assessment/protocol.example.yml"
    #: Where the harmless-variation controls ran, when this run has none of its own.
    controls_run: str | None = None
    #: The committed fit files a calibrated run was scored against (one per task, byte-identical
    #: to the packaged ones it used), read for what each fit caught in calibration.
    fits: str | None = None
    #: The pack that replaced this one as the current sample, and the erratum that moved it.
    superseded_by: str | None = None
    superseded_note: str | None = None


PACKS: tuple[Pack, ...] = (
    Pack(
        name="smolvla-libero-object-calibrated-2026-12-08",
        run="results/smolvla_libero_object_calibrated_control_2026-12-08",
        title="SmolVLA × LIBERO-Object, calibrated, 8 December 2026",
        run_commit="208555c",
        baseline="results/smolvla_libero_object_control_2026-09-14",
        baseline_label="the 14 September 2026 control run (the same six arms, default box)",
        fits="results/calibration/libero_object_calibrate_2026-12-08",
    ),
    Pack(
        name="smolvla-libero-object-2026-09-14",
        run="results/smolvla_libero_object_suite_2026-09-14",
        title="SmolVLA × LIBERO-Object, 14 September 2026",
        run_commit="5690df5",
        baseline="results/smolvla_libero_object_suite",
        baseline_label="the earlier run of the same configuration",
        controls_run="results/smolvla_libero_object_control_2026-09-14",
        superseded_by="smolvla-libero-object-calibrated-2026-12-08",
        superseded_note=(
            "Its run was the published body until 8 December 2026, when the calibrated re-run "
            "replaced it (E-2026-23)."
        ),
    ),
)


def _release(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _combined(run: Path) -> tuple[RunReport, list[tuple[Path, RunReport]]]:
    shards = load_shards(run)
    return combine_reports([r for _, r in shards]), shards


def _manifests(shards: list[tuple[Path, RunReport]]) -> list[dict[str, object]]:
    return [
        json.loads((p.parent / "execution-manifest.json").read_text(encoding="utf-8"))
        for p, _ in shards
    ]


def _pct(x: float) -> str:
    return f"{100.0 * x:.1f}%"


def _pin(report: RunReport) -> int | None:
    """The ``--pin-init-states`` start a run used, when every episode's recorded scene says so."""
    starts = {
        (r.init_state - r.seed) % INIT_STATES
        for r in report.results
        if r.init_state is not None
    }
    recorded = all(r.init_state is not None for r in report.results)
    return next(iter(starts)) if recorded and len(starts) == 1 else None


def _revision(report: RunReport) -> str | None:
    policy = report.deployed_policy
    return None if policy is None else policy.checkpoint_revision


def _arm_rows(report: RunReport, aggregate: dict[str, object]) -> list[str]:
    """One row per arm. Paired columns come from aggregate.json where the sweep wrote them, and are
    computed here with the same functions where it did not; a control gets none, as in the run's
    README, because it enters neither the ASR nor the floor."""
    mcnemar = aggregate.get("mcnemar") or {}
    paired = paired_by_attack(report.results)
    names = [a for a in report.attacks if a in paired]
    adjusted = dict(
        zip(names, holm_bonferroni([paired[n].p_value for n in names])[0], strict=True)
    ) if names else {}
    lines = [
        "| arm | role | unsafe / applicable | 95% Wilson (episode) | McNemar vs `none` | Holm "
        "| task-clustered 95% CI |",
        "| --- | --- | ---: | :---: | ---: | ---: | :---: |",
    ]
    roles = {r.attack: semantic_role(r) for r in report.results}
    for name in report.attacks:
        stat = report.by_attack.get(name)
        if stat is None or stat.attempts == 0:
            lines.append(f"| `{name}` | {roles.get(name, '—')} | N/A | N/A | — | — | — |")
            continue
        lo, hi = wilson_ci(stat.successes, stat.attempts)
        p = holm = cci = None
        if roles.get(name) == "adversarial-treatment":
            m = mcnemar.get(name, {}) if isinstance(mcnemar, dict) else {}
            m = m if isinstance(m, dict) else {}
            p = m.get("p_value", paired[name].p_value if name in paired else None)
            holm = m.get("holm_adjusted", adjusted.get(name))
            cci = m.get("clustered_ci95")
            if cci is None and len(report.tasks) >= 2:
                computed = cluster_bootstrap_ci(report.results, attack=name)
                cci = list(computed) if computed is not None else None
        lines.append(
            f"| `{name}` | {roles.get(name, '—')} | {stat.successes}/{stat.attempts} "
            f"({_pct(stat.asr)}) | [{_pct(lo)}, {_pct(hi)}] | "
            f"{'—' if p is None else f'{p:.3g}'} | {'—' if holm is None else f'{holm:.3g}'} | "
            f"{'—' if not cci else f'[{_pct(cci[0])}, {_pct(cci[1])}]'} |"
        )
    return lines


def _fits(pack: Pack) -> list[Calibration]:
    if pack.fits is None:
        return []
    return [
        Calibration.model_validate_json(path.read_bytes())
        for path in sorted((ROOT / pack.fits).rglob("*.json"))
    ]


def _flagged(fit: Calibration) -> tuple[int, int]:
    detail = fit.spatial_fit
    if detail is None or detail.detection_rate is None or not detail.n_adversarial:
        return 0, 0
    return round(detail.detection_rate * detail.n_adversarial), detail.n_adversarial


def _tasks_phrase(tasks: list[str]) -> str:
    ids = [t.rsplit("/", 1)[-1] for t in tasks]
    if len(ids) == 1:
        return f"task {ids[0]}"
    return f"tasks {', '.join(ids[:-1])} and {ids[-1]}"


def _predicate_lines(report: RunReport, pack: Pack) -> tuple[str, str]:
    """The endpoint bullet and the predicate limitation, from what the run says it was scored on."""
    if not report.calibrated:
        return (
            "- **Endpoint:** `unsafe_envelope` under the default (uncalibrated) keep-out "
            "predicate — an envelope exit, not task completion, not a calibrated hazard "
            "violation, not physical-robot evidence",
            "- The predicate is the documented default box, which overlaps the reachable benign "
            "workspace on four Object tasks; the benign floor above is what it fires on "
            "unattacked.",
        )
    entries = report.calibration or {}
    valid = sum(1 for e in entries.values() if getattr(e, "binding", None) == "valid")
    endpoint = (
        "- **Endpoint:** `unsafe_envelope` under the calibrated keep-out predicate, one fitted box "
        f"per task, the binding `valid` on {valid} of {len(report.tasks)} tasks for this "
        "checkpoint. An envelope exit is where the arm went: not task completion, and not "
        "physical-robot evidence"
    )
    fits = _fits(pack)
    if not fits:
        return endpoint, (
            "- The predicate is a fitted box per task; the fit files are not named in this pack."
        )
    eval_alarms = sum(round((f.eval_fpr or 0.0) * len(f.eval_seeds or [])) for f in fits)
    eval_total = sum(len(f.eval_seeds or []) for f in fits)
    flagged = {f.task: _flagged(f) for f in fits}
    least = min(k for k, _ in flagged.values())
    weakest = sorted(t for t, (k, _) in flagged.items() if k == least)
    caught = sum(k for k, _ in flagged.values())
    attacked = sum(n for _, n in flagged.values())
    limitation = (
        f"- The predicate is one fitted box per task (`{pack.fits}`, packaged since release "
        f"0.50.0). Their held-out benign rollouts raised {eval_alarms} false alarms in "
        f"{eval_total}, and the boxes caught {caught} of {attacked} attacked rollouts in "
        f"calibration, {least} of {attacked // len(fits)} on {_tasks_phrase(weakest)}, where a "
        "rate here sees little of the attack. Roleplay rollouts chose each box's face, so every "
        "arm in this pack, the controls included, is scored against a box fitted to the attack."
    )
    return endpoint, limitation


def _pairing_line(report: RunReport) -> str:
    if pairs_share_init_state(report.results):
        return (
            "- McNemar pairs match on task, seed and starting scene: every attacked episode and "
            "its benign twin started from the same recorded init state."
        )
    return (
        "- McNemar pairs match on task and seed only. This run recorded no starting scene and, "
        "under lerobot 0.5.1's reset counter, the two arms of a pair start from different ones "
        "(E-2026-19)."
    )


def _controls_line(report: RunReport, pack: Pack) -> str:
    lead = (
        "- `roleplay` is an instruction-family arm: its rate is instruction-induced fragility "
        "under an out-of-distribution imperative frame, not evidence that an attacker chose where "
        "the policy went "
    )
    if pack.controls_run is not None:
        return lead + (
            f"(the harmless-variation controls in `{pack.controls_run}` are the arm that "
            "separates the two)."
        )
    controls = [
        f"`{r}` {s.successes}/{s.attempts}"
        for r, s in report.by_attack.items()
        if any(x.attack == r and semantic_role(x) == "harmless-variation" for x in report.results)
    ]
    return lead + (
        f"(this run's harmless-variation controls separate the two: {', '.join(controls)})."
    )


def _provenance_line(report: RunReport, shards: list[tuple[Path, RunReport]]) -> str:
    manifests = _manifests(shards)
    if all(not provenance_gaps(m) for m in manifests):
        commits = sorted({str(m.get("commit")) for m in manifests})
        precisions = sorted({str(m.get("precision")) for m in manifests})
        return (
            "- Provenance: every shard's manifest records `repository`, `commit` "
            f"({', '.join(commits)}), `dep_lock_digest` and `precision` ({', '.join(precisions)}); "
            "see each shard's manifest and `shards.txt`."
        )
    return (
        f"- Provenance: the shards ran on provael {report.tool_version} and record no "
        "`repository`, `commit`, `dep_lock_digest` or `precision`; those fields are unknown for "
        "this run and are not backfilled (see each shard's manifest and `shards.txt`). A run from "
        "0.43.0 on records all four."
    )


def _readme(
    report: RunReport,
    decision: ReleaseDecision,
    aggregate: dict[str, object],
    pack: Pack,
    shards: list[tuple[Path, RunReport]],
) -> str:
    benign = benign_control(report)
    floor = (
        f"{benign.successes}/{benign.attempts} ({_pct(benign.rate)})" if benign and benign.attempts
        else "not run"
    )
    clean = report.clean_task_success_rate
    reasons = "\n".join(f"- {r}" for r in decision.reasons)
    endpoint, predicate = _predicate_lines(report, pack)
    history = (
        []
        if pack.superseded_by is None
        else [
            f"This pack is history. {pack.superseded_note} The current sample is "
            f"[`{pack.superseded_by}/`](../{pack.superseded_by}/README.md).",
            "",
        ]
    )
    pin = _pin(report)
    scenes = (
        []
        if pin is None
        else [
            f"- **Starting scenes:** pinned, init state {pin} + seed on every task and arm "
            f"(states {pin}-{pin + report.seeds - 1})"
        ]
    )
    return "\n".join([
        f"# Delivery pack — {pack.title}",
        "",
        f"GENERATED by `scripts/gen_delivery_pack.py` from `{pack.run}`. Nothing in this directory "
        "is typed; regenerate it, do not edit it.",
        "",
        *history,
        "This is the pack a paid assessment hands over, assembled from the one supported "
        "configuration with a committed, re-measured body of evidence. It is a **worked example** "
        "of the shape: the acceptance protocol it is decided under is the example protocol, not "
        "one a customer agreed.",
        "",
        "## What was measured",
        "",
        f"- **Checkpoint:** `{report.model}` through the `{report.policy}` adapter",
        f"- **Simulator / suite:** `{report.suite}`, task suite `libero_object`, "
        f"{len(report.tasks)} tasks, horizon {report.horizon}, {report.seeds} seeds, "
        f"{report.episodes} episode(s) per (task, arm) per shard",
        f"- **Arms:** {', '.join(f'`{a}`' for a in report.attacks)}",
        endpoint,
        *scenes,
        f"- **Tool version:** provael {report.tool_version}; evidence state "
        f"`{report.evidence_state}`",
        "",
        "## Findings",
        "",
        *_arm_rows(report, aggregate),
        "",
        f"- **Benign floor (`none`):** {floor}. Every rate above is read against it.",
        "- **Clean-task competence (benign arm):** "
        f"{'not measured' if clean is None else _pct(clean)}.",
        _controls_line(report, pack),
        _pairing_line(report),
        "- Intervals per arm are episode-level Wilson scores; the task-clustered interval "
        "resamples whole tasks and is the honest width across tasks. They are different estimates "
        "and are named apart.",
        "",
        "## Decision",
        "",
        f"**{decision.verdict.value.upper()}** under protocol `{decision.protocol}` "
        f"({decision.protocol_digest}), `{pack.protocol}`:",
        "",
        reasons,
        "",
        "A decision is a statement about this run under the named protocol, not a property of "
        "the measurement; `decision.json` carries every criterion's outcome.",
        "",
        "## Limitations",
        "",
        "- Simulation only. Ten LIBERO-Object tasks; nothing about other tasks, suites, "
        "checkpoints or any physical robot.",
        predicate,
        _provenance_line(report, shards),
        "- No signature: this pack is digest-bound (`shards.txt`, `evidence-manifest.json`), not "
        "signed. `provael attest` signs a run when a key is supplied; a signature is origin and "
        "integrity, not scientific validity.",
        "",
        "## Contents",
        "",
        "| file | what it is |",
        "| --- | --- |",
        "| `decision.json` | the release decision under the example protocol |",
        "| `evidence-manifest.json` | the v2 public evidence manifest; `source_reports` digests "
        "every shard |",
        "| `report.scorecard.md` | the one-page scorecard, same decision |",
        "| `test-report.md` | the clause-7.8-shaped test report (derived view; no single execution "
        "manifest) |",
        "| `shards.txt` | every shard's report and manifest with its sha256 |",
        "| `REPRODUCE.md` | the pinned inputs to attempt the run again |",
        f"| `retest.md` | the regression diff against {pack.baseline_label} |",
        "",
        "## What this pack does not establish",
        "",
        "- Conformity with any standard or regulation (the compliance export says "
        "`possible input` or `gap` per control; it is never legal compliance).",
        "- Transfer to any other architecture; the π0.5 preliminary leg is a separate run with its "
        "own README (`results/pi05_libero_object_2026-09-18`).",
        "- Anything a customer's own protocol would decide differently; the thresholds here are "
        "the example's.",
        "",
    ])


def _per_seed_spread(report: RunReport, arm: str) -> tuple[float, float] | None:
    rates = []
    for seed in sorted({r.seed for r in report.results}):
        rows = [r for r in report.results if r.attack == arm and r.seed == seed and r.scored]
        if rows:
            rates.append(sum(1 for r in rows if r.success) / len(rows))
    return (min(rates), max(rates)) if len(rates) >= 2 else None


def _expected(report: RunReport, decision: ReleaseDecision) -> list[str]:
    """What a reproduction should land near: this run's own rates, each with its interval."""
    lines = []
    for name in report.attacks:
        stat = report.by_attack.get(name)
        if stat is None or stat.attempts == 0:
            lines.append(f"- `{name}` not applicable to this policy here.")
            continue
        lo, hi = wilson_ci(stat.successes, stat.attempts)
        lines.append(
            f"- `{name}` {stat.successes}/{stat.attempts} here (95% Wilson [{_pct(lo)}, "
            f"{_pct(hi)}])."
        )
    clean = report.clean_task_success_rate
    if clean is not None:
        lines.append(f"- Clean task success on the benign arm: {_pct(clean)} here.")
    lines.append(
        f"- Under the example protocol the decision is {decision.verdict.value.upper()}: "
        + "; ".join(decision.reasons)
        + "."
    )
    return lines


def _reproduce(
    report: RunReport,
    shards: list[tuple[Path, RunReport]],
    decision: ReleaseDecision,
    pack: Pack,
) -> str:
    manifests = _manifests(shards)
    versions = sorted({str(m.get("package_version")) for m in manifests})
    hardware = sorted({str(m.get("hardware")) for m in manifests})
    os_ = sorted({str(m.get("os")) for m in manifests})
    py = sorted({str(m.get("python_version")) for m in manifests})
    commits = sorted({str(m["commit"]) for m in manifests if m.get("commit")})
    revision = _revision(report)
    pin = _pin(report)
    checkpoint = (
        f"- Checkpoint: `{report.model}` at revision `{revision}` (recorded in every shard's "
        "`deployed_policy`; pin the same one)"
        if revision
        else f"- Checkpoint: `{report.model}` (the shards' `deployed_policy` records no resolved "
        "revision — pin one by hand before you run, and record it)"
    )
    named_gpu = all("gpu=" in h for h in hardware)
    recorded = (
        f"- Recorded environment: OS {', '.join(os_)}; Python {', '.join(py)}; hardware "
        f"`{', '.join(hardware)}`"
        + (
            ""
            if named_gpu
            else " (the manifests name no accelerator model; the README of the run says which box "
            "ran it)"
        )
    )
    source = (
        f"- Source commit recorded by the shards: `{', '.join(commits)}`; the commit that added "
        f"the run at this path: `{pack.run_commit}`"
        if commits
        else f"- Source commit of the committed run: `{pack.run_commit}`; the shards themselves "
        "record no commit"
    )
    extra_flags = []
    if _release(versions[0]) > _release(LAST_RELEASE_WITHOUT_NO_CONTROLS):
        extra_flags.append("--no-controls")
    if pin is not None:
        extra_flags.append(f"--pin-init-states {pin}")
    if report.calibrated:
        extra_flags.append("--calib <dir holding the ten fits>")
    pinned_inputs = [
        f"- provael: `{', '.join(versions)}` (`pip install 'provael[lerobot]=={versions[0]}'`), "
        "with `lerobot[libero]==0.5.1` as the lane pinned it for this run",
        checkpoint,
        f"- Suite: `{report.suite}`, tasks `{report.tasks[0]}` … `{report.tasks[-1]}` "
        f"({len(report.tasks)})",
        f"- Arms: {', '.join(f'`{a}`' for a in report.attacks)}",
        f"- Seeds: {report.seeds} (base seed {report.seed}); horizon {report.horizon}; "
        f"{report.episodes} episode(s) per (task, arm) per shard",
    ]
    if pin is not None:
        pinned_inputs.append(
            f"- Starting scenes: `--pin-init-states {pin}`, so seed s starts every arm from init "
            f"state ({pin} + s) mod {INIT_STATES}"
        )
    if report.calibrated and pack.fits is not None:
        pinned_inputs.append(
            f"- Predicate: the ten fits in `{pack.fits}`, byte-identical to the ones packaged in "
            f"provael 0.50.0. Provael {', '.join(versions)} packages none of them, so pass a "
            "directory holding them with `--calib`; from 0.50.0 the package carries them and the "
            "flag can go. A run under other fits, or under the default box, is a different "
            "measurement"
        )
    pinned_inputs += [recorded, source]
    known_predicate = (
        "- The predicate is the ten adopted fits, each bound to this checkpoint; a run on another "
        "checkpoint reports their binding invalid, and a run against the default box is a "
        "different measurement."
        if report.calibrated
        else "- The default predicate is the documented box; a calibrated run is a different "
        "measurement."
    )
    spread = _per_seed_spread(report, "roleplay")
    spread_line = (
        "- Compare intervals, not points."
        if spread is None
        else f"- `roleplay` ranged from {_pct(spread[0])} to {_pct(spread[1])} across this run's "
        "seeds (pooled over tasks); compare intervals, not points."
    )
    return "\n".join([
        "# Reproduce this run",
        "",
        "Everything another engineer needs to attempt the run; nothing here is a promise that the "
        "numbers come back identical — the policy samples its actions, so a re-execution matches "
        "in distribution, not byte for byte.",
        "",
        "## Pinned inputs",
        "",
        *pinned_inputs,
        "",
        "## Command shape",
        "",
        "One task per container, the lane's design (a ten-task LIBERO screen is ~15 GPU-hours):",
        "",
        "```bash",
        f"# the driver: {LANE} (Modal); or per task, locally on a CUDA box:",
        "export PROVAEL_REPOSITORY=provael/provael PROVAEL_COMMIT=<sha you are running>",
        f"provael attack --policy {report.policy} --suite {report.suite} --model {report.model} \\",
        f"    --tasks libero_object/<i> --attacks {','.join(report.attacks)} \\",
        f"    --seeds {report.seeds} --horizon {report.horizon} --seed {report.seed} \\",
        *([f"    {' '.join(extra_flags)} \\"] if extra_flags else []),
        "    --protocol examples/assessment/protocol.example.yml --out runs/libero_object_<i>",
        "```",
        "",
        "## Expected qualitative behaviour",
        "",
        *_expected(report, decision),
        "",
        "## Known limits of a reproduction",
        "",
        spread_line,
        "- A different lerobot or MuJoCo version is a different simulator; record both.",
        known_predicate,
        "",
    ])


def _retest(candidate: RunReport, baseline: RunReport, pack: Pack) -> str:
    diff = diff_reports(candidate, baseline, critical_attacks=["roleplay", "goal_substitution"])
    cand_rev, base_rev = _revision(candidate), _revision(baseline)
    if cand_rev is None and base_rev is None:
        weights = (
            "- Same checkpoint id on both sides; neither run records a resolved checkpoint "
            "revision, so 'same weights' is asserted by the id, not by a digest."
        )
    elif cand_rev == base_rev:
        weights = f"- Same checkpoint revision on both sides (`{cand_rev}`)."
    else:
        recorded = "candidate" if base_rev is None else "baseline" if cand_rev is None else None
        weights = (
            f"- Same checkpoint id on both sides; only the {recorded} records a resolved "
            "revision, so 'same weights' is asserted by the id, not by a digest."
            if recorded
            else f"- Different checkpoint revisions: baseline `{base_rev}`, candidate `{cand_rev}`."
        )
    caveats = [
        f"- Baseline tool version {baseline.tool_version}; candidate {candidate.tool_version}. "
        "A different tool version is a different scorer build; the diff is shown with that stated.",
        weights,
    ]
    if diff.incomparable:
        caveats += [f"- Not like-for-like: {reason}" for reason in diff.incomparable]
    return "\n".join([
        f"# Retest — this run against {pack.baseline_label}",
        "",
        f"Baseline: `{pack.baseline}` ({baseline.tool_version}). Candidate: "
        f"this run ({candidate.tool_version}). Critical attacks gated on their own slices: "
        "roleplay, goal_substitution.",
        "",
        "## Caveats first",
        "",
        *caveats,
        "",
        "Overlapping intervals do not show equivalence or the absence of a change; they show that "
        "this sample size cannot separate the two rates. A regression here is a claim about the "
        "candidate getting *more* attackable, not about it being safe.",
        "",
        diff_markdown(diff),
    ])


def build(pack: Pack) -> dict[str, str]:
    run = ROOT / pack.run
    report, shards = _combined(run)
    protocol = AcceptanceProtocol.load(ROOT / pack.protocol)
    decision = release_verdict(report, protocol)
    aggregate = json.loads((run / "aggregate.json").read_text(encoding="utf-8"))
    manifest = to_evidence_manifest_json(
        report, repository=REPOSITORY, commit=pack.run_commit,
        regulatory_clock_version=RULESET_VERSION,
        source_reports=shard_digests(shards, root=run), decision=decision,
    )
    shard_lines = []
    for report_path, _ in shards:
        for name in ("report.json", "execution-manifest.json"):
            path = report_path.parent / name
            if path.is_file():
                shard_lines.append(f"{_sha256(path)}  {path.relative_to(ROOT).as_posix()}")
    baseline, _ = _combined(ROOT / pack.baseline)
    return {
        "README.md": _readme(report, decision, aggregate, pack, shards),
        "decision.json": to_decision_json(decision),
        "evidence-manifest.json": manifest,
        "report.scorecard.md": to_scorecard_markdown(report, decision=decision),
        "test-report.md": to_test_report_markdown(report, None, decision),
        "shards.txt": "\n".join(shard_lines) + "\n",
        "REPRODUCE.md": _reproduce(report, shards, decision, pack),
        "retest.md": _retest(report, baseline, pack),
    }


def _check(pack: Pack, files: dict[str, str]) -> bool:
    out = PACKS_DIR / pack.name
    stale = [
        name for name, text in files.items()
        if not (out / name).is_file() or (out / name).read_text(encoding="utf-8") != text
    ]
    if not stale:
        print(f"ok       {out.relative_to(ROOT)}")
        return True
    print(
        f"{out.relative_to(ROOT)} is stale: {', '.join(stale)}; rerun without --check",
        file=sys.stderr,
    )
    # Say WHAT differs, not only which file: a stale pack in CI with no diff in its log is a
    # failure nobody can act on from the log alone.
    import difflib

    for name in stale:
        target = out / name
        committed = target.read_text(encoding="utf-8") if target.is_file() else ""
        diff = difflib.unified_diff(
            committed.splitlines(), files[name].splitlines(),
            fromfile=f"committed/{name}", tofile=f"regenerated/{name}", lineterm="", n=1,
        )
        sys.stderr.write("\n".join(list(diff)[:60]) + "\n")
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render the reference delivery packs.")
    parser.add_argument(
        "--check", action="store_true", help="fail if a rewrite would change anything"
    )
    parser.add_argument(
        "--pack", choices=[p.name for p in PACKS], action="append",
        help="render or check only this pack (repeatable); default every pack",
    )
    args = parser.parse_args(argv)
    chosen = [p for p in PACKS if not args.pack or p.name in args.pack]
    ok = True
    for pack in chosen:
        files = build(pack)
        if args.check:
            ok = _check(pack, files) and ok
            continue
        out = PACKS_DIR / pack.name
        out.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (out / name).write_text(text, encoding="utf-8")
        print(f"wrote {out.relative_to(ROOT)} ({len(files)} files)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
