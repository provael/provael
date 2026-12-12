# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`provael --help` is a published surface, and a refactor must not move it.

WHY THIS EXISTS. Issue #193 asks for `src/provael/cli.py` — three thousand lines and 27 top-level
commands — to be split into modules, and states the acceptance plainly: every `--help` must render
identically before and after, because adopters have pinned these commands and flags in their own
scripts. That acceptance cannot be checked by reading a two-thousand-line file move.

`scripts/gen_cli_surface.py` captures the surface as data — command order, help text, parameter
names, flags, required-ness, each option's default, choices and range, the root's own options
(`--version`), and which commands are hidden or deprecated — and
`tests/fixtures/cli-surface.json` is the committed snapshot. The snapshot is data rather than
rendered `--help` text because rendered help wraps to the terminal: a byte-comparison of it fails
on a different `COLUMNS` and passes on a genuinely lost option that happened to reflow.

WHAT IT CATCHES, verified by mutation rather than asserted:

* two commands reordered — caught. Typer prints in registration order, so a split that re-registers
  in a different order moves what a reader sees while every command still exists. This is the
  regression a file move actually produces.
* an option renamed — caught.
* a help string rewritten — caught.
* a global option (one on `provael` itself, like `--version`) added, renamed or dropped — caught
  since 6 December 2026. Before then the walk started at the sub-commands, so the root's options
  sat outside the snapshot.
* an option's default changed: caught (support policy, rule 5). A default that would read
  differently on another machine (computed when the command runs, an absolute path, an object) is
  recorded as a placeholder, so for one of those only a change of kind is caught.
* a command hidden or unhidden — caught. A hidden command is not listed by `--help`, and the CLI
  reference page (`docs/cli.md`, rendered from this same data) leaves it out.
* a command's PYTHON FUNCTION renamed — deliberately NOT caught, and that is the property the split
  depends on. Every command carries its name explicitly in `@app.command("...")`, so moving and
  renaming the implementation cannot move the surface.

WHEN THIS FAILS AND YOU MEANT IT: run `make gen-cli-surface`, commit the diff, and say in the
commit message what changed about `provael --help`. A diff here is adopter-visible.

IF YOU MUTATION-TEST THIS, CLEAR `__pycache__` BETWEEN MUTATIONS. Restoring `cli.py` with `cp`
gives it a fresh mtime, and CPython still served the mutated bytecode on the next run here — so a
snapshot regenerated after a "restore" captured the mutation instead of the real surface, and the
committed fixture had two commands in the wrong order while every check reported green. `find src
-name __pycache__ -type d -exec rm -rf {} +` between steps, or the guard verifies the mutation
against itself.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
GENERATOR = REPO / "scripts" / "gen_cli_surface.py"
SNAPSHOT = REPO / "tests" / "fixtures" / "cli-surface.json"


def _generator():
    spec = importlib.util.spec_from_file_location("gen_cli_surface", GENERATOR)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_cli_surface_has_not_moved() -> None:
    assert _generator().main(["--check"]) == 0, (
        "the CLI surface differs from tests/fixtures/cli-surface.json. If you changed `provael "
        "--help` on purpose, run `make gen-cli-surface` and say so in the commit."
    )


def test_the_snapshot_is_not_empty() -> None:
    """A generator that silently produced nothing would make the check above vacuous."""
    import json

    data = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    assert len(data["commands"]) >= 25, f"only {len(data['commands'])} commands captured"
    assert sum(len(c["params"]) for c in data["commands"]) >= 100
    assert any("commands" in c for c in data["commands"]), (
        "no sub-group captured, so `provael leaderboard build` and `provael study eai04` are "
        "outside the snapshot entirely"
    )


def test_command_order_is_preserved_verbatim() -> None:
    """Stated as a literal, so a reviewer of the split can read the surface without the fixture."""
    import json

    data = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    assert [c["name"] for c in data["commands"]] == [
        "version", "crosswalk",
        "list-policies", "list-suites", "list-attacks", "list-recipes", "list-reproductions",
        "list-defenses",
        "attack", "reproduce", "report",
        "gate",  # the Action's release gate for any CI (provael.gate)
        "transfer-test", "export", "compose-video", "dossier",
        "serve", "mcp",
        "evidence-manifest", "attest",
        "trust-key",  # builds the trust store strict `attest --verify` needs
        "validate", "calibrate", "workspace-bounds", "coverage",
        "watch",
        "offline-study", "sim-to-real",
        "power-trace",  # the SO-101 bench's INA226 logger (provael.power_trace)
        "submit", "verify-checkpoint", "check-server",
        "vla-eval-proxy",  # an attack-in-the-middle model server for AI2's vla-eval (scaffolding)
        "ros-audit",  # a subscribe-only observer of a ROS 2 graph, through rosbridge (scaffolding)
        "mitigation", "doctor",
        "leaderboard", "study",
    ]


def test_the_root_options_and_hidden_commands_are_captured() -> None:
    """The root's own options and the hidden flag are in the snapshot, not only the sub-commands.

    `provael --version` lives on the root command, so a walk that starts at the sub-commands cannot
    see it. The hidden commands are read from the Typer app directly rather than through the
    generator, so a generator that quietly stopped recording `hidden` fails here instead of
    agreeing with itself (no command is hidden since the deprecated `certify` alias was removed).
    """
    import json

    from typer._click.core import Context
    from typer.main import get_command

    from provael.cli import app

    data = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    assert ["--version"] in [p["opts"] for p in data["params"]], data["params"]

    root = get_command(app)
    ctx = Context(root, info_name="provael")
    live = [
        name
        for name in root.list_commands(ctx)  # type: ignore[attr-defined]
        if root.get_command(ctx, name).hidden  # type: ignore[attr-defined]
    ]
    assert [c["name"] for c in data["commands"] if c.get("hidden")] == live


def test_nothing_imports_a_top_level_click() -> None:
    """typer vendors click as `typer._click` and ships no top-level `click`; CI has none installed.

    A local environment can have `click` through another package, so `from click.testing import
    Result` passed here and failed in CI with ModuleNotFoundError (#394, 6 December 2026). Import
    from `typer` (e.g. `typer.testing.Result`) instead.
    """
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    pattern = re.compile(r"^\s*(?:from\s+click[\s.]|import\s+click\b)", re.M)
    offenders = [
        str(path.relative_to(root))
        for folder in ("src", "tests", "scripts")
        for path in (root / folder).rglob("*.py")
        if pattern.search(path.read_text(encoding="utf-8"))
    ]
    assert not offenders, f"top-level click imported in: {offenders}"


def _snapshot_params(entry: dict, path: tuple[str, ...]) -> dict[tuple[str, ...], dict]:
    """Every parameter in the snapshot, keyed by (command path..., parameter name)."""
    found = {(*path, p["name"]): p for p in entry.get("params", [])}
    for sub in entry.get("commands", []):
        found |= _snapshot_params(sub, (*path, sub["name"]))
    return found


def _live_params(cmd: Any, ctx: Any, path: tuple[str, ...]) -> dict[tuple[str, ...], Any]:
    """Every parameter of the CLI this tree builds, keyed the same way, read from Typer directly."""
    found = {(*path, p.name): p for p in cmd.params}
    if callable(getattr(cmd, "list_commands", None)):
        for name in cmd.list_commands(ctx):
            sub = cmd.get_command(ctx, name)
            found |= _live_params(sub, type(ctx)(sub, info_name=name, parent=ctx), (*path, name))
    return found


def test_every_default_the_cli_has_is_in_the_snapshot() -> None:
    """Support policy rule 5: a changed default shows as a surface diff, so every one is recorded.

    Read from the Typer app, not through the generator, so a generator that dropped a default
    fails here instead of agreeing with itself. Until 11 December 2026 it did drop two kinds
    without a trace, a callable and an object; none exists today, which is why this checks the
    rule against the live CLI and the next test checks those kinds directly.
    """
    import json

    from typer._click.core import Context
    from typer.main import get_command

    from provael.cli import app

    data = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    recorded = _snapshot_params(data, ())
    root = get_command(app)
    live = _live_params(root, Context(root, info_name="provael"), ())
    assert recorded.keys() == live.keys()
    missing = [
        " ".join(key)
        for key, param in live.items()
        if not param.required and param.default is not None and "default" not in recorded[key]
    ]
    assert not missing, f"defaults the snapshot does not record: {missing}"
    assert sum("default" in p for p in recorded.values()) >= 100, "the default check saw too little"


def test_a_default_that_differs_by_machine_is_written_as_a_placeholder() -> None:
    """The snapshot is compared byte for byte on every machine, so a default must read the same."""
    from enum import Enum
    from pathlib import PurePosixPath, PureWindowsPath

    gen = _generator()

    class Colour(Enum):
        RED = "red"

    assert gen._plain(Colour.RED) == "red"
    assert gen._plain(PurePosixPath("runs/stub")) == "runs/stub"
    assert gen._plain(PureWindowsPath("runs\\stub")) == "runs/stub"  # one spelling on every OS
    assert gen._plain(PurePosixPath("/home/someone/runs")) == gen.ABSOLUTE_PATH_DEFAULT
    assert gen._plain(PureWindowsPath("C:\\Users\\someone")) == gen.ABSOLUTE_PATH_DEFAULT
    assert gen._plain(lambda: "anything") == gen.COMPUTED_DEFAULT  # never called
    assert gen._plain(object()) == "<object>"  # no repr, so no memory address
    assert gen._plain((1, PurePosixPath("a/b"))) == [1, "a/b"]
    assert gen._plain(None) is None
