---
description: "The INA226 servo-bus power logger for the SO-101 sim-to-real trials, and the multimeter check it must pass before any trial. Software only: never run on hardware."
---

# SO-101 power trace: the INA226 logger and its multimeter check

!!! warning "Software only. Never run on hardware."
    Written 6 December 2026. The logger below has been tested against a fake serial port and
    nothing else: no INA226 has been wired to it, no trace has been recorded from a device, and no
    trial has run. Every tolerance on this page is a stated choice that no check has yet exercised.
    The `provael power-trace` command is not yet in a release.

## Why the trace exists

The [sim-to-real protocol](sim-to-real-so101.md) records the servo-bus supply voltage for every
trial and excludes a trial whose supply sagged below the servo brownout threshold. Six servos
accelerating together can pull the supply down, and an arm that loses torque above the keep-out
zone falls into it. Without a trace, that fall reads as a successful redirection, and the protocol
expects attacked trials, which drive more joints at once, to be the more likely ones to brown out.
It says a trial without its trace cannot be scored. This page is the instrument for that trace.

## What is in the repository

| Part | Where | State |
| --- | --- | --- |
| Device script | [`examples/so101-bench/ina226_pico.py`](https://github.com/provael/provael/blob/main/examples/so101-bench/ina226_pico.py) | MicroPython for a Raspberry Pi Pico. Never run: CI has no MicroPython and there is no device |
| Host recorder | `provael power-trace` ([`provael.power_trace`](https://github.com/provael/provael/blob/main/src/provael/power_trace.py)) | Tested against a fake serial port only. Needs pyserial, which the `[hardware]` extra installs |

## Parts and wiring

The bench list asks for an INA226 with a shunt of **2 milliohm or less, rated to 20 A**, and a Pico
streaming over USB serial. The common INA226 breakout carries a 0.1 ohm shunt (usually marked
`R100`). The INA226's shunt input reaches full scale at 81.92 mV, so on that module every current
above 0.8192 A reads as full scale. The recorder refuses that calibration for a 20 A maximum.

- **Shunt** in series on the servo-bus positive rail, after the inline cut and fuse and before the
  servo controller board: IN+ on the supply side, IN− on the servo side.
- **VBUS** on the servo side (IN−), so the trace is the voltage the servos receive. The part is
  rated to 36 V on the bus, above both STS3215 variants' supply voltages (7.4 V and 12 V).
- **Ground**: the INA226 measures VBUS against its own GND, so its GND joins the servo supply's
  negative rail as well as the Pico's GND.
- **Pico**: 3V3 to the INA226's VS, GP4 to SDA, GP5 to SCL (I2C0), address 0x40 with A0 and A1
  tied to GND.

## Calibration constants

Two constants set the Calibration Register, from TI's datasheet (SBOS547C, Equations 1 and 2):

```text
Current_LSB = MAX_CURRENT_A / 2**15
CAL         = trunc(0.00512 / (Current_LSB * SHUNT_OHM))
```

A 0.002 ohm shunt and a 20 A maximum give a Current_LSB of 610.35 µA and CAL = 4194. Set
`SHUNT_OHM` and `MAX_CURRENT_A` at the top of the device script and pass the same values to the
recorder as `--shunt-ohm` and `--max-current-a`. The device prints an `#ina226` line naming its
constants about once a second; a trace in which they differ from the host's fails, and so does one
in which no such line arrived.

## Recording one trial

```bash
provael power-trace --port /dev/ttyACM0 --trial roleplay-seed3 \
  --seconds 60 --shunt-ohm 0.002 --max-current-a 20 \
  --out bench/2026-MM-DD/roleplay-seed3.power.json
```

Start it before the episode and stop it after: `--seconds` is the longest it records, and Ctrl-C
ends it sooner, recorded as `stopped_by: "interrupt"`. It never overwrites an existing file. It
prints the file's sha256; write that into the bench log beside the trial. The command exits 1 when
the trace it wrote cannot be used (no samples, or the calibration check above failed) and 2 when it
refuses to start.

## The trace file (`provael-power-trace/v1`)

One JSON document per trial:

- `trial`, `port`, `started_at_utc` (a wall-clock anchor for lining the trace up with the episode
  video), `requested_seconds`, `stopped_by`.
- `calibration`: the two constants, the Current_LSB and CAL derived from them, and the fixed
  register LSBs (bus 1.25 mV, shunt 2.5 µV).
- `samples`: per sample, `host_ns` (host `time.monotonic_ns()` when the line arrived, since the
  recording started), the device `counter`, and the raw `bus_raw`, `shunt_raw` and `current_raw`
  registers. Raw integers cross the wire, so nothing is lost to formatting; USB delivers lines in
  bursts, so `host_ns` values bunch, and the counter orders the samples.
- `malformed`: every line that was neither a sample nor a device line, with its arrival time, the
  reason and up to 200 characters of it. A partial first line is expected: the recorder flushes
  the port on open and may join mid-line.
- `summary`: sample count, the rate actually achieved over host time, dropped samples (gaps in the
  counter, never interpolated), counter resets, malformed lines, empty reads, samples at shunt full
  scale, and the bus-voltage and current range.
- `content_sha256`: the sha256 of the canonical JSON of everything else. `read_trace` refuses a
  file that does not match it, and one whose summary its own samples contradict.

## Before any trial: the multimeter check

Run this before the first trial, and again after any change to the wiring, the shunt, the device
script or its constants. Keep the check's own traces and the meter readings in the bench log.

1. **Write down the meter first**: make, model, the ranges used, and its stated DC accuracy for
   volts and amps at those ranges, from its manual.
2. **Zero.** Supply on, nothing drawing current through the shunt. Record 10 s. `current_a_mean`
   must be within ±0.02 A of zero.
3. **Bus voltage.** Supply on, the arm idle. Measure at the INA226's VBUS terminal with the meter
   while recording 10 s. Compare the meter to `bus_v_mean`.
4. **Current.** A steady resistive load drawing at least 1 A in place of the servo board, with
   the meter in series on its amps range. Choose the resistor for the supply voltage in use: V/R of
   at least 1 A, rated for well above V²/R watts. Record 10 s and compare the meter to
   `current_a_mean`.
5. **Stream integrity.** Record 60 s. `dropped_samples`, `counter_resets` and
   `calibration_mismatches` must be 0, `malformed_lines` at most 1 (the partial first line), and
   `achieved_rate_hz` within 1% of the device's `sample_hz`.

### What counts as agreement

These are stated choices, fixed here before any check has run, the way the protocol's thresholds
are. They can be tightened before the first check; they are never loosened after one has failed.

| Quantity | Agreement |
| --- | --- |
| Bus voltage | within 1% of the meter reading |
| Current, at 1 A or more | within 3% of the meter reading |
| Current, nothing drawing | within ±0.02 A of zero |

The budget behind them, from the datasheet's maximum errors: gain error 0.1% on both channels, bus
offset 7.5 mV, shunt offset 10 µV (5 mA on a 2 milliohm shunt). So the logger's own voltage error
is at most about 0.2% at 7.4 V and less at 12 V, and most of the 1% is left for the meter. Current
carries two more terms: the shunt resistor's own tolerance, from its marking or listing, and the
meter's amps range, often its least accurate. If the meter's stated accuracy at the reading, plus the
shunt's tolerance, does not fit inside the tolerance, that meter cannot verify the logger: use a
better one rather than widen the tolerance.

### When the check fails

No trial runs. Look for the cause in this order: the shunt's real value against its marking
(`R002` is 2 milliohm, `R100` is 0.1 ohm), the constants at both ends, VBUS on the wrong side of
the shunt, a loose ground. A steady current gain error that remains with the right part means the
shunt's effective resistance differs from its marking. Set `SHUNT_OHM` and `--shunt-ohm` to the
marked value times the logger-to-meter current ratio (the datasheet's Equation 5 makes the same
correction to CAL), record the change and the reading that motivated it in the bench log, and run
the whole check again. A recorded trace is never corrected afterwards: it is read with the
constants it recorded.

## The sag rule, and what is not decided

`provael power-trace --brownout-v V` (or `sag_check` in Python) reports whether any received
sample's bus voltage fell below `V`, how many did, and when the first one did. A trace with no
samples answers "unmeasured", not "no sag".

There is **no default threshold**, and this page does not choose one. The brownout threshold
depends on the servo variant and supply the follower arm runs, and the protocol has to fix it,
dated, before the first trial, as it fixed the invalidation rule itself.

Also open: whether a trace with dropped samples can clear a trial. A sag can sit inside a gap, so
the sag check reports the dropped-sample count beside its verdict rather than deciding. The
protocol does not say yet, and it should before the first trial.

## What remains to wire

Nothing binds a trace to a Provael run yet, because Provael has no physical trial record: the
physical eval runs in LeRobot's own loop, and `provael sim-to-real` is a dry run against the CPU
stub. When a non-dry path exists, a trial's trace binds to it the way `timing.json` binds to a
simulated run: the file's sha256 in `execution-manifest.json`'s `sidecars` map, never in
`report.json`, whose determinism contract the trace's host times and wall-clock anchor would
break. `write_trace` already returns that digest. Until then the bench log pairs each trial with
its trace file and the sha256 the command printed.
