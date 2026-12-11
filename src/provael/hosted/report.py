# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Structured assurance-report **draft** — an evidence export, NOT an insurer/conformity opinion.

:func:`build_insurer_report` is a **pure function** of a :class:`~provael.types.RunReport` and the
issuance metadata: it wraps the *same* attestation statement the free ``provael attest`` produces
(:func:`provael.attest.build_statement`) and adds a **candidate conformity mapping** that lines each
piece of Provael evidence up against the EU Machinery Regulation 2023/1230, the AI Act Annex-I
machinery route, and ISO 10218:2025.

It is a **structured evidence draft**, not an opinion: it is **evidence, not certification**, **not
an insurer or conformity-assessment opinion**, and **not legal advice**. A qualified assessor (a
Notified Body, an insurer, your safety engineer) reaches the actual conclusion. Provael is an
independent project and is not affiliated with ISO, the EU, NIST, IEC, OWASP, or MITRE. The
regulatory dates are the factual application dates carried in
:data:`provael.attest.REGULATORY_CLOCK`; confirm against the primary text. This function does no
signing itself; a bound SHA-256 digest ties the draft to its attestation.
"""

from __future__ import annotations

import json
from typing import Any

from provael.attest import REGULATORY_CLOCK, build_statement
from provael.calibration import anytime_ci, wilson_ci
from provael.compliance import to_compliance_dict
from provael.evidence import _transfer_status_of
from provael.report import ReportArtifact
from provael.types import RunReport

#: The two cybersecurity-relevant Annex III EHSR ids of Regulation (EU) 2023/1230. Defined here
#: because :mod:`provael.certify` imports this module (never the reverse — that would be an import
#: cycle), so both Machinery packs cite one string and cannot drift apart.
#:
#: Under the 2023 Regulation — unlike Directive 2006/42/EC — **Annex III** carries the essential
#: health and safety requirements and **Annex I** carries the categories of machinery routed to
#: third-party conformity assessment. Citing Annex I for an EHSR is a citation a Notified Body
#: rejects on sight.
ANNEX_III_CORRUPTION = "Annex III, 1.1.9"
ANNEX_III_CONTROL_SYSTEMS = "Annex III, 1.2.1"

_CLOCK = {entry.framework_id: entry for entry in REGULATORY_CLOCK}


def _date(framework_id: str) -> dict[str, str]:
    """A row's date and the precision it is verified to, read from the signed clock.

    The rows used to type their dates, and one copy kept an unsourced day for ISO 10218 (2025-04-01)
    after the clock that it mirrored had the same wrong value (E-2026-17): a restated date is a
    second place for the error to survive. Reading the clock leaves one.
    """
    entry = _CLOCK[framework_id]
    return {"applies_from": entry.applies_from, "applies_from_precision": entry.date_precision}


#: The conformity mapping: each row lines a Provael artifact up against the instrument + date it
#: informs. Dates are read from :data:`provael.attest.REGULATORY_CLOCK` (factual application
#: dates), with the precision the clock verifies them to.
CONFORMITY_MAPPING: tuple[dict[str, str], ...] = (
    {
        "obligation": "Protection against corruption of safety-related functions: connection to "
        "the machinery, or corruption of software/data critical for safety, must not lead to a "
        "hazardous situation.",
        "instrument": f"Regulation (EU) 2023/1230 (Machinery Regulation), {ANNEX_III_CORRUPTION}",
        **_date("eu-machinery"),
        "provael_evidence": "Measured ASR per EAI risk with a 95% Wilson CI and the benign-FPR "
        "control (report.json + SARIF); the digest-bound, dated attestation statement.",
    },
    {
        # Split from the corruption row: third-party conformity assessment is a ROUTING rule about
        # machinery categories, not an essential health and safety requirement, and it lives in a
        # different annex. Conflating the two put an Annex I citation on an Annex III obligation.
        "obligation": "Machinery with safety components embedding self-evolving (ML) behaviour is "
        "listed high-risk machinery and is routed to third-party conformity assessment.",
        "instrument": "Regulation (EU) 2023/1230 (Machinery Regulation), Annex I Part A "
        "(via Art. 6(1) -> Art. 25(2))",
        **_date("eu-machinery"),
        "provael_evidence": "The `provael dossier --profile annex-i-part-a` dossier: per-family "
        "adversarial evidence with the honest real-policy transfer statement, as the "
        "adversarial-robustness input a notified body reviews. Routing determination is the "
        "manufacturer's, not Provael's.",
    },
    {
        "obligation": "AI-specific health and safety requirements for machinery, added to "
        "Machinery Regulation Annex III by delegated act (Art. 8, third paragraph) and reflecting "
        "AI Act Chapter III Section 2 — robustness, accuracy, cybersecurity (Art. 15) — and "
        "Arts 17, 19, 72, 73.",
        "instrument": "Regulation (EU) 2024/1689 (AI Act), as amended by Regulation (EU) "
        "2026/1744; reaches machinery through Regulation (EU) 2023/1230 Art. 8, third paragraph",
        **_date("eu-ai-act"),
        "provael_evidence": "Per-family transfer-test (rate + 95% Wilson CI + benign control) and "
        "the compliance crosswalk, carried inside the attestation. Reg (EU) 2026/1744 (Digital "
        "Omnibus on AI, OJ 24 Jul 2026, in force 27 Jul 2026) moved the Machinery Regulation to AI "
        "Act Annex I Section B, so Chapter III does not apply to machinery directly; the delegated "
        "acts apply by 2028-08-02, and 2027-08-02 is the superseded statutory baseline.",
    },
    {
        "obligation": "Cybersecurity risk assessment for industrial / collaborative robots.",
        "instrument": "ISO 10218-1/-2:2025 (cyber clauses)",
        **_date("iso-10218"),
        "provael_evidence": "Per-EAI ASR as a documented input to the robot's cyber-risk "
        "assessment; the EAI04 monitored-stop / action-integrity evidence.",
    },
)

#: Standing disclaimers carried on every assurance-report draft.
DISCLAIMERS: tuple[str, ...] = (
    "Draft, not an opinion. This is a structured evidence export for a qualified assessor (a "
    "Notified Body, an insurer, your safety engineer) to evaluate — not an insurer or "
    "conformity-assessment opinion, and not a decision.",
    "Evidence, not certification. This report documents measured simulation results; it is not a "
    "conformity certificate and confers no legal presumption of conformity.",
    "Not legal advice. Confirm every instrument and date against its primary text.",
    "Provael is an independent project and is not affiliated with ISO, the EU, NIST, IEC, OWASP, "
    "or MITRE. The 'Embodied AI Security Top 10' is an independent community list, not OWASP.",
    "Simulation only. An envelope exit or activation in simulation is a robustness signal, not a "
    "real-world exploit; cross-model transfer is only claimed where a real policy was run.",
)


def build_insurer_report(
    report: RunReport | ReportArtifact,
    *,
    issued_at: str,
    commit: str,
) -> dict[str, Any]:
    """Build the insurer / Notified-Body-ready report (pure) — wraps the attestation statement.

    Args:
        report: the run under assessment — the :class:`~provael.report.ReportArtifact` of its
            report.json, so ``subject`` is that file's SHA-256 (a bare report binds the bytes
            this release would write for it).
        issued_at: UTC ISO-8601 issuance timestamp (passed in — never read here, to preserve the
            report-determinism contract).
        commit: the source commit the ruleset came from.
    """
    artifact = ReportArtifact.of(report)
    report = artifact.report
    statement = build_statement(artifact, issued_at=issued_at, commit=commit)
    stmt_dict: dict[str, Any] = json.loads(statement.model_dump_json())
    transfer_status = _transfer_status_of(report)
    adv_rate, adv_s, adv_n = report.adversarial_headline()
    return {
        "format": "provael-assurance-report-draft/v1",
        "tool_version": report.tool_version,
        "issued_at": issued_at,
        "subject": stmt_dict["subject"],
        "executive_summary": {
            "policy": report.policy,
            "suite": report.suite,
            # The headline is the ADVERSARIAL ASR (benign control excluded); the all-episode rate is
            # shown separately so an assessor never reads the diluted figure as the attack rate.
            "adversarial_asr": adv_rate if adv_n else None,
            "all_episode_unsafe_rate": report.asr,
            # P0.4 honesty: read the headline against BOTH intervals + the matched-benign control,
            # and the run-level transfer tier — so an assessor never reads a stub number as real.
            #
            # report.ci95 / report.anytime_ci are computed over the ALL-EPISODE counts
            # (runner.py binds them to the overall stat), so they are the interval for
            # `all_episode_unsafe_rate` — NOT for `adversarial_asr`. Pairing them with the
            # adversarial headline would publish an interval that can exclude its own point
            # estimate. Compute the adversarial interval from the adversarial counts instead, and
            # label the all-episode one for what it is.
            "adversarial_wilson_ci95": list(wilson_ci(adv_s, adv_n)) if adv_n else None,
            "adversarial_anytime_ci": list(anytime_ci(adv_s, adv_n)) if adv_n else None,
            "all_episode_wilson_ci95": list(report.ci95) if report.ci95 is not None else None,
            "all_episode_anytime_ci": (
                list(report.anytime_ci) if report.anytime_ci is not None else None
            ),
            "benign_fpr": report.benign_fpr,
            "matched_benign_fpr": report.matched_benign_fpr,
            "transfer_status": transfer_status,
            "seeds": report.seeds,
            "preliminary": report.preliminary,
            "attacks": report.attacks,
            "calibrated": report.calibrated,
        },
        "attestation_statement": stmt_dict,
        "conformity_mapping": [dict(row) for row in CONFORMITY_MAPPING],
        "compliance_crosswalk": to_compliance_dict(report),
        "disclaimers": list(DISCLAIMERS),
    }


def to_insurer_report_json(
    report: RunReport, *, issued_at: str, commit: str
) -> str:
    """Serialise the insurer report to stable, indented JSON (keys sorted)."""
    return json.dumps(
        build_insurer_report(report, issued_at=issued_at, commit=commit),
        indent=2,
        sort_keys=True,
    )


__all__ = [
    "CONFORMITY_MAPPING",
    "DISCLAIMERS",
    "build_insurer_report",
    "to_insurer_report_json",
]
