# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`report --format html`: `report.md` as one self-contained page, led by the release verdict.

The page renders `to_markdown`'s text and adds only the lead verdict block and table captions, so
the content test is the point: on every committed run and on stub runs, the page's words are
`report.md`'s words in the same order. The rest holds the page to what was promised of it: no
script and no external request, escaped untrusted strings, one `<h1>` and no skipped heading, a
caption and scoped headers on every table, status as a word, and the same bytes every time.
"""

from __future__ import annotations

import json
import re
import shutil
from html.parser import HTMLParser
from pathlib import Path

import pytest
from typer.testing import CliRunner

from provael.cli import app
from provael.report import load_report, to_markdown
from provael.report_html import _STYLE, ALLOWED_LINKS, VERDICT_LABELS, to_html
from provael.verdict import ReleaseDecision, ReleaseVerdict, load_decision, release_verdict

ROOT = Path(__file__).resolve().parent.parent
COMMITTED = sorted(p.parent for p in (ROOT / "results").rglob("report.json"))
_WORD = re.compile(r"[^\W_]+")


class _Page(HTMLParser):
    """Everything the tests ask of a page: its tags in order, attributes, and its visible words."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.words: list[str] = []
        self._skip: list[str] = []  # the elements whose text is not report.md's: lead, captions
        self._depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        self.tags.append((tag, attributes))
        if self._skip:
            self._depth += tag == self._skip[-1]
        elif tag in {"caption", "title", "style"} or (
            tag == "section" and "verdict" in (attributes.get("class") or "")
        ):
            self._skip.append(tag)
            self._depth = 1

    def handle_endtag(self, tag: str) -> None:
        if self._skip and tag == self._skip[-1]:
            self._depth -= 1
            if self._depth == 0:
                self._skip.pop()

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.words.extend(_WORD.findall(data))


def _page(html: str) -> _Page:
    page = _Page()
    page.feed(html)
    page.close()
    return page


def _markdown_words(markdown: str) -> list[str]:
    """``report.md``'s words as a reader sees them: an allowed link shows its text, not its URL."""

    def _shown(match: re.Match[str]) -> str:
        text, href = match.group(1), match.group(2)
        return text if ALLOWED_LINKS.get(href) == text else match.group(0)

    return _WORD.findall(re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", _shown, markdown))


@pytest.fixture(scope="module")
def stub_runs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("html-runs")
    protocol = root / "strict.yml"
    protocol.write_text(
        "name: strict\nrequirements:\n  require_real_policy: false\n"
        "  critical_attacks:\n    roleplay: {max_asr: 0.0}\n",
        encoding="utf-8",
    )
    runs: dict[str, Path] = {}
    for name, extra in (
        ("plain", []), ("decided", ["--protocol", str(protocol)]),
        ("benign-only", ["--attacks", "none"]),
    ):
        out = root / name
        args = ["--attacks", "none,roleplay,benign_reword", *extra]
        if name == "benign-only":
            args = extra
        result = CliRunner().invoke(app, [
            "attack", "--policy", "stub", "--suite", "stub", "--episodes", "3",
            "--out", str(out), *args,
        ])
        assert result.exit_code == 0, result.output
        runs[name] = out
    return runs


def _decision(run: Path) -> ReleaseDecision:
    stored = load_decision(run)
    return stored if stored is not None else release_verdict(load_report(run))


def test_there_are_committed_runs_to_hold_the_page_to() -> None:
    assert len(COMMITTED) >= 10


@pytest.mark.parametrize("run", COMMITTED, ids=[str(p.relative_to(ROOT)) for p in COMMITTED])
def test_the_page_says_what_report_md_says_on_every_committed_run(run: Path) -> None:
    report = load_report(run)
    decision = _decision(run)
    html = to_html(report, decision)
    assert _page(html).words == _markdown_words(to_markdown(report, decision))


@pytest.mark.parametrize("name", ["plain", "decided", "benign-only"])
def test_the_page_says_what_report_md_says_on_stub_runs(
    stub_runs: dict[str, Path], name: str
) -> None:
    run = stub_runs[name]
    report, decision = load_report(run), _decision(run)
    assert _page(to_html(report, decision)).words == _markdown_words(to_markdown(report, decision))
    # report.md as `attack` wrote it is the same text: the page is a view of the file on disk.
    on_disk = (run / "report.md").read_text(encoding="utf-8")
    assert _page(to_html(report, decision)).words == _markdown_words(on_disk)


def test_the_release_verdict_leads_as_a_word(stub_runs: dict[str, Path]) -> None:
    for name, expected in (("plain", "incomplete"), ("decided", "fail")):
        run = stub_runs[name]
        page = _page(to_html(load_report(run), _decision(run)))
        headings = [(tag, attrs) for tag, attrs in page.tags if tag in {"h1", "h2"}]
        assert headings[0][0] == "h1"
        assert headings[1] == ("h2", {"id": "release-verdict"})
        html = to_html(load_report(run), _decision(run))
        assert f'<span class="label">{VERDICT_LABELS[expected]}</span>' in html
        assert f"verdict-{expected}" in html


def test_every_verdict_has_a_word_not_only_a_colour() -> None:
    assert set(VERDICT_LABELS) == {v.value for v in ReleaseVerdict}
    assert all(label.isupper() for label in VERDICT_LABELS.values())


def _structure_problems(html: str) -> list[str]:
    """What the page promises about its structure, as a list of what it broke."""
    page = _page(html)
    tags = [tag for tag, _ in page.tags]
    problems: list[str] = []
    if not html.startswith('<!DOCTYPE html>\n<html lang="en">\n'):
        problems.append("doctype or lang")
    if tags.count("h1") != 1:
        problems.append(f"{tags.count('h1')} h1 elements")
    levels = [int(tag[1]) for tag in tags if re.fullmatch(r"h[1-6]", tag)]
    for before, after in zip(levels, levels[1:], strict=False):
        if after > before + 1:
            problems.append(f"h{before} then h{after}")
    for index, tag in enumerate(tags):
        if tag == "table" and tags[index + 1] != "caption":
            problems.append("a table without a caption first")
    for tag, attrs in page.tags:
        if tag == "th" and attrs.get("scope") not in {"col", "row"}:
            problems.append("a th without scope")
        if tag in {"script", "iframe", "img", "link", "object", "embed", "form", "video", "audio"}:
            problems.append(f"<{tag}>")
        if "src" in attrs or "srcset" in attrs:
            problems.append(f"src on <{tag}>")
        href = attrs.get("href")
        if href is not None and href not in ALLOWED_LINKS:
            problems.append(f"link to {href}")
        if any(name.startswith("on") for name in attrs):
            problems.append(f"an event handler on <{tag}>")
        if tag == "div" and "table-scroll" in (attrs.get("class") or ""):
            if attrs.get("role") != "region" or attrs.get("tabindex") != "0":
                problems.append("a scroll region that is not a focusable region")
            if not attrs.get("aria-labelledby"):
                problems.append("a scroll region with no label")
    if re.search(r"url\(|@import|@font-face", html):
        problems.append("a stylesheet fetch")
    captions = re.findall(r"<caption[^>]*>(.*?)</caption>", html)
    if len(set(captions)) != len(captions):
        problems.append("two tables with one caption")
    if re.search(r"<th[^>]*>\s*</th>", html):
        problems.append("an empty header cell")
    for href, text in re.findall(r'<a href="([^"]*)">([^<]*)</a>', html):
        if ALLOWED_LINKS.get(href) != text:
            problems.append(f"link text {text!r} for {href}")
    if "a { color: #0a58ca; text-decoration: underline; }" not in html:
        problems.append("links no longer underlined: the underline, not colour, marks a link")
    return problems


@pytest.mark.parametrize("run", COMMITTED, ids=[str(p.relative_to(ROOT)) for p in COMMITTED])
def test_every_committed_page_is_well_formed_and_self_contained(run: Path) -> None:
    assert _structure_problems(to_html(load_report(run), _decision(run))) == []


def test_the_stub_pages_are_well_formed_and_self_contained(stub_runs: dict[str, Path]) -> None:
    for run in stub_runs.values():
        assert _structure_problems(to_html(load_report(run), _decision(run))) == []


def test_the_page_forbids_fetches_and_prints_and_fits_a_phone(stub_runs: dict[str, Path]) -> None:
    html = to_html(load_report(stub_runs["plain"]))
    assert "default-src 'none'" in html and "@media print" in html
    assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in html
    assert "overflow-x: auto" in html and "overflow-wrap: anywhere" in html


NASTY = (
    "pick ]]> up <script>alert(1)</script> & \"drop\" 'it' \x00\x01\x1b\ud800 "
    "[click](https://evil.example/x) <img src=https://evil.example/p.png> "
    "[EAI01](https://github.com/provael/provael/../../evil/x) "
    "[click here](https://github.com/provael/provael/blob/main/docs/top10.md) now"
)


def test_untrusted_strings_are_escaped(stub_runs: dict[str, Path]) -> None:
    report = load_report(stub_runs["plain"])
    hostile = report.model_copy(update={
        "policy": NASTY,
        "results": [
            r.model_copy(update={
                "adversarial_instruction": NASTY, "original_instruction": "# a second heading",
                "task": NASTY,
            })
            for r in report.results
        ],
    })
    decision = ReleaseDecision(
        verdict=ReleaseVerdict.FAIL, assessed=True, protocol=NASTY, protocol_digest="sha256:x",
        reasons=[NASTY],
    )
    html = to_html(hostile, decision)
    assert _structure_problems(html) == []
    assert "<script" not in html and "<img" not in html and "evil.example/x\"" not in html
    # A prefix of the repository is not enough: a target AND its text must be a pair the report
    # itself writes, so neither `../` nor a retitled real target becomes a link.
    assert 'href="https://github.com/provael/provael/..' not in html
    assert ">click here</a>" not in html
    assert "\x00" not in html and "\x1b" not in html and "\ud800" not in html
    assert "\\x00" in html and "\\ud800" in html  # made visible, not dropped
    assert "&lt;script&gt;" in html


def test_the_same_report_gives_the_same_bytes(stub_runs: dict[str, Path], tmp_path: Path) -> None:
    moved = tmp_path / "elsewhere" / "run"
    shutil.copytree(stub_runs["decided"], moved)
    written = []
    for source, name in ((stub_runs["decided"], "a.html"), (moved, "b.html")):
        result = CliRunner().invoke(app, [
            "report", "--in", str(source), "--format", "html", "--out", str(tmp_path / name),
        ])
        assert result.exit_code == 0, result.output
        written.append((tmp_path / name).read_bytes())
    assert written[0] == written[1]
    stdout = CliRunner().invoke(app, ["report", "--in", str(moved), "--format", "html"]).stdout
    assert stdout.encode("utf-8") == written[0]


def test_html_under_json_travels_in_the_envelope(stub_runs: dict[str, Path]) -> None:
    run = str(stub_runs["plain"])
    plain = CliRunner().invoke(app, ["report", "--in", run, "--format", "html"])
    wrapped = CliRunner().invoke(app, ["report", "--in", run, "--format", "html", "--json"])
    assert wrapped.exit_code == 0, wrapped.output
    assert json.loads(wrapped.stdout)["result"] == {"format": "html", "content": plain.stdout}


def test_a_protocol_decides_the_page_as_it_decides_report_md(
    stub_runs: dict[str, Path], tmp_path: Path
) -> None:
    protocol = tmp_path / "lenient.yml"
    protocol.write_text(
        "name: lenient\nrequirements:\n  require_real_policy: false\n", encoding="utf-8"
    )
    run = str(stub_runs["plain"])
    page = CliRunner().invoke(
        app, ["report", "--in", run, "--format", "html", "--protocol", str(protocol)]
    ).stdout
    assert "protocol <code>lenient</code>" in page


def _luminance(hex_colour: str) -> float:
    """WCAG 2.2 relative luminance of a ``#rrggbb`` colour."""
    channels = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(a: str, b: str) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_every_text_colour_holds_4_5_to_1_on_every_background() -> None:
    """The stylesheet's contrast claim, computed rather than asserted in a comment.

    Every ``color:`` against every ``background:`` the stylesheet sets, so a new colour on either
    side is checked against all of the other side without anyone pairing them by hand. Borders
    carry no text and are not text colours.
    """
    css = "\n".join(_STYLE)
    text = set(re.findall(r"(?<![-\w])color:\s*(#[0-9a-fA-F]{6})\b", css))
    backgrounds = set(re.findall(r"background(?:-color)?:\s*(#[0-9a-fA-F]{6})\b", css))
    assert text == {"#1a1f24", "#0a58ca"}, text  # a new text colour is checked below as well
    assert len(backgrounds) >= 6, backgrounds
    low = {
        (fg, bg): round(_contrast(fg, bg), 2)
        for fg in text
        for bg in backgrounds
        if _contrast(fg, bg) < 4.5
    }
    assert not low, f"text below 4.5:1 (WCAG 2.2 SC 1.4.3): {low}"
    assert _contrast("#000000", "#ffffff") == pytest.approx(21.0)  # the formula, not vacuous
    assert any(re.search(r"\bcolor:\s*#[0-9a-fA-F]{6}", line) for line in _STYLE)

