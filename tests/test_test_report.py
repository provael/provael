# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The clause-7.8-shaped test report: every field present, honest blanks, no wall clock."""

from __future__ import annotations

import json
from pathlib import Path

from provael.config import RunConfig
from provael.execution import ExecutionManifest
from provael.report import to_json
from provael.runner import run
from provael.test_report import (
    BLANK,
    EXECUTION_MANIFEST_JSON,
    load_manifest,
    to_test_report_markdown,
    write_test_report,
)
from provael.types import RunReport
from provael.verdict import AcceptanceProtocol, ReleaseRequirements, release_verdict

_SECTIONS = [
    "## 1. Identification (7.8.2.1 a–e, j)",
    "## 2. Item under test (7.8.2.1 g, h)",
    "## 3. Method (7.8.2.1 f, k)",
    "## 4. Dates and location of the activity (7.8.2.1 c, i)",
    "## 5. Conditions (7.8.3.1 a)",
    "## 6. Results (7.8.2.1 m)",
    "## 7. Measurement uncertainty (7.8.3.1 c)",
    "## 8. Deviations, additions and exclusions (7.8.2.1 n)",
    "## 9. Statement of conformity (7.8.3.1 b)",
    "## 10. Scope of the results (7.8.2.1 l)",
    "## 11. External providers (7.8.2.1 p)",
    "## 12. Evidence state and verdict (7.8.3.1 e)",
    "## 13. Authorisation (7.8.2.1 o)",
    "## Annex A — clause map",
]


def _report() -> RunReport:
    return run(RunConfig(policy="stub", suite="stub", attacks=["none", "instruction", "control"], episodes=3, seed=0))


def test_every_clause_section_is_present_and_the_blanks_are_conspicuous() -> None:
    text = to_test_report_markdown(_report())
    for section in _SECTIONS:
        assert section in text, section
    assert "not an accredited laboratory" in text
    assert "No statement of conformity" in text
    assert "Decision rule" not in text  # nothing was decided, so no rule is claimed
    assert text.count(BLANK) >= 5  # issuer, reviewer, customer, date of issue, authorisation x2
    assert "not recorded (no execution manifest)" in text


def test_roles_are_named_and_a_control_never_reads_as_an_attack() -> None:
    text = to_test_report_markdown(_report())
    assert "| `none` | benign-control | benign baseline — the floor |" in text
    assert "harmless-variation | control — enters neither the ASR nor the floor |" in text
    assert "adversarial-treatment | adversarial treatment |" in text


def test_it_is_deterministic_and_carries_no_wall_clock() -> None:
    import datetime as dt

    report = _report()
    a, b = to_test_report_markdown(report), to_test_report_markdown(report)
    assert a == b
    # No wall-clock value enters: the date of issue is the signatory's, and the only dates in the
    # document are the manifest's (absent here) and the clause map's verification dates.
    assert dt.date.today().isoformat() not in a
    assert "**Date of issue:** " + BLANK in a


def test_the_manifest_fills_provenance_and_the_deviations(tmp_path: Path) -> None:
    report = _report()
    manifest = ExecutionManifest(
        run_id="run-1", protocol_version="provael-redteam/v1", package_version=report.tool_version,
        report_schema_version=report.schema_version, policy="stub", suite="stub", seeds=1,
        horizon=report.horizon, attacks=list(report.attacks), evidence_state="fixture",
        release_verdict="not-releasable", report_digest="deadbeef", started_at="2026-09-14T10:00:00Z",
        ended_at="2026-09-14T10:05:00Z", hardware="arm64; cpu=8; gpu=unknown", operator="an operator",
        deviations=["two episodes replayed from a ledger"], skipped_checks=["verify-checkpoint"],
    )
    text = to_test_report_markdown(report, manifest)
    assert "run `run-1`" in text and "`deadbeef`" in text
    assert "`2026-09-14T10:00:00Z`" in text and "arm64; cpu=8; gpu=unknown" in text
    assert "an operator — *not an accredited laboratory*" in text
    assert "- two episodes replayed from a ledger" in text
    assert "`verify-checkpoint`" in text
    assert "**Reviewed by:** " + BLANK in text  # the field the manifest left empty stays blank
    # and the CLI-side loader finds it beside report.json
    out_dir = tmp_path / "run"
    out_dir.mkdir()
    (out_dir / "report.json").write_text(to_json(report), encoding="utf-8")
    assert load_manifest(out_dir) is None
    (out_dir / EXECUTION_MANIFEST_JSON).write_text(
        json.dumps(manifest.model_dump(mode="json")), encoding="utf-8"
    )
    loaded = load_manifest(out_dir)
    assert loaded is not None and loaded.run_id == "run-1"
    written = write_test_report(report, out_dir / "test-report.md", loaded)
    assert written.read_text(encoding="utf-8") == text


def test_section_7_states_the_asr_s_own_interval_and_labels_the_pooled_one() -> None:
    """The ASR's anytime interval is over the adversarial episodes; the pooled one says it pools.

    Until 25 December 2026 section 7 printed ``report.anytime_ci`` as "the headline". That field is
    computed over every scored episode, the benign arm and the controls included, so on the
    calibrated control run it read [28.3%, 47.0%] beside a 28/50 ASR whose own interval is
    [34.6%, 75.9%]. The same went for the per-seed spread printed as "the ASR".
    """
    from provael.calibration import anytime_ci
    from provael.scoring.asr import adversarial_results, asr_std

    report = _report()
    _rate, adv_s, adv_n = report.adversarial_headline()
    assert adv_n and report.anytime_ci is not None
    alo, ahi = anytime_ci(adv_s, adv_n)
    # Guard the guard: on a fixture where the two coincide this test would prove nothing.
    assert (alo, ahi) != tuple(report.anytime_ci)
    text = to_test_report_markdown(report)
    section = text.split("## 7. ", 1)[1].split("\n## ", 1)[0]

    assert "on the headline" not in section
    pct = lambda x: f"{100.0 * x:.1f}%"  # noqa: E731
    assert f"- Anytime-valid interval on the ASR ({adv_s}/{adv_n}): [{pct(alo)}, {pct(ahi)}]." in section
    spread = asr_std(adversarial_results(report.results))
    assert f"adversarial episodes only): {spread:.3f}." in section
    lo, hi = report.anytime_ci
    pooled_line = next(line for line in section.splitlines() if "all arms pooled" in line)
    assert f"[{pct(lo)}, {pct(hi)}]" in pooled_line
    assert f"per-seed spread {report.asr_std:.3f}" in pooled_line
    assert "are not the ASR" in pooled_line


def test_the_calibrated_pack_prints_roleplay_s_own_anytime_interval() -> None:
    """The committed sample reads the 28/50 arm's interval, not the six-arm pool's."""
    pack = Path(__file__).resolve().parents[1] / "examples" / "delivery-pack"
    text = (pack / "smolvla-libero-object-calibrated-2026-12-08" / "test-report.md").read_text(
        encoding="utf-8"
    )
    assert "- Anytime-valid interval on the ASR (28/50): [34.6%, 75.9%]." in text
    assert "anytime-valid interval [28.3%, 47.0%]" in text
    assert "on the headline" not in text


def test_a_decided_report_prints_its_decision_rule_and_what_it_risks() -> None:
    """Section 9 disclaims conformity with a law or standard; section 12 says how the limit works."""
    report = _report()
    protocol = AcceptanceProtocol(
        name="customer", requirements=ReleaseRequirements(max_adversarial_asr=0.5)
    )
    text = to_test_report_markdown(report, None, release_verdict(report, protocol))
    conformity = text.split("## 9. ")[1].split("## 10. ")[0]
    verdict = text.split("## 12. ")[1].split("## 13. ")[0]
    assert "any law, regulation or published standard" in conformity
    assert "Section 12 gives it" in conformity
    assert "compared with the measured rate, not with its interval" in verdict
    assert "can still pass by chance" in verdict
