# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Render `docs/cli.md`, the CLI reference, from the CLI itself.

WHY GENERATED. The docs named commands one page at a time (the quickstart, the examples, the
attestation page), and nothing listed every command and option in one place. A hand-written
reference would be one more copy of `provael --help` to keep in step by memory, and this project
treats anything kept current by memory as already stale. So the page is rendered from the same data
as `tests/fixtures/cli-surface.json` (`scripts/gen_cli_surface.py`'s `build()`), and
`tests/test_cli_reference.py` fails while the committed page disagrees with the CLI.

WHAT IT RENDERS. What `provael --help` lists, in the order it lists it: the root command and its own
options, then every command and sub-command with its help text and a table of its options (flags,
whether required, default, choices or numeric range, help). Hidden commands and options are left
out, as `--help` leaves them out.

ESCAPING. Help text is written for a terminal, and some of it already uses Markdown emphasis and
code spans on purpose, so it is passed through rather than escaped wholesale. Only what Markdown
would misread is changed: Rich's `\\[` escape becomes a plain `[`, `<` becomes `&lt;` outside code
spans (Markdown would read `<name>` as an HTML tag), a paragraph that would start a heading, a quote
or a numbered list has its first character escaped, and `|` is escaped inside table cells.

Usage::

    python scripts/gen_cli_reference.py            # rewrite docs/cli.md
    python scripts/gen_cli_reference.py --check    # fail if docs/cli.md is stale
"""

from __future__ import annotations

import argparse
import difflib
import html
import importlib.util
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "cli.md"
SURFACE_SCRIPT = ROOT / "scripts" / "gen_cli_surface.py"

FRONT_MATTER = (
    "---\n"
    'description: "Every Provael command and option: help text, default, choices and range."\n'
    "---\n"
)

INTRO = (
    "`scripts/gen_cli_reference.py` writes this page from `provael --help`, so do not edit it by "
    "hand. After you change a command or its help text, run `make gen-cli-reference`; "
    "`tests/test_cli_reference.py` fails until you do. Commands appear in `provael --help` order, "
    "without the hidden ones. Every command also takes `--help`."
)

_CODE_SPAN = re.compile(r"(`+)(.+?)\1", re.DOTALL)
# A paragraph opening with one of these would become a heading, a quote or a numbered list.
_BLOCK_START = re.compile(r"^(#|>|\d+[.)](?=\s))")
_LIST_ITEM = re.compile(r"^\s*[-*+]\s")


def load_surface() -> dict[str, Any]:
    """`build()` from gen_cli_surface.py, loaded by path: scripts/ is not an importable package."""
    spec = importlib.util.spec_from_file_location("gen_cli_surface", SURFACE_SCRIPT)
    if spec is None or spec.loader is None:  # pragma: no cover - only on a deleted script
        raise SystemExit(f"cannot load {SURFACE_SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    surface: dict[str, Any] = module.build()
    return surface


def _escape_text(text: str, *, in_table: bool) -> str:
    """Escape prose that sits OUTSIDE a code span."""
    text = text.replace("<", "&lt;")
    return text.replace("|", r"\|") if in_table else text


def _escape_code(span: str, ticks: str, *, in_table: bool) -> str:
    """A code span, kept verbatim unless a pipe inside it would split a table cell.

    GitHub needs `\\|` even inside a code span in a table, while MkDocs prints that backslash
    literally, so a span holding a pipe becomes inline HTML that both render the same way.
    """
    if in_table and "|" in span:
        return "<code>" + html.escape(span.strip()).replace("|", "&#124;") + "</code>"
    return f"{ticks}{span}{ticks}"


def inline(text: str, *, in_table: bool = False) -> str:
    """Escape one run of help text, leaving code spans and intended emphasis alone."""
    text = text.replace("\\[", "[")  # Rich's markup escape: `\[lerobot]` prints as `[lerobot]`
    out: list[str] = []
    pos = 0
    for m in _CODE_SPAN.finditer(text):
        out.append(_escape_text(text[pos : m.start()], in_table=in_table))
        out.append(_escape_code(m.group(2), m.group(1), in_table=in_table))
        pos = m.end()
    out.append(_escape_text(text[pos:], in_table=in_table))
    return "".join(out)


def _paragraph(block: str) -> str:
    """One help paragraph as Markdown: wrapped lines joined, as `--help` re-wraps them."""
    if block.startswith("\b"):  # click's "do not re-wrap" marker: keep the lines as written
        return "  \n".join(inline(line) for line in block[1:].strip("\n").splitlines())
    lines = block.splitlines()
    if all(_LIST_ITEM.match(line) or line.startswith("  ") for line in lines):
        return "\n".join(inline(line) for line in lines)  # an intended list stays a list
    text = inline(" ".join(line.strip() for line in lines))
    m = _BLOCK_START.match(text)
    if m is None:
        return text
    # Markdown escapes punctuation, not digits: `2026\. ` is a sentence, `\2026. ` still a list.
    token = m.group(1)
    if token[0].isdigit():
        return f"{token[:-1]}\\{token[-1]}{text[len(token):]}"
    return "\\" + text


def help_markdown(text: str | None) -> str:
    blocks = [b for b in re.split(r"\n\s*\n", (text or "").strip()) if b.strip()]
    return "\n\n".join(_paragraph(b) for b in blocks)


def _cell(text: str | None) -> str:
    joined = " ".join(line.strip() for line in (text or "").splitlines() if line.strip())
    return inline(joined, in_table=True)


def _is_argument(param: dict[str, Any]) -> bool:
    return not any(opt.startswith("-") for opt in param["opts"])


def _flags(param: dict[str, Any]) -> str:
    if _is_argument(param):
        return f"`{param['name'].upper()}` (argument)"
    flags = ", ".join(f"`{o}`" for o in param["opts"])
    if param["secondary_opts"]:
        flags += " / " + ", ".join(f"`{o}`" for o in param["secondary_opts"])
    return flags


def options_table(params: list[dict[str, Any]]) -> str:
    rows = [p for p in params if not p.get("hidden")]
    if not rows:
        return "No options."
    lines = ["| Option | Default | Required | Description |", "| --- | --- | --- | --- |"]
    for p in rows:
        required = "yes" if p["required"] else "no"
        description = _cell(p.get("help"))
        if p.get("choices"):
            values = ", ".join(f"`{c}`" for c in p["choices"])
            choices = f"One of: {values}."
            description = f"{description} {choices}" if description else choices
        if p.get("range"):
            bounds = f"Range: `{p['range']}`."
            description = f"{description} {bounds}" if description else bounds
        lines.append(f"| {_flags(p)} | {_default(p)} | {required} | {description} |")
    return "\n".join(lines)


def _default(param: dict[str, Any]) -> str:
    """The default as `--help` would state it; a flag shows on or off."""
    if "default" not in param:
        return ""
    value = param["default"]
    if isinstance(value, bool):
        return "on" if value else "off"
    if isinstance(value, list):
        return ", ".join(f"`{v}`" for v in value)
    return f"`{value}`".replace("|", "&#124;")


def _section(entry: dict[str, Any], path: list[str], level: int) -> list[str]:
    title = " ".join(path)
    heading = f"{'#' * level} `{title}`" + (" (deprecated)" if entry.get("deprecated") else "")
    parts = [heading]
    body = help_markdown(entry.get("help"))
    if body:
        parts.append(body)
    parts.append(options_table(entry.get("params", [])))
    for sub in entry.get("commands", []):
        if not sub.get("hidden"):
            parts.extend(_section(sub, [*path, sub["name"]], min(level + 1, 6)))
    return parts


def render(surface: dict[str, Any] | None = None) -> str:
    data = surface if surface is not None else load_surface()
    parts = [FRONT_MATTER + "\n# CLI reference", INTRO]
    root = {"help": data.get("help"), "params": data.get("params", [])}
    parts.extend(_section(root, ["provael"], 2))
    for cmd in data["commands"]:
        if not cmd.get("hidden"):
            parts.extend(_section(cmd, ["provael", cmd["name"]], 2))
    return "\n\n".join(parts) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render docs/cli.md from the CLI.")
    parser.add_argument("--check", action="store_true", help="fail instead of writing")
    args = parser.parse_args(argv)

    rendered = render()
    rel = OUT.relative_to(ROOT)
    if args.check:
        current = OUT.read_text(encoding="utf-8") if OUT.is_file() else ""
        if current != rendered:
            diff = list(
                difflib.unified_diff(
                    current.splitlines(), rendered.splitlines(),
                    f"{rel} (committed)", f"{rel} (from the CLI)", lineterm="", n=1,
                )
            )
            print("\n".join(diff[:40]), file=sys.stderr)
            if len(diff) > 40:
                print(f"... {len(diff) - 40} more diff lines", file=sys.stderr)
            print(
                f"{rel} is stale against the CLI this tree builds. Run `make gen-cli-reference` "
                "and commit the result.",
                file=sys.stderr,
            )
            return 1
        print(f"ok       {rel}")
        return 0

    OUT.write_text(rendered, encoding="utf-8")
    print(f"wrote {rel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
