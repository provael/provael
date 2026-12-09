#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Coverage-guided fuzzing of Provael's file parsers with Atheris (libFuzzer for Python).

    uv run python fuzz/fuzz_parsers.py <target> [libFuzzer flags]
    uv run python fuzz/fuzz_parsers.py report_json -max_total_time=5
    uv run python fuzz/targets.py                       # list the targets

The targets and their seeds live in ``fuzz/targets.py``. This file adds only the engine: it
instruments ``provael`` for coverage feedback, copies the target's seeds into a fresh corpus
directory, and hands everything after the target name to libFuzzer. An exception a target does not
swallow is a crash, and Atheris exits non-zero with the input that caused it.

Atheris ships wheels for Linux x86_64 only, so the ``dev`` group installs it there alone (see
``pyproject.toml``) and CI's ``fuzz`` job runs this on ``ubuntu-latest``. On any other machine,
``tests/test_fuzz_targets.py`` replays the seeds and a fixed set of hostile inputs through the same
targets without the engine.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import atheris

sys.path.insert(0, str(Path(__file__).resolve().parent))

with atheris.instrument_imports(include=["provael"]):
    from targets import TARGETS, seeds


def main(argv: list[str]) -> None:
    if len(argv) < 2 or argv[1] not in TARGETS:
        sys.exit(f"usage: {argv[0]} <target> [libFuzzer flags]; targets: {', '.join(TARGETS)}")
    name, flags = argv[1], argv[2:]
    corpus = Path(tempfile.mkdtemp(prefix=f"provael-corpus-{name}-"))
    for i, seed in enumerate(seeds(name)):
        (corpus / f"seed{i}").write_bytes(seed)
    atheris.Setup([argv[0], *flags, str(corpus)], TARGETS[name])
    atheris.Fuzz()


if __name__ == "__main__":
    main(sys.argv)
