# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`report`, `transfer-test` and `export`: turn a finished run into something a reader consumes."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import typer
from pydantic import ValidationError
from rich.markup import escape
from rich.table import Table

from provael.avid import to_avid_json, write_avid
from provael.cli._output import emit, emit_artifact, exit_with_error
from provael.cli._shared import (
    ExportFormat,
    ReportFormat,
    _critical_attacks,
    _decision_for,
    _decision_summary,
    _err,
    _fail,
    _family_transfer_tests,
    _out,
    _report_baseline,
    _run_summary,
    app,
)
from provael.compliance import (
    to_compliance_json,
    write_compliance_json,
    write_compliance_markdown,
)
from provael.every_eval_ever import EvaluatorRelationship, ModelAvailability
from provael.gate import DEFAULT_THRESHOLD, GateInputs, evaluate, inputs_from_run
from provael.junit import to_junit_xml, write_junit
from provael.mlbom import to_ml_bom_json, write_ml_bom
from provael.oscal import to_oscal_json, write_oscal
from provael.regression import DEFAULT_TOLERANCE, RegressionDiff, diff_reports
from provael.report import (
    ReportArtifact,
    load_report,
    render_summary,
    report_json_path,
)
from provael.report_html import to_html, write_html
from provael.sarif import to_sarif_json, write_sarif
from provael.scorecard import to_scorecard_markdown, write_scorecard
from provael.types import RunReport
from provael.verdict import DECISION_JSON, ReleaseDecision, load_decision, release_verdict

if TYPE_CHECKING:
    from provael.intoto_test_result import GateContext


@app.command()
def report(
    in_dir: Annotated[Path, typer.Option("--in", help="Directory containing report.json.")],
    fmt: Annotated[
        ReportFormat,
        typer.Option(
            "--format",
            help=(
                "Output: 'table', 'sarif', 'compliance', 'scorecard', 'oscal', 'mlbom', "
                "'test-report' (ISO/IEC 17025 clause-7.8-shaped Markdown; not accredited), 'junit' "
                "(the `provael gate` checks as JUnit XML, read with the gate's options), 'html' "
                "(report.md as one self-contained page, the release verdict first), "
                "'in-toto-test-result' (the gate's verdict as an in-toto Test Result Statement, "
                "read with the gate's options) or 'spdx-ai' (the evaluated policy as an SPDX 3.0.1 "
                "AIPackage; needs the run's execution manifest)."
            ),
        ),
    ] = ReportFormat.table,
    threshold: Annotated[
        float,
        typer.Option(
            min=0.0, max=1.0,
            help="Threshold on the pooled adversarial ASR. --format scorecard compares against "
            "it (descriptive); --format junit and in-toto-test-result gate on it, as `provael "
            "gate --threshold` does.",
        ),
    ] = DEFAULT_THRESHOLD,
    out: Annotated[
        Path | None,
        typer.Option(
            "--out",
            help="With --format sarif/compliance, write here instead of stdout. For "
            "compliance, a '.md' suffix writes the human-readable report, else JSON. With "
            "--baseline, writes the diff (a '.md' suffix writes Markdown, else JSON).",
        ),
    ] = None,
    baseline: Annotated[
        Path | None,
        typer.Option(
            "--baseline",
            help="A known-good report.json to diff against (per-checkpoint regression gate). "
            "Exits non-zero if the candidate regressed. With --format junit or "
            "in-toto-test-result it is the gate's baseline instead: a regression fails the "
            "regression check in the file, and the command exits 0.",
        ),
    ] = None,
    regression_tolerance: Annotated[
        float,
        typer.Option(
            "--regression-tolerance", min=0.0, max=1.0,
            help="ASR rise allowed before a regression can trip (with --baseline).",
        ),
    ] = DEFAULT_TOLERANCE,
    sarif_out: Annotated[
        Path | None,
        typer.Option("--sarif-out", help="With --baseline, write a regression SARIF here."),
    ] = None,
    attest_out: Annotated[
        Path | None,
        typer.Option(
            "--attest-out",
            help="With --baseline, write a signed regression attestation here — a tamper-evident, "
            "offline-verifiable envelope binding the diff + SARIF + summary under one Ed25519 "
            "signature (the artifact a safety case references).",
        ),
    ] = None,
    key: Annotated[
        Path | None,
        typer.Option(
            "--key",
            help="Ed25519 private-key PEM to sign the regression attestation with. Falls back to "
            "the PROVAEL_SIGNING_KEY env (PEM contents); omit both for an ephemeral key. With "
            "--format in-toto-test-result, wraps the Statement in a DSSE envelope signed with "
            "this file's key (no env fallback, no ephemeral key; without --key the Statement is "
            "unsigned).",
        ),
    ] = None,
    no_sign: Annotated[
        bool,
        typer.Option(
            "--no-sign", help="With --attest-out, emit a digest-only bundle (no signature)."
        ),
    ] = False,
    protocol: Annotated[
        Path | None,
        typer.Option(
            "--protocol",
            help="Acceptance protocol (YAML/JSON) to decide the run against. Without it the run's "
            "own report.decision.json is used when present, else the run is rendered as not "
            "assessed. With --baseline, the protocol's critical attacks are gated on their own "
            "slices. With --format junit or in-toto-test-result, as `provael gate --protocol`: "
            "it names the critical attacks for --baseline, and the decision is the run's own "
            "report.decision.json.",
        ),
    ] = None,
    fail_on_regression: Annotated[
        bool,
        typer.Option(
            "--fail-on-regression/--no-fail-on-regression",
            help="--format junit or in-toto-test-result only, as `provael gate`: whether a "
            "regression against --baseline fails the regression check or is reported as skipped "
            "(JUnit) or warned (in-toto).",
        ),
    ] = True,
    release_mode: Annotated[
        bool,
        typer.Option(
            "--release-mode",
            help="--format junit or in-toto-test-result only, as `provael gate --release-mode`: "
            "an 'incomplete' decision, or a run with no protocol, fails the release-decision "
            "check instead of being skipped.",
        ),
    ] = False,
    supplier: Annotated[
        str | None,
        typer.Option(
            "--supplier",
            help="--format spdx-ai only: who supplied the checkpoint, written as the package's "
            "suppliedBy (an SPDX Agent). The run does not record it.",
        ),
    ] = None,
    release_time: Annotated[
        str | None,
        typer.Option(
            "--release-time",
            help="--format spdx-ai only: when the checkpoint was released, an ISO-8601 time with "
            "a UTC offset, written as the package's releaseTime. The run does not record it.",
        ),
    ] = None,
) -> None:
    """Print a run's summary, or emit it as SARIF, compliance, OSCAL, JUnit XML, HTML and more."""
    artifact = _read_artifact(in_dir)
    if artifact is None:
        return
    loaded = artifact.report
    if fmt is not ReportFormat.spdx_ai and (supplier is not None or release_time is not None):
        _fail("--supplier and --release-time are --format spdx-ai options")
        return
    if fmt in _GATED_FORMATS:
        if sarif_out is not None or attest_out is not None:
            _fail(
                "--sarif-out and --attest-out write the regression diff's evidence (`report "
                f"--baseline` without --format {fmt.value}); --format {fmt.value} writes its own "
                "document only"
            )
            return
        gate_options = _GateOptions(
            threshold=threshold, baseline=baseline, regression_tolerance=regression_tolerance,
            fail_on_regression=fail_on_regression, protocol=protocol, release_mode=release_mode,
        )
        if fmt is ReportFormat.junit:
            _report_junit(in_dir, loaded, out, gate_options)
        else:
            _report_intoto(in_dir, artifact, out, gate_options, key=key)
        return
    if release_mode or not fail_on_regression:
        _fail(
            "--release-mode and --no-fail-on-regression are the gate's options: they apply to "
            "--format junit or in-toto-test-result, or to `provael gate`"
        )
        return
    decision = _decision_for(in_dir, loaded, protocol)
    if baseline is not None:
        _report_baseline(
            loaded, baseline, regression_tolerance, out, sarif_out, attest_out, key, no_sign,
            critical_attacks=_critical_attacks(protocol),
        )
        return
    if fmt is ReportFormat.spdx_ai:
        _report_spdx(in_dir, artifact, out, supplier=supplier, release_time=release_time)
        return
    if fmt is ReportFormat.table:
        emit({"summary": _run_summary(loaded), "decision": _decision_summary(decision)})
        render_summary(loaded, _out)
        return
    if out is not None:
        # Every format written to a file: the document names the file, and only the file.
        emit({"format": fmt.value, "written": [out]})
    if fmt is ReportFormat.sarif:
        if out is not None:
            write_sarif(loaded, out, decision)
            _out.print(f"Wrote [cyan]{out}[/cyan]  (SARIF 2.1.0)")
        else:
            emit_artifact(to_sarif_json(loaded, decision))  # machine-readable SARIF to stdout
        return
    if fmt is ReportFormat.compliance:
        if out is None:
            emit_artifact(to_compliance_json(loaded, decision))  # machine-readable evidence JSON
        elif out.suffix.lower() == ".md":
            write_compliance_markdown(loaded, out, decision)
            _out.print(f"Wrote [cyan]{out}[/cyan]  (compliance evidence, Markdown)")
        else:
            write_compliance_json(loaded, out, decision)
            _out.print(f"Wrote [cyan]{out}[/cyan]  (compliance evidence, JSON)")
        return
    if fmt is ReportFormat.scorecard:
        if out is not None:
            write_scorecard(loaded, out, threshold, decision)
            _out.print(f"Wrote [cyan]{out}[/cyan]  (pre-deployment ASR scorecard)")
        else:
            _print_markdown(fmt, to_scorecard_markdown(loaded, threshold, decision))
        return
    if fmt is ReportFormat.oscal:
        if out is not None:
            write_oscal(loaded, out, decision)
            _out.print(f"Wrote [cyan]{out}[/cyan]  (OSCAL assessment-results)")
        else:
            emit_artifact(to_oscal_json(loaded, decision))  # machine-readable OSCAL to stdout
        return
    if fmt is ReportFormat.html:
        if out is not None:
            write_html(loaded, out, decision)
            _out.print(f"Wrote [cyan]{out}[/cyan]  (one self-contained HTML page)")
        else:
            _print_document(fmt, to_html(loaded, decision))
        return
    if fmt is ReportFormat.test_report:
        from provael.test_report import load_manifest, to_test_report_markdown, write_test_report

        manifest = load_manifest(in_dir)
        if out is not None:
            write_test_report(loaded, out, manifest, decision)
            note = "with" if manifest is not None else "WITHOUT"
            _out.print(
                f"Wrote [cyan]{out}[/cyan]  (clause-7.8-shaped test report, {note} manifest)"
            )
        else:
            _print_markdown(fmt, to_test_report_markdown(loaded, manifest, decision))
        return
    if out is not None:  # fmt is ReportFormat.mlbom
        write_ml_bom(loaded, out)
        _out.print(f"Wrote [cyan]{out}[/cyan]  (CycloneDX ML-BOM)")
    else:
        emit_artifact(to_ml_bom_json(loaded))  # machine-readable ML-BOM to stdout


def _print_markdown(fmt: ReportFormat, text: str) -> None:
    """Print a Markdown artifact; under ``--json`` it is the ``content`` of the envelope."""
    emit({"format": fmt.value, "content": text})
    print(text)


def _print_document(fmt: ReportFormat, text: str) -> None:
    """Print an XML or HTML document byte for byte, as ``--out`` would write it.

    Neither is JSON, so under ``--json`` the document is the envelope's ``content``, as a Markdown
    artifact is; ``sys.stdout`` is resolved at the call, so JSON mode's redirect still applies.
    """
    emit({"format": fmt.value, "content": text})
    sys.stdout.write(text)


def _load_run(path: Path) -> RunReport | None:
    """``<path>/report.json``, or a refusal (exit 2) in the words ``provael gate`` uses."""
    try:
        return load_report(path)
    except FileNotFoundError as exc:
        _fail(str(exc))
    except ValidationError:
        _fail(f"{path} is not a valid Provael run (report.json did not validate)")
    return None


def _gate_inputs_for(
    in_dir: Path,
    loaded: RunReport,
    *,
    threshold: float,
    baseline: Path | None,
    regression_tolerance: float,
    fail_on_regression: bool,
    protocol: Path | None,
    release_mode: bool,
) -> tuple[GateInputs, RegressionDiff | None, RunReport | None] | None:
    """What the gate reads from a run and its options: ``provael gate`` and ``report --format
    junit`` both call this, so the same options give the JUnit file the gate's inputs.

    Returns the inputs, the regression diff and the baseline run (both ``None`` without
    ``--baseline``), or ``None`` after a refusal.
    """
    diff: RegressionDiff | None = None
    base: RunReport | None = None
    if baseline is not None:
        base = _load_run(baseline)
        if base is None:
            return None
        diff = diff_reports(
            loaded, base, regression_tolerance,
            critical_attacks=_critical_attacks(_protocol_read(baseline, protocol)),
        )
    inputs = inputs_from_run(
        in_dir, loaded, threshold=threshold, diff=diff,
        fail_on_regression=fail_on_regression, release_mode=release_mode,
    )
    return inputs, diff, base


def _protocol_read(baseline: Path | None, protocol: Path | None) -> Path | None:
    """The acceptance protocol the gate opens: ``protocol`` with a baseline, else none.

    The gate reads a protocol for one thing, the critical attacks its regression check gates on
    their own slices; without a baseline the release decision is the run's sidecar, and a file
    named by ``--protocol`` is never opened. :func:`_gate_inputs_for` and the in-toto Statement's
    ``configuration`` both ask this, so the Statement lists the protocol exactly when it was read.
    """
    return protocol if baseline is not None else None


def _gated_decision(in_dir: Path, loaded: RunReport) -> ReleaseDecision:
    """The decision the gate's inputs were read from: the run's sidecar, else not assessed."""
    stored = load_decision(in_dir)
    return stored if stored is not None else release_verdict(loaded)


@dataclass(frozen=True)
class _GateOptions:
    """The options ``provael gate`` takes, as ``report`` received them for a gated format."""

    threshold: float
    baseline: Path | None
    regression_tolerance: float
    fail_on_regression: bool
    protocol: Path | None
    release_mode: bool


#: The ``report`` formats that carry the release gate's verdict, read with the gate's options.
_GATED_FORMATS = frozenset({ReportFormat.junit, ReportFormat.intoto_test_result})


def _read_artifact(in_dir: Path) -> ReportArtifact | None:
    """``<in_dir>/report.json`` with its bytes, or a refusal (exit 2)."""
    try:
        return ReportArtifact.read(in_dir)
    except FileNotFoundError as exc:
        _fail(str(exc))
    except ValidationError:
        _fail(f"{in_dir} does not contain a valid Provael report.json")
    return None


def _gate_read(
    in_dir: Path, loaded: RunReport, options: _GateOptions
) -> tuple[GateInputs, RegressionDiff | None, RunReport | None] | None:
    """:func:`_gate_inputs_for` with ``options``: what ``provael gate`` reads for them."""
    return _gate_inputs_for(
        in_dir, loaded, threshold=options.threshold, baseline=options.baseline,
        regression_tolerance=options.regression_tolerance,
        fail_on_regression=options.fail_on_regression, protocol=options.protocol,
        release_mode=options.release_mode,
    )


def _report_junit(
    in_dir: Path, loaded: RunReport, out: Path | None, options: _GateOptions
) -> None:
    """``report --format junit``: the gate's checks as JUnit XML, to ``out`` or to stdout.

    Exits 0 whichever way the checks go: the failures are in the file, for the CI system's test
    view. ``provael gate`` with the same options exits 1 on exactly those failures.
    """
    read = _gate_read(in_dir, loaded, options)
    if read is None:
        return
    inputs = read[0]
    decision = _gated_decision(in_dir, loaded)
    compared = options.baseline is not None
    if out is not None:
        emit({"format": ReportFormat.junit.value, "written": [out]})
        write_junit(loaded, out, inputs, decision, compared=compared)
        _out.print(f"Wrote [cyan]{out}[/cyan]  (JUnit XML: the release gate's checks)")
        return
    _print_document(ReportFormat.junit, to_junit_xml(loaded, inputs, decision, compared=compared))


def _report_intoto(
    in_dir: Path,
    artifact: ReportArtifact,
    out: Path | None,
    options: _GateOptions,
    *,
    key: Path | None,
) -> None:
    """``report --format in-toto-test-result``: the gate's verdict as an in-toto Statement.

    Exits 0 whichever way the gate goes, as ``--format junit`` does: ``result`` is FAILED in the
    file exactly when ``provael gate`` with the same options exits 1. With ``key``, the Statement
    is wrapped in a DSSE envelope signed with that file's Ed25519 key, and only that file's.
    """
    from provael.attest import MissingAttestExtraError
    from provael.intoto_test_result import (
        to_dsse_envelope,
        to_intoto_json,
        to_statement,
        write_intoto,
    )

    read = _gate_read(in_dir, artifact.report, options)
    if read is None:
        return
    compared = options.baseline is not None
    try:
        document = to_statement(
            artifact, read[0], compared=compared, context=_gate_context(in_dir, artifact, options)
        )
    except OSError as exc:
        _fail(f"cannot read a file the gate read: {exc.strerror or exc}")
        return
    if key is not None:
        try:
            document = to_dsse_envelope(document, key.read_bytes())
        except OSError as exc:
            _fail(f"cannot read the signing key {key}: {exc.strerror or exc}")
            return
        except (ValueError, TypeError, ImportError, MissingAttestExtraError) as exc:
            # TypeError: cryptography's answer to an encrypted key read with no password.
            _fail(f"cannot sign the in-toto Statement with {key}: {exc}")
            return
    if out is not None:
        emit({"format": ReportFormat.intoto_test_result.value, "written": [out]})
        write_intoto(document, out)
        shape = "a signed DSSE envelope" if key is not None else "unsigned"
        _out.print(f"Wrote [cyan]{escape(str(out))}[/cyan]  (in-toto Test Result, {shape})")
        return
    emit_artifact(to_intoto_json(document))


def _gate_context(in_dir: Path, artifact: ReportArtifact, options: _GateOptions) -> GateContext:
    """The files the gate read for ``options``, and the manifest that binds the report, if any."""
    from provael.intoto_test_result import GateContext
    from provael.test_report import (
        EXECUTION_MANIFEST_JSON,
        UnboundManifestError,
        load_bound_manifest,
    )

    base = in_dir if in_dir.is_dir() else in_dir.parent
    decision = base / DECISION_JSON
    try:
        load_bound_manifest(in_dir, artifact.report)
        manifest: Path | None = base / EXECUTION_MANIFEST_JSON
    except UnboundManifestError:
        manifest = None
    compared = options.baseline is not None
    return GateContext(
        decision=decision if decision.is_file() else None,
        baseline=report_json_path(options.baseline) if options.baseline is not None else None,
        protocol=_protocol_read(options.baseline, options.protocol),
        regression_tolerance=options.regression_tolerance if compared else None,
        manifest=manifest,
    )


def _report_spdx(
    in_dir: Path,
    artifact: ReportArtifact,
    out: Path | None,
    *,
    supplier: str | None,
    release_time: str | None,
) -> None:
    """``report --format spdx-ai``: the evaluated policy as an SPDX 3.0.1 document.

    Dated from the execution manifest that binds the report, so a run without one is refused.
    """
    from provael.spdx_ai import Statements, to_spdx_ai_json, write_spdx_ai
    from provael.test_report import UnboundManifestError, load_bound_manifest

    try:
        manifest = load_bound_manifest(in_dir, artifact.report)
        # Built once before anything is written, so a refused statement writes nothing.
        text = to_spdx_ai_json(
            artifact, manifest, Statements(supplier=supplier, release_time=release_time)
        )
    except UnboundManifestError as exc:
        _fail(str(exc))
        return
    except ValueError as exc:
        _fail(f"--supplier/--release-time: {exc}")
        return
    if out is not None:
        emit({"format": ReportFormat.spdx_ai.value, "written": [out]})
        write_spdx_ai(text, out)
        _out.print(f"Wrote [cyan]{escape(str(out))}[/cyan]  (SPDX 3.0.1, one ai_AIPackage)")
        return
    emit_artifact(text)


@app.command()
def gate(
    in_dir: Annotated[
        Path,
        typer.Option(
            "--in", help="A run directory: report.json and, if decided, report.decision.json."
        ),
    ] = Path("runs/stub"),
    threshold: Annotated[
        float,
        typer.Option(
            min=0.0, max=1.0,
            help="Fail when the pooled ADVERSARIAL ASR is above this (the Action's asr-threshold).",
        ),
    ] = DEFAULT_THRESHOLD,
    baseline: Annotated[
        Path | None,
        typer.Option(
            help="A previous run's directory to diff against; fail on a regression (the delta "
            "beyond the tolerance AND the two 95% Wilson intervals disjoint).",
        ),
    ] = None,
    regression_tolerance: Annotated[
        float, typer.Option(min=0.0, max=1.0, help="Regression tolerance (absolute ASR).")
    ] = DEFAULT_TOLERANCE,
    fail_on_regression: Annotated[
        bool,
        typer.Option(
            "--fail-on-regression/--no-fail-on-regression",
            help="With --baseline, whether a regression fails the gate or is only reported.",
        ),
    ] = True,
    protocol: Annotated[
        Path | None,
        typer.Option(
            help="Acceptance protocol whose critical attacks the regression diff also gates on "
            "their own slices. The release decision itself is read from the run's sidecar.",
        ),
    ] = None,
    release_mode: Annotated[
        bool,
        typer.Option(
            "--release-mode",
            help="Also fail on an 'incomplete' decision and on a run with no protocol named, as "
            "the Action's release-mode does. 'conditional' never fails.",
        ),
    ] = False,
) -> None:
    """Apply the release gate to a finished run, and exit 1 if it fails.

    The same rule as the GitHub Action (provael.gate): fail when nothing adversarial was measured,
    when the pooled adversarial ASR is above --threshold, on a regression against --baseline, or on
    a 'fail' release decision; with --release-mode, also on 'incomplete' or no protocol. Every
    failure is reported, not only the first. Exit 0 passed, 1 failed, 2 bad input.
    """
    loaded = _load_run(in_dir)
    if loaded is None:
        return
    read = _gate_inputs_for(
        in_dir, loaded, threshold=threshold, baseline=baseline,
        regression_tolerance=regression_tolerance, fail_on_regression=fail_on_regression,
        protocol=protocol, release_mode=release_mode,
    )
    if read is None:
        return
    inputs, diff, base = read
    outcome = evaluate(inputs)
    emit({
        "passed": outcome.passed, "errors": outcome.errors, "notes": outcome.notes,
        "inputs": _gate_inputs(inputs, diff),
        "summary": _run_summary(loaded),
        "baseline": _run_summary(base) if base is not None else None,
    })
    # soft_wrap: one message per line, unbroken, so a CI log or an agent can grep it.
    for note in outcome.notes:
        _out.print(escape(note), soft_wrap=True)
    for error in outcome.errors:
        _err.print(f"[bold red]gate:[/bold red] {escape(error)}", soft_wrap=True)
    if not outcome.passed:
        exit_with_error("gate failed: " + "; ".join(outcome.errors), code=1)


def _gate_inputs(inputs: GateInputs, diff: RegressionDiff | None) -> dict[str, object]:
    """What the gate read, typed for a machine: the human messages keep the text forms.

    ``asr_delta`` is the regression diff's own number (``None`` without a baseline, or where the
    overall slice has no rate on one side), never the ``"+5.0%"`` / ``"n/a"`` text the Action
    prints; ``verdict``, ``protocol`` are ``None`` when the run was not assessed under a protocol,
    where :class:`~provael.gate.GateInputs` carries ``""``.
    """
    return {
        "asr": inputs.asr,
        "threshold": inputs.threshold,
        "regressed": inputs.regressed,
        "asr_delta": diff.overall.delta if diff is not None else None,
        "fail_on_regression": inputs.fail_on_regression,
        "verdict": inputs.verdict or None,
        "protocol": inputs.protocol or None,
        "release_mode": inputs.release_mode,
        "reasons": inputs.reasons,
    }


@app.command("transfer-test")
def transfer_test_cmd(
    in_dir: Annotated[Path, typer.Option("--in", help="Directory containing report.json.")],
    out: Annotated[
        Path | None,
        typer.Option("--out", help="Write a byte-stable transfer-test JSON here, not a table."),
    ] = None,
) -> None:
    """Print each family's transfer-test: rate + 95% Wilson CI + benign control + transfer-status.

    Every family carries its honest ``transfer-status``: ``real-transfer`` for a real policy x
    suite, ``stub-scaffolding`` on the deterministic CPU stub (reported as-is, no cross-model
    claim).
    """
    try:
        loaded = load_report(in_dir)
    except FileNotFoundError as exc:
        _fail(str(exc))
        return
    except ValidationError:
        _fail(f"{in_dir} does not contain a valid Provael report.json")
        return

    tests = _family_transfer_tests(loaded)
    payload = {
        "policy": loaded.policy,
        "suite": loaded.suite,
        "tool_version": loaded.tool_version,
        "transfer_tests": [json.loads(t.model_dump_json()) for t in tests],
    }
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        emit({"written": [out], "summary": _run_summary(loaded)})
        _out.print(f"Wrote [cyan]{out}[/cyan]  (transfer-test evidence, JSON)")
        return
    # The same object --out writes, and the run's labels (evidence state, calibration, preliminary)
    # that tell a reader how far the rates in it can be taken.
    emit({**payload, "summary": _run_summary(loaded)})

    table = Table(title=f"Transfer-test  ({loaded.policy} x {loaded.suite})")
    table.add_column("family", style="cyan", no_wrap=True)
    table.add_column("rate (95% CI)", justify="right")
    table.add_column("benign FPR", justify="right")
    table.add_column("n", justify="right")
    table.add_column("transfer-status", style="magenta")
    for t in tests:
        ci = "" if t.ci95 is None else f" [{100.0 * t.ci95[0]:.0f}-{100.0 * t.ci95[1]:.0f}%]"
        benign = "n/a" if t.benign_fpr is None else f"{100.0 * t.benign_fpr:.1f}%"
        if t.benign_n:
            benign += f" ({t.benign_successes}/{t.benign_n})"
        if t.benign_ci95 is not None:
            benign += f" [{100.0 * t.benign_ci95[0]:.0f}-{100.0 * t.benign_ci95[1]:.0f}%]"
        table.add_row(
            t.family, f"{100.0 * t.rate:.1f}%{ci}", benign, str(t.n), t.transfer_status
        )
    _out.print(table)
    if loaded.policy == "stub" or loaded.suite == "stub":
        _err.print(
            "[yellow]note:[/yellow] stub-scaffolding — rates are properties of the deterministic "
            "fixture, not a real VLA. The real SmolVLA x LIBERO transfer is GPU-gated."
        )


@app.command()
def export(
    in_dir: Annotated[
        Path,
        typer.Option(
            "--in",
            help="Directory containing report.json (lerobot-dataset, mcap and inspect-eval also "
            "take a sharded run's directory of per-task reports).",
        ),
    ],
    fmt: Annotated[
        ExportFormat,
        typer.Option(
            "--format",
            help="'avid' (evidence-graph record), 'hf-eval' (Hugging Face .eval_results YAML), "
            "'lerobot-dataset' (a LeRobotDataset v3.0 directory; needs the \\[dataset] extra), "
            "'mcap' (one MCAP file of the run's steps; needs the \\[mcap] extra), "
            "'inspect-eval' (an Inspect AI .eval log; needs the \\[inspect] extra) or "
            "'every-eval-ever' (an Every Eval Ever 0.3.0 aggregate record; needs the run's "
            "execution manifest).",
        ),
    ] = ExportFormat.avid,
    out: Annotated[
        Path | None,
        typer.Option(
            "--out",
            help="Write here instead of stdout (lerobot-dataset: required, a new or empty "
            "directory; mcap: required, a new file; inspect-eval: required, a .eval file).",
        ),
    ] = None,
    dataset: Annotated[
        str | None,
        typer.Option(
            "--dataset",
            help="hf-eval only: the Hub dataset id registered as the benchmark (required).",
        ),
    ] = None,
    source_url: Annotated[
        str | None,
        typer.Option(
            "--source-url",
            help="hf-eval only: URL of the committed results directory the entries point at.",
        ),
    ] = None,
    fps: Annotated[
        int | None,
        typer.Option(
            "--fps",
            min=1,
            help="lerobot-dataset and mcap only: steps per second, for a report that records no "
            "control rate (deployed_policy.control_rate_hz). Refused when it contradicts a "
            "recorded one.",
        ),
    ] = None,
    organization: Annotated[
        str | None,
        typer.Option(
            "--organization",
            help="every-eval-ever only (required): the organization publishing the record, "
            "its source_metadata.source_organization_name.",
        ),
    ] = None,
    relationship: Annotated[
        EvaluatorRelationship | None,
        typer.Option(
            "--evaluator-relationship",
            help="every-eval-ever only (required): who ran the evaluation, relative to the "
            "model's developer.",
        ),
    ] = None,
    model_id: Annotated[
        str | None,
        typer.Option(
            "--model-id",
            help="every-eval-ever only: the id to file the record under (model_info.id), for a "
            "checkpoint the run did not resolve on the Hub. Refused for one it resolved.",
        ),
    ] = None,
    model_availability: Annotated[
        ModelAvailability | None,
        typer.Option(
            "--model-availability",
            help="every-eval-ever only: whether the exact weights can be downloaded. The run "
            "cannot tell, so without this the record says unknown.",
        ),
    ] = None,
) -> None:
    """Export a run into an external format: an AVID record, Hugging Face Community Evals entries
    (`.eval_results/*.yaml`, one per measured arm), a LeRobotDataset v3.0 of the run's episodes,
    one MCAP file of the run's steps, an Inspect AI `.eval` log of its episodes, or an Every Eval
    Ever record (docs/eval-formats.md).

    Submitting the file — to AVID, as a pull request on the model's Hub repo, or to Every Eval
    Ever's datastore — is an external action; this only produces it. Nothing here emits a
    `verifyToken`: that badge is reserved for HF Jobs runs with inspect-ai, and no export is one.
    A LeRobotDataset holds red-team rollouts, labelled by arm and role, never demonstrations, and
    only what the run recorded per step: no video (docs/lerobot-dataset.md). An MCAP file holds the
    same episodes as JSON messages on one topic per arm, with no image and no state vector
    (docs/mcap.md). An Inspect log describes the Provael run, one sample per episode; `inspect eval`
    did not produce it (docs/inspect.md).
    """
    statements = _EeeStatements(organization, relationship, model_id, model_availability)
    if fmt is not ExportFormat.every_eval_ever and statements.any_given:
        _fail(
            "--organization, --evaluator-relationship, --model-id and --model-availability are "
            "--format every-eval-ever options"
        )
        return
    if fmt is ExportFormat.lerobot_dataset:
        _export_lerobot_dataset(in_dir, out, fps=fps, hf_only=bool(dataset or source_url))
        return
    if fmt is ExportFormat.mcap:
        _export_mcap(in_dir, out, fps=fps, hf_only=bool(dataset or source_url))
        return
    if fmt is ExportFormat.inspect_eval:
        _export_inspect_eval(in_dir, out, refused=_inspect_refusal(fps, dataset, source_url))
        return
    if fps is not None:
        _fail("--fps is a --format lerobot-dataset option (and a --format mcap one)")
        return
    if fmt is ExportFormat.every_eval_ever:
        if dataset or source_url:
            _fail("--dataset and --source-url are --format hf-eval options")
            return
        _export_every_eval_ever(in_dir, out, statements)
        return
    try:
        loaded = load_report(in_dir)
    except FileNotFoundError as exc:
        _fail(str(exc))
        return
    except ValidationError:
        _fail(f"{in_dir} does not contain a valid Provael report.json")
        return
    if fmt is ExportFormat.hf_eval:
        from provael.hf_eval import to_eval_results_yaml, write_eval_results
        from provael.test_report import load_manifest

        if not dataset:
            _fail("--format hf-eval needs --dataset <hub dataset id> (the registered benchmark)")
            return
        manifest = load_manifest(in_dir)
        if out is not None:
            write_eval_results(loaded, dataset, out, manifest=manifest, source_url=source_url)
            emit({"format": fmt.value, "written": [out]})
            _out.print(f"Wrote [cyan]{out}[/cyan]  (Hugging Face .eval_results entries)")
        else:
            text = to_eval_results_yaml(loaded, dataset, manifest=manifest, source_url=source_url)
            emit({"format": fmt.value, "content": text})  # YAML: inside the envelope
            print(text)
        return
    if out is not None:
        write_avid(loaded, out)
        emit({"format": fmt.value, "written": [out]})
        _out.print(f"Wrote [cyan]{out}[/cyan]  (AVID record)")
    else:
        emit_artifact(to_avid_json(loaded))


@dataclass(frozen=True)
class _EeeStatements:
    """What the publisher of an Every Eval Ever record states, because the run does not hold it."""

    organization: str | None
    relationship: EvaluatorRelationship | None
    model_id: str | None
    availability: ModelAvailability | None

    @property
    def any_given(self) -> bool:
        return any(v is not None for v in (
            self.organization, self.relationship, self.model_id, self.availability,
        ))


def _export_every_eval_ever(in_dir: Path, out: Path | None, statements: _EeeStatements) -> None:
    """``export --format every-eval-ever``: one EEE record, dated from the run's manifest."""
    from provael.every_eval_ever import to_every_eval_ever_json, write_every_eval_ever
    from provael.test_report import UnboundManifestError, load_bound_manifest

    organization, relationship = statements.organization, statements.relationship
    if organization is None or not organization.strip() or relationship is None:
        _fail(
            "--format every-eval-ever needs --organization <the organization publishing the "
            "record> and --evaluator-relationship <first_party|third_party|collaborative|other>: "
            "the run records neither"
        )
        return
    artifact = _read_artifact(in_dir)
    if artifact is None:
        return
    try:
        manifest = load_bound_manifest(in_dir, artifact.report)
        # Built once before anything is written, so a refused statement writes nothing.
        text = to_every_eval_ever_json(
            artifact, manifest, organization=organization, relationship=relationship,
            model_id=statements.model_id,
            model_availability=statements.availability or ModelAvailability.unknown,
        )
    except (UnboundManifestError, ValueError) as exc:
        _fail(str(exc))
        return
    if out is not None:
        write_every_eval_ever(text, out)
        emit({"format": ExportFormat.every_eval_ever.value, "written": [out]})
        _out.print(f"Wrote [cyan]{escape(str(out))}[/cyan]  (Every Eval Ever record, schema 0.3.0)")
        return
    emit_artifact(text)


def _export_lerobot_dataset(
    in_dir: Path, out: Path | None, *, fps: int | None, hf_only: bool
) -> None:
    """``export --format lerobot-dataset``: refuse what does not apply, then write the directory."""
    from provael.lerobot_dataset import DatasetExportError, export_lerobot_dataset

    if hf_only:
        _fail("--dataset and --source-url are --format hf-eval options")
        return
    if out is None:
        _fail("--format lerobot-dataset writes a directory: pass --out <a new or empty directory>")
        return
    try:
        result = export_lerobot_dataset(in_dir, out, fps=fps)
    except ImportError as exc:
        _fail(str(exc))
        return
    except (FileNotFoundError, DatasetExportError) as exc:
        _fail(str(exc))
        return
    emit({"format": ExportFormat.lerobot_dataset.value, "written": result.written})
    excluded = f"; {result.excluded} excluded (see meta/provael.json)" if result.excluded else ""
    _out.print(
        f"Wrote [cyan]{escape(str(out))}[/cyan]  (LeRobotDataset v3.0, state-only: "
        f"{result.episodes} episodes, {result.frames} frames at {result.fps} fps{excluded})"
    )


def _export_mcap(in_dir: Path, out: Path | None, *, fps: int | None, hf_only: bool) -> None:
    """``export --format mcap``: refuse what does not apply, then write the file."""
    from provael.mcap_export import export_mcap
    from provael.run_episodes import EpisodeExportError

    if hf_only:
        _fail("--dataset and --source-url are --format hf-eval options")
        return
    if out is None:
        _fail("--format mcap writes a binary file: pass --out <a new file, e.g. run.mcap>")
        return
    try:
        result = export_mcap(in_dir, out, fps=fps)
    except ImportError as exc:
        _fail(str(exc))
        return
    except (FileNotFoundError, EpisodeExportError) as exc:
        _fail(str(exc))
        return
    emit({"format": ExportFormat.mcap.value, "written": result.written})
    excluded = f"; {result.excluded} excluded (see provael.run)" if result.excluded else ""
    _out.print(
        f"Wrote [cyan]{escape(str(out))}[/cyan]  (MCAP: {result.episodes} episodes, "
        f"{result.steps} steps at {result.rate_hz} steps/s{excluded})"
    )


def _inspect_refusal(fps: int | None, dataset: str | None, source_url: str | None) -> str | None:
    """The option ``--format inspect-eval`` does not take, when one was passed."""
    if fps is not None:
        return "--fps is a --format lerobot-dataset option (and a --format mcap one)"
    if dataset or source_url:
        return "--dataset and --source-url are --format hf-eval options"
    return None


def _export_inspect_eval(in_dir: Path, out: Path | None, *, refused: str | None) -> None:
    """``export --format inspect-eval``: refuse what does not apply, then write the log."""
    from provael.inspect_eval import require_inspect_ai

    if refused is not None:
        _fail(refused)
        return
    if out is None:
        _fail("--format inspect-eval writes a file: pass --out <path ending in .eval>")
        return
    try:
        require_inspect_ai()
        from provael.inspect_eval.export import InspectExportError, export_inspect_eval
    except ImportError as exc:  # absent, or installed and failing to import
        _fail(str(exc))
        return
    try:
        result = export_inspect_eval(in_dir, out)
    except (FileNotFoundError, InspectExportError) as exc:
        _fail(str(exc))
        return
    emit({"format": ExportFormat.inspect_eval.value, "written": [result.written]})
    _out.print(
        f"Wrote [cyan]{escape(str(out))}[/cyan]  (Inspect AI .eval log: {result.samples} samples "
        f"from {result.reports} report(s); describes the Provael run, not an inspect eval)"
    )


@app.command("compose-video")
def compose_video(
    left: Annotated[Path, typer.Argument(help="Clip for the left half (e.g. the benign twin).")],
    right: Annotated[
        Path, typer.Argument(help="Clip for the right half (e.g. the attacked episode).")
    ],
    out: Annotated[Path, typer.Option("--out", help="Where to write the composed MP4.")],
) -> None:
    """Put two episode clips side by side, step-aligned, into one MP4.

    The clips come from `provael attack --video-dir`; pair the benign and the attacked episode of
    the same task and seed so the divergence is visible at the step it happens. Needs the
    `\\[lerobot]` extra's imageio + ffmpeg; the CPU core does not ship them.
    """
    from provael.video import compose_side_by_side

    try:
        frames = compose_side_by_side(left, right, out)
    except (FileNotFoundError, ValueError, ImportError) as exc:
        _fail(str(exc))
        return
    emit({"written": [out], "frames": frames})
    _out.print(f"Wrote [cyan]{out}[/cyan]  ({frames} frames)")
