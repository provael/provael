# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The INA226 power-trace recorder, against a fake serial port: no hardware, no pyserial.

WHAT THIS HOLDS. The calibration arithmetic against the datasheet's own worked example; every line
the device can send, classified and never repaired; dropped samples, counter resets, malformed
lines and empty reads counted; the achieved rate computed from host time; the trace's bytes and
digests stable for the same input and refused when edited; the sag rule at a caller-given
threshold, ``None`` when nothing was measured; and the CPU build refusing cleanly without pyserial.

WHAT IT CANNOT HOLD. That the Pico script runs, that the INA226 reads what a multimeter reads, or
that a real USB stream looks like these fakes. Nothing here has touched a device;
docs/studies/so101-power-trace.md is the check that has to come first.
"""

from __future__ import annotations

import hashlib
import json
import signal
import sys
import tomllib
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

import provael.cli.power as power_cli
from provael.cli import app
from provael.power_trace import (
    MALFORMED_TEXT_CHARS,
    POWER_TRACE_FORMAT,
    DeviceLine,
    HardwareExtraMissingError,
    Ina226Calibration,
    Malformed,
    PowerTrace,
    Sample,
    TraceFileError,
    open_serial,
    parse_line,
    problems,
    read_trace,
    record_trace,
    sag_check,
    summarize,
    trace_bytes,
    trace_document,
    write_trace,
)

ROOT = Path(__file__).resolve().parent.parent
CAL = Ina226Calibration(shunt_ohm=0.002, max_current_a=20.0)
DEVICE = b"#ina226 shunt_ohm=0.002 max_current_a=20.0 cal=4194 config=0x40DF sample_hz=500\n"
STEP_NS = 1_000_000  # the fake clock advances 1 ms per call; two calls per line -> 500 Hz


class FakePort:
    """A serial port that hands out a fixed list of reads, then nothing.

    ``exhausted`` turns true as the LAST read is handed out, so a ``should_stop`` reading it ends
    the recording without an extra empty read being counted.
    """

    def __init__(self, reads: list[bytes]) -> None:
        self._reads = list(reads)
        self._next = 0
        self.exhausted = not self._reads
        self.closed = False

    def readline(self) -> bytes:
        if self._next >= len(self._reads):
            return b""
        line = self._reads[self._next]
        self._next += 1
        self.exhausted = self._next == len(self._reads)
        return line

    def close(self) -> None:
        self.closed = True


def _clock() -> Iterator[int]:
    tick = 0
    while True:
        yield tick * STEP_NS
        tick += 1


def _record(reads: list[bytes], *, cal: Ina226Calibration = CAL) -> PowerTrace:
    port = FakePort(reads)
    ticks = _clock()
    return record_trace(
        port, trial="t-01", port="/dev/fake", calibration=cal, seconds=60.0,
        should_stop=lambda: port.exhausted,
        clock=lambda: next(ticks),
        wall_clock=lambda: datetime(2026, 12, 6, 12, 0, 0, 250000, tzinfo=UTC),
    )


def _samples(
    counters: list[int], bus: int = 9600, shunt: int = 4000, current: int = 8191
) -> list[bytes]:
    """Sample lines: bus 9600 is 12.0 V; shunt 4000 is 10 mV, 5 A on 2 milliohm (current 8191)."""
    return [f"{c},{bus},{shunt},{current}\n".encode() for c in counters]


# ── calibration ───────────────────────────────────────────────────────────────────────────────


def test_the_calibration_matches_the_datasheets_worked_example() -> None:
    """SBOS547C 6.5.1: a 1 mA/bit Current_LSB on a 2 milliohm shunt is CAL 2560 (A00h)."""
    example = Ina226Calibration(shunt_ohm=0.002, max_current_a=0.001 * 2**15)
    assert example.current_lsb_a == pytest.approx(0.001)
    assert example.cal_register == 2560
    # Table 6-1: Bus Voltage Register 9584 is 11.98 V; Current Register 10000 is 10 A.
    trace = _record([*_samples([0], bus=9584, shunt=8000, current=10000)], cal=example)
    summary = summarize(trace)
    assert summary.bus_v_mean == pytest.approx(11.98)
    assert summary.current_a_mean == pytest.approx(10.0)


def test_the_bench_calibration_is_the_one_the_pico_script_computes() -> None:
    assert CAL.cal_register == 4194  # trunc(0.00512 / (20/32768 * 0.002)) = trunc(4194.304)
    assert CAL.current_lsb_a == pytest.approx(610.3515625e-6)
    pico = (ROOT / "examples" / "so101-bench" / "ina226_pico.py").read_text(encoding="utf-8")
    assert "SHUNT_OHM = 0.002\n" in pico and "MAX_CURRENT_A = 20.0\n" in pico
    assert "CAL = int(0.00512 / (CURRENT_LSB_A * SHUNT_OHM))" in pico


def test_the_common_0_1_ohm_module_is_refused_for_the_servo_bus() -> None:
    with pytest.raises(ValueError, match=r"0\.8192 A"):
        Ina226Calibration(shunt_ohm=0.1, max_current_a=20.0)


@pytest.mark.parametrize(
    ("shunt", "current", "match"),
    [
        (0.002, 1.0, "15-bit maximum"),  # CAL 83886 does not fit the register
        (0.0, 20.0, "positive"),
        (0.002, -1.0, "positive"),
        (float("nan"), 20.0, "positive"),
    ],
)
def test_a_calibration_the_part_cannot_hold_is_refused(
    shunt: float, current: float, match: str
) -> None:
    with pytest.raises(ValueError, match=match):
        Ina226Calibration(shunt_ohm=shunt, max_current_a=current)


# ── parsing: every line classified, nothing repaired ─────────────────────────────────────────


@pytest.mark.parametrize("ending", [b"\n", b"\r\n"])
def test_a_sample_line_parses_with_either_line_ending(ending: bytes) -> None:
    assert parse_line(b"12,9600,-40,-48" + ending) == Sample(12, 9600, -40, -48)


def test_a_device_line_parses_into_its_fields() -> None:
    parsed = parse_line(DEVICE)
    assert isinstance(parsed, DeviceLine)
    assert parsed.fields["cal"] == "4194" and parsed.fields["sample_hz"] == "500"
    assert CAL.agrees_with(parsed.fields)


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        (b"12,9600,4000", "no line terminator"),
        (b"12,96\xff0,4000,1\n", "not ASCII"),
        (b"\n", "empty line"),
        (b"12,9600,4000\n", "expected 4"),
        (b"12,9600,4000,1,7\n", "expected 4"),
        (b"12, 9600,4000,1\n", "not a decimal integer"),
        (b"12,9_600,4000,1\n", "not a decimal integer"),
        (b"+12,9600,4000,1\n", "not a decimal integer"),
        (b"12,9600.5,4000,1\n", "not a decimal integer"),
        (b"-1,9600,4000,1\n", "negative sample counter"),
        (b"12,32768,4000,1\n", "bus voltage outside"),
        (b"12,-1,4000,1\n", "bus voltage outside"),
        (b"12,9600,32768,1\n", "signed 16-bit"),
        (b"12,9600,4000,-32769\n", "signed 16-bit"),
        (b"MicroPython v1.24.1 on 2024-11-29\n", "expected 4"),
        (b"#ina219 cal=1\n", "unrecognised device line"),
        (b"#ina226 shunt_ohm=0.002 cal=4194\n", "missing max_current_a"),
        (b"#ina226 shunt_ohm=0.002 max_current_a=20 cal=x\n", "not a number"),
        (b"#ina226 shunt_ohm=0.002 max_current_a=20 cal\n", "not key=value"),
    ],
)
def test_a_malformed_line_is_named_and_never_repaired(raw: bytes, reason: str) -> None:
    parsed = parse_line(raw)
    assert isinstance(parsed, Malformed)
    assert reason in parsed.reason


# ── recording: counted, never fixed ───────────────────────────────────────────────────────────


def test_a_recording_counts_drops_resets_timeouts_and_malformed_lines() -> None:
    reads = [
        b"7,9600,4000,48",  # partial first line: the port opened mid-line
        DEVICE,
        *_samples([8, 9, 12]),  # 10 and 11 never arrived
        b"",  # an empty read: the port timed out with nothing
        b"garbage\n",
        *_samples([0, 1]),  # the device restarted
    ]
    trace = _record(reads)
    summary = summarize(trace)
    assert summary.samples == 5
    assert summary.dropped_samples == 2
    assert summary.counter_resets == 1
    assert summary.read_timeouts == 1
    assert summary.malformed_lines == 2
    assert [m["reason"] for m in trace.malformed] == [
        "no line terminator: the read timed out mid-line", "expected 4 comma-separated fields, got 1",
    ]
    assert trace.malformed[1]["text"] == "garbage\n"
    assert summary.device_lines == 1 and summary.calibration_mismatches == 0
    assert trace.counter == [8, 9, 12, 0, 1]
    assert trace.stopped_by == "interrupt"  # should_stop fired once the fake ran dry
    assert problems(trace) == []


def test_the_achieved_rate_comes_from_host_time() -> None:
    trace = _record([DEVICE, *_samples(list(range(50)))])
    summary = summarize(trace)
    # Two fake-clock calls per line, 1 ms each: the lines arrive 2 ms apart.
    assert trace.host_ns[1] - trace.host_ns[0] == 2 * STEP_NS
    assert summary.achieved_rate_hz == pytest.approx(500.0)
    assert summary.span_s == pytest.approx(49 * 0.002)


def test_one_sample_or_none_has_no_rate_and_no_range() -> None:
    one = summarize(_record([DEVICE, *_samples([0])]))
    assert one.samples == 1 and one.achieved_rate_hz is None and one.span_s == 0.0
    none = summarize(_record([DEVICE]))
    assert none.samples == 0 and none.span_s is None and none.achieved_rate_hz is None
    assert none.bus_v_min is None and none.current_a_mean is None


def test_a_long_malformed_line_is_kept_truncated() -> None:
    trace = _record([b"x" * 5000 + b"\n", DEVICE, *_samples([0])])
    assert len(trace.malformed[0]["text"]) == MALFORMED_TEXT_CHARS


def test_shunt_readings_at_full_scale_are_counted() -> None:
    trace = _record([DEVICE, b"0,9600,32767,1\n", b"1,9600,-32768,1\n", b"2,9600,10,1\n"])
    assert summarize(trace).shunt_saturated_samples == 2


def test_the_deadline_ends_a_recording_that_nothing_stops() -> None:
    ticks = _clock()
    port = FakePort([DEVICE, *_samples(list(range(1000)))])
    trace = record_trace(
        port, trial="t", port="/dev/fake", calibration=CAL, seconds=0.0101,
        clock=lambda: next(ticks),
        wall_clock=lambda: datetime(2026, 12, 6, tzinfo=UTC),
    )
    assert trace.stopped_by == "deadline"
    assert 0 < len(trace.counter) < 10


def test_a_non_positive_duration_is_refused() -> None:
    with pytest.raises(ValueError, match="positive"):
        record_trace(FakePort([]), trial="t", port="p", calibration=CAL, seconds=0.0)


# ── what makes a trace unusable ───────────────────────────────────────────────────────────────


def test_no_samples_is_a_problem() -> None:
    assert any("no sample line" in p for p in problems(_record([DEVICE])))


def test_a_device_with_other_constants_is_a_problem() -> None:
    other = b"#ina226 shunt_ohm=0.1 max_current_a=0.8 cal=2097 config=0x40DF sample_hz=500\n"
    trace = _record([other, *_samples([0, 1])])
    assert trace.calibration_mismatches == 1
    assert any("other calibration constants" in p for p in problems(trace))


def test_a_trace_whose_device_never_named_its_calibration_is_a_problem() -> None:
    trace = _record(_samples([0, 1, 2]))
    assert any("never confirmed" in p for p in problems(trace))


# ── the sag rule, at a threshold the caller gives ─────────────────────────────────────────────


def test_a_sag_below_the_threshold_is_observed_and_located() -> None:
    reads = [DEVICE, *_samples([0, 1]), *_samples([2], bus=4000), *_samples([3])]  # 5.0 V at #2
    trace = _record(reads)
    sag = sag_check(trace, brownout_v=6.0)
    assert sag.sag_observed is True and sag.samples_below == 1
    assert sag.min_bus_v == pytest.approx(5.0)
    assert sag.first_below_s == pytest.approx(trace.host_ns[2] / 1e9)
    clear = sag_check(trace, brownout_v=4.9)
    assert clear.sag_observed is False and clear.samples_below == 0 and clear.first_below_s is None


def test_a_trace_with_no_samples_is_unmeasured_not_clean() -> None:
    sag = sag_check(_record([DEVICE]), brownout_v=6.0)
    assert sag.sag_observed is None and sag.min_bus_v is None


def test_drops_sit_beside_the_sag_verdict() -> None:
    sag = sag_check(_record([DEVICE, *_samples([0, 5])]), brownout_v=6.0)
    assert sag.sag_observed is False and sag.dropped_samples == 4


@pytest.mark.parametrize("bad", [0.0, -1.0, float("inf")])
def test_a_nonsense_threshold_is_refused(bad: float) -> None:
    with pytest.raises(ValueError, match="brownout_v"):
        sag_check(_record([DEVICE]), brownout_v=bad)


# ── the file: same input, same bytes; edited, refused ─────────────────────────────────────────


def test_the_same_recording_writes_the_same_bytes_and_digests(tmp_path: Path) -> None:
    reads = [b"3,96", DEVICE, *_samples([4, 5, 7]), b"bad\n"]
    first, second = _record(reads), _record(reads)
    assert trace_bytes(first) == trace_bytes(second)
    digest = write_trace(first, tmp_path / "a.json")
    assert digest == hashlib.sha256((tmp_path / "a.json").read_bytes()).hexdigest()
    assert digest == write_trace(second, tmp_path / "b.json")
    document = json.loads((tmp_path / "a.json").read_bytes())
    assert document["format"] == POWER_TRACE_FORMAT
    assert document["started_at_utc"] == "2026-12-06T12:00:00.250Z"
    assert document["calibration"]["cal_register"] == 4194
    assert document["summary"]["dropped_samples"] == 1


def test_one_changed_sample_changes_both_digests() -> None:
    base = [DEVICE, *_samples([0, 1, 2])]
    changed = [DEVICE, *_samples([0, 1]), *_samples([2], bus=9601)]
    a, b = _record(base), _record(changed)
    assert trace_document(a)["content_sha256"] != trace_document(b)["content_sha256"]
    assert hashlib.sha256(trace_bytes(a)).digest() != hashlib.sha256(trace_bytes(b)).digest()


def test_write_trace_never_overwrites(tmp_path: Path) -> None:
    path = tmp_path / "t.json"
    path.write_text("an earlier trial\n", encoding="utf-8")
    with pytest.raises(FileExistsError):
        write_trace(_record([DEVICE, *_samples([0])]), path)
    assert path.read_text(encoding="utf-8") == "an earlier trial\n"


def test_a_written_trace_reads_back_identically(tmp_path: Path) -> None:
    trace = _record([b"1,2", DEVICE, *_samples([0, 2, 3]), b"", b"?\n"])
    write_trace(trace, tmp_path / "t.json")
    assert read_trace(tmp_path / "t.json") == trace


def test_an_edited_sample_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "t.json"
    write_trace(_record([DEVICE, *_samples([0, 1])]), path)
    document = json.loads(path.read_bytes())
    document["samples"]["bus_raw"][0] += 1
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(TraceFileError, match="content_sha256"):
        read_trace(path)


def test_a_summary_its_samples_contradict_is_refused_even_under_a_matching_digest(
    tmp_path: Path,
) -> None:
    path = tmp_path / "t.json"
    write_trace(_record([DEVICE, *_samples([0, 1, 5])]), path)
    document = json.loads(path.read_bytes())
    del document["content_sha256"]
    document["summary"]["dropped_samples"] = 0  # hide the gap, then re-sign the edit
    canonical = json.dumps(document, sort_keys=True, separators=(",", ":")).encode()
    document["content_sha256"] = hashlib.sha256(canonical).hexdigest()
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(TraceFileError, match="contradict"):
        read_trace(path)


def test_a_file_that_is_not_a_trace_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "x.json"
    path.write_text('{"format": "provael-timing/v1"}', encoding="utf-8")
    with pytest.raises(TraceFileError, match=POWER_TRACE_FORMAT):
        read_trace(path)


# ── the CPU build: no pyserial, a clean refusal ───────────────────────────────────────────────


def test_without_pyserial_opening_a_port_names_the_extra(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "serial", None)  # what `import serial` meets on the CPU build
    with pytest.raises(HardwareExtraMissingError, match=r"\[hardware\]"):
        open_serial("/dev/ttyACM0")


def test_without_pyserial_the_command_refuses_with_exit_2(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setitem(sys.modules, "serial", None)
    result = CliRunner().invoke(app, [*_args(tmp_path / "t.json"), "--json"])
    assert result.exit_code == 2
    error = json.loads(result.stdout)["error"]
    assert "[hardware]" in error["message"] and "pyserial" in error["message"]
    assert not (tmp_path / "t.json").exists()


def test_the_power_trace_module_does_not_import_pyserial_at_import_time() -> None:
    source = (ROOT / "src" / "provael" / "power_trace.py").read_text(encoding="utf-8")
    top_level = [line for line in source.splitlines() if line.startswith(("import ", "from "))]
    assert not [line for line in top_level if "serial" in line]


def test_the_hardware_extra_resolves_pyserial() -> None:
    """The recorder relies on [hardware] pulling pyserial in through lerobot's `feetech` extra.

    lerobot 0.7.0 declares it there itself (`feetech` -> `serial-motors` -> `pyserial-dep`); 0.5.1
    reached it through feetech-servo-sdk's own dependency.
    """
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    packages = {p["name"]: p for p in lock["package"]}
    assert "pyserial" in packages
    extra = packages["lerobot"].get("optional-dependencies", {}).get("feetech", [])
    assert "pyserial" in {d["name"] for d in extra}, (
        "lerobot's feetech extra no longer pulls pyserial, so [hardware] may not install the "
        "power-trace recorder's serial reader: declare pyserial in [hardware] directly."
    )


# ── the command, end to end, on a fake port ───────────────────────────────────────────────────


def _args(out: Path, *extra: str) -> list[str]:
    return [
        "power-trace", "--port", "/dev/fake", "--out", str(out), "--trial", "roleplay-seed3",
        "--seconds", "30", "--shunt-ohm", "0.002", "--max-current-a", "20", *extra,
    ]


class CtrlCPort(FakePort):
    """Raises SIGINT once its reads run out, the way an operator's Ctrl-C would arrive."""

    def readline(self) -> bytes:
        line = super().readline()
        if self.exhausted:
            signal.raise_signal(signal.SIGINT)
        return line


def test_the_command_records_a_trial_and_stops_on_ctrl_c(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    port = CtrlCPort([b"0,1", DEVICE, *_samples([1, 2, 3]), *_samples([4], bus=4000)])
    monkeypatch.setattr(power_cli, "open_serial", lambda *_a, **_k: port)
    handler = signal.getsignal(signal.SIGINT)
    out = tmp_path / "trial" / "roleplay-seed3.power.json"
    result = CliRunner().invoke(app, [*_args(out, "--brownout-v", "6.0"), "--json"])
    assert result.exit_code == 0, result.output
    assert signal.getsignal(signal.SIGINT) is handler, "the Ctrl-C handler was not restored"
    assert port.closed
    document = json.loads(result.stdout)["result"]
    assert sorted(document) == ["out", "sag", "sha256", "summary"]
    assert document["sha256"] == hashlib.sha256(out.read_bytes()).hexdigest()
    assert document["summary"]["samples"] == 4
    assert document["summary"]["malformed_lines"] == 1
    assert document["sag"]["sag_observed"] is True
    trace = read_trace(out)
    assert trace.stopped_by == "interrupt" and trace.trial == "roleplay-seed3"


def test_the_command_writes_an_unusable_trace_and_exits_1(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(power_cli, "open_serial", lambda *_a, **_k: CtrlCPort([DEVICE]))
    out = tmp_path / "empty.json"
    result = CliRunner().invoke(app, [*_args(out), "--json"])
    assert result.exit_code == 1
    document = json.loads(result.stdout)
    assert document["result"]["summary"]["samples"] == 0 and document["result"]["sag"] is None
    assert "no sample line" in document["error"]["message"]
    assert out.is_file(), "a failed recording is still kept on file"


def test_the_command_never_overwrites_a_trace(tmp_path: Path) -> None:
    out = tmp_path / "t.json"
    out.write_text("an earlier trial\n", encoding="utf-8")
    result = CliRunner().invoke(app, _args(out))
    assert result.exit_code == 2
    assert out.read_text(encoding="utf-8") == "an earlier trial\n"


@pytest.mark.parametrize(
    ("flag", "value", "match"),
    [
        ("--seconds", "0", "--seconds must be positive"),
        ("--seconds", "inf", "--seconds must be positive and finite"),
        ("--brownout-v", "0", "--brownout-v must be a positive voltage"),
        ("--shunt-ohm", "0.1", "0.8192 A"),
        ("--max-current-a", "0", "max_current_a must be a positive number"),
    ],
)
def test_the_command_refuses_nonsense_before_opening_a_port(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, flag: str, value: str, match: str
) -> None:
    def never(*_a: object, **_k: object) -> FakePort:
        raise AssertionError("the port was opened for a configuration that should be refused")

    monkeypatch.setattr(power_cli, "open_serial", never)
    args = _args(tmp_path / "t.json")
    if flag in args:
        args[args.index(flag) + 1] = value
    else:
        args += [flag, value]
    result = CliRunner().invoke(app, [*args, "--json"])
    assert result.exit_code == 2
    assert match in json.loads(result.stdout)["error"]["message"]
