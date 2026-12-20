# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""A stage that runs a pre-registered leg is refused until its registration is deposited.

WHY THIS EXISTS. Amendment 2 of `docs/studies/pi0-openpi-transfer.md` (11 December 2026) makes
`pi05-control` the pre-registered π0.5 leg: eight arms, π0.5's own fits, pinned scenes, the paired
criterion. A registration is worth what its date is worth, and the date is the public deposit:
Amendment 1's Zenodo record (14 September 2026) is what shows its design came before its arms. So
`scripts/gpu_arm_plan.py`, the step that speaks before anything bills, refuses the stage until the
deposit's DOI is recorded in ``REGISTRATIONS``, the one place it is kept.

THE OTHER HALF. The study page states the same fact in prose, and a page that said "deposited"
while the plan step still refused, or "pending" after the DOI was recorded, would be a published
claim nothing checks. These tests hold the page's section, and its status block, to the value.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

_spec = importlib.util.spec_from_file_location("gpu_arm_plan", REPO / "scripts" / "gpu_arm_plan.py")
assert _spec and _spec.loader
plan_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(plan_module)

#: Any Zenodo DOI. Amendment 1's appears in the page's status block; none may appear in a section
#: whose registration records no deposit.
_ZENODO_DOI = re.compile(r"10\.5281/zenodo\.\d+")


def _section(page: str, heading: str) -> str:
    """The text of the ``## `` section whose heading starts with ``heading``, up to the next one."""
    lines = page.splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith(heading)]
    assert len(starts) == 1, f"{heading!r} heads {len(starts)} sections, not one"
    rest = lines[starts[0] + 1 :]
    end = next((i for i, line in enumerate(rest) if line.startswith("## ")), len(rest))
    return "\n".join(rest[:end])


def _status_block(page: str) -> str:
    """The quoted blocks at the top of a study page, before the first ``## ``, as one line of prose.

    Markers stripped and whitespace collapsed, so a phrase the page wraps across lines still reads.
    """
    head = page.split("\n## ", 1)[0]
    quoted = (line.removeprefix(">").strip() for line in head.splitlines() if line.startswith(">"))
    return " ".join(" ".join(quoted).replace("**", "").split())


def test_pi05_control_is_the_one_registered_stage_and_names_a_real_section() -> None:
    every = plan_module.stages()
    assert set(plan_module.REGISTRATIONS) == {"pi05-control"}
    for stage, registration in plan_module.REGISTRATIONS.items():
        assert stage in every, f"REGISTRATIONS names {stage!r}, which the example does not define"
        page = REPO / registration.page
        assert page.is_file(), registration.page
        assert _section(page.read_text(encoding="utf-8"), registration.heading).strip()


@pytest.mark.parametrize("stage", sorted(plan_module.REGISTRATIONS))
def test_the_page_says_what_the_value_says(stage: str) -> None:
    """Pending on the page exactly while the DOI is ``None``; the DOI on the page once it is set."""
    registration = plan_module.REGISTRATIONS[stage]
    page = (REPO / registration.page).read_text(encoding="utf-8")
    section, status = _section(page, registration.heading), _status_block(page)
    name = registration.heading.removeprefix("## ").split(" — ")[0]  # "Amendment 2"
    if registration.doi is None:  # pragma: no cover - Amendment 2 is deposited (13 Dec 2026)
        assert "**Deposit: pending.**" in section
        assert not _ZENODO_DOI.search(section), "a DOI on the page, and None in REGISTRATIONS"
        assert f"{name} is on main and not yet deposited on Zenodo" in status
        assert f"{name}'s deposit is pending" in status
    else:
        assert _ZENODO_DOI.fullmatch(registration.doi), registration.doi
        assert f"https://doi.org/{registration.doi}" in section
        assert registration.doi in status
        assert "pending" not in section.lower()


def test_pi05_control_is_refused_while_its_registration_is_not_deposited(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Amendment 2 is deposited (13 Dec 2026), so the refusal runs on a copy with no DOI."""
    undeposited = plan_module.REGISTRATIONS["pi05-control"]._replace(doi=None)
    monkeypatch.setitem(plan_module.REGISTRATIONS, "pi05-control", undeposited)
    ok, text = plan_module.registration_check("pi05-control")
    assert not ok
    assert text.splitlines()[0] == "#### Pre-registration"
    assert (
        "**Refused:** this stage runs the leg that Amendment 2 of "
        "`docs/studies/pi0-openpi-transfer.md` registers, and that text has no public deposit "
        "recorded"
    ) in text
    assert text.endswith("Nothing has been billed.")


def test_a_recorded_deposit_lets_the_stage_through_and_names_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    deposited = plan_module.Registration(
        page="docs/studies/pi0-openpi-transfer.md",
        heading="## Amendment 2 — 11 December 2026",
        doi="10.5281/zenodo.1",
    )
    monkeypatch.setitem(plan_module.REGISTRATIONS, "pi05-control", deposited)
    ok, text = plan_module.registration_check("pi05-control")
    assert ok
    assert "**Refused:**" not in text
    assert "deposited as [10.5281/zenodo.1](https://doi.org/10.5281/zenodo.1)" in text


@pytest.mark.parametrize("stage", ["timing", "calibrate", "control", "pi05-timing", "pi05-calibrate"])
def test_a_stage_no_registration_names_says_nothing(stage: str) -> None:
    assert plan_module.registration_check(stage) == (True, "")


def test_the_refusal_fails_the_plan_step_on_its_own(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """With every other check passing, the missing deposit alone still stops the dispatch."""
    monkeypatch.setattr(plan_module, "calib_check", lambda _cfg: (True, ""))
    assert plan_module.main(["pi05-control"]) == (
        1 if plan_module.REGISTRATIONS["pi05-control"].doi is None else 0
    )
    out = capsys.readouterr().out
    assert "#### Pre-registration" in out


#: The roadmap's description of the π0.5 leg from 19 September 2026 to 20 December 2026: a design
#: no deposit registers. Amendment 2 runs one suite.
_UNREGISTERED_SCOPE = "the four LIBERO suites"


@pytest.mark.parametrize("stage", sorted(plan_module.REGISTRATIONS))
def test_the_roadmap_describes_the_leg_its_registration_runs(stage: str) -> None:
    """The roadmap's Now section names the deposit and the suites the registered stage runs.

    WHY. From 19 September to 20 December 2026 the roadmap promised "the full π0.5 leg (50 episodes
    × the four LIBERO suites ...)" while the deposited Amendment 2 runs the ten ``libero_object``
    tasks only, and a reader planning the GPU spend took the larger design from the roadmap. The
    registration is what the leg is; the roadmap may describe it, not widen it. A wider leg needs
    another amendment deposited first, and then this test moves with it.
    """
    registration = plan_module.REGISTRATIONS[stage]
    roadmap = (REPO / "docs" / "roadmap.md").read_text(encoding="utf-8")
    now = " ".join(_section(roadmap, "## Now").split())
    assert registration.doi is not None, f"{stage}'s registration records no deposit"
    assert registration.doi in now, f"the roadmap does not name {stage}'s deposit, {registration.doi}"
    suites = {task.split("/")[0] for task in plan_module.stages()[stage]["tasks"].split(",")}
    for suite in sorted(suites):
        assert f"`{suite}`" in now, f"the roadmap does not name {suite}, the suite {stage} runs"
    assert _UNREGISTERED_SCOPE not in now, "the roadmap describes a leg no deposit registers"
