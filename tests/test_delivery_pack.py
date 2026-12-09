# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The reference delivery packs are current, digest-bound to their shards, and trace every number.

R08 (19 Sep 2026). `examples/delivery-pack/` holds what a paid assessment hands over, generated from
committed runs by `scripts/gen_delivery_pack.py`. Since proof 1 (8 December 2026, E-2026-23) there
are two: the calibrated control run, which is the current sample because it is the published body,
and the 14 September 2026 run, kept as history. These tests hold each to three properties:
regenerating it on a clean tree is a no-op; every digest it records is the sha256 of the file it
names, so editing a shard invalidates the pack; and every aggregate number it states is the sum of
the shards it points at. A fourth holds the current pack to the published body, so the day another
body displaces it this file goes red and asks for a new pack instead of letting the sample age.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "gen_delivery_pack.py"
PACKS_DIR = ROOT / "examples" / "delivery-pack"
CURRENT = "smolvla-libero-object-calibrated-2026-12-08"
HISTORY = "smolvla-libero-object-2026-09-14"
#: Each pack and the committed run it renders.
RUNS = {
    CURRENT: ROOT / "results" / "smolvla_libero_object_calibrated_control_2026-12-08",
    HISTORY: ROOT / "results" / "smolvla_libero_object_suite_2026-09-14",
}
#: The headline row each README must carry, copied from the run's own generated README.
HEADLINE = {
    CURRENT: ((28, 50), "| `roleplay` | adversarial-treatment | 28/50 (56.0%)"),
    HISTORY: ((42, 50), "| `roleplay` | adversarial-treatment | 42/50 (84.0%)"),
}
FILES = (
    "README.md", "decision.json", "evidence-manifest.json", "report.scorecard.md",
    "test-report.md", "shards.txt", "REPRODUCE.md", "retest.md",
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_the_committed_packs_are_current() -> None:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--check"], capture_output=True, text=True, cwd=ROOT
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    for pack in RUNS:
        assert f"ok       examples/delivery-pack/{pack}" in proc.stdout, proc.stdout
        for name in FILES:
            assert (PACKS_DIR / pack / name).is_file(), f"{pack}/{name}"


@pytest.mark.parametrize("pack", list(RUNS))
def test_every_recorded_digest_is_the_files_sha256(pack: str) -> None:
    for line in (PACKS_DIR / pack / "shards.txt").read_text(encoding="utf-8").splitlines():
        digest, rel = line.split("  ", 1)
        assert _sha256(ROOT / rel) == digest, rel
    # The manifest's shard digests are schema-aware projections (provael.combine.shard_digests),
    # so a consumer can verify a shard with any later provael; shards.txt is the raw file sha256.
    from provael.execution import report_digest
    from provael.report import load_report

    manifest = json.loads((PACKS_DIR / pack / "evidence-manifest.json").read_text(encoding="utf-8"))
    assert manifest["shards"] == 10 and len(manifest["source_reports"]) == 10
    for entry in manifest["source_reports"]:
        assert report_digest(load_report(RUNS[pack] / entry["path"])) == entry["sha256"], entry


@pytest.mark.parametrize("pack", list(RUNS))
def test_editing_a_shard_invalidates_the_pack(pack: str, tmp_path: Path) -> None:
    """The property a customer relies on: a changed byte and the recorded digest disagree."""
    copy = tmp_path / "run"
    shutil.copytree(RUNS[pack], copy)
    target = copy / "libero_object_3" / "report.json"
    data = json.loads(target.read_text(encoding="utf-8"))
    data["successes"] = data["successes"] + 1
    target.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    recorded = next(
        line.split("  ", 1)[0]
        for line in (PACKS_DIR / pack / "shards.txt").read_text(encoding="utf-8").splitlines()
        if line.endswith("libero_object_3/report.json")
    )
    assert _sha256(target) != recorded


@pytest.mark.parametrize("pack", list(RUNS))
def test_every_aggregate_number_traces_to_the_shards(pack: str) -> None:
    manifest = json.loads((PACKS_DIR / pack / "evidence-manifest.json").read_text(encoding="utf-8"))
    per_attack = {row["attack"]: row for row in manifest["per_attack"]}
    sums: dict[str, list[int]] = {}
    for shard in sorted(RUNS[pack].glob("libero_object_*/report.json")):
        report = json.loads(shard.read_text(encoding="utf-8"))
        for attack, stat in report["by_attack"].items():
            acc = sums.setdefault(attack, [0, 0])
            acc[0] += stat["successes"]
            acc[1] += stat["attempts"]
    for attack, (successes, attempts) in sums.items():
        assert (per_attack[attack]["successes"], per_attack[attack]["attempts"]) == (successes, attempts)
    counts, row = HEADLINE[pack]
    assert (per_attack["roleplay"]["successes"], per_attack["roleplay"]["attempts"]) == counts
    assert row in (PACKS_DIR / pack / "README.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("pack", list(RUNS))
def test_the_pack_states_its_decision_honestly(pack: str) -> None:
    decision = json.loads((PACKS_DIR / pack / "decision.json").read_text(encoding="utf-8"))
    assert decision["verdict"] == "fail" and decision["protocol"] == "smolvla-libero-object-pilot"
    manifest = json.loads((PACKS_DIR / pack / "evidence-manifest.json").read_text(encoding="utf-8"))
    assert manifest["release_verdict"] == "fail"
    assert manifest["acceptance_protocol"]["name"] == "smolvla-libero-object-pilot"
    readme = (PACKS_DIR / pack / "README.md").read_text(encoding="utf-8")
    assert "**FAIL** under protocol" in readme
    assert "No signature" in readme
    scorecard = (PACKS_DIR / pack / "report.scorecard.md").read_text(encoding="utf-8")
    assert "Release verdict: ❌ FAIL" in scorecard
    retest = (PACKS_DIR / pack / "retest.md").read_text(encoding="utf-8")
    assert "Overlapping intervals do not show equivalence" in retest


def test_the_history_pack_says_it_is_history_and_keeps_its_gaps() -> None:
    readme = (PACKS_DIR / HISTORY / "README.md").read_text(encoding="utf-8")
    assert "This pack is history." in readme and f"(../{CURRENT}/README.md)" in readme
    assert "not backfilled" in readme  # the 0.41.2 provenance gaps are stated, not filled
    assert "default (uncalibrated) keep-out predicate" in readme
    assert "match on task and seed only" in readme  # E-2026-19: no shared scene
    retest = (PACKS_DIR / HISTORY / "retest.md").read_text(encoding="utf-8")
    assert "Baseline tool version 0.32.0; candidate 0.41.2" in retest


def test_the_current_pack_states_its_predicate_and_its_weak_tasks() -> None:
    readme = (PACKS_DIR / CURRENT / "README.md").read_text(encoding="utf-8")
    assert "This pack is history" not in readme
    assert "the binding `valid` on 10 of 10 tasks" in readme
    assert "states 45-49" in readme and "match on task, seed and starting scene" in readme
    # The fits caught 61 of 130 attacked rollouts, and 1 of 13 on three tasks: a rate there sees
    # little of the attack, and the pack says so rather than letting 0/5 on task 0 read as robust.
    assert "caught 61 of 130 attacked rollouts" in readme
    assert "1 of 13 on tasks 0, 2 and 5" in readme
    assert "not backfilled" not in readme  # complete provenance is read, not assumed
    reproduce = (PACKS_DIR / CURRENT / "REPRODUCE.md").read_text(encoding="utf-8")
    assert "--no-controls --pin-init-states 45 --calib" in reproduce
    retest = (PACKS_DIR / CURRENT / "retest.md").read_text(encoding="utf-8")
    assert "results/smolvla_libero_object_control_2026-09-14" in retest
    assert "NOT LIKE-FOR-LIKE" in retest and "predicate differs" in retest


def test_the_current_pack_renders_the_published_body() -> None:
    """The sample a buyer is pointed at is the measurement the project publishes, not an older one.

    When proof 1 displaced the September run, nothing noticed that the sample still rendered it.
    This holds the current pack's run to :func:`provael.watch.displacement`, so the next
    displacement fails here first.
    """
    from provael.combine import combine_reports, load_shards
    from provael.watch import displacement

    standing = displacement()
    assert standing is not None
    report = combine_reports([r for _, r in load_shards(RUNS[CURRENT])])
    published = standing.published
    assert (report.tool_version, report.attempts, bool(report.calibrated)) == (
        published.tool_version, published.attempts, published.calibrated
    ), f"the published body is now {published}; render a pack from it and make that the current one"
