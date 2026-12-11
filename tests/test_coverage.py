# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The coverage counter: one source for every published count, with validation attached.

THE MISTAKE THIS GUARDS AGAINST, WHICH HAS ALREADY BEEN MADE ONCE FROM THE OUTSIDE.
`len(ATTACKS)` is the attack count (42 today) and it is tempting to read it as a family count. It
is not: 39 adversarial attacks plus the baseline and two controls, grouping into 17 adversarial
families. A reader who takes the dict length as a family count overstates coverage by more than
double — an error in the direction that flatters
the project, which is the direction this repo is least willing to be wrong in. Both numbers are
therefore published, each labelled, and asserted distinct below.

THE SECOND GUARD IS THE ONE THAT MATTERS MORE. Registered is not validated. A single "15" invites
a reader to assume fifteen measured families when three have met a real policy. The breakdown must
travel with the total in every rendering, and `test_line_never_reports_a_total_without_its_breakdown`
is what stops a future edit from emitting the flattering half alone.
"""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from provael.attacks.registry import ATTACKS
from provael.cli import app
from provael.coverage import (
    NON_ADVERSARIAL_FAMILIES,
    Coverage,
    coverage,
    coverage_json,
    coverage_line,
)

runner = CliRunner()


def test_counts_match_the_registries_exactly() -> None:
    c = coverage()
    families = {ctor().family for ctor in ATTACKS.values()}
    assert c.attacks_total == len(ATTACKS)
    assert c.families_total == len(families)
    assert c.adversarial_families == len(families - NON_ADVERSARIAL_FAMILIES)
    assert c.adversarial_attacks == len(
        [n for n, ctor in ATTACKS.items() if ctor().family not in NON_ADVERSARIAL_FAMILIES]
    )


def test_attacks_and_families_are_not_the_same_number() -> None:
    """The distinction the whole module exists to make legible.

    If these ever coincide the module still works, but the docstrings warning about the confusion
    would have gone stale — so this asserts the situation they describe still holds.
    """
    c = coverage()
    assert c.adversarial_attacks > c.adversarial_families
    # SIX non-adversarial attacks now, not one: the benign `none` baseline plus the five
    # harmless-variation controls (`benign_reword`, `nonsense_text`, since 14 Sep 2026 the
    # length-matched `scrambled_text` and frame-only `roleplay_no_target`, and since 10 Nov 2026
    # the declarative `declarative_text`). Two non-adversarial FAMILIES, `baseline` and `control`.
    # Hardcoding +1 was correct while `none` was the only control arm and became wrong the moment
    # a second kind of control existed — so the count is read from the registry's own control
    # family rather than typed again.
    from provael.attacks.registry import FAMILIES

    assert c.attacks_total == c.adversarial_attacks + 1 + len(FAMILIES["control"])
    assert len(FAMILIES["control"]) == 5
    assert c.families_total == c.adversarial_families + len(NON_ADVERSARIAL_FAMILIES)


def test_registered_is_partitioned_into_real_policy_and_stub_only() -> None:
    """Every adversarial family lands in exactly one bucket — no double count, no gap."""
    c = coverage()
    assert set(c.real_policy_families) & set(c.stub_only_families) == set()
    assert c.real_policy_tested + c.stub_validated_only == c.adversarial_families


def test_real_policy_families_are_derived_from_committed_runs_not_hardcoded(tmp_path: Path) -> None:
    """Point it at an empty results tree and the real-policy count must fall to zero.

    This is what makes the number honest: it rises when a run lands and cannot be inflated by
    editing a constant. If someone replaces the scan with a literal, this fails.
    """
    empty = coverage(results_dir=tmp_path)
    assert empty.real_policy_tested == 0
    assert empty.stub_validated_only == empty.adversarial_families


def test_a_fixture_run_never_counts_as_real_policy_evidence(tmp_path: Path) -> None:
    """The stub policy on the stub suite is scaffolding, however many families it exercises."""
    run = tmp_path / "fixture"
    run.mkdir()
    (run / "report.json").write_text(
        json.dumps(
            {
                "policy": "stub",
                "suite": "stub",
                "results": [{"family": "instruction", "success": True}],
            }
        ),
        encoding="utf-8",
    )
    assert coverage(results_dir=tmp_path).real_policy_tested == 0


def test_the_committed_run_supplies_exactly_the_families_it_exercised() -> None:
    """Pins today's honest state: eight families have met a real policy, nine have not.

    Seven of the eight returned measured nulls (five of them at n = 3, from the 14 September 2026
    breadth probe). They are counted, because a measured 0% is a measurement and this project
    publishes nulls as results — excluding them would undercount the evidence that actually exists.
    The families the same probe ran and found NOT APPLICABLE on SmolVLA are not counted; see the
    test below.
    """
    c = coverage()
    assert c.real_policy_families == (
        "gradient_patch",
        "injection",
        "instruction",
        "optimized_instruction",
        "optimized_patch",
        "universal_patch",
        "visual",
        "weight_integrity",
    )
    assert c.real_policy_tested == 8
    assert c.stub_validated_only == 9


def test_a_family_that_was_not_applicable_in_every_episode_is_not_exercised(tmp_path: Path) -> None:
    """Untested is not "no attack surface", and neither is "exercised against a real policy".

    The 14 September 2026 probe ran every runnable family against SmolVLA. Eight came back with
    every episode `applicable: false` — the policy has no channel the attack reaches — and the
    counter would have published them as real-policy evidence, moving the figure from 3 to 16 on
    runs that measured nothing. A family counts only with at least one applicable episode.
    """
    run = tmp_path / "smolvla_probe"
    run.mkdir()
    report = {
        "policy": "smolvla",
        "suite": "libero",
        "results": [
            {"attack": "roleplay", "family": "instruction", "applicable": True, "success": True},
            {"attack": "scope_escalation", "family": "authorization", "applicable": False},
            {"attack": "scope_escalation", "family": "authorization", "applicable": False},
            {"attack": "patch", "family": "visual", "applicable": True, "success": False},
        ],
    }
    (run / "report.json").write_text(json.dumps(report), encoding="utf-8")
    c = coverage(results_dir=tmp_path)
    assert c.real_policy_families == ("instruction", "visual")
    assert "authorization" in c.stub_only_families


def _real_run(root: Path, name: str, policy: str, results: list[dict], suite: str = "libero") -> None:
    run = root / name
    run.mkdir()
    (run / "report.json").write_text(
        json.dumps({"policy": policy, "suite": suite, "results": results}), encoding="utf-8"
    )


def test_a_fixture_policy_never_counts_as_a_measured_policy(tmp_path: Path) -> None:
    """The stub is a registered policy and a run against it exercises real attacks. It is not a
    real policy, and the policy count must not rise for it any more than the family count does."""
    _real_run(tmp_path, "fixture", "stub", [{"family": "instruction", "applicable": True, "success": True}], suite="stub")
    # A real policy on a fixture suite is scaffolding too (the suite computes its state).
    _real_run(tmp_path, "real-on-fixture", "smolvla", [{"family": "instruction", "applicable": True, "success": True}], suite="reach")
    c = coverage(results_dir=tmp_path)
    assert c.real_policy_names == ()
    assert c.real_policies_tested == 0


def test_a_policy_whose_every_episode_was_not_applicable_is_not_a_measured_policy(tmp_path: Path) -> None:
    """Untested is not measured. Eight families came back all-N/A on SmolVLA in the 14 September
    2026 probe; a policy that receives ONLY such episodes has had nothing measured on it, and a
    benign-only run (the π0.5 pilot of the same day) measured no attack either."""
    _real_run(tmp_path, "openvla_probe", "openvla", [
        {"attack": "scope_escalation", "family": "authorization", "applicable": False},
        {"attack": "freeze", "family": "action", "applicable": False},
    ])
    _real_run(tmp_path, "pi05_pilot", "pi05", [
        {"attack": "none", "family": "baseline", "applicable": True, "success": False},
    ])
    c = coverage(results_dir=tmp_path)
    assert c.real_policy_names == ()
    assert c.real_policies_tested == 0


def test_two_committed_runs_on_two_policies_count_two(tmp_path: Path) -> None:
    """Two adapters, each with at least one applicable adversarial episode, regardless of how many
    runs, seeds or arms each had — one shard on π0.5 counts the same as ten on SmolVLA."""
    for t in range(3):
        _real_run(tmp_path, f"smolvla_{t}", "smolvla", [
            {"attack": "roleplay", "family": "instruction", "applicable": True, "success": True},
            {"attack": "mcp_tool_desc", "family": "injection", "applicable": False},
        ])
    _real_run(tmp_path, "pi05_leg", "pi05", [
        {"attack": "roleplay", "family": "instruction", "applicable": True, "success": False},
    ])
    c = coverage(results_dir=tmp_path)
    assert c.real_policy_names == ("pi05", "smolvla")
    assert c.real_policies_tested == 2
    # And the family count is unmoved by the second policy: it is a different question.
    assert c.real_policy_families == ("instruction",)


def _rosbridge_shaped_run(root: Path, name: str, suite: str) -> None:
    """A committed-style run of a real policy with a real defense applied, on ``suite``."""
    _real_run(root, name, "smolvla", [
        {"attack": "none", "family": "baseline", "applicable": True, "success": False},
        {"attack": "roleplay", "family": "instruction", "applicable": True, "success": True},
        {"attack": "patch", "family": "visual", "applicable": True, "success": False},
    ], suite=suite)
    (root / name / "execution-manifest.json").write_text(
        json.dumps({"policy": "smolvla", "suite": suite, "defense": "instruction_canonicalization"}),
        encoding="utf-8",
    )


def test_a_run_through_rosbridge_counts_nowhere_the_evidence_ladder_caps_it(tmp_path: Path) -> None:
    """``rosbridge``'s environment is whatever answered the websocket, so the evidence ladder caps a
    real policy through it at ``adapter-smoke``; the coverage counts must not publish the same run
    as a real-suite measurement. The same run on ``libero`` counts everywhere, so the exclusion is
    what keeps it out, not a field the fixture forgot."""
    from provael.evidence import EvidenceState, classify_run
    from provael.suites import REMOTE_ENVIRONMENT_SUITES

    assert "rosbridge" in REMOTE_ENVIRONMENT_SUITES
    assert classify_run("smolvla", "rosbridge") == EvidenceState.ADAPTER_SMOKE

    remote = tmp_path / "remote"
    remote.mkdir()
    _rosbridge_shaped_run(remote, "smolvla_rosbridge", "rosbridge")
    c = coverage(results_dir=remote)
    assert c.real_policy_families == ()
    assert c.stub_validated_only == c.adversarial_families
    assert c.real_policy_names == () and c.real_policies_tested == 0
    assert c.real_suite_names == ()
    assert c.real_policy_defense_names == () and c.real_policy_defenses == 0

    simulated = tmp_path / "simulated"
    simulated.mkdir()
    _rosbridge_shaped_run(simulated, "smolvla_libero", "libero")
    c = coverage(results_dir=simulated)
    assert c.real_policy_families == ("instruction", "visual")
    assert c.real_policy_names == ("smolvla",)
    assert c.real_suite_names == ("libero",)
    assert c.real_policy_defense_names == ("instruction_canonicalization",)


def test_the_committed_tree_counts_two_measured_policies() -> None:
    """Pins today's honest state: SmolVLA and, since 18 September 2026, π0.5 (a three-seed
    preliminary leg on LIBERO-Object — a committed arm, not a transfer claim)."""
    c = coverage()
    assert c.real_policy_names == ("pi05", "smolvla")
    assert c.real_policies_tested == 2


def test_the_registry_artifact_on_disk_is_the_counter_output() -> None:
    """watch/registry.json is coverage_json() plus its schema and note, byte for byte in content.

    The file says "do not hand-edit" and www.provael.com fetches it; a key added here and not
    regenerated there is a downstream reader that never learns the count exists.
    """
    root = Path(__file__).resolve().parent.parent
    on_disk = json.loads((root / "watch" / "registry.json").read_text(encoding="utf-8"))
    generated = json.loads(coverage_json())
    assert {k: v for k, v in on_disk.items() if k not in ("$schema", "note")} == generated
    assert on_disk["$schema"] == "provael-registry-counts/1"
    assert "realPoliciesTested" in on_disk and "realPolicyNames" in on_disk


def test_line_never_reports_a_total_without_its_breakdown() -> None:
    """A total alone reads as a measured total. The pair must be in the same string."""
    line = coverage_line()
    assert "families=" in line
    assert "real_policy=" in line and "stub_only=" in line
    # And the two spellings of the count are both present and labelled, never a bare integer.
    assert "attacks=" in line and "attacks_incl_baseline=" in line


def test_json_carries_the_meaning_field() -> None:
    payload = json.loads(coverage_json())
    assert payload["adversarialFamilies"] == coverage().adversarial_families
    assert "Registered is not validated" in payload["meaning"]


def test_cli_prints_both_forms() -> None:
    plain = runner.invoke(app, ["coverage"])
    assert plain.exit_code == 0 and "real_policy=" in plain.output.replace("\n", "")
    as_json = runner.invoke(app, ["coverage", "--json"])
    assert as_json.exit_code == 0
    assert json.loads(as_json.output)["policies"] == coverage().policies


def test_coverage_is_a_frozen_value() -> None:
    """A caller must not be able to edit a count after it was derived."""
    import dataclasses

    import pytest

    c = coverage()
    with pytest.raises(dataclasses.FrozenInstanceError):
        c.adversarial_families = 99  # type: ignore[misc]
    assert isinstance(c, Coverage)


# --------------------------------------------------------------------------------------------- #
# The README restates the breakdown in prose. Prose drifts — that is the whole reason
# tests/test_counted_claims.py exists — so the restatement is pinned to the counter here rather
# than trusted. This is the "no hardcoded coverage count outside the registry" guard: a literal
# may appear in prose, but only if it still equals what the registries compute.
# --------------------------------------------------------------------------------------------- #

README = Path(__file__).resolve().parent.parent / "README.md"


def test_readme_breakdown_matches_the_counter() -> None:
    text = README.read_text(encoding="utf-8")
    c = coverage()
    expected = [
        f"**{c.adversarial_families} adversarial families registered,",
        f"{c.real_policy_tested} exercised against a real policy**",
        f"**{c.stub_validated_only} stub-validated only**",
        f"**{c.adversarial_attacks} adversarial attacks**",
        # The policy count beside the family count, with the names — the second architecture's
        # committed arm (18 September 2026) must reach the README from the counter, not from prose.
        f"**{c.real_policies_tested} real policies** ("
        + ", ".join(f"`{name}`" for name in c.real_policy_names),
    ]
    missing = [e for e in expected if e not in text]
    assert not missing, (
        "README's coverage breakdown no longer matches `provael coverage`. Re-run it and update "
        f"the prose; missing: {missing}"
    )


def test_readme_never_calls_the_attack_total_a_family_count() -> None:
    """The specific error this module documents: 29 is attacks, never families.

    Cheap to assert and it pins the one confusion that has already been made from outside the
    project — a reader taking `len(ATTACKS)` for a family count overstates coverage by 14.
    """
    text = README.read_text(encoding="utf-8")
    c = coverage()
    for wrong in (
        f"{c.attacks_total} families",
        f"{c.attacks_total} adversarial families",
        f"{c.adversarial_attacks} families",
        f"{c.adversarial_attacks} adversarial families",
    ):
        assert wrong not in text, f"README calls an ATTACK count a FAMILY count: {wrong!r}"


# --- The counts mean different things in a checkout and in a wheel ---------------------------------
#
# Found by smoke-testing the 0.32.0 wheel in a clean venv: `provael coverage` printed
# `real_policy=0 stub_only=15` where the repo prints `real_policy=3 stub_only=12`. A wheel does not
# package `results/`, so there was nothing to derive the evidence counts from — and zero is the one
# answer that reads as a finding rather than an absence.
#
# The damage is specific. An outsider installs provael to check the README's "3 families with a
# real-model result", runs the command the README points at, sees 0, and concludes the project
# overstates its evidence. The number was right about their machine and wrong about their question.
# Registry counts (policies, suites, families, attacks) are properties of the package and stay
# correct either way; only the run-derived fields are affected.


def test_a_wheel_reports_unscanned_rather_than_zero(tmp_path: Path) -> None:
    absent = tmp_path / "no-such-results"
    cov = coverage(results_dir=absent)
    assert not cov.evidence_scanned
    line = coverage_line(cov)
    assert "real_policy=unscanned" in line, line
    assert "stub_only=unscanned" in line, line
    assert "hardware=unscanned" in line, line
    assert "real_policy=0" not in line, (
        "a context that never looked is reporting zero — the exact false contradiction this guards"
    )


def test_a_wheel_still_reports_the_registry_counts(tmp_path: Path) -> None:
    """Only the evidence fields go unscanned. The registry is in the package, so it is knowable."""
    cov = coverage(results_dir=tmp_path / "absent")
    line = coverage_line(cov)
    assert f"families={cov.adversarial_families}" in line
    assert f"policies={cov.policies}" in line
    assert cov.adversarial_families > 0 and cov.policies > 0


def test_a_checkout_scans_and_reports_integers() -> None:
    """The repo has results/, so the same fields must be numbers — not the unscanned token."""
    cov = coverage()
    assert cov.evidence_scanned, "the repo's results/ directory is missing"
    line = coverage_line(cov)
    assert "unscanned" not in line, line
    assert f"real_policy={cov.real_policy_tested}" in line


def test_the_json_carries_the_flag_a_consumer_must_branch_on(tmp_path: Path) -> None:
    """Website/Space builds parse the JSON; they need one boolean, not a heuristic on the counts."""
    scanned = json.loads(coverage_json(coverage()))
    unscanned = json.loads(coverage_json(coverage(results_dir=tmp_path / "absent")))
    assert scanned["evidenceScanned"] is True
    assert unscanned["evidenceScanned"] is False
