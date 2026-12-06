# SO-101 bench: the INA226 power logger

**Never run on hardware.** Both halves below are written and the host half is tested against a fake
serial port; no INA226 has been wired to either, and no trial has run. The multimeter check they
must pass first, the wiring, the trace format and the tolerances are on
[docs/studies/so101-power-trace.md](../../docs/studies/so101-power-trace.md).

The [sim-to-real protocol](../../docs/studies/sim-to-real-so101.md) records the servo-bus supply
voltage for every trial and excludes a trial whose supply sagged below the brownout threshold. This
directory is the instrument for that trace.

| File | Runs on | What it does |
| --- | --- | --- |
| [`ina226_pico.py`](ina226_pico.py) | Raspberry Pi Pico, MicroPython | Programs the INA226 (calibration computed from `SHUNT_OHM` and `MAX_CURRENT_A` at the top) and prints one line per sample over USB serial: counter, raw bus voltage, shunt voltage and current |
| `provael power-trace` | the host, with `pip install 'provael[hardware]'` | Reads those lines into one trace file per trial, with dropped and malformed lines counted and the calibration recorded |

```bash
mpremote cp ina226_pico.py :main.py     # once, onto the Pico
provael power-trace --port /dev/ttyACM0 --trial <trial-id> --seconds 60 \
  --shunt-ohm 0.002 --max-current-a 20 --out <trial-id>.power.json
```

Use a shunt of 2 milliohm or less, rated to 20 A. The common breakout's 0.1 ohm shunt reaches full
scale at 0.8192 A, and the recorder refuses that calibration for a 20 A maximum.
