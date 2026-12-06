# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""MkDocs hook: write /llms.txt and /llms-full.txt (https://llmstxt.org/) into every docs build.

WHY A HOOK AND NOT THE mkdocs-llmstxt PLUGIN. The plugin was wired first, on 6 December 2026, and
removed the same day: its mdformat-tables dependency caps markdown-it-py below 4, and uv.lock
resolves one version for every environment, so a docs-only feature would have downgraded a package
that rich, and so the CLI and the container image, run on. This needs no dependency beyond MkDocs
itself: the index is built from each page's own title and description, and the full text is each
page's Markdown source.

WHAT IT WRITES, with no network and no clock, so the same tree always writes the same bytes:

* ``llms.txt``: ``# <site_name>``, the ``site_description`` as a quote, a short description, then
  one ``## <section>`` per entry in :data:`SECTIONS`, each page a link line. A page's title is its
  first H1; its description is its front-matter ``description``, else the line in
  :data:`DESCRIPTIONS`, else the first sentences of its first paragraph.
* ``llms-full.txt``: the same header, then every listed page's Markdown source in the same order,
  each preceded by its canonical URL. Relative links are made absolute against :data:`BASE_URL`,
  because a relative link means nothing in a file read outside the site. A relative link whose
  target is not in docs/ is logged as a warning, which ``mkdocs build --strict`` turns into a
  failed build, so the file cannot ship a link to nothing.

Links point at /latest/ (every page's canonical URL; see the ``mike`` entry in mkdocs.yml) whichever
version is being built. scripts/gen_root_stubs.py copies the pair to the site root. Wired under
``hooks:`` in mkdocs.yml; it lives in scripts/ because MkDocs publishes every non-Markdown file it
finds in docs/.
"""

from __future__ import annotations

import logging
import posixpath
import re
from pathlib import Path
from typing import Any, NamedTuple

import yaml

log = logging.getLogger("mkdocs.hooks.llmstxt")

BASE_URL = "https://docs.provael.com/latest/"

DESCRIPTION = (
    "Provael is an open-source command-line tool that red-teams open Vision-Language-Action (VLA) "
    "robot policies in simulation. It reports an attack success rate beside a benign control and "
    "writes evidence files: report.json, SARIF, OSCAL, a CycloneDX ML-BOM and, if you ask for one, "
    "a signed attestation. The files are evidence for a safety or compliance review. Provael does "
    "not certify a policy."
)

#: The pages the two files carry, in order. llms-full.txt is the full text of every page named
#: here, so what goes in is a choice rather than a glob.
SECTIONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Getting started", ("index.md", "quickstart.md", "first-run-transcript.md", "examples.md",
                         "cli.md", "python-api.md", "agents.md")),
    ("Method", ("protocol.md", "attacks.md", "defenses.md")),
    ("Evidence and compliance", ("compliance/index.md", "attestation.md",
                                 "checkpoint-integrity.md")),
    ("Results", ("findings/index.md", "studies/index.md", "errata.md", "roadmap.md")),
    ("Reference", ("glossary.md", "faq.md", "changelog.md")),
)

#: One line each for listed pages whose source has no front-matter ``description``, where the
#: first paragraph does not summarise the page on its own.
DESCRIPTIONS: dict[str, str] = {
    "first-run-transcript.md": "A first run on a clean machine, timed step by step",
    "examples.md": "Runnable examples, simplest first",
    "defenses.md": "How a defense is measured and the bar it has to clear",
    "compliance/index.md": "The compliance crosswalk from the evidence to robot-safety standards "
    "and product law",
    "attestation.md": "The signed, offline-verifiable evidence bundle",
    "checkpoint-integrity.md": "Checking a checkpoint before you load it",
    "findings/index.md": "Results measured on real policies, with denominators and controls",
    "studies/index.md": "Pre-registered studies, both run and not yet run",
    "errata.md": "Dated corrections to published artifacts",
    "roadmap.md": "What is shipped and what is planned",
    "glossary.md": "Definitions of the terms Provael reports",
    "faq.md": "Frequently asked questions",
    "changelog.md": "Where the changelog and releases live",
}

_FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
_FENCE = re.compile(r"^\s*(```|~~~)")
_INLINE_LINK = re.compile(r"\]\(\s*<?([^)\s>]+)>?((?:\s+\"[^\"]*\")?)\s*\)")
_MD_LINK_TEXT = re.compile(r"\[([^\]]*)\]\([^)]*\)")


# A NamedTuple rather than a frozen dataclass: tests load this file by path without registering it
# in sys.modules, which a dataclass under `from __future__ import annotations` needs.
class Page(NamedTuple):
    src: str
    url: str
    title: str
    description: str
    body: str


def page_url(src: str) -> str:
    """The canonical /latest/ URL MkDocs gives ``src`` with directory URLs on."""
    stem = src[: -len(".md")]
    if stem == "index" or stem.endswith(("/index", "/README")):
        stem = stem.rsplit("/", 1)[0] if "/" in stem else ""
    return BASE_URL + (f"{stem}/" if stem else "")


def _prose_lines(body: str) -> list[str]:
    """The body with fenced code blanked out, so a `# comment` in a shell block is not an H1."""
    out, fenced = [], False
    for line in body.splitlines():
        if _FENCE.match(line):
            fenced = not fenced
        out.append("" if fenced or _FENCE.match(line) else line)
    return out


def _first_paragraph(lines: list[str]) -> str:
    para: list[str] = []
    for line in lines:
        if not line.strip():
            if para:
                break
        elif not para and re.match(r"\s*(#|>|!!!|<|\||[-*+] |\d+\. )", line):
            continue
        else:
            para.append(line.strip())
    text = _MD_LINK_TEXT.sub(r"\1", " ".join(para)).replace("**", "")
    sentences = re.split(r"(?<=[.?!])\s+", text)
    summary = sentences[0]
    for sentence in sentences[1:]:
        if len(summary) + len(sentence) > 200:
            break
        summary += " " + sentence
    return summary


def read_page(docs_dir: Path, src: str) -> Page:
    text = (docs_dir / src).read_text(encoding="utf-8")
    meta: dict[str, Any] = {}
    if m := _FRONT_MATTER.match(text):
        loaded = yaml.safe_load(m.group(1))
        meta = loaded if isinstance(loaded, dict) else {}
        text = text[m.end() :]
    lines = _prose_lines(text)
    h1 = next((i for i, line in enumerate(lines) if line.startswith("# ")), None)
    title = lines[h1][2:].strip() if h1 is not None else src
    title = re.sub(r"\s*\{[^}]*\}$", "", title)  # attr_list's `{#id}`
    description = (
        str(meta.get("description") or "")
        or DESCRIPTIONS.get(src, "")
        or _first_paragraph(lines[h1 + 1 :] if h1 is not None else lines)
    )
    description = " ".join(description.split())
    if description and description[-1] not in ".?!":
        description += "."
    return Page(src, page_url(src), title, description, text.strip("\n"))


def absolutize(body: str, src: str, docs_dir: Path) -> str:
    """Rewrite each relative inline link in ``body`` (outside code fences) to an absolute URL."""

    def target(m: re.Match[str]) -> str:
        href, title = m.group(1), m.group(2)
        if re.match(r"[a-z][a-z0-9+.-]*:|/", href, re.IGNORECASE):
            return m.group(0)  # absolute already: https:, mailto:, or site-rooted
        path, _, fragment = href.partition("#")
        frag = f"#{fragment}" if fragment else ""
        if not path:
            return f"]({page_url(src)}{frag}{title})"
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(src), path))
        if not (docs_dir / resolved).is_file():
            log.warning("llms-full.txt: %s links to %s, which is not in docs/", src, href)
            return m.group(0)
        url = page_url(resolved) if resolved.endswith(".md") else BASE_URL + resolved
        return f"]({url}{frag}{title})"

    out, fenced = [], False
    for line in body.splitlines():
        if _FENCE.match(line):
            fenced = not fenced
            out.append(line)
        else:
            out.append(line if fenced else _INLINE_LINK.sub(target, line))
    return "\n".join(out)


def _escape(title: str) -> str:
    return title.replace("[", r"\[").replace("]", r"\]")


def render(docs_dir: Path, site_name: str, summary: str) -> tuple[str, str]:
    """``(llms.txt, llms-full.txt)`` for the pages in :data:`SECTIONS`."""
    header = f"# {site_name}\n\n> {' '.join(summary.split())}\n\n{DESCRIPTION}\n"
    index, full = [header], [header]
    for section, sources in SECTIONS:
        pages = [read_page(docs_dir, src) for src in sources]
        index.append(f"## {section}\n")
        index.append("".join(f"- [{_escape(p.title)}]({p.url}): {p.description}\n" for p in pages))
        full.extend(f"URL: {p.url}\n\n{absolutize(p.body, p.src, docs_dir)}\n" for p in pages)
    return "\n".join(index), "\n".join(full)


def on_post_build(config: Any, **kwargs: Any) -> None:
    index, full = render(
        Path(config.docs_dir), config.site_name, config.site_description or ""
    )
    site = Path(config.site_dir)
    (site / "llms.txt").write_text(index, encoding="utf-8")
    (site / "llms-full.txt").write_text(full, encoding="utf-8")
