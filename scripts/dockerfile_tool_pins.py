#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Print the tools the Dockerfiles pin as requirement lines, so pip-audit can audit them.

WHAT WENT WRONG. Both images were built with uv 0.9.18 from 0.33.0 to 0.50.0, and uv 0.9.18 has
three advisories (CVE-2026-119327, CVE-2026-114109, CVE-2026-114110). ci.yml audits `uv export` of
the lock, and uv is not in the lock: it is a tool the Dockerfiles copy in from
`ghcr.io/astral-sh/uv`, pinned by a digest that said nothing about its version. No lane saw it.

WHAT THIS DOES. It reads `Dockerfile` and `Dockerfile.gpu` (or the paths given), finds every `FROM`
and `COPY --from=` that names a tool image in :data:`TOOL_IMAGES`, and prints one `name==version`
line per tool, deduplicated, taking the version from the pin itself:

    ghcr.io/astral-sh/uv:0.13.14@sha256:<64 hex>   ->   uv==0.13.14

It exits 1, printing one line per problem to stderr, on a tool pin with no version in its tag (a
digest alone, a bare name, an `${ARG}`), a tool pin with no digest, the files pinning one tool at
two versions, and files that pin no tool at all (an empty requirements file would audit nothing and
pass). Text only: no network, no Docker. tests/test_dockerfile_tool_pins.py holds it.

    python scripts/dockerfile_tool_pins.py > audit-images.txt
    python scripts/dockerfile_tool_pins.py path/to/Dockerfile ...
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

#: The files the images are built from.
DEFAULT_DOCKERFILES = (ROOT / "Dockerfile", ROOT / "Dockerfile.gpu")

#: Tool image -> the PyPI name its version is published under, which is what pip-audit looks up.
TOOL_IMAGES = {"ghcr.io/astral-sh/uv": "uv"}

#: A tag that carries a release: `0.13.14`, or a variant of one such as `0.13.14-trixie-slim`.
VERSION_TAG = re.compile(r"^(\d+\.\d+\.\d+)(?:-[\w.-]+)?$")
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")


@dataclass(frozen=True)
class Pin:
    """One tool image reference, where it was found, and the version its tag names."""

    package: str
    version: str | None
    where: str


def _instructions(path: Path) -> list[tuple[int, str]]:
    """(first line number, text) per instruction, continuations joined and comments dropped."""
    out: list[tuple[int, str]] = []
    parts: list[str] = []
    start = 0
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if line.startswith("#") or (not line and not parts):
            continue
        if not parts:
            start = number
        parts.append(line.removesuffix("\\").strip())
        if not line.endswith("\\"):
            out.append((start, " ".join(p for p in parts if p)))
            parts = []
    if parts:
        out.append((start, " ".join(p for p in parts if p)))
    return out


def _image_ref(instruction: str) -> str | None:
    """The image a FROM builds on, or the image a COPY --from copies out of."""
    words = instruction.split()
    keyword = words[0].upper()
    if keyword == "FROM":
        images = [word for word in words[1:] if not word.startswith("--")]
        return images[0] if images else None
    if keyword == "COPY":
        for word in words[1:]:
            if word.lower().startswith("--from="):
                return word.split("=", 1)[1]
    return None


def _split(ref: str) -> tuple[str, str | None, str | None]:
    """(name, tag, digest) of an image reference; a registry port is not read as a tag."""
    name, _, digest = ref.partition("@")
    tag = None
    if ":" in name.rsplit("/", 1)[-1]:
        name, tag = name.rsplit(":", 1)
    return name, tag, digest or None


def read_pins(path: Path) -> tuple[list[Pin], list[str]]:
    """Every tool pin in one Dockerfile, and one problem line per pin that cannot be audited."""
    pins: list[Pin] = []
    problems: list[str] = []
    for number, instruction in _instructions(path):
        ref = _image_ref(instruction)
        if ref is None:
            continue
        name, tag, digest = _split(ref)
        package = TOOL_IMAGES.get(name)
        if package is None:
            continue
        where = f"{path.name}:{number}"
        match = VERSION_TAG.match(tag or "")
        if match is None:
            problems.append(
                f"{where}: `{ref}` names no {package} version in its tag, so it cannot be audited; "
                f"pin it as {name}:<version>@sha256:<index digest>"
            )
        if digest is None or not DIGEST.match(digest):
            problems.append(f"{where}: `{ref}` is not pinned by a sha256 digest")
        pins.append(Pin(package, match.group(1) if match else None, where))
    return pins, problems


def collect(paths: list[Path]) -> tuple[list[str], list[str]]:
    """The requirement lines for every tool the files pin, and every problem found."""
    pins: list[Pin] = []
    problems: list[str] = []
    for path in paths:
        try:
            found, wrong = read_pins(path)
        except OSError as exc:
            problems.append(f"cannot read {path}: {exc}")
            continue
        pins += found
        problems += wrong
    if not pins and not problems:
        names = ", ".join(sorted(TOOL_IMAGES))
        problems.append(f"no pin of {names} found in {', '.join(p.name for p in paths)}")
    versions: dict[str, dict[str, list[str]]] = {}
    for pin in pins:
        if pin.version is not None:
            versions.setdefault(pin.package, {}).setdefault(pin.version, []).append(pin.where)
    for package, seen in sorted(versions.items()):
        if len(seen) > 1:
            listed = "; ".join(f"{v} at {', '.join(at)}" for v, at in sorted(seen.items()))
            problems.append(f"{package} is pinned at {len(seen)} versions: {listed}")
    lines = [f"{package}=={version}" for package, seen in versions.items() for version in seen]
    return sorted(lines), problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Print the tool versions the Dockerfiles pin, in requirements format."
    )
    parser.add_argument(
        "dockerfiles",
        nargs="*",
        type=Path,
        help="Dockerfiles to read; default: Dockerfile and Dockerfile.gpu at the repo root",
    )
    args = parser.parse_args(argv)
    lines, problems = collect(list(args.dockerfiles) or list(DEFAULT_DOCKERFILES))
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        return 1
    for line in lines:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
