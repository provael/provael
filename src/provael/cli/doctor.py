# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The `doctor` command: everything about this install that changes what a number means."""

from __future__ import annotations

import json
import os
import platform
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import typer
from rich.markup import escape
from rich.text import Text

from provael import __version__
from provael.cli._output import emit
from provael.cli._shared import _out, app
from provael.runtime_versions import (
    LOCKED_LEROBOT_RESOLUTION,
    TRACKED_PACKAGES,
    drift_warnings,
    installed_versions,
)
from provael.watch import (
    STALE_AFTER_RELEASES,
    STALE_DAYS,
    age_days,
    displacement,
    latest_measurement,
    published_measurement,
    releases_behind,
)


class _Checks:
    """Every line doctor prints that states a fact, printed for a human and recorded for ``--json``.

    A record is ``section``, ``name``, ``value`` and ``note``: ``value`` is the printed value with
    its colour markup removed, so the JSON says exactly what the screen says, and ``note`` is the
    dimmed note beside it, or None.
    """

    def __init__(self) -> None:
        self.section = "versions"
        self.items: list[dict[str, str | None]] = []

    def heading(self, title: str) -> None:
        self.section = title
        _out.print(f"\n[bold]{title}[/bold]")

    def row(self, label: str, value: str, note: str = "") -> None:
        suffix = f"  [dim]{escape(note)}[/dim]" if note else ""
        _out.print(f"  [bold]{label:<22}[/bold] {value}{suffix}")
        self.record(label, value, note)

    def line(self, markup: str, name: str, value: str, note: str | None = None) -> None:
        """Print ``markup`` as is, and record it as ``name`` = ``value`` (markup allowed)."""
        _out.print(markup)
        self.record(name, value, note)

    def record(self, name: str, value: str, note: str | None) -> None:
        self.items.append({
            "section": self.section, "name": name,
            "value": Text.from_markup(value).plain, "note": note or None,
        })


@app.command()
def doctor(
    offline: Annotated[
        bool,
        typer.Option("--offline", help="Skip the PyPI lookup; everything else is local anyway."),
    ] = False,
) -> None:
    """Diagnose this install in one screen: versions, backends, calibration, freshness.

    WHY THIS EXISTS. There were twenty-six top-level commands and not one of them answered "why did
    that not work on my machine". The first-run transcript shows the cold path is twenty seconds, so
    the install is not the problem — the SECOND run is, when someone reaches for `--policy smolvla`
    without the `\\[lerobot]` extra, or for the keep-out suite without a calibration, and gets an
    import error or a silent default instead of a diagnosis.

    Everything here is read locally except the PyPI version, which `--offline` skips. Nothing is
    inferred: a backend is reported as importable only after actually importing it, and the
    calibration and freshness rows read the same constants the runtime does.
    """

    from provael.policies.registry import POLICIES, SCAFFOLDING_POLICIES
    from provael.suites import SUITES, make_suite, suite_gating_note, suite_scaffolding_note
    from provael.suites.keepout_zones import (
        CALIBRATED_ZONES,
        REQUIRE_CALIBRATED_ENV,
        STRICT_BY_DEFAULT,
        WITHHELD_CALIBRATIONS,
        require_calibrated,
    )

    checks = _Checks()
    row = checks.row

    _out.print("\n[bold]provael doctor[/bold]\n")

    # ── versions ─────────────────────────────────────────────────────────────
    row("python", platform.python_version(), f"{platform.system()} {platform.machine()}")
    row("provael", __version__, "installed")
    if offline:
        row("pypi", "[dim]skipped (--offline)[/dim]")
    else:
        try:
            import urllib.request

            with urllib.request.urlopen(  # noqa: S310 - fixed https host, no user input
                "https://pypi.org/pypi/provael/json", timeout=6
            ) as fh:
                latest = json.loads(fh.read())["info"]["version"]
            if latest == __version__:
                row("pypi", latest, "up to date")
            else:
                row("pypi", f"[yellow]{latest}[/yellow]", f"installed {__version__} — upgrade")
        except Exception as exc:  # noqa: BLE001 - a diagnostic must not fail on a network blip
            row("pypi", "[dim]unavailable[/dim]", f"{type(exc).__name__}; use --offline to skip")

    # ── the simulator and policy stack ───────────────────────────────────────
    # What a LIBERO run would measure on, beside the [lerobot] resolution in uv.lock. The same two
    # warnings `provael attack` prints before a run, so the diagnosis is available before the GPU
    # time is spent. The notes go through row(), which escapes them: "[lerobot]" is bracketed text
    # Rich would otherwise read as a style tag and drop.
    checks.heading("simulator and policy stack")
    installed = installed_versions()
    for name in TRACKED_PACKAGES:
        have, locked = installed.get(name), LOCKED_LEROBOT_RESOLUTION.get(name)
        if have is None:
            row(name, "[dim]not installed[/dim]", f"[lerobot] lock: {locked}" if locked else "")
        elif locked is not None and have != locked:
            row(name, f"[yellow]{escape(have)}[/yellow]", f"[lerobot] lock: {locked}")
        else:
            row(name, escape(have), "matches the [lerobot] lock")
    for line in drift_warnings(installed, suite="libero", uses_lerobot=True):
        checks.line(
            f"  [yellow]warning:[/yellow] [dim]{escape(line)}[/dim]", "warning", escape(line)
        )

    # ── policy backends ──────────────────────────────────────────────────────
    checks.heading("policy backends")
    for name in sorted(POLICIES):
        note = SCAFFOLDING_POLICIES.get(name)
        if note:
            # escape(), because the note names extras in brackets — "needs lerobot[groot], which
            # provael[lerobot] does not install". Rich reads [groot] and [lerobot] as style tags
            # and DELETES them, so this line rendered "needs lerobot, which provael does not
            # install": the opposite of true, since provael[lerobot] exists and installs fine.
            #
            # A disclosure that inverts its own meaning is worse than no disclosure. list-policies
            # got this right (see policy_is_ready above); doctor shipped without it.
            checks.line(
                f"  [yellow]scaffolding[/yellow]  {name:<10} [dim]{escape(note)}[/dim]",
                name, "scaffolding", note,
            )
        else:
            checks.line(f"  [green]ready[/green]        {name:<10}", name, "ready")
    _out.print(
        "  [dim]'ready' = registered and constructible, NOT that a checkpoint is present.[/dim]"
    )

    # ── suites ───────────────────────────────────────────────────────────────
    checks.heading("suites")
    for name in sorted(SUITES):
        scaffold = suite_scaffolding_note(name)
        if scaffold is not None:
            # The policy half above has said "scaffolding" since it learned to; the suite half said
            # "importable" for every scaffolded suite until 28 September 2026, which reads as one
            # command away from a measurement. Same row shape, same escape() (the notes carry
            # bracketed names), same word.
            checks.line(
                f"  [yellow]scaffolding[/yellow]  {name:<10} [dim]{escape(scaffold)}[/dim]",
                name, "scaffolding", scaffold,
            )
            continue
        try:
            make_suite(name)
            gating = suite_gating_note(name)
            if gating is not None:
                # Importable is not runnable: say in the same row what still stands in the way,
                # so "importable" is never read as "one command away".
                checks.line(
                    f"  [green]importable[/green]   {name:<10} [dim]{escape(gating)}[/dim]",
                    name, "importable", gating,
                )
            else:
                checks.line(f"  [green]importable[/green]   {name}", name, "importable")
        except Exception as exc:  # noqa: BLE001 - reporting the failure IS the job here
            first = str(exc).strip().splitlines()[0][:78]
            # Same class: an exception message is arbitrary text, and any [...] in it would be
            # eaten as markup. An import error that silently loses part of itself is the worst
            # possible thing to print in a diagnostic command.
            checks.line(
                f"  [red]unavailable[/red]  {name:<10} [dim]{escape(first)}[/dim]",
                name, "unavailable", first,
            )

    # ── the two things that silently change what a number means ──────────────
    checks.heading("predicate & freshness")
    strict = os.environ.get(REQUIRE_CALIBRATED_ENV, "").strip()
    # Both halves come from the loaded artifacts, never from a literal. The row used to print the
    # string "none" for two different states — nothing fitted yet, and fitted then measured and
    # rejected — and only one of those is still waiting on work.
    if CALIBRATED_ZONES:
        versions = sorted({c.tool_version for c in CALIBRATED_ZONES.values()})
        weakest = min(c.detection_rate for c in CALIBRATED_ZONES.values())
        colour = "green" if weakest > 0.0 else "red"
        row(
            "calibrated zones",
            f"[{colour}]{len(CALIBRATED_ZONES)} adopted[/{colour}]",
            f"fitted by {', '.join(versions)}; every other task falls back to the DEFAULT box",
        )
        for task, adopted in sorted(CALIBRATED_ZONES.items()):
            hits = round(adopted.detection_rate * adopted.n_adversarial)
            mark = "green" if adopted.detection_rate > 0.0 else "red"
            zone = (
                f"face {adopted.face:<3} [{mark}]{100.0 * adopted.detection_rate:.0f}%[/{mark}] "
                f"({hits}/{adopted.n_adversarial} attacked flagged)"
            )
            checks.line(f"    [dim]{task:<20}[/dim] {zone}", f"calibrated zone {task}", zone)
    else:
        row(
            "calibrated zones",
            "[yellow]0 adopted[/yellow]",
            "every keep-out run uses the DEFAULT box — see issue #136",
        )

    if WITHHELD_CALIBRATIONS:
        # Named individually rather than counted, because "which tasks" is the question a reader
        # asks next and a count cannot answer it.
        by_reason: dict[str, list[str]] = {}
        for task, held in sorted(WITHHELD_CALIBRATIONS.items()):
            by_reason.setdefault(held.reason, []).append(task)
        row(
            "withheld fits",
            f"[yellow]{len(WITHHELD_CALIBRATIONS)}[/yellow]",
            "loaded and checked, NOT adopted — measured and rejected, not merely missing",
        )
        for reason, tasks in by_reason.items():
            _out.print(f"    [dim]{escape(', '.join(tasks))}[/dim]")
            checks.line(
                f"      [dim]{escape(reason)}[/dim]", "withheld fit",
                escape(", ".join(tasks)), reason,
            )

    # The EFFECTIVE state, from the same reader the runtime uses: once LIBERO requires a calibrated
    # predicate by default, "unset" no longer means "off", and a row that printed only the raw
    # variable would describe the gate as open while every LIBERO run refused.
    enforced = require_calibrated()
    if strict:
        state = f"{strict} ({'refuses' if enforced else 'warns'})"
    else:
        state = f"unset ({'refuses' if STRICT_BY_DEFAULT else 'warns'}, the default)"
    row(
        REQUIRE_CALIBRATED_ENV,
        f"[green]{state}[/green]" if enforced else f"[yellow]{state}[/yellow]",
        "0 measures an uncalibrated LIBERO task against the default box with a warning; "
        "any other value refuses it",
    )

    # The SECOND staleness window, and the one the age row below cannot see. www.provael.com has
    # carried this on every page; the CLI had no way to say it, so a reader running `provael doctor`
    # on a green badge had no signal that the published number was measured nine minors ago.
    published = published_measurement()
    if published is None:
        row("published result", "[red]none[/red]", "no real-model measurement is committed")
    else:
        gap = releases_behind(published.tool_version, __version__)
        if gap is None:
            row(
                "published result",
                f"measured with [yellow]v{published.tool_version}[/yellow]",
                f"release gap unknown — cannot compare against {__version__}",
            )
        else:
            plural = "release" if gap == 1 else "releases"
            stale = gap > STALE_AFTER_RELEASES
            row(
                "published result",
                f"measured with [{'red' if stale else 'green'}]v{published.tool_version}"
                f"[/{'red' if stale else 'green'}]",
                f"{gap} {plural} behind {__version__}; window is {STALE_AFTER_RELEASES}"
                + (" — PAST IT" if stale else ""),
            )
        # What would move that row, and how far along it is. A reader who sees "9 releases behind"
        # beside a lane that runs twice a week needs the third number: the body the lane is
        # building, against the size and coverage it has to reach. Without it the two rows above
        # read as a project that is not trying, when it is a lane that could not add up.
        standing = displacement()
        if standing is not None and standing.challenger is not None:
            body = standing.challenger
            covered = len(body.tasks or ())
            total = len(standing.published.tasks or ())
            row(
                "re-measurement",
                f"v{body.tool_version}: {body.attempts} of {standing.published.attempts} attempts",
                f"covers {covered} of {total} task(s); needs {standing.attempts_needed} more "
                f"attempt(s) and {len(standing.tasks_missing or ())} more task(s) to displace "
                f"v{standing.published.tool_version}",
            )

    latest_run = latest_measurement(Path("watch"))
    age = age_days(latest_run)
    if age is None:
        row("last measured", "[red]never[/red]", "no measurement recorded")
    elif age > STALE_DAYS:
        row(
            "last measured",
            f"[red]{int(age)} days ago[/red]",
            f"over STALE_DAYS={STALE_DAYS}; see docs/standards/last-measured.md",
        )
    else:
        row("last measured", f"[green]{int(age)} days ago[/green]", f"within {STALE_DAYS}")

    emit({"checks": checks.items})
    _out.print(
        f"\n[dim]checked {datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%SZ')} · "
        f"nothing here is inferred; every row was read from this install.[/dim]\n"
    )
