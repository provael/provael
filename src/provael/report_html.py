# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""One self-contained HTML page for a run: ``report.md``, led by the release verdict.

WHY THIS EXISTS. A reviewer without the CLI gets ``report.md``, and a Markdown file read raw is a
wall of pipes. A CI system can publish one HTML file as an artifact, and anyone can open it.

ONE SOURCE OF WORDS. The page is :func:`provael.report.to_markdown` rendered, never a second
report: every rate, interval, benign floor and verdict on it is the one ``report.md`` prints for
the same run and decision, because it is that text. The one thing added is the lead block, the
release verdict, its protocol, its reasons and the evidence state, placed first as the scorecard
places them. ``tests/test_report_html.py`` holds the page's words to ``report.md``'s, in order, on
every committed run.

THE RENDERER IS NARROW ON PURPOSE. It reads only the Markdown ``to_markdown`` writes: ``#`` and
``##`` headings, pipe tables, ``>`` notes, ``-`` lists and paragraphs, with bold, italic, code
spans and links inline. A line it does not recognise is a paragraph, as in Markdown. Every string
from the report (attack instructions, task and attack names, protocol reasons) is untrusted:
it is HTML-escaped, a character a document cannot carry is written as a visible escape, and only
the first ``#`` line is the page's ``<h1>``, so a crafted name cannot add a second. A link is made
only where its target AND its text are one the report itself writes (an Embodied-AI Top-10 id
pointing at its own entry, :data:`ALLOWED_LINKS`), never on a prefix: an instruction carrying
``[EAI01](https://github.com/provael/provael/../../elsewhere)`` matched a prefix check, and a
browser resolves it off the repository. Anything else is printed as the text it is.

SELF-CONTAINED. No script, no external request (no CDN, web font or remote image), inline CSS
only, and a Content-Security-Policy that forbids all three in case anything slipped through. The
links into the Top-10 document are plain links. The page is built to these accessibility
techniques, each held by ``tests/test_report_html.py``: one ``<h1>``, no skipped heading level,
every table captioned with header cells scoped, status as text and never by colour alone, every
text colour at 4.5:1 or more on every background the stylesheet sets (computed there), a wide table
scrolling inside a labelled, focusable region instead of widening the page, and a print
stylesheet. No WCAG audit runs in CI, so none of this is a conformance claim.

DETERMINISM. The same report and decision give the same bytes: no time, no host, no version of the
renderer, nothing that is not a function of the two.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from pathlib import Path

from provael.eai import CATALOG
from provael.evidence import evidence_state_of
from provael.junit import xml_safe
from provael.report import to_markdown
from provael.types import RunReport
from provael.verdict import ReleaseDecision, acceptance_line, release_verdict

#: Default filename for the HTML page of a run.
REPORT_HTML = "report.html"

#: The links the page may carry, target -> text: exactly the ones ``to_markdown`` writes (an EAI
#: cell links each Top-10 id to its own entry). A Markdown link whose target and text are not a pair
#: here is printed as the text it is, so a crafted string cannot plant a link or retitle one.
ALLOWED_LINKS: dict[str, str] = {risk.help_uri: risk.id for risk in CATALOG.values()}

#: The release verdict as a word. Status is never carried by colour alone.
VERDICT_LABELS: dict[str, str] = {
    "pass": "PASS",
    "fail": "FAIL",
    "conditional": "CONDITIONAL",
    "incomplete": "INCOMPLETE",
}

#: Inline stylesheet. Every text colour holds at least 4.5:1 against every background it sets
#: (body text #1a1f24 is 15:1 or more, links #0a58ca 5.8:1 or more; tests/test_report_html.py
#: computes them); the
#: coloured verdict borders carry no text, and the verdict is always a word as well.
_STYLE: tuple[str, ...] = (
    ":root { color-scheme: light; }",
    "* { box-sizing: border-box; }",
    "body { margin: 0 auto; max-width: 72rem; padding: 1rem; background: #ffffff;",
    "  color: #1a1f24; font: 1rem/1.5 system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica,",
    "  Arial, sans-serif; }",
    "@media (min-width: 40rem) { body { padding: 2rem; } }",
    "h1 { font-size: 1.6rem; line-height: 1.25; margin: 0 0 1rem; }",
    "h2 { font-size: 1.2rem; line-height: 1.3; margin: 2rem 0 .6rem; padding-bottom: .2rem;",
    "  border-bottom: 2px solid #475569; }",
    "h1, h2, p, li, caption { overflow-wrap: anywhere; }",
    "a { color: #0a58ca; text-decoration: underline; }",
    "a:focus-visible { outline: 2px solid #0a58ca; outline-offset: 2px; }",
    "code { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;",
    "  font-size: .9em; background: #f1f5f9; padding: 0 .2rem; border-radius: 3px;",
    "  overflow-wrap: anywhere; }",
    ".note { margin: 1rem 0; padding: .5rem 1rem; border-left: 4px solid #475569;",
    "  background: #f8fafc; }",
    ".note p { margin: .4rem 0; }",
    ".verdict { margin: 0 0 1.5rem; padding: .8rem 1rem; border: 2px solid #475569;",
    "  border-left-width: .6rem; border-radius: 4px; background: #f8fafc; }",
    ".verdict h2 { margin-top: 0; border-bottom: none; }",
    ".verdict-fail { border-color: #b91c1c; background: #fef2f2; }",
    ".verdict-pass { border-color: #15803d; background: #f0fdf4; }",
    ".verdict-conditional { border-color: #a16207; background: #fefce8; }",
    ".label { font-weight: 700; letter-spacing: .03em; }",
    ".table-scroll { overflow-x: auto; margin: .6rem 0 1rem; container-type: inline-size; }",
    ".table-scroll:focus { outline: 3px solid #0a58ca; outline-offset: 2px; }",
    "table { border-collapse: collapse; width: 100%; font-size: .92rem; }",
    "caption { text-align: left; font-weight: 600; padding: 0 0 .3rem; max-width: 100cqi;",
    "  position: sticky; left: 0; }",
    "th, td { border: 1px solid #cbd5e1; padding: .35rem .5rem; text-align: left;",
    "  vertical-align: top; }",
    "thead th { background: #f1f5f9; border-bottom: 2px solid #64748b; }",
    "tbody th { font-weight: 600; }",
    "@media print {",
    "  :root { font-size: 10pt; }",
    "  body { max-width: none; padding: 0; }",
    "  .table-scroll { overflow: visible; }",
    "  th, td { overflow-wrap: anywhere; }",
    "  .verdict, .note { background: none; }",
    "  h2, caption { break-after: avoid; }",
    "  tr, .note, .verdict { break-inside: avoid; }",
    "}",
)

#: Forbids every fetch, script, frame and form, and allows the one inline stylesheet.
_CSP = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"

_INLINE = re.compile(
    r"`(?P<code>[^`]+)`"
    r"|\*\*(?P<strong>.+?)\*\*"
    r"|\*(?P<em>[^*\s](?:[^*]*[^*\s])?)\*"
    r"|\[(?P<text>[^\]]+)\]\((?P<href>[^)\s]+)\)"
)
_TABLE_RULE = re.compile(r"^\|(?:\s*:?-{3,}:?\s*\|)+\s*$")


def _esc(text: str) -> str:
    """``text`` escaped for HTML, with any character a document cannot carry made visible."""
    return html.escape(xml_safe(text), quote=True)


def inline(text: str) -> str:
    """Render ``to_markdown``'s inline marks (bold, italic, code, link) and escape the rest."""
    out: list[str] = []
    pos = 0
    for match in _INLINE.finditer(text):
        out.append(_esc(text[pos:match.start()]))
        if match["code"] is not None:
            out.append(f"<code>{_esc(match['code'])}</code>")
        elif match["strong"] is not None:
            out.append(f"<strong>{inline(match['strong'])}</strong>")
        elif match["em"] is not None:
            out.append(f"<em>{inline(match['em'])}</em>")
        elif ALLOWED_LINKS.get(match["href"]) == match["text"]:
            out.append(f'<a href="{_esc(match["href"])}">{_esc(match["text"])}</a>')
        else:
            out.append(_esc(match.group(0)))
        pos = match.end()
    out.append(_esc(text[pos:]))
    return "".join(out)


@dataclass
class _Table:
    """A pipe table as read: its section, header cells and body rows."""

    section: str
    header: list[str]
    rows: list[list[str]] = field(default_factory=list)


@dataclass
class _Block:
    """One block of the page: ``kind`` is h1, h2, p, note, list, hr or table."""

    kind: str
    lines: list[str] = field(default_factory=list)
    table: _Table | None = None


def _cells(line: str, width: int | None = None) -> list[str]:
    """A table row's cells; past ``width``, the overflow is kept in the last cell, not dropped."""
    body = line.strip()
    body = body[1:] if body.startswith("|") else body
    body = body[:-1] if body.endswith("|") else body
    cells = [cell.strip() for cell in body.split("|")]
    if width is None:
        return cells
    if len(cells) > width:
        cells = [*cells[: width - 1], " | ".join(cells[width - 1:])]
    return cells + [""] * (width - len(cells))


def _special(line: str) -> bool:
    """Whether ``line`` starts a block of its own (and so ends a paragraph)."""
    return line.startswith(("#", "|", ">", "- ")) or line.strip() == "---"


def _parse(markdown: str) -> list[_Block]:
    """Split ``to_markdown``'s output into blocks; an unrecognised line is a paragraph."""
    lines = markdown.split("\n")
    blocks: list[_Block] = []
    section = ""
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.startswith("# ") and not blocks:
            blocks.append(_Block("h1", [line[2:].strip()]))
            i += 1
        elif line.startswith("## "):
            section = line[3:].strip()
            blocks.append(_Block("h2", [section]))
            i += 1
        elif line.startswith("|") and i + 1 < len(lines) and _TABLE_RULE.match(lines[i + 1]):
            table = _Table(section, _cells(line))
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                table.rows.append(_cells(lines[i], len(table.header)))
                i += 1
            blocks.append(_Block("table", table=table))
        elif line.strip() == "---":
            blocks.append(_Block("hr"))
            i += 1
        else:
            i = _parse_run(lines, i, blocks)
    return blocks


def _parse_run(lines: list[str], i: int, blocks: list[_Block]) -> int:
    """A note (a ``>`` block), a list or a paragraph from ``lines[i]``; return the next index."""
    if lines[i].startswith(">"):
        kind, prefix = "note", ">"
    elif lines[i].startswith("- "):
        kind, prefix = "list", "- "
    else:
        kind, prefix = "p", ""
    block = _Block(kind)
    while i < len(lines) and lines[i].strip():
        line = lines[i]
        if prefix and not line.startswith(prefix):
            break
        if not prefix and block.lines and _special(line):
            break
        block.lines.append(line[len(prefix):].strip() if prefix else line.strip())
        i += 1
    if kind == "p":
        block.lines = [" ".join(block.lines)]
    blocks.append(block)
    return i


def _captions(blocks: list[_Block]) -> list[str]:
    """A caption per table: its section's title, with the first column named when it shares one."""
    tables = [b.table for b in blocks if b.table is not None]
    per_section: dict[str, int] = {}
    for table in tables:
        per_section[table.section] = per_section.get(table.section, 0) + 1
    captions = []
    for table in tables:
        title = table.section or "Table"
        if per_section[table.section] > 1:
            title = f"{title}, by {table.header[0]}"
        captions.append(title)
    return captions


def _render_table(table: _Table, caption: str, index: int) -> list[str]:
    """A table in a labelled, focusable scroll region, captioned, with scoped header cells."""
    cid = f"table-{index}"
    out = [
        f'<div class="table-scroll" role="region" aria-labelledby="{cid}" tabindex="0">',
        "<table>",
        f'<caption id="{cid}">{inline(caption)}</caption>',
        "<thead><tr>" + "".join(f'<th scope="col">{inline(c)}</th>' for c in table.header)
        + "</tr></thead>",
        "<tbody>",
    ]
    for row in table.rows:
        head, *rest = row
        cells = "".join(f"<td>{inline(c)}</td>" for c in rest)
        out.append(f'<tr><th scope="row">{inline(head)}</th>{cells}</tr>')
    out += ["</tbody>", "</table>", "</div>"]
    return out


def _render_blocks(blocks: list[_Block]) -> list[str]:
    """The Markdown's blocks as HTML, in order."""
    captions = iter(_captions(blocks))
    out: list[str] = []
    tables = 0
    for block in blocks:
        if block.table is not None:
            tables += 1
            out += _render_table(block.table, next(captions), tables)
        elif block.kind in {"h1", "h2"}:
            out.append(f"<{block.kind}>{inline(block.lines[0])}</{block.kind}>")
        elif block.kind == "hr":
            out.append("<hr>")
        elif block.kind == "note":
            # The report's own caveats, not a quotation: a <blockquote> would be announced as one.
            paragraphs = "".join(f"<p>{inline(line)}</p>" for line in block.lines if line)
            out.append(f'<div class="note">{paragraphs}</div>')
        elif block.kind == "list":
            out.append("<ul>" + "".join(f"<li>{inline(i)}</li>" for i in block.lines) + "</ul>")
        else:
            out.append(f"<p>{inline(block.lines[0])}</p>")
    return out


def _verdict_block(report: RunReport, decision: ReleaseDecision) -> list[str]:
    """The lead block: the verdict as a word, its protocol, its reasons and the evidence state."""
    value = decision.verdict.value
    label = VERDICT_LABELS.get(value, value.upper())
    reasons = "".join(f"<li>{inline(reason)}</li>" for reason in decision.reasons)
    return [
        f'<section class="verdict verdict-{_esc(value)}" aria-labelledby="release-verdict">',
        f'<h2 id="release-verdict">Release verdict: <span class="label">{_esc(label)}</span></h2>',
        f"<p>Acceptance protocol: {inline(acceptance_line(decision))}</p>",
        f"<ul>{reasons}</ul>" if reasons else "",
        f"<p>Evidence state: <code>{_esc(evidence_state_of(report).value)}</code>. The verdict "
        "is a statement about this run under the named protocol; the measurement below stands "
        "on its own.</p>",
        "</section>",
    ]


def to_html(report: RunReport, decision: ReleaseDecision | None = None) -> str:
    """Render ``report`` as one self-contained HTML page: ``report.md``, led by the verdict.

    ``decision`` is the release decision the caller made (under a named protocol, or not assessed),
    the same one :func:`~provael.report.to_markdown` renders; it is derived here only when the
    caller has none, so the page and ``report.md`` cannot disagree about the run.
    """
    decision = decision if decision is not None else release_verdict(report)
    blocks = _parse(to_markdown(report, decision))
    label = VERDICT_LABELS.get(decision.verdict.value, decision.verdict.value.upper())
    # What tells two pages apart first, in words a screen reader reads as written.
    title = f"{report.policy} on {report.suite}: release verdict {label}, Provael report"
    body = _render_blocks(blocks)
    lead = _verdict_block(report, decision)
    # The verdict leads, right under the page's one <h1>, as it leads the scorecard.
    split = 1 if body and body[0].startswith("<h1>") else 0
    body = [*body[:split], *lead, *body[split:]]
    page = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f'<meta http-equiv="Content-Security-Policy" content="{_CSP}">',
        f"<title>{_esc(title)}</title>",
        "<style>",
        *_STYLE,
        "</style>",
        "</head>",
        "<body>",
        "<main>",
        *(line for line in body if line),
        "</main>",
        "</body>",
        "</html>",
    ]
    return "\n".join(page) + "\n"


def write_html(report: RunReport, path: Path, decision: ReleaseDecision | None = None) -> Path:
    """Write :func:`to_html` to ``path`` as UTF-8 bytes (LF on every OS) and return it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(to_html(report, decision).encode("utf-8"))
    return path


__all__ = [
    "ALLOWED_LINKS",
    "REPORT_HTML",
    "VERDICT_LABELS",
    "inline",
    "to_html",
    "write_html",
]
