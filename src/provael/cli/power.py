# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The `power-trace` command: record one trial's servo-bus power trace from the SO-101 bench."""

from __future__ import annotations

import math
import signal
import threading
from pathlib import Path
from typing import Annotated

import typer
from rich.markup import escape

from provael.cli._output import emit, exit_with_error
from provael.cli._shared import _err, _fail, _out, app
from provael.power_trace import (
    DEFAULT_BAUD,
    POWER_TRACE_FORMAT,
    HardwareExtraMissingError,
    Ina226Calibration,
    LineSource,
    PowerTrace,
    SagCheck,
    TraceSummary,
    open_serial,
    problems,
    record_trace,
    sag_check,
    summarize,
    write_trace,
)


@app.command("power-trace")
def power_trace_cmd(
    port: Annotated[
        str,
        typer.Option("--port", help="Serial device the Pico enumerates as (/dev/ttyACM0 on Linux, "
                     "/dev/tty.usbmodem... on macOS, COM3 on Windows)."),
    ],
    out: Annotated[
        Path,
        typer.Option("--out", help=f"Trace file to write ({POWER_TRACE_FORMAT} JSON). Refused if "
                     "it exists: a trial's trace is never overwritten."),
    ],
    trial: Annotated[
        str,
        typer.Option("--trial", help="The trial this trace belongs to, as the bench log names it."),
    ],
    seconds: Annotated[
        float,
        typer.Option("--seconds", help="How long to record. Ctrl-C stops sooner, and the trace "
                     "records that it was interrupted."),
    ],
    shunt_ohm: Annotated[
        float,
        typer.Option("--shunt-ohm", help="Shunt resistance in ohms: SHUNT_OHM in ina226_pico.py."),
    ],
    max_current_a: Annotated[
        float,
        typer.Option("--max-current-a", help="Maximum expected current in amperes: MAX_CURRENT_A "
                     "in ina226_pico.py."),
    ],
    brownout_v: Annotated[
        float | None,
        typer.Option("--brownout-v", help="Apply the pre-registered sag rule at this bus voltage: "
                     "report whether any sample fell below it. No default: the protocol fixes the "
                     "threshold before the first trial."),
    ] = None,
    baud: Annotated[
        int, typer.Option("--baud", help="Baud rate (USB serial on the Pico ignores it).")
    ] = DEFAULT_BAUD,
) -> None:
    """Record one trial's servo-bus voltage and current from an INA226 on a Raspberry Pi Pico.

    Reads the lines examples/so101-bench/ina226_pico.py prints and writes one trace file: every
    sample's raw registers with the host time it arrived, the rate actually achieved, dropped and
    malformed lines counted (never repaired), and the calibration constants, under a sha256 of its
    own content. It records; it moves nothing. Needs pyserial, from the \\[hardware] extra.

    Never run against a device yet. Check it against a multimeter first:
    docs/studies/so101-power-trace.md.

    Exits 1 when the trace was written but cannot be used: no samples, device calibration
    constants that differ from these, or none reported at all.
    """
    try:
        calibration = Ina226Calibration(shunt_ohm, max_current_a)
    except ValueError as exc:
        _fail(str(exc))
        return
    if not (math.isfinite(seconds) and seconds > 0):
        _fail(f"--seconds must be positive and finite, got {seconds}")
    if brownout_v is not None and not brownout_v > 0:
        _fail(f"--brownout-v must be a positive voltage, got {brownout_v}")
    if out.exists():
        _fail(f"{out} exists, and a trial's trace is never overwritten. Choose a new --out.")
    try:
        out.parent.mkdir(parents=True, exist_ok=True)  # before recording, not after
    except OSError as exc:
        _fail(f"cannot create {out.parent}: {exc}")
    try:
        source = open_serial(port, baud=baud)
    except HardwareExtraMissingError as exc:
        _fail(str(exc))
        return
    except (OSError, ValueError) as exc:
        _fail(f"could not open {port}: {exc}")
        return
    _err.print(
        f"[dim]recording {escape(trial)} from {escape(port)} for up to {seconds:g} s; "
        "Ctrl-C stops sooner[/dim]"
    )
    trace = _record(source, trial=trial, port=port, calibration=calibration, seconds=seconds)
    try:
        digest = write_trace(trace, out)
    except FileExistsError:
        _fail(f"{out} appeared while recording, and a trial's trace is never overwritten")
        return
    summary = summarize(trace)
    sag = sag_check(trace, brownout_v=brownout_v) if brownout_v is not None else None
    emit({"out": out, "sha256": digest, "summary": summary, "sag": sag})
    _render(out, digest, trace, summary, sag)
    issues = problems(trace)
    if issues:
        for issue in issues:
            _err.print(f"[red]x[/red] {escape(issue)}")
        exit_with_error(
            "the trace was written and cannot be used as recorded: " + "; ".join(issues), code=1
        )


def _record(
    source: LineSource, *, trial: str, port: str, calibration: Ina226Calibration, seconds: float
) -> PowerTrace:
    """Record with Ctrl-C turned into a stop at the next line boundary, then close the port."""
    stop = threading.Event()
    previous = signal.signal(signal.SIGINT, lambda _signum, _frame: stop.set())
    try:
        return record_trace(
            source, trial=trial, port=port, calibration=calibration, seconds=seconds,
            should_stop=stop.is_set,
        )
    finally:
        signal.signal(signal.SIGINT, previous)
        source.close()


def _render(
    out: Path, digest: str, trace: PowerTrace, summary: TraceSummary, sag: SagCheck | None
) -> None:
    def num(value: float | None, unit: str) -> str:
        return "n/a" if value is None else f"{value:.3f} {unit}"

    rate = "n/a" if summary.achieved_rate_hz is None else f"{summary.achieved_rate_hz:.1f} Hz"
    _out.print(f"[green]wrote[/green] {escape(str(out))}  sha256 {digest}")
    _out.print(
        f"  {summary.samples} samples at {rate} ({trace.stopped_by}); "
        f"{summary.dropped_samples} dropped, {summary.counter_resets} counter resets, "
        f"{summary.malformed_lines} malformed, {summary.read_timeouts} empty reads"
    )
    _out.print(
        f"  bus {num(summary.bus_v_min, 'V')} min / {num(summary.bus_v_mean, 'V')} mean / "
        f"{num(summary.bus_v_max, 'V')} max; current {num(summary.current_a_mean, 'A')} mean, "
        f"{num(summary.current_a_max, 'A')} max; {summary.shunt_saturated_samples} at shunt "
        "full scale"
    )
    if sag is not None:
        verdict = {True: "[red]SAG[/red]", False: "no sag", None: "unmeasured (no samples)"}
        _out.print(
            f"  below {sag.brownout_v:g} V: {verdict[sag.sag_observed]} "
            f"({sag.samples_below} samples; {sag.dropped_samples} dropped samples unseen)"
        )
