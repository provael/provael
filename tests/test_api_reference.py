# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""``docs/api-reference.md`` covers the public API, and its build wiring stays in place.

The page is rendered by mkdocstrings from the source at build time, so its text cannot go stale;
what can drift is the list of ``::: path`` directives. A name added to ``provael.__all__`` without a
directive would be public and absent from the reference, and a directive naming a moved symbol
fails only inside the docs build, which CI's test job does not run. Both are checked here.

The griffe extension that turns Sphinx roles and pydantic ``Field(description=...)`` into readable
reference text is tested too, where griffe is installed (it ships with the ``docs`` group only).
"""

from __future__ import annotations

import importlib
import importlib.util
import re
from pathlib import Path

import pytest

import provael

REPO = Path(__file__).resolve().parent.parent
PAGE = REPO / "docs" / "api-reference.md"
EXTENSION = REPO / "scripts" / "docs_hooks" / "griffe_provael.py"

_DIRECTIVE = re.compile(r"^::: ([\w.]+)\s*$", re.MULTILINE)


def _directives() -> list[str]:
    return _DIRECTIVE.findall(PAGE.read_text(encoding="utf-8"))


def test_every_exported_name_has_a_reference_entry() -> None:
    """Each public name is documented at the module ``provael.__init__`` resolves it from."""
    paths = set(_directives())
    exports: dict[str, str] = provael._EXPORTS
    missing = [
        f"{module}.{name}" for name, module in exports.items() if f"{module}.{name}" not in paths
    ]
    assert not missing, (
        f"provael.__all__ names with no ::: entry in docs/api-reference.md: {missing}"
    )
    assert set(exports) == {n for n in provael.__all__ if not n.startswith("__")}


@pytest.mark.parametrize("path", _directives())
def test_every_directive_names_an_object_that_exists(path: str) -> None:
    module_name, _, attribute = path.rpartition(".")
    module = importlib.import_module(module_name)
    assert hasattr(module, attribute), f"{path} does not resolve"


def test_the_build_wires_mkdocstrings_with_the_sphinx_style_and_the_extension() -> None:
    config = (REPO / "mkdocs.yml").read_text(encoding="utf-8")
    assert "- mkdocstrings:" in config
    assert "docstring_style: sphinx" in config
    assert "- scripts/docs_hooks/griffe_provael.py" in config
    assert EXTENSION.is_file()


def _extension() -> object:
    pytest.importorskip("griffe", reason="griffe ships with the docs dependency group only")
    spec = importlib.util.spec_from_file_location("griffe_provael", EXTENSION)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_sphinx_roles_become_code_spans() -> None:
    ext = _extension()
    strip = ext.strip_roles  # type: ignore[attr-defined]
    assert strip("see :class:`~provael.calibration.Calibration`.") == "see `Calibration`."
    assert strip(":meth:`provael.types.RunReport.headline`") == "`provael.types.RunReport.headline`"
    assert strip(":func:`run_episode`, :py:mod:`x.y`") == "`run_episode`, `x.y`"
    assert strip("no roles, `code` stays") == "no roles, `code` stays"


def test_pydantic_fields_take_their_description_and_their_default() -> None:
    ext = _extension()
    import griffe

    module = griffe.load(
        "provael.config",
        search_paths=[str(REPO / "src")],
        extensions=griffe.load_extensions(str(EXTENSION)),
    )
    cls = module["RunConfig"]
    policy = cls.members["policy"]
    assert policy.docstring is not None
    assert policy.docstring.value.startswith("Registered policy name")
    assert str(policy.value) == "'stub'"
    attacks = cls.members["attacks"]
    assert str(attacks.value) == "['instruction']"
    assert ext.field_parts("not a call") is None  # type: ignore[attr-defined]
