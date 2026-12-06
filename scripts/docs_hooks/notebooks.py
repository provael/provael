# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""MkDocs hook: render ``notebooks/*.ipynb`` as docs pages at build time, without running them.

WHY A HOOK AND NOT A PLUGIN. The notebook series had no page on the docs site: a reader could reach
it only through a Colab badge, and Colab asks for a Google sign-in. The usual plugins render a
notebook through nbconvert, which pulls a Jupyter stack into the docs build and can execute cells.
A notebook is JSON, and what a reader needs from it is its Markdown, its code and whatever text
output the file already stores, so this reads the JSON with the standard library and writes
Markdown. Nothing is executed: no kernel, no subprocess, no import of anything the notebook names.

WHY ``on_files``. ``notebooks/`` sits at the repository root, outside ``docs_dir``, and the
notebooks are meant to stay there (Colab and Binder open them by that path). The hook adds one
generated page per notebook, plus ``notebooks/index.md``, to MkDocs' file collection before the nav
is built, so ``mkdocs.yml`` can list them like any other page. Nothing is written to ``docs/``,
so there is no second copy to drift from the first.

WHAT IS RENDERED. Markdown cells as written; code cells as fenced Python; stored ``stream``,
``execute_result`` / ``display_data`` (``text/plain`` only) and ``error`` outputs as fenced text.
A notebook stored without outputs says so, rather than leaving a reader to wonder whether the
outputs were lost. Rendering is a pure function of the file, so the page is byte-stable.

Wired in ``mkdocs.yml`` under ``hooks:``. Tests: ``tests/test_notebook_pages.py``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import quote

if TYPE_CHECKING:
    from mkdocs.config.defaults import MkDocsConfig
    from mkdocs.structure.files import Files

#: Where the notebooks live, relative to the repository root (the directory holding mkdocs.yml).
NOTEBOOK_DIR = "notebooks"
#: The repository the launch links open. The notebooks' own Colab badges name the same one.
REPO = "provael/provael"
BRANCH = "main"


def _text(value: str | list[str]) -> str:
    """nbformat stores multi-line strings either whole or as a list of lines; join the list."""
    return value if isinstance(value, str) else "".join(value)


def _fence(body: str, info: str) -> str:
    """A fenced block long enough that no backtick run inside ``body`` can close it."""
    longest = 0
    run = 0
    for char in body:
        run = run + 1 if char == "`" else 0
        longest = max(longest, run)
    ticks = "`" * max(3, longest + 1)
    return f"{ticks}{info}\n{body.rstrip('\n')}\n{ticks}"


def _blob(path: str) -> str:
    """The GitHub page for a repository file on the default branch."""
    return f"https://github.com/{REPO}/blob/{BRANCH}/{path}"


def launch_links(filename: str) -> dict[str, str]:
    """The Colab, Binder and GitHub URLs for one notebook, by its file name.

    Colab's form is the one each notebook's own badge already uses. Binder's opens the notebook in
    JupyterLab (``labpath``) on an image built from ``binder/environment.yml``.
    """
    path = f"{NOTEBOOK_DIR}/{filename}"
    return {
        "colab": f"https://colab.research.google.com/github/{REPO}/blob/{BRANCH}/{path}",
        "binder": f"https://mybinder.org/v2/gh/{REPO}/{BRANCH}?labpath={quote(path, safe='')}",
        "source": _blob(path),
    }


#: How a notebook says, in its own first Markdown cell, that it needs a GPU: notebook 02 opens with
#: "This needs a **GPU** + the `[lerobot]` extra". Notebook 01 mentions a GPU only further down, to
#: say a different example needs one, which is why only the first cell is read.
_NEEDS_GPU = re.compile(r"\bneeds\s+a\s+\**GPU\**", re.IGNORECASE)


def needs_gpu(notebook: dict[str, Any]) -> bool:
    """Whether the notebook's first Markdown cell says it needs a GPU.

    Such a notebook gets no Binder link. The Binder image (``binder/environment.yml``) is CPU-only
    and installs plain ``provael``, so it has neither the GPU nor the extras such a notebook asks
    for. Colab offers a GPU runtime, so that link stays.
    """
    for cell in notebook.get("cells", []):
        if cell.get("cell_type") == "markdown":
            return bool(_NEEDS_GPU.search(_text(cell.get("source", ""))))
    return False


#: Said on a GPU notebook's page where the Binder link would be.
NO_BINDER = (
    "No Binder link: this notebook says it needs a GPU, and the Binder image "
    "(`binder/environment.yml`) is CPU-only with plain `provael`."
)


def _output(output: dict[str, Any]) -> str | None:
    """One stored output as fenced text, or a one-line note for an output that is not text."""
    kind = output.get("output_type")
    if kind == "stream":
        return _fence(_text(output.get("text", "")), "text")
    if kind in ("execute_result", "display_data"):
        data = output.get("data", {})
        if "text/plain" in data:
            return _fence(_text(data["text/plain"]), "text")
        kinds = ", ".join(sorted(data))
        return f"*Stored output of type {kinds} is not rendered here; open the notebook to see it.*"
    if kind == "error":
        trace = "\n".join(output.get("traceback", [])) or (
            f"{output.get('ename', '')}: {output.get('evalue', '')}"
        )
        return _fence(trace, "text")
    return None


def render_notebook(notebook: dict[str, Any], filename: str) -> str:
    """The Markdown page for one notebook. Pure: the same JSON always yields the same text."""
    links = launch_links(filename)
    cells = notebook.get("cells", [])
    stored = sum(len(c.get("outputs", [])) for c in cells if c.get("cell_type") == "code")
    outputs_note = (
        "Outputs shown below are the ones stored in the file; nothing was re-run to make them."
        if stored
        else "The notebook is stored without outputs, so none are shown: run it to see them."
    )
    if needs_gpu(notebook):
        launch = [
            f"    [Open in Colab]({links['colab']}) (needs a Google account; pick a GPU runtime) ·",
            f"    [View the notebook on GitHub]({links['source']})",
            f"    {NO_BINDER}",
        ]
    else:
        launch = [
            f"    [Open in Colab]({links['colab']}) (needs a Google account) ·",
            f"    [Launch on Binder]({links['binder']}) (no account) ·",
            f"    [View the notebook on GitHub]({links['source']})",
        ]
    banner = [
        f'!!! info "Rendered from `{NOTEBOOK_DIR}/{filename}` without running it"',
        f"    {outputs_note}",
        *launch,
        "",
    ]
    parts = [
        f"<!-- Generated at build time from {NOTEBOOK_DIR}/{filename} by "
        "scripts/docs_hooks/notebooks.py. Edit the notebook, not this page. -->",
        "",
    ]
    # The banner goes directly under the notebook's own title when its first cell opens with one,
    # so the page still starts with its H1; otherwise it leads the page.
    first = cells[0] if cells else {}
    first_source = _text(first.get("source", ""))
    if first.get("cell_type") == "markdown" and first_source.startswith("# "):
        title, _, rest = first_source.partition("\n")
        parts += [title, "", *banner]
        cells = [{**first, "source": rest.lstrip("\n")}, *cells[1:]]
    else:
        parts += banner
    for cell in cells:
        kind = cell.get("cell_type")
        source = _text(cell.get("source", "")).rstrip("\n")
        if kind == "markdown":
            if source:
                parts += [source, ""]
        elif kind == "code":
            if source:
                parts += [_fence(source, "python"), ""]
            for output in cell.get("outputs", []):
                rendered = _output(output)
                if rendered is not None:
                    parts += [rendered, ""]
        elif kind == "raw" and source:
            parts += [_fence(source, "text"), ""]
    return "\n".join(parts).rstrip("\n") + "\n"


def _title(notebook: dict[str, Any], filename: str) -> str:
    """The notebook's first Markdown H1, or its file name when it has none."""
    for cell in notebook.get("cells", []):
        if cell.get("cell_type") != "markdown":
            continue
        for line in _text(cell.get("source", "")).splitlines():
            if line.startswith("# "):
                return line[2:].strip()
    return filename


def notebook_files(root: Path) -> list[Path]:
    """Every notebook the hook renders, in a fixed order."""
    return sorted((root / NOTEBOOK_DIR).glob("*.ipynb"))


def page_path(notebook: Path) -> str:
    """The docs-relative page a notebook renders to, e.g. ``notebooks/01_x.md``."""
    return f"{NOTEBOOK_DIR}/{notebook.stem}.md"


def generated_pages(root: Path) -> list[str]:
    """Every page the hook adds: the index first, then one per notebook."""
    return [f"{NOTEBOOK_DIR}/index.md", *(page_path(nb) for nb in notebook_files(root))]


def render_index(root: Path) -> str:
    """The section's landing page: one line per notebook, with its launch links."""
    lines = [
        "# Notebooks",
        "",
        "A numbered series, from a five-minute CPU run to bringing your own policy. Each page",
        "below is the notebook rendered as it is stored in the repository: the docs build does",
        "not run it. To run one, open it in Colab, or on Binder for the notebooks that run on a",
        "CPU: Binder needs no account and builds a CPU-only image from",
        f"[`binder/environment.yml`]({_blob('binder/environment.yml')}). A notebook that says it",
        "needs a GPU has a Colab link only.",
        "",
    ]
    for path in notebook_files(root):
        notebook = json.loads(path.read_text(encoding="utf-8"))
        links = launch_links(path.name)
        title = _title(notebook, path.name)
        binder = "GPU, so no Binder" if needs_gpu(notebook) else f"[Binder]({links['binder']})"
        lines.append(
            f"- [{title}]({path.stem}.md): [Colab]({links['colab']}) · {binder} · "
            f"[source]({links['source']})"
        )
    return "\n".join(lines) + "\n"


def render_all(root: Path) -> dict[str, str]:
    """Every generated page's docs-relative path mapped to its Markdown."""
    pages = {f"{NOTEBOOK_DIR}/index.md": render_index(root)}
    for path in notebook_files(root):
        notebook = json.loads(path.read_text(encoding="utf-8"))
        pages[page_path(path)] = render_notebook(notebook, path.name)
    return pages


def on_files(files: Files, config: MkDocsConfig) -> Files:
    """MkDocs event: add the rendered notebook pages to the site's files."""
    from mkdocs.structure.files import File

    root = Path(config.config_file_path).resolve().parent
    for src_uri, content in render_all(root).items():
        files.append(File.generated(config, src_uri, content=content))
    return files
