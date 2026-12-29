#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Fail when the plugin's separate repository no longer matches ``plugins/provael/``.

WHY THERE ARE TWO COPIES. Anthropic's plugin directory stops validating a repository whose archive
is over 50 MiB. This one was 48.2 MiB on 28 December 2026, most of it ``results/``, and it grows
with each committed run. So ``provael/provael-plugin`` holds the plugin files alone.

WHICH COPY WINS. This repository's. The mirror is never edited by hand: change
``plugins/provael/`` here, then copy the folder and ``LICENSE`` to the root of the mirror. A release
changes the plugin's version, so each release needs that copy too.

The check wants the same files with the same bytes, and nothing extra: a skill that exists only in
the mirror would reach people who install from the directory without ever being reviewed here.

    python scripts/check_plugin_mirror.py --mirror <checkout of provael/provael-plugin>
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _tree(folder: Path) -> dict[str, Path]:
    """Every file under ``folder`` by relative path, without Git's own directory."""
    return {
        path.relative_to(folder).as_posix(): path
        for path in folder.rglob("*")
        if (path.is_file() or path.is_symlink())
        and path.relative_to(folder).parts[0] != ".git"
        and path.name != ".DS_Store"
    }


def differences(root: Path, mirror: Path) -> list[str]:
    """What the mirror is missing, holds extra or holds changed, one line each."""
    ours = _tree(root / "plugins" / "provael")
    if not ours:
        return ["plugins/provael/ holds no files, so there is nothing to compare"]
    ours["LICENSE"] = root / "LICENSE"
    theirs = _tree(mirror)
    problems = [f"missing from the mirror: {name}" for name in sorted(ours.keys() - theirs.keys())]
    problems += [f"only in the mirror: {name}" for name in sorted(theirs.keys() - ours.keys())]
    for name in sorted(ours.keys() & theirs.keys()):
        if theirs[name].is_symlink() or ours[name].read_bytes() != theirs[name].read_bytes():
            problems.append(f"differs: {name}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare the plugin with its mirror repository.")
    parser.add_argument("--mirror", type=Path, required=True, help="a checkout of the mirror")
    args = parser.parse_args(argv)
    if not args.mirror.is_dir():
        print(f"no such folder: {args.mirror}", file=sys.stderr)
        return 2
    problems = differences(ROOT, args.mirror)
    if problems:
        print("provael/provael-plugin does not match plugins/provael/:")
        for problem in problems:
            print(f"  {problem}")
        print("This repository is the source: copy plugins/provael/ and LICENSE to the mirror.")
        return 1
    print("provael/provael-plugin matches plugins/provael/ and LICENSE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
