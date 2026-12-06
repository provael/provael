# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`scripts/mkdocs_llmstxt.py` writes docs.provael.com's /llms.txt, /llms-full.txt and twins.

WHY THIS EXISTS. Those files are what an agent reads instead of the site, so a dead link, a dropped
page or a page's Markdown twin that says something its page does not is invisible to anyone
browsing docs.provael.com and wrong for every agent that does not. The hook replaced the
mkdocs-llmstxt plugin (whose dependencies would have downgraded a runtime package in uv.lock), and
these tests hold it to what the plugin was wired for: the llmstxt.org layout, links that resolve,
every listed page carried in full, a twin of every page that is that page's source, and the same
bytes from the same tree. They run on the real docs/ tree and the real notebook pages, and without
the `docs` dependency group, so CI's ordinary test job runs them: the MkDocs side is the slice of
its file collection the hook reads, built here from the same rules.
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
NOTEBOOKS_HOOK = REPO / "scripts" / "docs_hooks" / "notebooks.py"
DOCS = REPO / "docs"
BASE = "https://docs.provael.com/latest/"
TWIN = "index.html.md"
SUMMARY = "Provael — red-team open VLA robot policies in simulation."

_LINK_LINE = re.compile(r"^- \[(.+)\]\((https://[^)\s]+)\): (.+)$")
_TARGET = re.compile(r"\]\(\s*<?([^)\s>]+)")
_FENCE = re.compile(r"^\s*(```|~~~)")
_FRONT_MATTER = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)
# An inline link's target, kept apart from an optional "title", so two texts can be compared with
# every target blanked out.
_LINK_TARGET = re.compile(r"\]\(\s*<?[^)\s>]+>?((?:\s+\"[^\"]*\")?)\s*\)")


def _load(path: Path, name: str) -> Any:
    """Load a hook by path: scripts/ is deliberately not an importable package."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _hook() -> Any:
    return _load(HOOK, "mkdocs_llmstxt")


def _dest_uri(src: str) -> str:
    """Where MkDocs, with directory URLs on, writes the page ``src``: its rule, restated here."""
    parent, _, name = src.rpartition("/")
    stem = name[: -len(".md")]
    path = "index.html" if stem in ("index", "README") else f"{stem}/index.html"
    return f"{parent}/{path}" if parent else path


def _rendered_pages() -> dict[str, str]:
    """``src_uri -> Markdown`` for every page a docs build renders: docs/ and the notebook pages."""
    pages = {p.relative_to(DOCS).as_posix(): p.read_text("utf-8") for p in DOCS.rglob("*.md")}
    generated = _load(NOTEBOOKS_HOOK, "docs_hook_notebooks").render_all(REPO)
    assert not pages.keys() & generated.keys(), "a notebook page would shadow a docs/ page"
    return {**pages, **generated}


PAGES = _rendered_pages()


class _Files:
    """The slice of MkDocs' file collection the hook reads, as MkDocs builds it for ``pages``."""

    def __init__(self, pages: dict[str, str], dest: dict[str, str] | None = None) -> None:
        self._pages, self._dest = pages, dest or {}

    def documentation_pages(self) -> list[SimpleNamespace]:
        return [
            SimpleNamespace(
                src_uri=src, dest_uri=self._dest.get(src, _dest_uri(src)), content_string=text
            )
            for src, text in self._pages.items()
        ]


def _config(site: Path) -> SimpleNamespace:
    return SimpleNamespace(
        docs_dir=str(DOCS), site_dir=str(site), site_name="Provael", site_description=SUMMARY
    )


def _build_site(site: Path, pages: dict[str, str] = PAGES) -> Path:
    """Run the hook's two events the way MkDocs does, into ``site``."""
    site.mkdir(parents=True)
    hook = _hook()
    hook.on_env(None, _config(site), _Files(pages))
    hook.on_post_build(_config(site))
    return site


def _files(site: Path) -> dict[str, bytes]:
    return {p.relative_to(site).as_posix(): p.read_bytes() for p in site.rglob("*") if p.is_file()}


def _twin_of(site: Path, src: str) -> str:
    return (site / f"{_dest_uri(src)}.md").read_text("utf-8")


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


def _page_for(url: str) -> str | None:
    """The rendered page (docs/ or a notebook page) behind a /latest/ page URL, if any."""
    if (found := _docs_file_for(url)) is not None:
        return found.relative_to(DOCS).as_posix()
    stem = url[len(BASE) :].partition("#")[0].rstrip("/")
    return next((s for s in (f"{stem}.md", f"{stem}/index.md") if s in PAGES), None)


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
def site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _build_site(tmp_path_factory.mktemp("llms") / "site")


@pytest.fixture(scope="module")
def built(site: Path) -> tuple[str, str]:
    return (site / "llms.txt").read_text("utf-8"), (site / "llms-full.txt").read_text("utf-8")


def test_the_same_tree_writes_the_same_bytes(site: Path, tmp_path: Path) -> None:
    assert _files(_build_site(tmp_path / "again")) == _files(site)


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


def test_every_llms_txt_link_is_the_twin_of_a_page_in_docs(
    built: tuple[str, str], site: Path
) -> None:
    """llmstxt.org: the links "should therefore point to LLM-friendly content, such as the
    markdown versions of pages", so each names a twin, and the build wrote that twin."""
    for line in built[0].splitlines():
        if m := _LINK_LINE.match(line):
            title, url, description = m.groups()
            assert url.startswith(BASE) and url.endswith(f"/{TWIN}"), url
            assert _docs_file_for(url[: -len(TWIN)]) is not None, f"{url} has no page in docs/"
            assert (site / url[len(BASE) :]).is_file(), f"{url}: the build wrote no such twin"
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


def test_llms_full_carries_each_listed_page_as_its_twin(
    built: tuple[str, str], site: Path
) -> None:
    """One text per page: what llms-full.txt carries is the twin, byte for byte."""
    hook = _hook()
    for _, sources in hook.SECTIONS:
        for src in sources:
            assert f"URL: {hook.page_url(src)}\n\n{_twin_of(site, src)}" in built[1], src


# --- the Markdown twins, on the real pages ---------------------------------------------------


def test_every_rendered_page_has_a_twin_and_nothing_else_does(site: Path) -> None:
    """A page without a twin is a page an agent cannot fetch as Markdown; a stray .md is not one."""
    notebook_pages = _load(NOTEBOOKS_HOOK, "docs_hook_notebooks").generated_pages(REPO)
    assert len(PAGES) > 90 and set(notebook_pages) <= PAGES.keys(), "is it reading the pages?"
    written = sorted(p.relative_to(site).as_posix() for p in site.rglob("*.md"))
    assert written == sorted(f"{_dest_uri(src)}.md" for src in PAGES)
    assert all(name.endswith(f"/{TWIN}") or name == TWIN for name in written)


@pytest.mark.parametrize("src", sorted(PAGES))
def test_a_twin_is_its_page_source(site: Path, src: str) -> None:
    """The source without its front matter, every line kept, only relative link targets moved.

    A twin that says something its page does not is worse than no twin, because nothing on the
    site shows the difference. Link targets are the one change, and each must be absolute and
    name a page or file that exists.
    """
    twin = _twin_of(site, src)
    source = _FRONT_MATTER.sub("", PAGES[src], count=1).strip("\n") + "\n"
    assert twin.endswith("\n") and not twin.endswith("\n\n"), src
    assert _LINK_TARGET.sub(r"](\1)", twin) == _LINK_TARGET.sub(r"](\1)", source), src
    for target in _prose_targets(twin):
        assert re.match(r"[a-z][a-z0-9+.-]*:|/", target, re.IGNORECASE), (src, target)
        if target.startswith(BASE):
            resolves = _page_for(target) is not None or _docs_file_for(target) is not None
            assert resolves, f"{src}: {target} points at nothing in the build"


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


@pytest.mark.parametrize(
    ("src", "path"),
    [
        ("index.md", "index.html.md"),
        ("quickstart.md", "quickstart/index.html.md"),
        ("compliance/index.md", "compliance/index.html.md"),
        ("crosswalk/README.md", "crosswalk/index.html.md"),
        ("notebooks/01_x.md", "notebooks/01_x/index.html.md"),
    ],
)
def test_a_twin_sits_at_the_page_url_with_index_html_md_appended(src: str, path: str) -> None:
    """llmstxt.org's rule for a URL without a file name, which every MkDocs directory URL is."""
    hook = _hook()
    assert hook.twin_path(src) == path == f"{_dest_uri(src)}.md"
    assert hook.twin_url(src) == f"{hook.page_url(src)}index.html.md"


def test_a_page_mkdocs_writes_elsewhere_is_a_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """With directory URLs off, the twin would not sit beside its page; a strict build fails."""
    files = _Files({"quickstart.md": "# Q\n"}, dest={"quickstart.md": "quickstart.html"})
    with caplog.at_level(logging.WARNING, logger="mkdocs.hooks.llmstxt"):
        _hook().on_env(None, _config(tmp_path), files)
    assert "quickstart.html" in caplog.text and "quickstart/index.html.md" in caplog.text


def test_a_listed_page_the_build_did_not_render_is_a_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """llms.txt must not link a twin nobody wrote."""
    pages = {src: text for src, text in PAGES.items() if src != "faq.md"}
    with caplog.at_level(logging.WARNING, logger="mkdocs.hooks.llmstxt"):
        site = _build_site(tmp_path / "site", pages)
    assert "faq.md" in caplog.text
    assert "faq/index.html.md" not in (site / "llms.txt").read_text("utf-8")
    assert not (site / "faq" / TWIN).exists()


def test_a_link_to_a_generated_page_resolves(tree: Path) -> None:
    """The notebook pages are not in docs/, so the build's page list is what a link resolves to."""
    hook = _hook()
    out = hook.absolutize("[nb](01_x.md#a)", "notebooks/index.md", tree, {"notebooks/01_x.md"})
    assert out == f"[nb]({BASE}notebooks/01_x/#a)"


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
