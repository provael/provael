# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""INA226 to USB serial, for a Raspberry Pi Pico running MicroPython. NEVER RUN ON HARDWARE.

This script has not run on a Pico or an INA226. It is written against TI's INA226 datasheet
(SBOS547C) and MicroPython's machine.I2C API, and nothing in this repository can execute it: CI has
no MicroPython. docs/studies/so101-power-trace.md is the multimeter check it must pass before a
trial reads its numbers.

Copy it to the Pico as main.py (for example `mpremote cp ina226_pico.py :main.py`). It prints one
line per sample,

    <counter>,<bus_raw>,<shunt_raw>,<current_raw>

the sample-slot counter and the raw Bus Voltage (02h), Shunt Voltage (01h) and Current (04h)
registers, plus a "#ina226 key=value ..." line about once a second naming the calibration it
programmed. `provael power-trace` on the host converts the registers and checks that line against
its own --shunt-ohm and --max-current-a. A slot the loop falls behind on is skipped, not
back-filled, so the host sees it as a gap in the counter.

String formatting is %-style throughout because every MicroPython port has it.
"""

import sys
import time

from machine import I2C, Pin

# The two constants the calibration is computed from; the host is given the same two. The common
# breakout's 0.1 ohm shunt reaches the 81.92 mV shunt full scale at 0.8192 A, far below what six
# servos draw: the servo bus needs a shunt of 2 milliohm or less, rated to 20 A.
SHUNT_OHM = 0.002
MAX_CURRENT_A = 20.0

# Datasheet Equation 2, then Equation 1:
#   Current_LSB = MAX_CURRENT_A / 2**15                       amperes per Current Register LSB
#   CAL         = trunc(0.00512 / (Current_LSB * SHUNT_OHM))   the 15-bit Calibration Register
# 0.002 ohm and 20 A give Current_LSB = 610.35 uA and CAL = 4194.
CURRENT_LSB_A = MAX_CURRENT_A / 32768
CAL = int(0.00512 / (CURRENT_LSB_A * SHUNT_OHM))

SAMPLE_HZ = 500
# Configuration Register (00h): bit 14 at its power-on 1, AVG 000 (one sample), bus and shunt
# conversion times 011 (588 us each), MODE 111 (shunt and bus, continuous). One conversion pair
# takes 1.176 ms, inside the 2 ms sample period at 500 Hz.
CONFIG = 0x4000 | (0b000 << 9) | (0b011 << 6) | (0b011 << 3) | 0b111  # 0x40DF
META_EVERY = SAMPLE_HZ  # one "#ina226" line per META_EVERY samples, about once a second

I2C_ID, SDA_PIN, SCL_PIN, I2C_HZ = 0, 4, 5, 400000  # GP4 / GP5 are I2C0's SDA / SCL
ADDRESS = 0x40  # A0 and A1 both tied to GND
REG_CONFIG, REG_SHUNT, REG_BUS, REG_CURRENT, REG_CAL = 0x00, 0x01, 0x02, 0x04, 0x05
REG_MANUFACTURER, TI = 0xFE, 0x5449

i2c = I2C(I2C_ID, sda=Pin(SDA_PIN), scl=Pin(SCL_PIN), freq=I2C_HZ)


def read_u16(reg):
    data = i2c.readfrom_mem(ADDRESS, reg, 2)
    return (data[0] << 8) | data[1]


def read_s16(reg):
    value = read_u16(reg)
    return value - 0x10000 if value & 0x8000 else value


def write_u16(reg, value):
    i2c.writeto_mem(ADDRESS, reg, bytes((value >> 8, value & 0xFF)))


def setup():
    if not 0 < CAL <= 0x7FFF:
        raise ValueError("CAL %d does not fit the 15-bit Calibration Register" % CAL)
    if read_u16(REG_MANUFACTURER) != TI:
        raise RuntimeError("no INA226 at 0x%02X: Manufacturer ID is not 0x5449" % ADDRESS)
    write_u16(REG_CONFIG, 0x8000)  # RST: back to power-on values
    time.sleep_ms(1)
    write_u16(REG_CONFIG, CONFIG)
    write_u16(REG_CAL, CAL)
    if read_u16(REG_CAL) != CAL:
        raise RuntimeError("the Calibration Register did not read back as written")


def main():
    setup()
    meta = "#ina226 shunt_ohm=%s max_current_a=%s cal=%d config=0x%04X sample_hz=%d\n" % (
        SHUNT_OHM, MAX_CURRENT_A, CAL, CONFIG, SAMPLE_HZ,
    )
    period_us = 1000000 // SAMPLE_HZ
    write = sys.stdout.write
    slot, since_meta, due = 0, META_EVERY, time.ticks_us()
    while True:
        late = time.ticks_diff(time.ticks_us(), due)
        if late < 0:
            time.sleep_us(-late)
        elif late >= period_us:  # behind by whole slots: skip them, and the counter shows the gap
            missed = late // period_us
            slot += missed
            due = time.ticks_add(due, missed * period_us)
        if since_meta >= META_EVERY:
            write(meta)
            since_meta = 0
        bus, shunt, current = read_u16(REG_BUS), read_s16(REG_SHUNT), read_s16(REG_CURRENT)
        write("%d,%d,%d,%d\n" % (slot, bus, shunt, current))
        since_meta += 1
        slot += 1
        due = time.ticks_add(due, period_us)


main()
