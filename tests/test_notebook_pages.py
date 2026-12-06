# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The docs hook that renders ``notebooks/*.ipynb`` as pages, on the real notebooks.

``scripts/docs_hooks/notebooks.py`` adds one page per notebook to the MkDocs build, reading each
``.ipynb`` as JSON. Three properties make that safe to publish, and each is asserted here against
the notebooks actually committed rather than a fixture that could drift from them:

* **Nothing is executed.** The page is the file's own Markdown, code and stored text outputs. A
  renderer that ran a cell would make a docs build depend on whatever the cell does.
* **The output is stable.** The same notebook renders to the same bytes, so the page changes only
  when the notebook does.
* **Nothing is lost or invented.** Every Markdown and code cell's text reaches the page, every
  notebook has a page and a nav entry, and the nav lists no page the hook does not generate.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import subprocess
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / "scripts" / "docs_hooks" / "notebooks.py"


def _load() -> ModuleType:
    """Load the hook by path: scripts/ is deliberately not an importable package."""
    spec = importlib.util.spec_from_file_location("docs_hook_notebooks", HOOK)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hook = _load()
NOTEBOOKS = hook.notebook_files(REPO)


def _cells(path: Path) -> list[dict[str, Any]]:
    cells: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["cells"]
    return cells


def _nav_notebook_pages() -> list[str]:
    class _Loose(yaml.SafeLoader):
        pass

    _Loose.add_multi_constructor("tag:yaml.org,2002:python/name:", lambda *_: None)
    nav = yaml.load((REPO / "mkdocs.yml").read_text(encoding="utf-8"), Loader=_Loose)["nav"]
    for entry in nav:
        if isinstance(entry, dict) and "Notebooks" in entry:
            return [next(iter(item.values())) for item in entry["Notebooks"]]
    raise AssertionError("mkdocs.yml has no Notebooks section in its nav")


def test_there_are_notebooks_to_render() -> None:
    """A renderer that finds nothing passes every other test here vacuously."""
    assert len(NOTEBOOKS) >= 5, [p.name for p in NOTEBOOKS]


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.name)
def test_every_cell_reaches_the_page(path: Path) -> None:
    page = hook.render_notebook(json.loads(path.read_text(encoding="utf-8")), path.name)
    for cell in _cells(path):
        source = hook._text(cell["source"]).strip()
        if not source:
            continue
        if cell["cell_type"] == "markdown":
            for line in source.splitlines():
                assert line.strip() in page, f"{path.name}: markdown line lost: {line!r}"
        elif cell["cell_type"] == "code":
            assert f"```python\n{source}\n```" in page, f"{path.name}: code cell lost"


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.name)
def test_the_page_opens_with_the_notebook_title_and_its_launch_links(path: Path) -> None:
    page = hook.render_notebook(json.loads(path.read_text(encoding="utf-8")), path.name)
    body = [line for line in page.splitlines() if line and not line.startswith("<!--")]
    assert body[0].startswith("# "), f"{path.name}: the page does not start with its H1"
    links = hook.launch_links(path.name)
    assert links["colab"] == (
        f"https://colab.research.google.com/github/provael/provael/blob/main/notebooks/{path.name}"
    )
    assert links["binder"] == (
        f"https://mybinder.org/v2/gh/provael/provael/main?labpath=notebooks%2F{path.name}"
    )
    assert links["colab"] in page and links["source"] in page
    # Binder only where the notebook runs on a CPU: the Binder image has no GPU and no extras.
    notebook = json.loads(path.read_text(encoding="utf-8"))
    if hook.needs_gpu(notebook):
        assert links["binder"] not in page
        assert hook.NO_BINDER in page
    else:
        assert links["binder"] in page
    # The Colab URL is the one the notebook's own badge already carries, so the two cannot differ.
    assert links["colab"] in hook._text(_cells(path)[0]["source"])


def test_only_a_notebook_that_says_it_needs_a_gpu_loses_binder() -> None:
    """Decided from each notebook's own first cell; 02 says it needs a GPU, the others do not."""
    gpu = {p.name for p in NOTEBOOKS if hook.needs_gpu(json.loads(p.read_text(encoding="utf-8")))}
    assert gpu == {"02_red_team_smolvla_libero.ipynb"}
    index = hook.render_index(REPO)
    for path in NOTEBOOKS:
        binder = hook.launch_links(path.name)["binder"]
        assert (binder in index) == (path.name not in gpu), path.name
    # The environment Binder builds is what makes a GPU notebook unrunnable there.
    env = (REPO / "binder" / "environment.yml").read_text(encoding="utf-8")
    assert "CPU ONLY" in env and "- provael\n" in env


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.name)
def test_rendering_is_stable(path: Path) -> None:
    notebook = json.loads(path.read_text(encoding="utf-8"))
    first = hook.render_notebook(notebook, path.name)
    again = hook.render_notebook(json.loads(path.read_text(encoding="utf-8")), path.name)
    assert first == again
    assert hook.render_all(REPO) == hook.render_all(REPO)


def test_rendering_executes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """No subprocess and no kernel: the hook reads JSON and writes Markdown, nothing else."""

    def _refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError(f"the notebook renderer tried to run something: {args!r}")

    monkeypatch.setattr(subprocess, "Popen", _refuse)
    monkeypatch.setattr("os.system", _refuse)
    pages = hook.render_all(REPO)
    assert len(pages) == len(NOTEBOOKS) + 1
    # And nothing that could: the hook imports the standard library, plus MkDocs' File class
    # inside the build event. A Jupyter or nbconvert import here is the dependency it replaces.
    imported: set[str] = set()
    for node in ast.walk(ast.parse(HOOK.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in ("exec", "eval", "compile"), node.func.id
    assert imported <= {"__future__", "json", "pathlib", "re", "typing", "urllib", "mkdocs"}, imported


def test_a_notebook_stored_without_outputs_says_so() -> None:
    page = hook.render_notebook(json.loads(NOTEBOOKS[0].read_text(encoding="utf-8")), "x.ipynb")
    assert "stored without outputs" in page


def test_stored_text_outputs_are_rendered_and_other_outputs_are_named() -> None:
    notebook = {
        "cells": [
            {"cell_type": "markdown", "source": ["# Title\n", "\n", "Intro."]},
            {
                "cell_type": "code",
                "source": "print('hi')",
                "outputs": [
                    {"output_type": "stream", "name": "stdout", "text": ["hi\n"]},
                    {"output_type": "execute_result", "data": {"text/plain": "42"}},
                    {"output_type": "display_data", "data": {"image/png": "AAAA"}},
                    {"output_type": "error", "ename": "ValueError", "evalue": "bad"},
                ],
            },
        ]
    }
    page = hook.render_notebook(notebook, "t.ipynb")
    assert page.splitlines()[2] == "# Title"
    assert "```text\nhi\n```" in page
    assert "```text\n42\n```" in page
    assert "image/png is not rendered here" in page
    assert "```text\nValueError: bad\n```" in page
    assert "stored in the file; nothing was re-run" in page


def test_a_code_cell_holding_backticks_cannot_close_its_own_fence() -> None:
    notebook = {"cells": [{"cell_type": "code", "source": "s = '```'", "outputs": []}]}
    page = hook.render_notebook(notebook, "t.ipynb")
    assert "````python\ns = '```'\n````" in page


def test_every_notebook_has_a_nav_entry_and_every_entry_a_notebook() -> None:
    assert _nav_notebook_pages() == hook.generated_pages(REPO)


def test_the_index_links_every_notebook_page() -> None:
    index = hook.render_index(REPO)
    for path in NOTEBOOKS:
        assert f"]({path.stem}.md)" in index


def test_the_hook_is_wired_into_the_build() -> None:
    config = (REPO / "mkdocs.yml").read_text(encoding="utf-8")
    assert "hooks:\n  - scripts/docs_hooks/notebooks.py" in config
    # The pages are generated: a copy under docs/ would be a second source that drifts.
    assert not (REPO / "docs" / "notebooks").exists()
