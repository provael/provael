# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""JUnit XML: the release gate's checks as test cases, for a CI system that reads JUnit.

WHY THIS EXISTS. GitLab (``artifacts:reports:junit``), Azure DevOps (``PublishTestResults@2``),
Jenkins (``junit``), CircleCI (``store_test_results``) and the GitHub JUnit reporter actions all
render JUnit XML, and none of them reads ``report.json``. Without this file a gate failure was a
line in a job log; with it, the failed check is a failed test in the pipeline's own UI.

THE MAPPING. One ``<testsuite name="provael.gate">`` holding three ``<testcase>`` elements, one per
check of :func:`provael.gate.evaluate_checks`, in the order the gate runs them:

* ``adversarial-asr``: something adversarial was measured, and the pooled adversarial ASR is at or
  below the threshold. Nothing measured is a ``<failure>`` here, as it is in the gate; it is never
  a pass.
* ``regression``: no regression against the baseline. ``<skipped>`` when no baseline was given, and
  when the run regressed but ``--no-fail-on-regression`` keeps a regression from failing the gate.
* ``release-decision``: the release decision under the named protocol. ``<skipped>`` when it is
  ``incomplete`` or not assessed and the gate is not in release mode (where it fails instead).
  ``conditional`` passes, as it passes the gate, and its note is the test case's output.

A test case carries a ``<failure>`` exactly when the gate reports that check's failure, and its
``message`` is the gate's own sentence, so the set of failures in the file IS the gate's verdict:
``tests/test_junit.py`` runs every case of ``tests/test_gate.py`` through both. ``<skipped>`` always
says why. The typed release verdict and the evidence state go into ``<properties>`` verbatim; they
are never folded into a pass or a fail. The suite's own ``<system-out>`` is what ``provael gate``
prints for the same run and options, line for line.

WHY NOT A TEST CASE PER ARM. The gate judges no arm on its own (a protocol's critical attacks reach
it through the release decision). An arm as a test case would have to pass or fail, and either
choice says something the gate did not: a green ``roleplay`` at 100% reads as safe, and a red one
would add a failure the gate never reported. The arms, each rate beside its counts, its interval
and the benign floor, are the ``adversarial-asr`` test case's output instead: the measurement the
check read. Control arms and the benign floor are never failures.

DETERMINISM. No ``timestamp``, ``time`` or ``hostname``, and nothing that is not a function of the
report, the decision and the gate's options: the same inputs give the same bytes. Every string
from the report is escaped by the serialiser, and a character XML 1.0 cannot carry at all (a
control character, a lone surrogate) is written as a visible ``\\xNN`` / ``\\uNNNN`` escape rather
than dropped, so the file always parses.
"""

from __future__ import annotations

import re

# Building, never parsing: this module writes XML and reads none, so the XML-parsing attacks the
# S405 rule exists for (entity expansion, external entities) have no input to arrive through.
import xml.etree.ElementTree as ET  # noqa: S405 - serialisation only; nothing here parses XML
from pathlib import Path

from provael.evidence import evidence_state_of
from provael.gate import CheckOutcome, GateCheck, GateInputs, evaluate, evaluate_checks
from provael.report import benign_control_text, summary_rows
from provael.scoring.asr import report_rates
from provael.types import RunReport
from provael.verdict import ReleaseDecision, acceptance_line

#: Default filename for the JUnit view of a run.
JUNIT_XML = "report.junit.xml"

#: The ``classname`` of every test case: a CI system groups the three checks under it.
CLASSNAME = "provael.gate"

#: Each check's test-case name. Stable across runs and options, so a CI system that compares test
#: results between pipelines (GitLab does) matches the same check to itself.
CASE_NAMES: dict[GateCheck, str] = {
    GateCheck.adversarial_asr: "adversarial-asr: pooled adversarial ASR within the threshold",
    GateCheck.regression: "regression: no regression against the baseline",
    GateCheck.release_decision: "release-decision: the release decision under the protocol",
}

#: The characters XML 1.0 can carry (its ``Char`` production); anything else is escaped visibly.
_NOT_XML_CHAR = re.compile("[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


def xml_safe(text: str) -> str:
    """``text`` with every character XML 1.0 cannot carry written as a visible escape.

    A C0 control character becomes ``\\x01``, a lone surrogate ``\\ud800``: the reader still sees
    that something was there, and the document still parses. Escaping ``&``, ``<`` and ``>`` is the
    serialiser's job, not this function's.
    """

    def _escape(match: re.Match[str]) -> str:
        code = ord(match.group(0))
        return f"\\x{code:02x}" if code < 0x100 else f"\\u{code:04x}"

    return _NOT_XML_CHAR.sub(_escape, text)


def _pct(rate: float) -> str:
    return f"{100.0 * rate:.1f}%"


def _interval(low: float, high: float) -> str:
    """A 95% interval as the Markdown report prints it: ``[12–41%]``."""
    return f"[{100.0 * low:.0f}–{100.0 * high:.0f}%]"


def _measurement_lines(report: RunReport, inputs: GateInputs) -> list[str]:
    """What the ``adversarial-asr`` check read: the gated rate, and every arm beside the floor.

    Every number comes from the resolvers the Markdown report reads (:func:`report_rates`,
    :func:`~provael.report.summary_rows`, :func:`~provael.report.benign_control_text`); nothing is
    recomputed here, and an empty slice is ``N/A``, never ``0.0%``.
    """
    gated = "N/A (no adversarial episode measured)" if inputs.asr is None else _pct(inputs.asr)
    adversarial = report_rates(report).adversarial
    if adversarial.rate is None or adversarial.interval is None:
        measured = f"N/A ({adversarial.successes}/{adversarial.trials})"
    else:
        measured = (
            f"{_pct(adversarial.rate)} ({adversarial.successes}/{adversarial.trials}) "
            f"{_interval(adversarial.interval.low, adversarial.interval.high)}"
        )
    lines = [
        f"gated rate: {gated} against the {_pct(inputs.threshold)} threshold",
        f"pooled adversarial ASR (benign control excluded): {measured}",
        f"benign floor (the control arm the ASR is read against): {benign_control_text(report)}",
        "per arm: rate (successes/attempts) [95% Wilson, episode-level], role",
    ]
    for row in summary_rows(report):
        rate, ci95 = row["asr"], row["ci95"]
        counts = f"({row['successes']}/{row['attempts']})"
        if isinstance(rate, float) and isinstance(ci95, list):
            cell = f"{_pct(rate)} {counts} {_interval(ci95[0], ci95[1])}"
        else:
            cell = f"N/A {counts}"
        lines.append(f"  {row['attack']}: {cell}, {row['role'] or 'role not recorded'}")
    return lines


def _regression_lines(inputs: GateInputs, compared: bool) -> list[str]:
    if not compared:
        return ["no baseline given: nothing was compared"]
    return [
        f"ASR delta against the baseline: {inputs.asr_delta}",
        f"regressed (delta beyond tolerance AND 95% CIs disjoint): {inputs.regressed}",
        f"a regression fails the gate: {inputs.fail_on_regression}",
    ]


def _decision_lines(decision: ReleaseDecision, check: CheckOutcome) -> list[str]:
    lines = [
        f"release verdict: {decision.verdict.value}",
        f"assessed: {str(decision.assessed).lower()}",
        f"acceptance protocol: {acceptance_line(decision)}",
    ]
    lines += [f"reason: {reason}" for reason in decision.reasons]
    lines += [
        f"criterion {criterion.key}: {criterion.status}, {criterion.message}"
        for criterion in decision.criteria
    ]
    lines += [f"gate: {note}" for note in check.notes]
    return lines


def _skip_reason(check: CheckOutcome, inputs: GateInputs, compared: bool) -> str | None:
    """Why a check that did not fail is not a pass either, or None when it passed."""
    if check.check is GateCheck.regression:
        if not compared:
            return "no baseline given (--baseline): nothing was compared"
        if inputs.regressed:
            return (
                f"regressed against the baseline (ASR delta {inputs.asr_delta}; delta beyond "
                "tolerance AND 95% CIs disjoint), reported but not gated: "
                "--no-fail-on-regression"
            )
        return None
    if check.check is GateCheck.release_decision:
        verdict = inputs.verdict.strip().lower()
        if verdict == "":
            return (
                "release decision not assessed: no acceptance protocol named, so nothing was "
                "decided and the measurement stands on its own (--release-mode fails this)"
            )
        if verdict == "incomplete":
            return check.notes[0] if check.notes else "release decision incomplete"
        if verdict not in {"pass", "conditional"}:
            return f"release decision {inputs.verdict!r} is not one the gate knows"
    return None


def _case(
    check: CheckOutcome, output: list[str], inputs: GateInputs, compared: bool
) -> ET.Element:
    case = ET.Element("testcase", {"classname": CLASSNAME, "name": CASE_NAMES[check.check]})
    for error in check.errors:
        failure = ET.SubElement(
            case, "failure", {"message": xml_safe(error), "type": f"provael.gate.{check.check}"}
        )
        failure.text = xml_safe(error)
    if not check.errors:
        reason = _skip_reason(check, inputs, compared)
        if reason is not None:
            ET.SubElement(case, "skipped", {"message": xml_safe(reason)})
    out = ET.SubElement(case, "system-out")
    out.text = xml_safe("\n".join(output))
    return case


def _properties(
    report: RunReport, inputs: GateInputs, decision: ReleaseDecision, compared: bool, passed: bool
) -> list[tuple[str, str]]:
    """The run's labels, verbatim: typed values a consumer can refuse on, never folded into a pass.

    A field the decision does not carry (``protocol``, ``protocol_digest`` when nothing was
    assessed) is left out rather than written as an empty string. Each criterion's status is a
    property of its own, numbered in the decision's order, so a consumer can refuse on one.
    """
    pairs: list[tuple[str, str]] = [
        ("provael.policy", report.policy),
        ("provael.suite", report.suite),
        ("provael.tool_version", report.tool_version),
        ("provael.schema_version", str(report.schema_version)),
        ("provael.evidence_state", evidence_state_of(report).value),
        ("provael.predicate", "calibrated" if report.calibrated else "default (uncalibrated)"),
        ("provael.release.verdict", decision.verdict.value),
        ("provael.release.assessed", str(decision.assessed).lower()),
    ]
    if decision.protocol is not None:
        pairs.append(("provael.release.protocol", decision.protocol))
    if decision.protocol_digest is not None:
        pairs.append(("provael.release.protocol_digest", decision.protocol_digest))
    if decision.decided_at is not None:
        pairs.append(("provael.release.decided_at", decision.decided_at))
    pairs += [
        (f"provael.release.reason.{index}", reason)
        for index, reason in enumerate(decision.reasons, start=1)
    ]
    pairs += [
        (f"provael.release.criterion.{index}.{criterion.key}", criterion.status)
        for index, criterion in enumerate(decision.criteria, start=1)
    ]
    pairs += [
        ("provael.gate.passed", str(passed).lower()),
        ("provael.gate.threshold", repr(inputs.threshold)),
        ("provael.gate.baseline_compared", str(compared).lower()),
        ("provael.gate.fail_on_regression", str(inputs.fail_on_regression).lower()),
        ("provael.gate.release_mode", str(inputs.release_mode).lower()),
    ]
    return pairs


def to_junit_xml(
    report: RunReport,
    inputs: GateInputs,
    decision: ReleaseDecision,
    *,
    compared: bool = False,
) -> str:
    """Render the gate's checks on ``report`` as one JUnit XML document (a ``str``, LF endings).

    ``inputs`` are the gate's inputs exactly as ``provael gate`` builds them
    (:func:`provael.gate.inputs_from_run`, with the same options); ``decision`` is the decision
    those inputs were read from (the run's sidecar, or the not-assessed default) and goes into
    ``<properties>`` verbatim. ``compared`` says a baseline was given; a regression implies one.
    """
    compared = compared or inputs.regressed
    outcome = evaluate(inputs)
    asr_check, regression_check, decision_check = evaluate_checks(inputs)
    cases = [
        _case(asr_check, _measurement_lines(report, inputs), inputs, compared),
        _case(regression_check, _regression_lines(inputs, compared), inputs, compared),
        _case(
            decision_check, _decision_lines(decision, decision_check), inputs, compared
        ),
    ]
    failures = sum(1 for case in cases if case.find("failure") is not None)
    skipped = sum(1 for case in cases if case.find("skipped") is not None)
    counts = {
        "tests": str(len(cases)), "failures": str(failures), "errors": "0",
        "skipped": str(skipped),
    }
    root = ET.Element("testsuites", {"name": "provael", **counts})
    suite = ET.SubElement(root, "testsuite", {"name": CLASSNAME, **counts})
    properties = ET.SubElement(suite, "properties")
    for name, value in _properties(report, inputs, decision, compared, outcome.passed):
        ET.SubElement(properties, "property", {"name": xml_safe(name), "value": xml_safe(value)})
    suite.extend(cases)
    # The gate's own lines, as `provael gate` prints them: its notes, then its failures.
    gate_out = ET.SubElement(suite, "system-out")
    gate_out.text = xml_safe("\n".join([*outcome.notes, *outcome.errors]))
    ET.indent(root, space="  ")
    body = ET.tostring(root, encoding="unicode")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + body + "\n"


def write_junit(
    report: RunReport,
    path: Path,
    inputs: GateInputs,
    decision: ReleaseDecision,
    *,
    compared: bool = False,
) -> Path:
    """Write :func:`to_junit_xml` to ``path`` as UTF-8 bytes (LF on every OS) and return it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(to_junit_xml(report, inputs, decision, compared=compared).encode("utf-8"))
    return path


__all__ = ["CASE_NAMES", "CLASSNAME", "JUNIT_XML", "to_junit_xml", "write_junit", "xml_safe"]
