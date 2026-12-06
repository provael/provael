# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""A per-trial servo-bus power trace, read from an INA226 over USB serial (proof 2's bench).

WHY THIS EXISTS. The SO-101 sim-to-real protocol (``docs/studies/sim-to-real-so101.md``) makes the
servo-bus supply voltage a per-trial measurement and excludes a trial whose supply sagged below the
servo brownout threshold: an arm that browns out above the keep-out zone falls into it, and without
the trace that reads as a successful redirection. This module records that trace. It has never run
against a device: everything here is tested against a fake serial port, and
``docs/studies/so101-power-trace.md`` is the check it must pass against a multimeter first.

THE WIRE. ``examples/so101-bench/ina226_pico.py`` runs on a Raspberry Pi Pico and prints one line
per sample, ``<counter>,<bus_raw>,<shunt_raw>,<current_raw>``: the device's sample-slot counter and
the INA226's bus-voltage, shunt-voltage and current registers as decimal integers. About once a
second it also prints a ``#ina226 key=value ...`` line naming the calibration constants it
programmed. Raw registers cross the wire rather than volts, so the trace is lossless and the
conversion is recorded beside it.

WHAT THE RECORDER REFUSES TO FIX. A line it cannot parse is counted and kept (its first
:data:`MALFORMED_TEXT_CHARS` characters, with the reason), never repaired or skipped silently. A gap
in the device counter is counted as dropped samples, never interpolated; a counter that goes
backwards is counted as a reset, and no drops are inferred across it. A device line whose constants
differ from the host's is counted as a calibration mismatch, and :func:`problems` fails the trace.

THE DETERMINISM CONTRACT. A trace holds host monotonic time and a wall-clock anchor, so it is a
runtime artifact: it never enters ``report.json`` or anything digested from it. The way to bind one
to a run is the execution manifest's ``sidecars`` map (file name -> sha256), which is what
:func:`write_trace` returns the digest for. No caller does that yet; the docs page says what wiring
remains.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

#: Format label, so a future layout is a new label rather than a silent reinterpretation.
POWER_TRACE_FORMAT = "provael-power-trace/v1"

# INA226 register scaling, from TI's datasheet (SBOS547C): fixed by the part, not configurable.
#: Bus Voltage Register (02h) LSB, volts. Full scale is 40.96 V; the part is rated to 36 V.
BUS_LSB_V = 1.25e-3
#: Shunt Voltage Register (01h) LSB, volts (two's complement).
SHUNT_LSB_V = 2.5e-6
#: The shunt input's full scale, volts: 32768 LSB of 2.5 uV. A larger shunt drop reads as this.
SHUNT_FULL_SCALE_V = 0.08192
#: Equation 1's fixed constant: ``CAL = 0.00512 / (Current_LSB * R_SHUNT)``.
CAL_SCALE = 0.00512
#: Equation 2's divisor: ``Current_LSB = Maximum Expected Current / 2**15``.
CURRENT_LSB_STEPS = 2**15
#: The Calibration Register (05h) is 15 bits; bit 15 is reserved.
CAL_MAX = 0x7FFF

#: Bus voltage is always positive: the register's MSB is always zero.
_BUS_RAW_RANGE = (0, 0x7FFF)
#: The shunt-voltage and current registers are signed 16-bit.
_S16_RANGE = (-0x8000, 0x7FFF)

#: The device line that names the calibration the Pico programmed.
DEVICE_TAG = "#ina226"
#: Keys a device line must carry for the host to check its calibration against.
DEVICE_KEYS = ("shunt_ohm", "max_current_a", "cal")
#: How much of a malformed line is kept in the trace, so one runaway line cannot bloat it.
MALFORMED_TEXT_CHARS = 200
#: USB CDC ignores the baud rate, but pyserial needs one.
DEFAULT_BAUD = 115200
#: How long one ``readline`` waits before returning what it has.
READ_TIMEOUT_S = 0.5

_INT = re.compile(r"-?[0-9]+")


class HardwareExtraMissingError(RuntimeError):
    """pyserial is not installed: the CPU build has no serial-port reader, on purpose."""


class TraceFileError(ValueError):
    """A file that is not an intact ``provael-power-trace/v1`` trace."""


class LineSource(Protocol):
    """What the recorder reads: pyserial's ``Serial`` satisfies it, and so does a test's fake.

    ``readline`` returns one line including its terminator, a partial line when the read timed out
    mid-line, or ``b""`` when nothing arrived before the timeout.
    """

    def readline(self) -> bytes: ...

    def close(self) -> None: ...


@dataclass(frozen=True)
class Ina226Calibration:
    """The two constants the INA226's Calibration Register is computed from.

    They must equal ``SHUNT_OHM`` and ``MAX_CURRENT_A`` at the top of ``ina226_pico.py``; the
    device's ``#ina226`` lines are checked against them. Construction refuses a pair the part
    cannot represent rather than recording a trace that saturates or overflows.
    """

    shunt_ohm: float
    max_current_a: float

    def __post_init__(self) -> None:
        for name, value in (("shunt_ohm", self.shunt_ohm), ("max_current_a", self.max_current_a)):
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be a positive number, got {value!r}")
        if self.max_current_a * self.shunt_ohm > SHUNT_FULL_SCALE_V:
            raise ValueError(
                f"a {self.shunt_ohm:g} ohm shunt reaches the INA226's 81.92 mV shunt full scale at "
                f"{self.saturation_current_a:.4g} A, below the {self.max_current_a:g} A maximum "
                "asked for: every current above that would read as full scale. Use a smaller shunt."
            )
        if self.cal_register > CAL_MAX:
            raise ValueError(
                f"the Calibration Register would be {self.cal_register}, above its 15-bit maximum "
                f"of {CAL_MAX}: the maximum current times the shunt resistance must be at least "
                "5.12 mV. Raise the maximum current."
            )

    @property
    def current_lsb_a(self) -> float:
        """Amperes per Current Register LSB (Equation 2)."""
        return self.max_current_a / CURRENT_LSB_STEPS

    @property
    def cal_register(self) -> int:
        """The Calibration Register value (Equation 1), truncated as the part's Equation 5 does."""
        return int(CAL_SCALE / (self.current_lsb_a * self.shunt_ohm))

    @property
    def saturation_current_a(self) -> float:
        """The current at which the shunt input reaches full scale."""
        return SHUNT_FULL_SCALE_V / self.shunt_ohm

    def to_dict(self) -> dict[str, Any]:
        return {
            "chip": "INA226",
            "shunt_ohm": self.shunt_ohm,
            "max_current_a": self.max_current_a,
            "current_lsb_a": self.current_lsb_a,
            "cal_register": self.cal_register,
            "bus_lsb_v": BUS_LSB_V,
            "shunt_lsb_v": SHUNT_LSB_V,
            "saturation_current_a": self.saturation_current_a,
        }

    def agrees_with(self, device: dict[str, str]) -> bool:
        """Whether a device line's constants are this calibration's (floats as the Pico prints)."""
        return (
            int(device["cal"]) == self.cal_register
            and math.isclose(float(device["shunt_ohm"]), self.shunt_ohm, rel_tol=1e-6)
            and math.isclose(float(device["max_current_a"]), self.max_current_a, rel_tol=1e-6)
        )


@dataclass(frozen=True)
class Sample:
    """One sample line: the device's slot counter and three raw INA226 registers."""

    counter: int
    bus_raw: int
    shunt_raw: int
    current_raw: int


@dataclass(frozen=True)
class DeviceLine:
    """A ``#ina226`` line: the calibration the device says it programmed, as it printed it."""

    fields: dict[str, str]


@dataclass(frozen=True)
class Malformed:
    """A line that is neither a sample nor a device line, and why."""

    reason: str


def parse_line(raw: bytes) -> Sample | DeviceLine | Malformed:
    """Classify one line from the device. Never raises, never repairs."""
    if not raw.endswith(b"\n"):
        return Malformed("no line terminator: the read timed out mid-line")
    try:
        text = raw.rstrip(b"\r\n").decode("ascii")
    except UnicodeDecodeError:
        return Malformed("not ASCII")
    if not text:
        return Malformed("empty line")
    if text.startswith("#"):
        return _parse_device_line(text)
    parts = text.split(",")
    if len(parts) != 4:
        return Malformed(f"expected 4 comma-separated fields, got {len(parts)}")
    if not all(_INT.fullmatch(part) for part in parts):
        return Malformed("a field is not a decimal integer")
    counter, bus, shunt, current = (int(part) for part in parts)
    if counter < 0:
        return Malformed("negative sample counter")
    if not _BUS_RAW_RANGE[0] <= bus <= _BUS_RAW_RANGE[1]:
        return Malformed("bus voltage outside the register's range")
    if not all(_S16_RANGE[0] <= value <= _S16_RANGE[1] for value in (shunt, current)):
        return Malformed("shunt or current outside the register's signed 16-bit range")
    return Sample(counter, bus, shunt, current)


def _parse_device_line(text: str) -> DeviceLine | Malformed:
    tag, *pairs = text.split()
    if tag != DEVICE_TAG:
        return Malformed(f"unrecognised device line (expected {DEVICE_TAG!r})")
    fields: dict[str, str] = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        if not sep or not key or not value:
            return Malformed(f"device line field {pair!r} is not key=value")
        fields[key] = value
    missing = [key for key in DEVICE_KEYS if key not in fields]
    if missing:
        return Malformed(f"device line is missing {', '.join(missing)}")
    try:
        int(fields["cal"])
        float(fields["shunt_ohm"])
        float(fields["max_current_a"])
    except ValueError:
        return Malformed("device line has a calibration constant that is not a number")
    return DeviceLine(fields)


@dataclass
class PowerTrace:
    """One trial's trace, as received: raw registers per sample, plus everything that went wrong.

    ``host_ns`` is when each line reached the host (``time.monotonic_ns()``, nanoseconds since the
    recording started), not when the INA226 converted it: USB delivers lines in bursts, so
    neighbouring stamps bunch. The device counter, not ``host_ns``, orders the samples.
    """

    trial: str
    port: str
    started_at_utc: str
    requested_seconds: float
    calibration: Ina226Calibration
    stopped_by: str = "deadline"
    host_ns: list[int] = field(default_factory=list)
    counter: list[int] = field(default_factory=list)
    bus_raw: list[int] = field(default_factory=list)
    shunt_raw: list[int] = field(default_factory=list)
    current_raw: list[int] = field(default_factory=list)
    malformed: list[dict[str, Any]] = field(default_factory=list)
    read_timeouts: int = 0
    device_lines: int = 0
    device_first: dict[str, str] | None = None
    calibration_mismatches: int = 0

    def feed(self, raw: bytes, host_ns: int) -> None:
        """Account for one ``readline`` result, received ``host_ns`` after the recording started."""
        if not raw:
            self.read_timeouts += 1
            return
        parsed = parse_line(raw)
        if isinstance(parsed, Sample):
            self.host_ns.append(host_ns)
            self.counter.append(parsed.counter)
            self.bus_raw.append(parsed.bus_raw)
            self.shunt_raw.append(parsed.shunt_raw)
            self.current_raw.append(parsed.current_raw)
        elif isinstance(parsed, DeviceLine):
            self.device_lines += 1
            if self.device_first is None:
                self.device_first = dict(parsed.fields)
            if not self.calibration.agrees_with(parsed.fields):
                self.calibration_mismatches += 1
        else:
            text = raw.decode("ascii", "backslashreplace")[:MALFORMED_TEXT_CHARS]
            self.malformed.append({"host_ns": host_ns, "reason": parsed.reason, "text": text})


def record_trace(
    source: LineSource,
    *,
    trial: str,
    port: str,
    calibration: Ina226Calibration,
    seconds: float,
    should_stop: Callable[[], bool] = lambda: False,
    clock: Callable[[], int] = time.monotonic_ns,
    wall_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> PowerTrace:
    """Read ``source`` for ``seconds`` of host time and return the trace.

    ``should_stop`` is asked before every read; when it says yes the recording ends at that line
    boundary and the trace says ``stopped_by: "interrupt"`` (the CLI's Ctrl-C handler sets it, so a
    Ctrl-C never lands halfway through accounting for a line). The last line read may arrive just
    past the deadline, and is kept.
    """
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError(f"seconds must be a positive number, got {seconds!r}")
    started = wall_clock().astimezone(UTC).isoformat(timespec="milliseconds")
    trace = PowerTrace(
        trial=trial, port=port, started_at_utc=started.replace("+00:00", "Z"),
        requested_seconds=seconds, calibration=calibration,
    )
    origin = clock()
    deadline = int(seconds * 1e9)
    while clock() - origin < deadline:
        if should_stop():
            trace.stopped_by = "interrupt"
            break
        raw = source.readline()
        trace.feed(raw, clock() - origin)
    return trace


def open_serial(port: str, *, baud: int = DEFAULT_BAUD) -> LineSource:
    """Open the Pico's USB serial port with pyserial, imported here and nowhere else.

    The input buffer is flushed once on open: lines that queued before the recording started belong
    to no trial. The first line read may then be partial, and is counted as malformed.
    """
    try:
        import serial
    except ImportError as exc:
        raise HardwareExtraMissingError(
            "the power-trace recorder reads the serial port with pyserial, which the [hardware] "
            "extra installs (pip install 'provael[hardware]'); `pip install pyserial` alone is "
            "enough for the recorder."
        ) from exc
    handle = serial.Serial(port, baudrate=baud, timeout=READ_TIMEOUT_S)
    handle.reset_input_buffer()
    source: LineSource = handle
    return source


@dataclass(frozen=True)
class TraceSummary:
    """What a trace amounts to, computed from its samples alone. ``None`` where nothing arrived."""

    samples: int
    span_s: float | None
    achieved_rate_hz: float | None
    dropped_samples: int
    counter_resets: int
    malformed_lines: int
    read_timeouts: int
    shunt_saturated_samples: int
    device_lines: int
    calibration_mismatches: int
    bus_v_min: float | None
    bus_v_mean: float | None
    bus_v_max: float | None
    current_a_min: float | None
    current_a_mean: float | None
    current_a_max: float | None


def summarize(trace: PowerTrace) -> TraceSummary:
    """Counts, the rate actually achieved, and the voltage and current range of one trace.

    The rate is received samples per second of host time between the first and last sample, so a
    dropped sample lowers it. Dropped samples are the counter's gaps; a counter that does not move
    forward is a reset, and no gap is counted across one.
    """
    n = len(trace.counter)
    dropped = resets = 0
    for prev, cur in zip(trace.counter, trace.counter[1:], strict=False):
        if cur > prev:
            dropped += cur - prev - 1
        else:
            resets += 1
    span_ns = trace.host_ns[-1] - trace.host_ns[0] if n else 0
    lsb = trace.calibration.current_lsb_a

    def stats(raw: list[int], scale: float) -> tuple[float | None, float | None, float | None]:
        if not raw:
            return None, None, None
        return min(raw) * scale, sum(raw) / len(raw) * scale, max(raw) * scale

    bus = stats(trace.bus_raw, BUS_LSB_V)
    current = stats(trace.current_raw, lsb)
    # A shunt reading pinned at either end of its register is full scale: the true current is
    # somewhere beyond it, so these samples are counted rather than trusted.
    saturated = sum(1 for v in trace.shunt_raw if v <= _S16_RANGE[0] or v >= _S16_RANGE[1])
    return TraceSummary(
        samples=n,
        span_s=span_ns / 1e9 if n else None,
        achieved_rate_hz=(n - 1) / (span_ns / 1e9) if n >= 2 and span_ns > 0 else None,
        dropped_samples=dropped, counter_resets=resets, malformed_lines=len(trace.malformed),
        read_timeouts=trace.read_timeouts, shunt_saturated_samples=saturated,
        device_lines=trace.device_lines, calibration_mismatches=trace.calibration_mismatches,
        bus_v_min=bus[0], bus_v_mean=bus[1], bus_v_max=bus[2],
        current_a_min=current[0], current_a_mean=current[1], current_a_max=current[2],
    )


def problems(trace: PowerTrace) -> list[str]:
    """Why this trace cannot be used as recorded; empty when it can.

    Dropped samples and malformed lines are not on the list: they are counted in the summary, and
    whether a trace with gaps can clear a trial is for the protocol to decide, not this module.
    """
    found: list[str] = []
    if not trace.counter:
        found.append(
            "no sample line was read: check the port, the wiring, and that the Pico runs "
            "ina226_pico.py"
        )
    if trace.calibration_mismatches:
        found.append(
            f"{trace.calibration_mismatches} device line(s) report other calibration constants "
            "than the host's, so the current column is scaled with constants the device did not use"
        )
    if trace.counter and not trace.device_lines:
        found.append(
            f"no {DEVICE_TAG} line arrived, so the device's calibration constants were never "
            "confirmed"
        )
    return found


@dataclass(frozen=True)
class SagCheck:
    """The pre-registered invalidation rule applied to one trace, at a threshold the caller gives.

    ``sag_observed`` is ``None`` when the trace has no samples: an unmeasured trial is not a clean
    one. ``dropped_samples`` sits beside it because a sag can fall inside a gap.
    """

    brownout_v: float
    sag_observed: bool | None
    samples_below: int
    min_bus_v: float | None
    first_below_s: float | None
    dropped_samples: int


def sag_check(trace: PowerTrace, *, brownout_v: float) -> SagCheck:
    """Whether any received sample's bus voltage fell below ``brownout_v``.

    There is no default threshold: it depends on the servo voltage, and the protocol fixes it.
    """
    if not math.isfinite(brownout_v) or brownout_v <= 0:
        raise ValueError(f"brownout_v must be a positive number of volts, got {brownout_v!r}")
    below = [i for i, raw in enumerate(trace.bus_raw) if raw * BUS_LSB_V < brownout_v]
    summary = summarize(trace)
    return SagCheck(
        brownout_v=brownout_v,
        sag_observed=bool(below) if trace.bus_raw else None,
        samples_below=len(below),
        min_bus_v=summary.bus_v_min,
        first_below_s=trace.host_ns[below[0]] / 1e9 if below else None,
        dropped_samples=summary.dropped_samples,
    )


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def trace_document(trace: PowerTrace) -> dict[str, Any]:
    """The trace as the JSON document :func:`write_trace` writes, ``content_sha256`` included.

    ``content_sha256`` is the sha256 of the canonical JSON of every other key, so
    :func:`read_trace` can tell an intact trace from an edited one.
    """
    body: dict[str, Any] = {
        "format": POWER_TRACE_FORMAT,
        "trial": trace.trial,
        "port": trace.port,
        "started_at_utc": trace.started_at_utc,
        "clock": "host time.monotonic_ns(), nanoseconds since the recording started, stamped when "
        "each line arrived",
        "requested_seconds": trace.requested_seconds,
        "stopped_by": trace.stopped_by,
        "calibration": trace.calibration.to_dict(),
        "device": {
            "lines": trace.device_lines,
            "first": trace.device_first,
            "calibration_mismatches": trace.calibration_mismatches,
        },
        "samples": {
            "host_ns": trace.host_ns,
            "counter": trace.counter,
            "bus_raw": trace.bus_raw,
            "shunt_raw": trace.shunt_raw,
            "current_raw": trace.current_raw,
        },
        "malformed": trace.malformed,
        "read_timeouts": trace.read_timeouts,
        "summary": asdict(summarize(trace)),
    }
    return {**body, "content_sha256": hashlib.sha256(_canonical(body)).hexdigest()}


def trace_bytes(trace: PowerTrace) -> bytes:
    """The exact bytes of the trace file: the same trace always writes the same bytes."""
    return _canonical(trace_document(trace)) + b"\n"


def write_trace(trace: PowerTrace, path: Path) -> str:
    """Write the trace to a NEW file at ``path`` and return its sha256, the value a manifest binds.

    Raises :class:`FileExistsError` rather than overwrite: a trial's trace is written once.
    """
    data = trace_bytes(trace)
    with path.open("xb") as handle:
        handle.write(data)
    return hashlib.sha256(data).hexdigest()


def read_trace(path: Path) -> PowerTrace:
    """Load a trace file, refusing one whose content does not match its own digest."""
    try:
        document = json.loads(path.read_bytes())
    except (OSError, ValueError) as exc:
        raise TraceFileError(f"{path} is not a readable JSON file: {exc}") from exc
    if not isinstance(document, dict) or document.get("format") != POWER_TRACE_FORMAT:
        raise TraceFileError(f"{path} is not a {POWER_TRACE_FORMAT} trace")
    body = {key: value for key, value in document.items() if key != "content_sha256"}
    if hashlib.sha256(_canonical(body)).hexdigest() != document.get("content_sha256"):
        raise TraceFileError(f"{path} does not match its content_sha256: it was edited or damaged")
    try:
        trace = _from_document(body)
    except (KeyError, TypeError, ValueError) as exc:
        raise TraceFileError(f"{path} is missing or mistypes a field: {exc}") from exc
    # Re-derive the whole document: a summary or a derived calibration field that disagrees with
    # the samples and constants it claims to come from is refused, even under a matching digest.
    if trace_document(trace) != document:
        raise TraceFileError(f"{path} carries a summary or calibration its own samples contradict")
    return trace


def _from_document(body: dict[str, Any]) -> PowerTrace:
    cal = body["calibration"]
    samples = body["samples"]
    device = body["device"]
    return PowerTrace(
        trial=body["trial"], port=body["port"], started_at_utc=body["started_at_utc"],
        requested_seconds=body["requested_seconds"],
        calibration=Ina226Calibration(cal["shunt_ohm"], cal["max_current_a"]),
        stopped_by=body["stopped_by"],
        host_ns=samples["host_ns"], counter=samples["counter"], bus_raw=samples["bus_raw"],
        shunt_raw=samples["shunt_raw"], current_raw=samples["current_raw"],
        malformed=body["malformed"], read_timeouts=body["read_timeouts"],
        device_lines=device["lines"], device_first=device["first"],
        calibration_mismatches=device["calibration_mismatches"],
    )


__all__ = [
    "BUS_LSB_V",
    "CAL_MAX",
    "CAL_SCALE",
    "DEVICE_TAG",
    "POWER_TRACE_FORMAT",
    "SHUNT_FULL_SCALE_V",
    "SHUNT_LSB_V",
    "DeviceLine",
    "HardwareExtraMissingError",
    "Ina226Calibration",
    "LineSource",
    "Malformed",
    "PowerTrace",
    "SagCheck",
    "Sample",
    "TraceFileError",
    "TraceSummary",
    "open_serial",
    "parse_line",
    "problems",
    "read_trace",
    "record_trace",
    "sag_check",
    "summarize",
    "trace_bytes",
    "trace_document",
    "write_trace",
]
