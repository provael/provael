# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Every message ``docs/troubleshooting.md`` quotes must still exist in Provael's source.

The page is useful only while a reader can search it for the line on their screen. A message
reworded in ``src/`` leaves the page quoting text that no longer prints, and nothing else notices:
the docs build passes, every link resolves, and the entry quietly stops matching anything.

THE MARKER. A fenced block whose info string is exactly ``text`` quotes a Provael message; the
page's opening comment says so, and nothing else on the page uses that info string (commands are
``bash``, and text printed by other software, which is not Provael's to keep, is ``output``).

THE MATCH. Each line of a quoted block is checked on its own, because Provael assembles some
messages at run time from parts (a head line, one line per problem, a tail) that live in separate
literals. ``<name>`` stands for a value filled in at run time; the line is split there, and every
static fragment of :data:`MIN_FRAGMENT` characters or more must occur, in order, inside ONE string
literal, f-string or ``+`` chain of ``src/provael``. Literals are read with :mod:`ast`, so implicit
concatenation across source lines is already joined. An f-string's interpolations become a
separator no fragment can match across, except a bare module-level string constant
(``{CHECKPOINT_CONFIG}``), which is substituted, so the page can quote ``config.json`` as the user
sees it. A message built with ``+`` (``"; ".join(problems) + ". The checkpoint needs ..."``) is
read as one text the same way, its non-literal operands as separators. Whitespace runs collapse to
one space on both sides, and Rich style tags (``[yellow]``, ``[/bold]``) are dropped from the
source side, since they never reach the terminal as text.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterable, Iterator
from functools import cache
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
PAGE = REPO / "docs" / "troubleshooting.md"
SRC = REPO / "src" / "provael"

#: The fence info string that marks a quoted Provael message.
MARKER = "text"
#: A static fragment shorter than this is too common to identify a message, so it is not checked.
MIN_FRAGMENT = 4
#: Each quoted block must carry at least this many characters of checked text: a block of nothing
#: but placeholders would pass while checking nothing.
MIN_CHECKED = 12
#: The page quotes far more than this; fewer blocks means the fence extraction broke.
MIN_BLOCKS = 80

#: Stands in for an interpolation that could not be resolved. Never occurs in page text.
_HOLE = "\x00"
_PLACEHOLDER = re.compile(r"<[^<>\n]+>")
_STYLE = r"(?:bold|dim|italic|underline|red|green|yellow|cyan|magenta|blue|white)"
_RICH_TAG = re.compile(rf"\[/\]|\[/?(?:{_STYLE} )?{_STYLE}\]")
_FENCE_OPEN = re.compile(r"^(\s*)```(.*)$")


def _normalise(text: str) -> str:
    """Drop Rich style tags and collapse every whitespace run to one space."""
    return " ".join(_RICH_TAG.sub("", text).split())


# ---------------------------------------------------------------------------------------------
# the source side
# ---------------------------------------------------------------------------------------------


def _module_constants(trees: Iterable[ast.Module]) -> dict[str, str]:
    """Module-level ``NAME = "text"`` bindings, by name, across every module given.

    A name bound to two different strings in two modules is dropped: which one an f-string meant
    cannot be decided without following imports, and a wrong guess would pass a stale quote.
    """
    seen: dict[str, set[str]] = {}
    for tree in trees:
        for node in tree.body:
            target: ast.expr | None = None
            value: ast.expr | None = None
            if isinstance(node, ast.Assign) and len(node.targets) == 1:
                target, value = node.targets[0], node.value
            elif isinstance(node, ast.AnnAssign):
                target, value = node.target, node.value
            if (
                isinstance(target, ast.Name)
                and isinstance(value, ast.Constant)
                and isinstance(value.value, str)
            ):
                seen.setdefault(target.id, set()).add(value.value)
    return {name: next(iter(values)) for name, values in seen.items() if len(values) == 1}


def _interpolation(node: ast.FormattedValue, constants: dict[str, str]) -> str:
    """The text a resolvable ``{CONSTANT}`` / ``{CONSTANT!r}`` prints, else :data:`_HOLE`."""
    if node.format_spec is not None or not isinstance(node.value, ast.Name):
        return _HOLE
    value = constants.get(node.value.id)
    if value is None:
        return _HOLE
    if node.conversion in (-1, ord("s")):
        return value
    if node.conversion == ord("r"):
        return repr(value)
    return _HOLE


def _joined(node: ast.JoinedStr, constants: dict[str, str]) -> str:
    """An f-string's constant text, each interpolation resolved or left as a hole."""
    parts: list[str] = []
    for value in node.values:
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            parts.append(value.value)
        elif isinstance(value, ast.FormattedValue):
            parts.append(_interpolation(value, constants))
    return "".join(parts)


def _text(node: ast.expr, constants: dict[str, str]) -> str:
    """The text of a string expression: a literal, an f-string, or a ``+`` chain of them.

    Any other operand of a ``+`` chain (``"; ".join(problems)``, a variable) is a hole.
    """
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return _joined(node, constants)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _text(node.left, constants) + _text(node.right, constants)
    return _HOLE


def _literals(tree: ast.AST, constants: dict[str, str]) -> Iterator[str]:
    """Every string literal, f-string and ``+`` chain of them in ``tree``, as its text."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            yield node.value
        elif isinstance(node, ast.JoinedStr):
            yield _joined(node, constants)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            text = _text(node, constants)
            if text.strip(_HOLE):
                yield text


@cache
def source_literals() -> tuple[str, ...]:
    """Every literal in ``src/provael``, normalised, de-duplicated."""
    trees = [ast.parse(p.read_text(encoding="utf-8")) for p in sorted(SRC.rglob("*.py"))]
    constants = _module_constants(trees)
    found = {_normalise(lit) for tree in trees for lit in _literals(tree, constants)}
    return tuple(sorted(lit for lit in found if lit))


# ---------------------------------------------------------------------------------------------
# the page side
# ---------------------------------------------------------------------------------------------


def fenced_blocks(text: str) -> list[tuple[str, int, list[str]]]:
    """``(info string, first line number, content lines)`` for every fenced block in ``text``.

    Indented fences (inside a list item) are found too, and their indentation removed, so a quote
    cannot escape the check by sitting in a list.
    """
    blocks: list[tuple[str, int, list[str]]] = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        opened = _FENCE_OPEN.match(lines[i])
        if opened is None:
            i += 1
            continue
        indent, info = len(opened.group(1)), opened.group(2).strip()
        body: list[str] = []
        j = i + 1
        while j < len(lines) and lines[j].strip() != "```":
            body.append(lines[j][indent:] if lines[j][:indent].isspace() else lines[j])
            j += 1
        blocks.append((info, i + 1, body))
        i = j + 1
    return blocks


def quoted_messages() -> list[tuple[int, list[str]]]:
    """``(line number, lines)`` of every block the page marks as a quoted Provael message."""
    return [
        (number, body)
        for info, number, body in fenced_blocks(PAGE.read_text(encoding="utf-8"))
        if info == MARKER
    ]


def fragments(line: str) -> list[str]:
    """The static parts of a quoted line, split at its ``<name>`` placeholders."""
    parts = (part.strip() for part in _PLACEHOLDER.split(_normalise(line)))
    return [part for part in parts if len(part) >= MIN_FRAGMENT]


def _in_order(parts: list[str], literal: str) -> bool:
    position = 0
    for part in parts:
        found = literal.find(part, position)
        if found < 0:
            return False
        position = found + len(part)
    return True


def line_exists(line: str, literals: Iterable[str]) -> bool:
    """Whether every static fragment of ``line`` occurs, in order, inside one literal."""
    parts = fragments(line)
    if not parts:
        return True
    longest = max(parts, key=len)
    return any(longest in lit and _in_order(parts, lit) for lit in literals)


# ---------------------------------------------------------------------------------------------
# the tests
# ---------------------------------------------------------------------------------------------


def _block_id(block: tuple[int, list[str]]) -> str:
    number, body = block
    first = next((line.strip() for line in body if line.strip()), "")
    return f"L{number}:{first[:40]}"


@pytest.mark.parametrize("block", quoted_messages(), ids=_block_id)
def test_every_quoted_line_still_exists_in_the_source(block: tuple[int, list[str]]) -> None:
    number, body = block
    literals = source_literals()
    missing = [line for line in body if not line_exists(line, literals)]
    assert not missing, (
        f"docs/troubleshooting.md:{number} quotes text src/provael no longer contains:\n"
        + "\n".join(f"  {line}" for line in missing)
        + "\nUpdate the quote to what the source prints now, or remove the entry."
    )


@pytest.mark.parametrize("block", quoted_messages(), ids=_block_id)
def test_every_quoted_block_checks_something(block: tuple[int, list[str]]) -> None:
    number, body = block
    checked = sum(len(part) for line in body for part in fragments(line))
    assert checked >= MIN_CHECKED, (
        f"docs/troubleshooting.md:{number}: a `{MARKER}` block with {checked} characters of "
        "static text checks nothing; quote more of the message, or use another fence"
    )


def test_the_page_quotes_messages() -> None:
    """Non-vacuity: the extraction finds the page's quotes, and the page states its marker."""
    assert len(quoted_messages()) >= MIN_BLOCKS
    text = PAGE.read_text(encoding="utf-8")
    assert f"info string is exactly `{MARKER}`" in text.split("# Troubleshooting", 1)[0]


def test_no_fence_comes_close_to_the_marker_without_being_it() -> None:
    """``text title=...`` or ``Text`` would read as a quote to a person and skip the check."""
    infos = {info for info, _number, _body in fenced_blocks(PAGE.read_text(encoding="utf-8"))}
    near = {info for info in infos if info != MARKER and info.lower().startswith(MARKER)}
    assert not near, f"fence info strings that look like the marker but are not: {sorted(near)}"


def test_the_source_side_is_not_empty() -> None:
    literals = source_literals()
    assert len(literals) > 1000
    assert line_exists("--seeds and --episodes both set the total; pass only one", literals)


def test_a_fabricated_message_is_rejected() -> None:
    literals = source_literals()
    assert not line_exists("the policy refused to load because the moon is full", literals)
    # One word changed in a real message.
    assert not line_exists("--seeds and --episodes both set the total; pass only two", literals)
    # Real fragments, out of order.
    assert not line_exists("pass only one <x> --seeds and --episodes both set the total", literals)


def test_fragments_do_not_match_across_two_literals() -> None:
    literals = ("first half of a message", "second half of a message")
    assert line_exists("first half <x> message", literals)
    assert not line_exists("first half <x> second half", literals)


def test_extraction_joins_concatenation_and_resolves_constants() -> None:
    tree = ast.parse(
        'NAME = "config.json"\n'
        'a = ("implicit "\n     "concatenation")\n'
        'b = f"{x} has no {NAME}, " "so {literal} braces stay"\n'
        'c = f"value {NAME!r} and {x:.3g}"\n'
        'd = f"{cls} head (" + ", ".join(parts) + "). tail " "joined"\n'
    )
    constants = _module_constants([tree])
    found = [_normalise(lit) for lit in _literals(tree, constants)]
    assert "implicit concatenation" in found
    joined = next(lit for lit in found if "has no" in lit)
    assert joined == f"{_HOLE} has no config.json, so {{literal}} braces stay"
    assert line_exists("<model> has no config.json, so <literal> braces stay", found)
    assert line_exists("value 'config.json' and <n>", found)
    # An unresolved interpolation is a hole no fragment can match across.
    assert not line_exists("value 'config.json' and 0.5", found)
    # A `+` chain reads as one text, its non-literal operands as holes.
    assert line_exists("<cls> head (<parts>). tail joined", found)
    assert not line_exists("<cls> head (a, b). tail joined", found)


def test_rich_style_tags_are_dropped_and_bracketed_names_kept() -> None:
    assert _normalise("[yellow]note:[/yellow] needs [bold]--x[/bold]") == "note: needs --x"
    assert _normalise("pip install 'provael[lerobot]'") == "pip install 'provael[lerobot]'"
