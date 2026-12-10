#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Build the wheel twice from this checkout and fail unless the two are byte-identical.

WHY. A reader who rebuilds a release wheel from its tag can only compare it with the published one
if the build is a function of the source. hatchling writes zip timestamps from
``SOURCE_DATE_EPOCH``, and both builds here set it to the commit time of ``HEAD``, so what is left
to differ is anything the build reads from the machine: the clock, the time zone, the order a
directory lists in. The second build runs in another time zone to make the first two visible.

WHAT IT DOES NOT SHOW. Two builds on one runner with one hatchling. A rebuild elsewhere with another
build-backend version is a different question, and this does not answer it.

    python scripts/check_reproducible_wheel.py          # make check-reproducible-wheel
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

#: The time zones the two builds run in. Different on purpose.
ZONES = ("UTC", "Asia/Kolkata")


def commit_epoch() -> str:
    """``SOURCE_DATE_EPOCH`` as the caller set it, else the commit time of ``HEAD``."""
    preset = os.environ.get("SOURCE_DATE_EPOCH")
    if preset:
        return preset
    out = subprocess.run(
        ["git", "log", "-1", "--format=%ct"],  # noqa: S607 - fixed argv, git on PATH
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    return out.stdout.strip()


def build(out_dir: Path, epoch: str, zone: str) -> Path:
    """Build one wheel into ``out_dir`` and return its path."""
    env = {**os.environ, "SOURCE_DATE_EPOCH": epoch, "TZ": zone}
    subprocess.run(
        ["uv", "build", "--wheel", "--out-dir", str(out_dir)],  # noqa: S607 - fixed argv
        cwd=ROOT, check=True, env=env,
    )
    (wheel,) = out_dir.glob("*.whl")
    return wheel


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def differing_members(a: Path, b: Path) -> list[str]:
    """Names of the archive members whose bytes or zip metadata differ, for the failure message."""
    with zipfile.ZipFile(a) as za, zipfile.ZipFile(b) as zb:
        infos_a = {i.filename: i for i in za.infolist()}
        infos_b = {i.filename: i for i in zb.infolist()}
        names = sorted(set(infos_a) | set(infos_b))
        out: list[str] = []
        for name in names:
            ia, ib = infos_a.get(name), infos_b.get(name)
            if ia is None or ib is None:
                out.append(f"{name}: in one wheel only")
            elif (ia.date_time, ia.external_attr) != (ib.date_time, ib.external_attr):
                out.append(f"{name}: zip metadata differs")
            elif za.read(name) != zb.read(name):
                out.append(f"{name}: contents differ")
        if not out and [i.filename for i in za.infolist()] != [i.filename for i in zb.infolist()]:
            out.append("member order differs")
        return out


def main() -> int:
    epoch = commit_epoch()
    with tempfile.TemporaryDirectory(prefix="provael-repro-") as tmp:
        wheels = [build(Path(tmp) / zone.replace("/", "_"), epoch, zone) for zone in ZONES]
        digests = [sha256(w) for w in wheels]
        for zone, wheel, digest in zip(ZONES, wheels, digests, strict=True):
            print(f"{digest}  {wheel.name}  (TZ={zone}, SOURCE_DATE_EPOCH={epoch})")
        if digests[0] == digests[1]:
            print("reproducible: the two wheels are byte-identical")
            return 0
        print("NOT reproducible:", file=sys.stderr)
        for line in differing_members(*wheels):
            print(f"  {line}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
