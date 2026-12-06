# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Griffe extension for docs/api-reference.md: Sphinx roles and pydantic field descriptions.

WHY THIS EXISTS. The API reference is rendered by mkdocstrings at build time from the source, so it
cannot go stale. Two things in this codebase's source do not render well through it unaided:

* **Sphinx cross-reference roles.** Docstrings here are Sphinx-style and cross-reference with
  ``:class:`~provael.calibration.Calibration``` and friends. Griffe's Sphinx parser reads field
  lists (``:param x:``) but leaves inline roles in the text, so the page printed the literal
  ``:class:`` before every reference. They become code spans here: the last dotted component for
  a ``~`` reference (what Sphinx itself shows), the full target otherwise.
* **Pydantic field descriptions.** A model's fields are documented in ``Field(description=...)``,
  not in a docstring, so mkdocstrings showed none of :class:`~provael.config.RunConfig`'s fields
  and printed the ``Field(...)`` call as each value. Each field's description becomes its
  docstring, and its value becomes the default the call declares.

Loaded by path from ``mkdocs.yml`` (``plugins.mkdocstrings.handlers.python.options.extensions``).
It reads source text only; it imports nothing from provael and changes nothing that ships.
"""

from __future__ import annotations

import ast
import re
from typing import Any

import griffe

#: ``:class:`~a.b.C```, ``:py:meth:`x```, ``:func:`f()``` — the roles this codebase writes.
_ROLE = re.compile(
    r":(?:py:)?(?:class|func|meth|mod|attr|data|exc|obj|const|type):`(~?)([^`<>]+?)(?:\(\))?`"
)


def strip_roles(text: str) -> str:
    """Rewrite every Sphinx cross-reference role in ``text`` as a Markdown code span."""

    def _span(match: re.Match[str]) -> str:
        short, target = match.group(1), match.group(2).strip()
        if short:
            target = target.rsplit(".", 1)[-1]
        return f"`{target}`"

    return _ROLE.sub(_span, text)


def _literal(expr: object) -> Any:
    """The Python value of a griffe expression that is a literal, or ``None`` when it is not."""
    try:
        return ast.literal_eval(str(expr))
    except (ValueError, SyntaxError):
        return None


def field_parts(value: object) -> tuple[str, str | None] | None:
    """``(description, default)`` for a ``Field(...)`` call, or ``None`` if ``value`` is not one.

    ``default`` is the source text of the default the call declares: its first positional
    argument, ``default=``, or ``default_factory`` as ``<factory>()`` (a lambda's body for a
    lambda); ``None`` for a required field (``...``), so the reference shows no value rather than
    an ellipsis.
    """
    if not isinstance(value, griffe.ExprCall) or str(value.function) != "Field":
        return None
    description = ""
    default: str | None = None
    for argument in value.arguments:
        if isinstance(argument, griffe.ExprKeyword):
            if argument.name == "description":
                text = _literal(argument.value)
                description = text if isinstance(text, str) else ""
            elif argument.name == "default_factory":
                factory = str(argument.value)
                # `default_factory=lambda: ["x"]` shows as `["x"]`, `default_factory=dict` as
                # `dict()`: the value a field starts with, not the callable that builds it.
                default = (
                    factory.split(":", 1)[1].strip()
                    if factory.startswith("lambda")
                    else f"{factory}()"
                )
            elif argument.name == "default":
                default = str(argument.value)
        elif default is None and str(argument) != "...":
            default = str(argument)
    return description, default


class ProvaelDocstrings(griffe.Extension):
    """Strip Sphinx roles from every docstring; surface pydantic field descriptions."""

    def on_instance(self, *, obj: griffe.Object, **kwargs: Any) -> None:
        if obj.docstring is not None:
            obj.docstring.value = strip_roles(obj.docstring.value)

    def on_attribute_instance(self, *, attr: griffe.Attribute, **kwargs: Any) -> None:
        parts = field_parts(attr.value)
        if parts is None:
            if attr.docstring is not None:
                attr.docstring.value = strip_roles(attr.docstring.value)
            return
        description, default = parts
        if description and attr.docstring is None:
            attr.docstring = griffe.Docstring(strip_roles(description), parent=attr)
        attr.value = default
