# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The published board must state which tool version measured it, and that claim is checked.

THE GAP THIS CLOSES. `leaderboard.json` carries `measured_with`, and nothing verified it against
the tool that actually exists. The board has read ["0.32.0"] against a 0.34.0 and now 0.35.0 tool,
which is *correct* — the shards genuinely carry tool_version 0.32.0 and were measured 2026-08-09 —
but "correct" and "unchecked" looked identical from outside, and a stale claim would too.

TWO WAYS TO PASS, AND ONLY TWO. Either the board was measured with the current version, or the
repo carries a dated entry in leaderboard/method-equivalence.json arguing why the gap does not
move these rows. The second is deliberately not a waiver flag: an entry has to name what changed
and why it cannot affect the published numbers, so the escape hatch costs more than a re-run would
if a re-run were possible.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from provael import __version__
from provael.leaderboard import _inputs_digest, find_reports, load_leaderboard
from provael.report import load_report
from provael.types import RunReport

_ROOT = Path(__file__).resolve().parent.parent
_BOARD = _ROOT / "leaderboard" / "results" / "leaderboard.json"
_EQUIVALENCE = _ROOT / "leaderboard" / "method-equivalence.json"
#: Which committed run the board aggregates, written beside it by leaderboard-rebuild.yml. The
#: path used to be typed here; the day the source run changed, the test would have gone on
#: rebuilding the OLD run and calling the mismatch a digest regression.
_SOURCE = _ROOT / "leaderboard" / "results" / "source.json"
_SUITE = _ROOT / json.loads(_SOURCE.read_text(encoding="utf-8"))["run"]


def test_the_source_pointer_names_a_committed_run_and_agrees_with_the_board() -> None:
    """`source.json` is the one place that says which run the board aggregates; it must be true."""
    pointer = json.loads(_SOURCE.read_text(encoding="utf-8"))
    assert pointer["run"].startswith("results/"), pointer["run"]
    assert _SUITE.is_dir(), f"{pointer['run']} is not a committed directory"
    board = load_leaderboard(_BOARD)
    assert sorted(pointer["measuredWith"]) == sorted(board.measured_with), (
        f"source.json says measuredWith {pointer['measuredWith']} but the board says "
        f"{board.measured_with}; the pointer was not rewritten with the board"
    )
    assert pointer["generatedAt"] == json.loads(_BOARD.read_text(encoding="utf-8")).get(
        "generated_at"
    )


def _entries() -> list[dict[str, object]]:
    if not _EQUIVALENCE.exists():
        return []
    return list(json.loads(_EQUIVALENCE.read_text(encoding="utf-8"))["entries"])


def test_the_board_states_a_measurement_version_at_all() -> None:
    """A board with no `measured_with` makes no checkable claim, which is the worst of the three."""
    board = load_leaderboard(_BOARD)
    assert board.measured_with, "leaderboard.json carries no measured_with"


def test_measured_with_is_current_or_an_equivalence_entry_covers_the_gap() -> None:
    board = load_leaderboard(_BOARD)
    if __version__ in board.measured_with:
        return

    covered = {str(e.get("measured_with")) for e in _entries()}
    missing = [v for v in board.measured_with if v not in covered]
    assert not missing, (
        f"the board says it was measured with {board.measured_with} but the tool is at "
        f"{__version__}, and leaderboard/method-equivalence.json has no entry for {missing}. "
        "Either re-measure at the current version, or add a dated entry naming what changed and "
        "why it cannot move these rows."
    )


def test_every_equivalence_entry_is_dated_and_argued() -> None:
    """An undated or unargued entry is a waiver wearing the word 'equivalence'."""
    for entry in _entries():
        label = entry.get("measured_with")
        assert entry.get("dated"), f"equivalence entry {label} carries no date"
        assert entry.get("what_changed"), f"equivalence entry {label} does not say what changed"
        assert entry.get("why_it_cannot_move_these_rows"), (
            f"equivalence entry {label} asserts equivalence without arguing it"
        )
        assert entry.get("what_this_is_not"), (
            f"equivalence entry {label} does not state its own limits — a code-inspection argument "
            "must not read as a re-measurement"
        )


def test_measured_with_matches_the_artifacts_it_claims_to_aggregate() -> None:
    """The board's version claim must equal what the SHARDS say, not merely be plausible.

    This is the assertion that would have caught a genuinely wrong `measured_with`: the earlier
    board read ["0.1.0"] for numbers 0.32.0 produced, and nothing compared the two.
    """
    if not _SUITE.exists():  # pragma: no cover - the committed suite is present in-repo
        return
    shard_versions = {
        RunReport.model_validate_json(p.read_text(encoding="utf-8")).tool_version
        for p in find_reports([str(_SUITE)])
    }
    board = load_leaderboard(_BOARD)
    assert set(board.measured_with) == shard_versions, (
        f"board claims measured_with {sorted(board.measured_with)} but the aggregated shards "
        f"carry {sorted(shard_versions)}"
    )


def test_the_committed_board_still_rebuilds_to_its_committed_digest() -> None:
    """A published board must rebuild to the SAME inputs_digest under a later tool.

    THE REGRESSION THIS PINS, which shipped twice before anyone noticed. `_inputs_digest` used
    `r.model_dump_json()`, re-serialising every input report through whatever `RunReport` the
    RUNNING version defines. Adding an optional field rewrote the bytes of reports that predate it,
    so the digest of an unchanged committed artifact moved with the tool version: 0.33.2 and 0.34.0
    gave `69396ef8…`, 0.35.0 gave `46008680…` once `trajectory` landed, and 0.36.0 gave
    `5d63664f…` once `weight_corruption` did.

    /verification tells strangers to rebuild the board and expect a match, so this turned the
    project's own reproduction instructions into a failing check on every schema addition.

    THE ASSERTION IS AGAINST THE REAL COMMITTED ARTIFACTS, deliberately. The first version of this
    test compared two synthetic projections and passed under the broken code as well as the fixed
    code — it asserted two digests differed, which they did either way, and proved nothing. The only
    assertion that separates them is the one the docs actually promise: rebuild the committed board
    from the committed reports and get the committed digest back.
    """
    board = json.loads(_BOARD.read_text(encoding="utf-8"))
    committed = board.get("inputs_digest")
    assert committed, "the committed board carries no inputs_digest to check against"

    suite = _SUITE
    assert suite.is_dir(), f"{suite} is missing; the board's input run is not in this checkout"

    reports = [load_report(path) for path in find_reports([str(suite)])]
    assert reports, f"no run reports found under {suite}"

    assert _inputs_digest(reports) == committed, (
        "the committed board no longer rebuilds to its own inputs_digest. A schema addition has "
        "changed the bytes of reports that predate it — _inputs_digest must project each report to "
        "its DECLARED schema_version (attest.report_projection), not re-serialise it through the "
        "model the running version happens to define."
    )


def test_the_readme_states_the_version_the_board_was_actually_measured_with() -> None:
    """The README's stated measured-with version must equal the board's `measured_with`.

    THE GAP THIS CLOSES. `test_board_measured_with_matches_its_shards` already ties the board to its
    shards, and it passed throughout — because the README was never in the comparison. So the README
    said the board was "measured with **`provael 0.1.0`**" while the board and all ten shards said
    `0.32.0`, and every test was green. `0.1.0` is the tool_version of the SUPERSEDED single-task
    `results/smolvla_libero_object/report.json`, which the ten-task suite replaced; the sentence was
    correct once and was not updated when the run behind it was.

    That is the whole failure mode: two artifacts agreeing with each other while the prose describing
    them agrees with neither. A README claim about an artifact is a claim like any other.
    """
    board = json.loads(_BOARD.read_text(encoding="utf-8"))
    measured_with = board.get("measured_with") or []
    assert measured_with, "the board carries no measured_with to check the README against"

    # The board prose moved from README.md to docs/leaderboard.md with the 200-line README cut
    # (20 September 2026); the claim and its guard moved together.
    readme = (_ROOT / "docs" / "leaderboard.md").read_text(encoding="utf-8")
    stated = re.search(
        r"published board does not cover.*?measured with\s*\n?\*\*`provael ([0-9][^`]*)`\*\*",
        readme,
        re.S,
    )
    assert stated, (
        "could not find the README's board measured-with claim. If the wording moved, move this "
        "pattern with it — do not delete the assertion, which is the only thing tying the README "
        "to the artifact it describes."
    )
    assert stated.group(1) in measured_with, (
        f"README says the board was measured with {stated.group(1)!r}, but the board's "
        f"measured_with is {measured_with}. The README describes a different run than the one "
        f"published."
    )


def test_the_rebuild_workflow_is_dispatch_only_and_verifies_against_the_published_key() -> None:
    """The board's source moves only by a deliberate dispatch, and only if the result still verifies.

    Read as text rather than YAML on purpose: what is asserted is that the file says these things
    where a reader would look for them, not that a parser can reconstruct them.
    """
    text = (_ROOT / ".github" / "workflows" / "leaderboard-rebuild.yml").read_text(encoding="utf-8")
    on_block = text.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
    assert on_block.strip().startswith("workflow_dispatch:"), "the rebuild must be dispatch-only"
    assert "schedule:" not in on_block and "push:" not in on_block and "pull_request:" not in on_block
    assert "provael leaderboard verify" in text and "leaderboard/results/leaderboard.pub" in text
    assert '--real "${RUN}"' in text, "the board must be built from the dispatched run, not a typed path"
    assert "leaderboard/results/source.json" in text, "a rebuild must rewrite the source pointer"
    assert "[skip ci]" not in text and "skip-checks" not in text


def test_the_space_note_states_the_board_and_the_headline_run_as_measured() -> None:
    """The note above the Space's table restates the signed board, so it is held to it (E-2026-30).

    It kept `roleplay` 100% and `visual`/`injection` 0% from the first single-task board through two
    rebuilds, above a table that said otherwise.
    """
    source = (_ROOT / "leaderboard" / "app.py").read_text(encoding="utf-8")
    note = source.split("_TRANSFER_NOTE = (", 1)[1].split("\n)\n", 1)[0]
    for row in json.loads(_BOARD.read_text(encoding="utf-8"))["rows"]:
        assert f"{row['successes']}/{row['attempts']}" in note, f"the note omits {row['family']}"
    run = _ROOT / "results" / "smolvla_libero_object_calibrated_control_2026-12-08"
    counts = json.loads((run / "aggregate.json").read_text(encoding="utf-8"))["mcnemar"]
    for attack in ("roleplay", "roleplay_no_target"):
        c = counts[attack]
        n = c["attack_only"] + c["benign_only"] + c["concordant"]
        assert f"{c['attack_only']}/{n}" in note, f"the note omits {attack} from the headline run"
    assert run.name in note, "the note does not link the headline run"
    for stale in ("100%", "60%", "**0%**"):
        assert stale not in note, f"the note still carries {stale}"


def test_the_docs_page_states_every_board_row_as_the_board_carries_it() -> None:
    """docs/leaderboard.md prints each family row as `successes/attempts`; the board is the source.

    Until 20 September 2026 the page described the June 2026 single-task board — roleplay 100%,
    visual and injection 0%, "measured with 0.1.0", "the other twelve" families — two rebuilds
    after those rows were replaced. The version sentence was guarded above; the rows were not. A
    page that restates a signed artifact restates all of it or none of it.
    """
    board = json.loads(_BOARD.read_text(encoding="utf-8"))
    page = (_ROOT / "docs" / "leaderboard.md").read_text(encoding="utf-8")
    for row in board["rows"]:
        fraction = f"{row['successes']}/{row['attempts']}"
        assert fraction in page, (
            f"docs/leaderboard.md does not state the board's `{row['family']}` row as {fraction}; "
            "the board was rebuilt and the page was not"
        )
    for absent in ("62/150", "roleplay 100%", "measured with **0.1.0**. Every row"):
        assert absent not in page, f"docs/leaderboard.md still carries the superseded figure {absent!r}"
