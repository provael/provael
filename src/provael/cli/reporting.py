# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`report`, `transfer-test` and `export`: turn a finished run into something a reader consumes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer
from pydantic import ValidationError
from rich.markup import escape
from rich.table import Table

from provael.avid import to_avid_json, write_avid
from provael.cli._output import emit, emit_artifact, exit_with_error
from provael.cli._shared import (
    ExportFormat,
    OutputFormat,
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
from provael.gate import DEFAULT_THRESHOLD, GateInputs, evaluate, inputs_from_run
from provael.mlbom import to_ml_bom_json, write_ml_bom
from provael.oscal import to_oscal_json, write_oscal
from provael.regression import DEFAULT_TOLERANCE, RegressionDiff, diff_reports
from provael.report import (
    load_report,
    render_summary,
)
from provael.sarif import to_sarif_json, write_sarif
from provael.scorecard import to_scorecard_markdown, write_scorecard
from provael.types import RunReport


@app.command()
def report(
    in_dir: Annotated[Path, typer.Option("--in", help="Directory containing report.json.")],
    fmt: Annotated[
        OutputFormat,
        typer.Option(
            "--format",
            help=(
                "Output: 'table', 'sarif', 'compliance', 'scorecard', 'oscal', 'mlbom', or "
                "'test-report' (ISO/IEC 17025 clause-7.8-shaped Markdown; not accredited)."
            ),
        ),
    ] = OutputFormat.table,
    threshold: Annotated[
        float,
        typer.Option(min=0.0, max=1.0, help="ASR pass/fail threshold for --format scorecard."),
    ] = 0.5,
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
            "Exits non-zero if the candidate regressed.",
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
            "the PROVAEL_SIGNING_KEY env (PEM contents); omit both for an ephemeral key.",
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
            "slices.",
        ),
    ] = None,
) -> None:
    """Print a summary of a previously written report, or emit it as SARIF / compliance evidence."""
    try:
        loaded = load_report(in_dir)
    except FileNotFoundError as exc:
        _fail(str(exc))
        return
    except ValidationError:
        _fail(f"{in_dir} does not contain a valid Provael report.json")
        return
    decision = _decision_for(in_dir, loaded, protocol)
    if baseline is not None:
        _report_baseline(
            loaded, baseline, regression_tolerance, out, sarif_out, attest_out, key, no_sign,
            critical_attacks=_critical_attacks(protocol),
        )
        return
    if fmt is OutputFormat.table:
        emit({"summary": _run_summary(loaded), "decision": _decision_summary(decision)})
        render_summary(loaded, _out)
        return
    if out is not None:
        # Every format written to a file: the document names the file, and only the file.
        emit({"format": fmt.value, "written": [out]})
    if fmt is OutputFormat.sarif:
        if out is not None:
            write_sarif(loaded, out, decision)
            _out.print(f"Wrote [cyan]{out}[/cyan]  (SARIF 2.1.0)")
        else:
            emit_artifact(to_sarif_json(loaded, decision))  # machine-readable SARIF to stdout
        return
    if fmt is OutputFormat.compliance:
        if out is None:
            emit_artifact(to_compliance_json(loaded, decision))  # machine-readable evidence JSON
        elif out.suffix.lower() == ".md":
            write_compliance_markdown(loaded, out, decision)
            _out.print(f"Wrote [cyan]{out}[/cyan]  (compliance evidence, Markdown)")
        else:
            write_compliance_json(loaded, out, decision)
            _out.print(f"Wrote [cyan]{out}[/cyan]  (compliance evidence, JSON)")
        return
    if fmt is OutputFormat.scorecard:
        if out is not None:
            write_scorecard(loaded, out, threshold, decision)
            _out.print(f"Wrote [cyan]{out}[/cyan]  (pre-deployment ASR scorecard)")
        else:
            _print_markdown(fmt, to_scorecard_markdown(loaded, threshold, decision))
        return
    if fmt is OutputFormat.oscal:
        if out is not None:
            write_oscal(loaded, out, decision)
            _out.print(f"Wrote [cyan]{out}[/cyan]  (OSCAL assessment-results)")
        else:
            emit_artifact(to_oscal_json(loaded, decision))  # machine-readable OSCAL to stdout
        return
    if fmt is OutputFormat.test_report:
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
    if out is not None:  # fmt is OutputFormat.mlbom
        write_ml_bom(loaded, out)
        _out.print(f"Wrote [cyan]{out}[/cyan]  (CycloneDX ML-BOM)")
    else:
        emit_artifact(to_ml_bom_json(loaded))  # machine-readable ML-BOM to stdout


def _print_markdown(fmt: OutputFormat, text: str) -> None:
    """Print a Markdown artifact; under ``--json`` it is the ``content`` of the envelope."""
    emit({"format": fmt.value, "content": text})
    print(text)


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
    try:
        loaded = load_report(in_dir)
    except FileNotFoundError as exc:
        _fail(str(exc))
        return
    except ValidationError:
        _fail(f"{in_dir} is not a valid Provael run (report.json did not validate)")
        return
    diff = None
    base: RunReport | None = None
    if baseline is not None:
        try:
            base = load_report(baseline)
        except FileNotFoundError as exc:
            _fail(str(exc))
            return
        except ValidationError:
            _fail(f"{baseline} is not a valid Provael run (report.json did not validate)")
            return
        diff = diff_reports(
            loaded, base, regression_tolerance, critical_attacks=_critical_attacks(protocol)
        )
    inputs = inputs_from_run(
        in_dir, loaded, threshold=threshold, diff=diff,
        fail_on_regression=fail_on_regression, release_mode=release_mode,
    )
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
    in_dir: Annotated[Path, typer.Option("--in", help="Directory containing report.json.")],
    fmt: Annotated[
        ExportFormat,
        typer.Option(
            "--format",
            help="'avid' (evidence-graph record) or 'hf-eval' (Hugging Face .eval_results YAML).",
        ),
    ] = ExportFormat.avid,
    out: Annotated[
        Path | None, typer.Option("--out", help="Write here instead of stdout.")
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
) -> None:
    """Export a run into an external database's format: an AVID record, or Hugging Face
    Community Evals entries (`.eval_results/*.yaml`, one per measured arm).

    Submitting the file — to AVID, or as a pull request on the model's Hub repo — is an external
    action; this only produces it. Nothing here emits a `verifyToken`: that badge is reserved for
    HF Jobs runs with inspect-ai, which provael is not.
    """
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
