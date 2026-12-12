#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Fail if any relative markdown link does not resolve CASE-EXACTLY against the git index.

WHY THE GIT INDEX AND NOT THE FILESYSTEM. macOS and Windows ship case-insensitive filesystems, so
``open("docs/TOP10.md")`` succeeds locally when the tracked file is ``docs/top10.md``. github.com
serves from a case-SENSITIVE store and returns 404. A local check therefore passes on exactly the
links that are broken for every visitor, which is the whole failure mode this script exists to
catch — and it is invisible to the author, by construction.

``git ls-files`` returns the tracked names with their real case, so comparing against that set
reproduces what github.com will do.

Directory targets (``examples/``, ``../adapters/``) are valid: GitHub renders a directory listing.
They are matched against the set of directories implied by tracked files rather than against the
files themselves.

ANCHORS. A relative link to a tracked ``.md`` file may carry ``#anchor``. The anchor must be the
slug of a heading in that file. Two renderers matter here, and they disagree on headings whose
punctuation separates two spaces: github.com keeps one hyphen per space (``EAI01 — Policy`` becomes
``eai01--policy``), while MkDocs/Python-Markdown collapses the run (``eai01-policy``). Files under
``docs/`` are published through MkDocs, everything else only through github.com, so ``docs/``
anchors are accepted when EITHER rule produces them and other files need the github.com slug.
Repeated headings take a suffix in both rules (``setup-1`` on github.com, ``setup_1`` in MkDocs),
and both are accepted. Pure ``#anchor`` links (same page) and anchors on directory targets are not
checked: they are not links to a tracked ``.md`` file.

Run:  uv run python scripts/check_links.py
"""

from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys

#: ``[text](target)`` with an optional ``#anchor``. Both parts are captured: the path is matched
#: case-exactly against the git index, and the anchor against the target file's heading slugs.
LINK = re.compile(r"\[[^\]]*\]\(([^)#\s]+)?(?:#([^)\s]*))?\)")

#: ``# Heading`` (ATX). Setext headings (``===`` / ``---`` underlines) are picked up separately.
ATX = re.compile(r"^ {0,3}(#{1,6})\s+(.*)$")
SETEXT = re.compile(r"^ {0,3}(=+|-{2,})\s*$")

#: Both rules drop punctuation but keep word characters (letters, digits, underscore) and hyphens.
PUNCTUATION = re.compile(r"[^\w\s-]")
#: MkDocs/Python-Markdown then collapses every run of spaces and hyphens into one hyphen.
SEPARATOR_RUN = re.compile(r"[-\s]+")


def _plain_heading(line: str) -> str:
    """Heading text with inline markup removed, so it slugs like the rendered heading."""
    text = re.sub(r"`([^`]*)`", r"\1", line)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return text.strip()


def _mkdocs_slug(heading: str) -> str:
    """Python-Markdown's ``toc`` slug: collapse the separator run instead of repeating it."""
    stripped = PUNCTUATION.sub("", heading.lower())
    return SEPARATOR_RUN.sub("-", stripped).strip("-")


def heading_slugs(path: str, mkdocs: bool) -> set[str]:
    """Every anchor the headings of ``path`` can produce, under the rules that render it."""
    text = pathlib.Path(path).read_text(encoding="utf-8")
    headings: list[str] = []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = ATX.match(line)
        if m:
            headings.append(_plain_heading(m.group(2)))
            continue
        if i + 1 < len(lines) and SETEXT.match(lines[i + 1]) and line.strip():
            headings.append(_plain_heading(line))
    slugs: set[str] = set()
    seen: dict[str, int] = {}
    for heading in headings:
        bases = {PUNCTUATION.sub("", heading.lower()).replace(" ", "-")}
        if mkdocs:
            bases.add(_mkdocs_slug(heading))
        for base in bases:
            count = seen.get(base, 0)
            seen[base] = count + 1
            slugs.add(base)
            if count:
                # github.com: ``setup-1``; MkDocs/Python-Markdown: ``setup_1``.
                slugs.add(f"{base}-{count}")
                slugs.add(f"{base}_{count}")
    return slugs

#: Not our problem: external URLs need the network (and rate-limit), and mailto has no path.
EXTERNAL = ("http://", "https://", "mailto:", "#")


def tracked_paths() -> tuple[set[str], set[str]]:
    """Every tracked file, and every directory those files imply, with git's exact casing."""
    out = subprocess.run(
        ["git", "ls-files"], capture_output=True, text=True, check=True
    ).stdout.split("\n")
    files = {line for line in out if line}
    dirs: set[str] = set()
    for f in files:
        parent = pathlib.PurePosixPath(f).parent
        while str(parent) not in (".", ""):
            dirs.add(str(parent))
            parent = parent.parent
    return files, dirs


def broken_links() -> list[str]:
    files, dirs = tracked_paths()
    markdown = subprocess.run(
        ["git", "ls-files", "*.md"], capture_output=True, text=True, check=True
    ).stdout.split()
    bad: list[str] = []
    for md in markdown:
        base = os.path.dirname(md)
        text = pathlib.Path(md).read_text(encoding="utf-8")
        for lineno, line in enumerate(text.splitlines(), 1):
            for target, anchor in LINK.findall(line):
                if not target or target.startswith(EXTERNAL):
                    continue  # same-page (``#anchor``), external and mailto links
                # normpath collapses "..", which PurePosixPath does NOT — without it every
                # "../top10.md" reads as a miss and the check drowns in false positives.
                resolved = os.path.normpath(os.path.join(base, target.rstrip("/")))
                if resolved not in files and resolved not in dirs:
                    bad.append(f"{md}:{lineno}: {target} -> {resolved}")
                    continue  # the path is broken already; its anchor cannot be judged
                if not anchor or not resolved.endswith(".md"):
                    continue  # a directory or non-markdown target has no headings
                within_docs = resolved == "docs" or resolved.startswith("docs/")
                if anchor.lower() in heading_slugs(resolved, within_docs):
                    continue
                bad.append(
                    f"{md}:{lineno}: {target}#{anchor} -> no heading in {resolved} has that anchor"
                )
    return bad


def main() -> int:
    bad = broken_links()
    if not bad:
        print("link check: all relative markdown links resolve case-exactly against the git index")
        return 0
    print(f"link check: {len(bad)} broken relative link(s)\n", file=sys.stderr)
    for item in bad:
        print(f"  {item}", file=sys.stderr)
    print(
        "\nNote: a case-only mismatch passes on macOS/Windows and 404s on github.com.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
