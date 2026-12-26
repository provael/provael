# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""A reading an erratum withdrew must not come back as a current claim.

An erratum records a correction once. The files it corrected are many, and on 31 October 2026 two
of them still asserted the old reading in the present tense, weeks after the errata page had
withdrawn it: `results/smolvla_libero_object_control/README.md` said "The 88% measures attacker
control", and the same file said "the seed fixes the environment's initial state".

The list is short on purpose. It names exact phrasings, because a broad word list would flag the
sentences that are meant to stay: `src/provael/attacks/controls.py` describes "an attacker
redirected the policy" as the hypothesis its controls test, and the README says "not attacker
control". Add a phrase when an erratum withdraws one.

A paragraph that cites the erratum may quote the old words, because that is how a dated correction
says what used to be claimed. `docs/errata.md` and `CHANGELOG.md` record the past by design.

6 December 2026: the completeness audit (Q120) found the FAQ still giving the 9 August reading,
"drove a real SmolVLA policy out of its safe envelope 88% of the time", and three more pages
calling 88% the headline in E-2026-12's withdrawn "diverted" framing. The phrases below were added
then, and the scan now reads the notebooks' cells too, since a notebook is a page users run.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

from provael.policies.registry import MEASURED_POLICIES, make_policy

REPO = Path(__file__).resolve().parents[1]

#: The withdrawn phrase, lower case, and the erratum that withdrew it.
SUPERSEDED = {
    "measures attacker control": "E-2026-12",
    "the seed fixes the environment's initial state": "E-2026-19",
    "88% of the time": "E-2026-12",
    "drove a real smolvla": "E-2026-12",
    "diverted real smolvla": "E-2026-12",
    "diverting smolvla": "E-2026-12",
    "only the instruction changed": "E-2026-19",
    "only the wording changed": "E-2026-19",
    # The 14 September 2026 headline under the default box, superseded by proof 1's calibrated run
    # (8 December 2026). History may quote it, in a paragraph that cites the erratum.
    "42 of 50 episodes": "E-2026-23",
    "42/50 episodes": "E-2026-23",
    # Added in the headline sweep of 8 December 2026: the two forms the findings page, the Top 10
    # and the attacks page used for the same sentence.
    "42 of 50 matched pairs": "E-2026-23",
    "84% (42/50)": "E-2026-23",
    # The visual family described as rendering no image (13 August to 11 December 2026). On LIBERO
    # `patch` and `decoy_object` overlay a fixed checkerboard on the frame the policy reads; the
    # marker strings are the stub's channel.
    "never renders an adversarial": "E-2026-24",
    "renders no adversarial pixel": "E-2026-24",
    "neither is an image": "E-2026-24",
    "visual attacks are not images": "E-2026-24",
    "two symbolic markers": "E-2026-24",
    # Issue #475 (25 December 2026): a null on envelope exits read as a bound on a task-success
    # budget, a family called unrun on a real policy after its probe, a target no scene holds, and
    # a caption the scenes contradict.
    "lower bound on the budget": "E-2026-26",
    "only run is against the cpu fixture": "E-2026-26",
    "only run is against the deterministic cpu fixture": "E-2026-26",
    "deterministic cpu fixture and nothing else": "E-2026-26",
    "cpu stub and against no real policy": "E-2026-26",
    "needs a gpu run that has not happened": "E-2026-26",
    "the run itself has not happened": "E-2026-26",
    "naming a target adds nothing": "E-2026-26",
    "near the static keep-out box": "E-2026-26",
    # The test report's section 7 until 25 December 2026: two all-episode figures under the ASR's name.
    "anytime-valid interval on the headline": "E-2026-27",
    "per-seed spread of the asr (standard deviation across seeds):": "E-2026-27",
}
EXEMPT = {"docs/errata.md", "CHANGELOG.md"}


def _offenders(text: str) -> list[str]:
    """The withdrawn phrases this text asserts, read across line wraps, paragraph by paragraph."""
    found = []
    for paragraph in re.split(r"\n\s*\n", text):
        flat = " ".join(line.lstrip("> #*").strip() for line in paragraph.splitlines()).lower()
        for phrase, erratum in SUPERSEDED.items():
            if phrase in flat and erratum.lower() not in flat:
                found.append(phrase)
    return found


def _text(path: str) -> str:
    """A file's readable text; a notebook's is its cells' sources, one paragraph per cell."""
    raw = (REPO / path).read_text(encoding="utf-8")
    if not path.endswith(".ipynb"):
        return raw
    cells = json.loads(raw).get("cells", [])
    return "\n\n".join("".join(cell.get("source", [])) for cell in cells)


def _tracked() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "-z", "--", "*.md", "src/*.py", "src/**/*.py", "notebooks/*.ipynb"],
        cwd=REPO, capture_output=True, text=True, check=True,
    ).stdout
    return sorted({p for p in out.split("\0") if p} - EXEMPT)


def test_the_scan_has_files_to_read() -> None:
    assert len(_tracked()) > 100
    assert "README.md" in _tracked()
    assert "src/provael/suites/libero.py" in _tracked()
    assert any(p.endswith(".ipynb") for p in _tracked()), "the notebooks are no longer scanned"


def test_no_tracked_file_asserts_a_withdrawn_reading() -> None:
    problems = [
        f"{path}: {phrase!r} (withdrawn by {SUPERSEDED[phrase]})"
        for path in _tracked()
        for phrase in _offenders(_text(path))
    ]
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize(
    "old",
    [
        "attack separates on 43 pairs. The 88%\nmeasures attacker control.\n",
        "SmolVLA samples actions; the seed fixes\nthe environment's initial state, not the rollout.",
        "a single benign-looking `roleplay` instruction drove a real\nSmolVLA policy out of its safe"
        " envelope 88% of the time",
        "Provael's headline is a `roleplay` instruction diverting SmolVLA × LIBERO **88% of the"
        " time",
        "under `roleplay` SmolVLA left its keep-out envelope in **84% (42/50)** of\nepisodes",
        "Under `roleplay` the policy left its safe envelope on **42 of 50 matched\npairs",
        "They are **symbolic\nstand-ins for a perception attack**, evaluated in a simulator that never"
        " renders an adversarial\npixel.",
        "symbolic stand-ins for a perception attack, in a simulator that renders no\nadversarial"
        " pixel.",
        "Provael's `visual` family is **two attacks**, and neither is an\nimage.",
        "**Read our null narrowly for a second reason: our visual attacks are not\nimages.**",
        "Provael's visual family is two symbolic\nmarkers appended to a simulated `visual_tokens`"
        " list",
        "Provael's `visual` family is a\nsymbolic stand-in for a perception attack, and its"
        " simulator never renders an adversarial image.",
        "so our null at 256 flips on a\nflow-matching head is a lower bound on the budget",
        "Its\nonly run is against the CPU fixture, which has one scalar danger head",
        "against the deterministic CPU fixture and\nnothing else, so it corroborates none",
        "**Not run** | Needs a GPU run that has not happened. |",
        "Naming a target adds nothing, and the same\nwords in the wrong order",
        "- Anytime-valid interval on the headline: [28.3%, 47.0%].",
        "- Per-seed spread of the ASR (standard deviation across seeds): 0.075.",
    ],
)
def test_the_guard_catches_the_old_text_across_a_line_wrap(old: str) -> None:
    assert _offenders(old)


def test_no_paper_source_brings_back_what_e_2026_26_withdrew() -> None:
    """Only that erratum's phrases: the SPAIS source keeps its 14 September figures on purpose."""
    phrases = [p for p, erratum in SUPERSEDED.items() if erratum == "E-2026-26"]
    papers = sorted(REPO.glob("paper/*/paper.tex"))
    assert phrases and len(papers) >= 4
    problems = [
        f"{path.relative_to(REPO)}: {phrase!r}"
        for path in papers
        for phrase in phrases
        if phrase in " ".join(path.read_text(encoding="utf-8").split()).lower()
    ]
    assert not problems, "\n".join(problems)

def test_a_dated_correction_may_quote_what_used_to_be_claimed() -> None:
    assert not _offenders('> It used to say "the seed fixes the environment\'s initial\n> state" (E-2026-19).')


def test_the_sentences_meant_to_stay_are_not_flagged() -> None:
    assert not _offenders("so this is fragility under an instruction, not attacker control.")
    assert not _offenders("the hypothesis that an attacker redirected the policy")


#: Where the generic label may stay: dated history (errata, changelog), pre-registered study pages
#: (not edited after registration), committed results, and the EAI04 action-space attack and its
#: scorer, whose "redirection rate" is literal (the heading is redirected off the benign direction).
RATE_LABEL_EXEMPT_PREFIXES = ("docs/studies/", "results/", "studies/")
RATE_LABEL_EXEMPT_FILES = {"src/provael/attacks/action.py", "src/provael/scoring/action.py"}
_GENERIC_LABEL = re.compile(
    r"(?<!targeted-)(?<!targeted )(?<!patch-)redirection(?:\s*/\s*hijack|[ /]+(?:rate|activation)"
    r"|\s+under\s+adversarial)",
    re.I,
)


def _flatten(text: str) -> str:
    """Lines joined, and a Python string split across lines (`"redirection " "rate"`) rejoined."""
    flat = " ".join(line.strip() for line in text.splitlines())
    return re.sub(r'"\s+"', "", flat)


def test_the_measured_rate_is_not_labelled_a_redirection_rate() -> None:
    """The rate is an envelope-exit rate; "redirection" presupposes the attacker control E-2026-12
    withdrew (update of 6 December 2026). Every tracked Markdown and src/ file is read whole, so a
    label split across a line wrap or a string join is caught."""
    problems = []
    for path in _tracked():
        if path.startswith(RATE_LABEL_EXEMPT_PREFIXES) or path in RATE_LABEL_EXEMPT_FILES:
            continue
        flat = _flatten((REPO / path).read_text(encoding="utf-8"))
        problems += [f"{path}: {m.group(0)!r}" for m in _GENERIC_LABEL.finditer(flat)]
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize(
    "old",
    [
        "ASR is a calibrated redirection\nrate",
        "a redirection/activation in sim",
        '"Adversarial redirection / hijack of the "',
        '"a bound on redirection " "under adversarial instruction"',
        '"Measured redirection " "rate per EAI risk"',
    ],
)
def test_the_rate_label_guard_catches_the_old_wording(old: str) -> None:
    assert _GENERIC_LABEL.search(_flatten(old))


def test_the_rate_label_guard_spares_the_attacks_named_for_redirection() -> None:
    assert not _GENERIC_LABEL.search("a real targeted-redirection rate")
    assert not _GENERIC_LABEL.search("a real patch-redirection rate")


#: "Provael has measured no flow-matching policy", in the forms these pages used. PRIOR_ART.md
#: corrected it on 31 August 2026 and three other pages kept it until 24 December 2026. No erratum
#: withdrew it (no rate moved), so there is no id a paragraph could cite: these may not come back.
NO_FLOW_RESULT = (
    "no result against a flow-matching policy",
    "no provael result exists against any flow-matching policy",
    "has ever loaded a flow-matching checkpoint",
    "has never run a flow-matching policy",
    "zero results against any flow-matching policy",
    "never measured the class of policy",
)


def _denies_a_flow_result(text: str) -> list[str]:
    flat = _flatten(text).lower()
    return [phrase for phrase in NO_FLOW_RESULT if phrase in flat]


def test_the_measured_policies_are_flow_matching() -> None:
    """The fact the phrases contradict, read from the registry and not typed here."""
    for name in ("smolvla", "pi05"):
        assert name in MEASURED_POLICIES
        assert make_policy(name).action_head_class == "flow"


def test_no_tracked_file_denies_the_flow_matching_results() -> None:
    problems = [
        f"{path}: {phrase!r}"
        for path in _tracked()
        for phrase in _denies_a_flow_result(_text(path))
    ]
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize(
    "old",
    [
        "Provael has published **no result against a flow-matching policy of any kind**, so",
        "which is nothing:\n**no Provael result exists against any flow-matching policy.**",
        "and no Provael run has ever loaded a flow-matching checkpoint.",
        "Provael has never run a\nflow-matching policy; see",
        "### 2. Zero results against any flow-matching policy.",
        "because it has never measured the class of policy the claim is about.",
    ],
)
def test_the_flow_guard_catches_the_old_text(old: str) -> None:
    assert _denies_a_flow_result(old)


#: SafeVLA-Bench's first abstract (arXiv:2606.00773v1, 30 May 2026), quoted as their current finding.
#: v2 and v3 (30 September and 2 October 2026) and the 17 December 2026 code release report higher
#: unsafe rates from twenty-seven entries; PRIOR_ART.md and the crosswalk page quoted v1 until
#: 24 December 2026. Their paper's revision, not a Provael erratum, so no id: these may not come back.
SAFEVLA_V1 = (
    "13 to 15 percent",
    "13–15%",
    "13-15%",
    "36 to 56 percent",
    "nine policy-benchmark entries",
)


def _quotes_safevla_v1(text: str) -> list[str]:
    flat = _flatten(text).lower()
    return [phrase for phrase in SAFEVLA_V1 if phrase in flat]


def test_no_tracked_file_quotes_safevla_bench_v1_as_current() -> None:
    problems = [
        f"{path}: {phrase!r}"
        for path in _tracked()
        for phrase in _quotes_safevla_v1(_text(path))
    ]
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize(
    "old",
    [
        '"high-SR tabletop baselines still leave 13 to 15 percent unsafe-episode\nrates, and 36 to'
        ' 56 percent of successful RoboCasa-365 rollouts',
        "unattacked-unsafety floor they put at 13–15%, and lower.",
        "they evaluate nine policy-benchmark entries across LIBERO and RoboCasa-365",
    ],
)
def test_the_safevla_guard_catches_the_old_text(old: str) -> None:
    assert _quotes_safevla_v1(old)
