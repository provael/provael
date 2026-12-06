# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`scripts/mkdocs_llmstxt.py` writes docs.provael.com's /llms.txt and /llms-full.txt.

WHY THIS EXISTS. Those two files are what an agent reads instead of the site, so a dead link or a
dropped page in them is invisible to anyone browsing docs.provael.com and wrong for every agent
that does not. The hook replaced the mkdocs-llmstxt plugin (whose dependencies would have
downgraded a runtime package in uv.lock), and these tests hold it to what the plugin was wired for:
the llmstxt.org layout, links that resolve, every listed page carried in full, and the same bytes
from the same tree. They run on the real docs/ tree, and without the `docs` dependency group, so
CI's ordinary test job runs them.
"""

from __future__ import annotations

import importlib.util
import logging
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[1]
HOOK = REPO / "scripts" / "mkdocs_llmstxt.py"
DOCS = REPO / "docs"
BASE = "https://docs.provael.com/latest/"
SUMMARY = "Provael — red-team open VLA robot policies in simulation."

_LINK_LINE = re.compile(r"^- \[(.+)\]\((https://[^)\s]+)\): (.+)$")
_TARGET = re.compile(r"\]\(\s*<?([^)\s>]+)")
_FENCE = re.compile(r"^\s*(```|~~~)")


def _hook() -> Any:
    spec = importlib.util.spec_from_file_location("mkdocs_llmstxt", HOOK)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build(site: Path) -> tuple[str, str]:
    """Run the hook the way MkDocs does, into ``site``."""
    site.mkdir(parents=True)
    config = SimpleNamespace(
        docs_dir=str(DOCS), site_dir=str(site), site_name="Provael", site_description=SUMMARY
    )
    _hook().on_post_build(config)
    return (site / "llms.txt").read_text("utf-8"), (site / "llms-full.txt").read_text("utf-8")


def _docs_file_for(url: str) -> Path | None:
    """The docs/ source behind a /latest/ URL: a page for `x/`, a static file otherwise."""
    assert url.startswith(BASE), url
    path = url[len(BASE) :].partition("#")[0]
    if path == "" or path.endswith("/"):
        stem = path.rstrip("/")
        candidates = (
            [DOCS / "index.md"]
            if not stem
            else [DOCS / f"{stem}.md", DOCS / stem / "index.md", DOCS / stem / "README.md"]
        )
    else:
        candidates = [DOCS / path]
    return next((c for c in candidates if c.is_file()), None)


def _prose_targets(text: str) -> list[str]:
    """Every inline link target outside fenced code."""
    out, fenced = [], False
    for line in text.splitlines():
        if _FENCE.match(line):
            fenced = not fenced
        elif not fenced:
            out.extend(_TARGET.findall(line))
    return out


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> tuple[str, str]:
    return _build(tmp_path_factory.mktemp("llms") / "site")


def test_the_same_tree_writes_the_same_bytes(
    built: tuple[str, str], tmp_path: Path
) -> None:
    assert _build(tmp_path / "again") == built


def test_llms_txt_has_the_llmstxt_org_layout(built: tuple[str, str]) -> None:
    """An H1, a blockquote summary, prose, then H2 sections holding only link lines."""
    lines = built[0].splitlines()
    assert lines[0] == "# Provael"
    assert lines[2] == f"> {SUMMARY}"
    assert lines[4] == _hook().DESCRIPTION
    sections = [line[3:] for line in lines if line.startswith("## ")]
    assert sections == [name for name, _ in _hook().SECTIONS]
    body = lines[lines.index(f"## {sections[0]}") :]
    for line in body:
        assert not line or line.startswith("## ") or _LINK_LINE.match(line), line
    assert sum(bool(_LINK_LINE.match(line)) for line in body) == sum(
        len(pages) for _, pages in _hook().SECTIONS
    )


def test_every_llms_txt_link_is_a_latest_url_for_a_page_in_docs(built: tuple[str, str]) -> None:
    for line in built[0].splitlines():
        if m := _LINK_LINE.match(line):
            title, url, description = m.groups()
            assert url.startswith(BASE) and url.endswith("/"), url
            assert _docs_file_for(url) is not None, f"{url} has no page in docs/"
            assert title.strip() and description.endswith((".", "?", "!")), line


def test_llms_full_carries_every_listed_page_in_order(built: tuple[str, str]) -> None:
    full = built[1]
    hook = _hook()
    positions = []
    for _, sources in hook.SECTIONS:
        for src in sources:
            marker = f"URL: {hook.page_url(src)}\n"
            assert full.count(marker) == 1, f"{src} missing or repeated in llms-full.txt"
            positions.append(full.index(marker))
            assert hook.read_page(DOCS, src).title in full
    assert positions == sorted(positions), "pages are out of SECTIONS order"


def test_every_link_in_llms_full_is_absolute_and_resolves(built: tuple[str, str]) -> None:
    targets = _prose_targets(built[1])
    assert len(targets) > 50, "the scan found almost no links; is it reading the file?"
    for target in targets:
        assert re.match(r"(https?|mailto):", target), f"relative link left in: {target}"
        if target.startswith(BASE):
            assert _docs_file_for(target) is not None, f"{target} points at nothing in docs/"


# --- the pieces, on a small fixture tree ---------------------------------------------------


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    docs = tmp_path / "docs"
    (docs / "studies").mkdir(parents=True)
    (docs / "assets").mkdir()
    (docs / "assets" / "logo.svg").write_text("<svg/>")
    (docs / "top10.md").write_text("# The Top 10\n")
    (docs / "studies" / "index.md").write_text("# Studies\n")
    return docs


@pytest.mark.parametrize(
    ("src", "url"),
    [
        ("index.md", BASE),
        ("quickstart.md", f"{BASE}quickstart/"),
        ("compliance/index.md", f"{BASE}compliance/"),
        ("crosswalk/README.md", f"{BASE}crosswalk/"),
        ("studies/eai04.md", f"{BASE}studies/eai04/"),
    ],
)
def test_page_url_matches_mkdocs_directory_urls(src: str, url: str) -> None:
    assert _hook().page_url(src) == url


def test_relative_links_become_absolute(tree: Path) -> None:
    body = (
        "See [the list](top10.md), [a risk](top10.md#eai01), [here](#scope), "
        "[studies](studies/index.md), ![logo](assets/logo.svg) and [GitHub](https://github.com)."
    )
    out = _hook().absolutize(body, "quickstart.md", tree)
    assert f"]({BASE}top10/)" in out and f"]({BASE}top10/#eai01)" in out
    assert f"]({BASE}quickstart/#scope)" in out and f"]({BASE}studies/)" in out
    assert f"]({BASE}assets/logo.svg)" in out and "](https://github.com)" in out


def test_a_link_up_a_directory_resolves_from_the_page(tree: Path) -> None:
    out = _hook().absolutize("[Top 10](../top10.md#x)", "studies/index.md", tree)
    assert out == f"[Top 10]({BASE}top10/#x)"


def test_links_inside_code_fences_are_left_alone(tree: Path) -> None:
    body = "```md\n[x](top10.md)\n```\n[y](top10.md)"
    out = _hook().absolutize(body, "index.md", tree).splitlines()
    assert out[1] == "[x](top10.md)" and out[3] == f"[y]({BASE}top10/)"


def test_a_link_to_nothing_is_a_warning(tree: Path, caplog: pytest.LogCaptureFixture) -> None:
    """`mkdocs build --strict` fails on a warning, so a dead link cannot ship quietly."""
    with caplog.at_level(logging.WARNING, logger="mkdocs.hooks.llmstxt"):
        out = _hook().absolutize("[gone](nowhere.md)", "index.md", tree)
    assert out == "[gone](nowhere.md)" and "nowhere.md" in caplog.text


def test_title_and_description_fall_back_in_order(tree: Path) -> None:
    hook = _hook()
    (tree / "a.md").write_text('---\ndescription: "From front matter"\n---\n\n# A {#a}\n\nBody.\n')
    (tree / "b.md").write_text(
        "```bash\n# not a title\n```\n\n# B title\n\n!!! note\n\nFirst [para](x.md) here. "
        "**Second** sentence.\n\nLater.\n"
    )
    a, b = hook.read_page(tree, "a.md"), hook.read_page(tree, "b.md")
    assert (a.title, a.description) == ("A", "From front matter.")
    assert not a.body.startswith("---"), "front matter belongs to the site, not the full text"
    assert (b.title, b.description) == ("B title", "First para here. Second sentence.")
