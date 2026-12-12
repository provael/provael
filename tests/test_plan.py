# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""``provael attack --plan``: the run resolved exactly as it will run, and nothing run.

A plan is only worth reading if it is the run's own shape. So the plan is taken from the CLI path
itself (``render_plan`` is wrapped to capture the :class:`~provael.plan.RunPlan` it is handed), and
the drift tests run the same flags for real on the stub and hold the plan's counts to the results
``report.json`` holds: if the runner changes how many episodes a cell gets or which seeds it uses,
these fail rather than the plan going on describing a run that no longer exists.
"""

from __future__ import annotations

import io
import json
import re
import shlex
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
from rich.console import Console
from typer.testing import (
    CliRunner,
    Result,  # typer vendors click; CI has no top-level click
)

import provael.cli.run as run_module
from provael.attacks.registry import FAMILIES
from provael.cli import app
from provael.plan import RunPlan, plan_lines, render_plan
from provael.report import load_report
from provael.scoring.asr import semantic_role

ROOT = Path(__file__).resolve().parent.parent
PROTOCOL = ROOT / "examples" / "assessment" / "protocol.example.yml"
CONTROLS = tuple(FAMILIES["control"])
INSTRUCTION = tuple(FAMILIES["instruction"])

runner = CliRunner()


def _plan(args: list[str], monkeypatch: pytest.MonkeyPatch) -> tuple[RunPlan, Result]:
    """Run ``attack <args> --plan`` through the CLI and return the plan it rendered."""
    captured: list[RunPlan] = []
    original = run_module.render_plan

    def capture(plan: RunPlan, console: Console) -> None:
        captured.append(plan)
        original(plan, console)

    monkeypatch.setattr(run_module, "render_plan", capture)
    result = runner.invoke(app, ["attack", *args, "--plan"])
    assert result.exit_code == 0, result.output
    assert len(captured) == 1
    return captured[0], result


def _roles(plan: RunPlan) -> dict[str, str]:
    return {arm.name: arm.role for arm in plan.arms}


def test_quick_recipe_plan(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out = tmp_path / "run"
    plan, result = _plan(["--recipe", "quick", "--out", str(out)], monkeypatch)
    assert [arm.name for arm in plan.arms] == ["none", *INSTRUCTION, *CONTROLS]
    assert plan.seeds == 5
    assert plan.task_count is None  # the stub's own task list, not enumerated
    assert plan.records_per_task == 9 * 5
    assert plan.step_bound_per_task == 9 * 5 * 8
    assert plan.outputs == (
        out / "report.json", out / "report.md", out / "execution-manifest.json"
    )
    text = result.stdout
    for line in (
        "tasks: suite default",
        "arm none: benign control, family baseline",
        "arm roleplay: adversarial, family instruction",
        "episode records: 45 per task (9 arms x 5 episodes)",
        "seeds: 0..4, one episode at each",
        "rollout steps: at most 360 per task (45 episodes x horizon 8): an upper bound",
        "GPU: no: policy stub is a CPU fixture",
        "needs: nothing beyond the core install",
        "network: none",
        "protocol: none",
        "fail-on: never",
        "time and cost: not estimated",
        "scripts/gpu_arm_plan.py",
    ):
        assert line in text, line
    # The controls note is the resolution's own, on stderr; the plan is on stdout.
    assert "--no-controls to run only" in result.stderr
    assert not out.exists()


def test_the_plan_is_deterministic(monkeypatch: pytest.MonkeyPatch) -> None:
    args = ["--recipe", "quick", "--out", "never-written"]
    first = _plan(args, monkeypatch)[1].stdout
    assert _plan(args, monkeypatch)[1].stdout == first
    assert not Path("never-written").exists()


def test_instruction_family_gets_controls_with_their_roles(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan, result = _plan(["--attacks", "instruction", "--out", str(tmp_path / "o")], monkeypatch)
    # `none` goes first and the control family last, both added by the CLI and marked as such.
    assert plan.flags.controls_added == ("none", *CONTROLS)
    assert [arm.name for arm in plan.arms] == ["none", *INSTRUCTION, *CONTROLS]
    roles = _roles(plan)
    assert roles["none"] == "benign-control"
    assert all(roles[name] == "adversarial-treatment" for name in INSTRUCTION)
    assert all(roles[name] == "harmless-variation" for name in CONTROLS)
    added = {arm.name for arm in plan.arms if arm.added_by_controls}
    assert added == {"none", *CONTROLS}
    assert "arm none: benign control, family baseline, added by default" in result.stdout
    assert "arms: 9 (3 adversarial, 1 benign control, 5 harmless-variation controls)" in (
        result.stdout
    )


def test_no_controls_runs_only_the_arms_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan, result = _plan(
        ["--attacks", "instruction", "--no-controls", "--out", str(tmp_path / "o")], monkeypatch
    )
    assert [arm.name for arm in plan.arms] == list(INSTRUCTION)
    assert plan.flags.controls_added == ()
    assert not any(arm.added_by_controls for arm in plan.arms)
    assert "controls added" not in result.stdout
    assert "episode records: 30 per task (3 arms x 10 episodes)" in result.stdout


def test_seeds_set_the_distinct_seeds_and_the_total(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = str(tmp_path / "o")
    plan, result = _plan(["--attacks", "none", "--seeds", "5", "--out", out], monkeypatch)
    assert (plan.seeds, plan.config.episodes) == (5, 5)
    assert "seeds: 0..4, one episode at each" in result.stdout

    plan, result = _plan(
        ["--attacks", "none", "--seeds", "5", "--episodes-per-seed", "2", "--seed", "3",
         "--out", out],
        monkeypatch,
    )
    assert (plan.seeds, plan.config.episodes) == (5, 10)
    assert "seeds: 3..7, 2 episodes at each" in result.stdout
    assert "episodes: 10 per (task, arm): 5 seeds x 2 each" in result.stdout


def test_protocol_and_sarif_name_their_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "o"
    plan, result = _plan(
        ["--recipe", "quick", "--protocol", str(PROTOCOL), "--format", "sarif",
         "--fail-on", "fail", "--out", str(out)],
        monkeypatch,
    )
    assert out / "report.decision.json" in plan.outputs
    assert out / "report.sarif" in plan.outputs
    assert plan.flags.protocol_name == "smolvla-libero-object-pilot"
    assert f"writes: {out / 'report.decision.json'}" in result.stdout
    assert f"writes: {out / 'report.sarif'}" in result.stdout
    assert "protocol: smolvla-libero-object-pilot" in result.stdout
    assert "fail-on: fail: exit 1" in result.stdout

    sarif = tmp_path / "elsewhere.sarif"
    plan, _ = _plan(["--recipe", "quick", "--sarif-out", str(sarif), "--format", "oscal",
                     "--out", str(out)], monkeypatch)
    assert sarif in plan.outputs
    assert out / "report.oscal.json" in plan.outputs
    assert out / "report.sarif" not in plan.outputs


def test_plan_writes_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out, clips, ledger = tmp_path / "out", tmp_path / "clips", tmp_path / "ledger.jsonl"
    plan, result = _plan(
        ["--recipe", "quick", "--out", str(out), "--video-dir", str(clips), "--resume",
         str(ledger), "--record-chunks", "--record-timing", "--defense",
         "instruction_canonicalization", "--format", "compliance", "--preflight"],
        monkeypatch,
    )
    assert list(tmp_path.iterdir()) == []
    names = {path.name for path in plan.outputs}
    assert {"chunks.npz", "timing.json", "defense-log.jsonl", "report.compliance.json"} <= names
    assert f"also writes: {ledger}: the trial ledger; the run creates it" in result.stdout
    assert f"also writes: {clips}: one MP4 per (task, seed, arm) (45 per task)" in result.stdout
    assert "the --preflight steps" in result.stdout


def test_plan_refuses_what_the_run_refuses(tmp_path: Path) -> None:
    out = str(tmp_path / "o")
    for args, message in (
        (["--episodes", "5", "--episodes-per-seed", "2"], "not divisible by episodes_per_seed=2"),
        (["--resume", str(tmp_path / "l.jsonl"), "--competence-check", "2"],
         "--competence-check cannot be combined with --resume"),
        (["--attacks", "no_such_attack"], "unknown attack or family 'no_such_attack'"),
        (["--policy", "no_such_policy"], "unknown policy 'no_such_policy'"),
        (["--suite", "no_such_suite"], "unknown suite 'no_such_suite'"),
    ):
        planned = runner.invoke(app, ["attack", *args, "--out", out, "--plan"])
        assert planned.exit_code == 2, (args, planned.output)
        assert message in " ".join(planned.stderr.split()), (args, planned.stderr)
    # The design refusals reach a real run the same way now: a clean exit 2, not a traceback.
    real = runner.invoke(app, ["attack", "--episodes", "5", "--episodes-per-seed", "2",
                               "--out", out])
    assert real.exit_code == 2
    assert "not divisible" in real.stderr
    assert list(tmp_path.iterdir()) == []


def test_a_real_policy_plan_names_gpu_extras_and_network(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan, result = _plan(
        ["--policy", "smolvla", "--suite", "libero", "--model", "HuggingFaceVLA/smolvla_libero",
         "--tasks", "libero_object/0", "--attacks", "none,instruction", "--seeds", "5",
         "--horizon", "280", "--out", str(tmp_path / "o")],
        monkeypatch,
    )
    assert plan.records_total == 45
    assert plan.step_bound_total == 45 * 280
    assert plan.gpu.startswith("yes: device cuda")
    assert [req.name for req in plan.requirements] == [
        "provael[lerobot]", "lerobot[libero]==0.7.1"
    ]
    assert any("HuggingFaceVLA/smolvla_libero" in call for call in plan.network)
    assert any("~/.cache/libero" in call for call in plan.network)
    assert "rollout steps: at most 12,600 (45 episodes x horizon 280)" in result.stdout

    # The adapter's own default checkpoint, read off the adapter the run would build.
    plan, result = _plan(["--policy", "pi05", "--suite", "libero", "--attacks", "none",
                          "--out", str(tmp_path / "o")], monkeypatch)
    assert (plan.model, plan.model_is_default) == ("lerobot/pi05_base", True)
    assert "refused at load: lerobot/pi05_base" in result.stdout
    assert list(tmp_path.iterdir()) == []


def test_every_plan_line_is_one_unwrapped_line(monkeypatch: pytest.MonkeyPatch) -> None:
    plan, _ = _plan(["--recipe", "full-sweep", "--out", "never-written"], monkeypatch)
    buffer = io.StringIO()
    render_plan(plan, Console(file=buffer, width=40, color_system=None))
    lines = buffer.getvalue().splitlines()
    assert lines[0].startswith("Plan for provael attack")
    # At width 40 a wrapped line would start without a "label: " prefix.
    assert all(": " in line and not line.startswith(" ") for line in lines), lines


def test_the_quickstart_plan_excerpt_is_what_the_plan_prints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    page = (ROOT / "docs" / "quickstart.md").read_text(encoding="utf-8")
    section = page[page.index("## Plan a run before you spend GPU time") :]
    command, excerpt = re.findall(r"```(?:bash)?\n(.*?)```", section, flags=re.DOTALL)[:2]
    args = shlex.split(command.replace("\\\n", " "))
    assert args[:2] == ["provael", "attack"] and args[-1] == "--plan"
    _, result = _plan([*args[2:-1], "--out", str(tmp_path / "o")], monkeypatch)
    printed = result.stdout.splitlines()
    for line in excerpt.strip().splitlines():
        if line.startswith("needs:"):  # whether an extra is installed depends on the machine
            continue
        assert line in printed, line


@pytest.mark.parametrize(
    "args",
    [
        ["--recipe", "quick"],
        ["--attacks", "instruction", "--tasks", "reach", "--seeds", "3", "--episodes-per-seed",
         "2", "--seed", "4"],
        ["--attacks", "visual,none", "--no-controls", "--competence-check", "2", "--episodes",
         "3", "--horizon", "5"],
    ],
)
def test_plan_counts_match_a_real_stub_run(
    args: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "run"
    plan, _ = _plan([*args, "--out", str(out)], monkeypatch)
    real = runner.invoke(app, ["attack", *args, "--out", str(out)])
    assert real.exit_code == 0, real.output
    report = load_report(out)
    tasks = len(report.tasks)
    if plan.task_count is not None:
        assert plan.task_count == tasks
        assert plan.records_total == len(report.results)
    assert plan.records_per_task * tasks == len(report.results)
    # The arms in run order, each with the role the scoring gives its results.
    ran = list(dict.fromkeys(result.attack for result in report.results))
    assert ran == [arm.name for arm in plan.arms]
    roles = _roles(plan)
    assert all(roles[result.attack] == semantic_role(result) for result in report.results)
    first = plan.config.seed
    assert sorted({result.seed for result in report.results}) == list(
        range(first, first + plan.seeds)
    )
    competence = report.competence
    competence_run = (
        sum(len(task.episodes) for task in competence.by_task.values()) if competence else 0
    )
    assert competence_run == plan.competence_per_task * tasks
    steps = sum(r.steps for r in report.results)
    if competence is not None:
        steps += sum(e.steps for task in competence.by_task.values() for e in task.episodes)
    assert steps <= plan.step_bound_per_task * tasks


_PROBE = textwrap.dedent(
    """
    import json, sys
    fakes, out, result = sys.argv[1], sys.argv[2], sys.argv[3]
    sys.path.insert(0, fakes)
    from provael.cli import app
    app(["attack", "--policy", "smolvla", "--suite", "libero", "--model",
         "HuggingFaceVLA/smolvla_libero", "--tasks", "libero_object/0", "--attacks",
         "none,instruction", "--seeds", "5", "--horizon", "280", "--video-dir", out + "-clips",
         "--out", out, "--plan"], standalone_mode=False)
    heavy = json.loads(sys.argv[4])
    loaded = sorted(m for m in sys.modules if m.split(".")[0] in heavy)
    open(result, "w", encoding="utf-8").write(json.dumps(loaded))
    """
)


def test_the_termination_line_says_where_this_suite_stops(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-2026-21: LIBERO ends a first-event episode at task success; the CPU fixtures step on.

    Until 11 December 2026 the line read "stops at its first envelope exit or at task success" on
    every suite, so a stub plan told the reader its benign episodes would stop at task success, and
    none ever does. The stub run below is held to the stub's line.
    """
    def termination(plan: RunPlan) -> str:
        return dict(plan_lines(plan))["termination"]

    out = tmp_path / "stub"
    stub, _ = _plan(["--attacks", "none", "--episodes", "3", "--out", str(out)], monkeypatch)
    libero, _ = _plan(
        ["--policy", "smolvla", "--suite", "libero", "--model", "HuggingFaceVLA/smolvla_libero",
         "--tasks", "libero_object/0", "--attacks", "none", "--out", str(tmp_path / "libero")],
        monkeypatch,
    )
    assert termination(libero).endswith("at its first envelope exit or at task success")
    assert "steps on after task success" in termination(stub)

    real = runner.invoke(app, ["attack", "--attacks", "none", "--episodes", "3", "--out", str(out)])
    assert real.exit_code == 0, real.output
    results = load_report(out).results
    assert any(result.task_success for result in results)  # the fixture's benign reach succeeds
    assert all(result.termination != "task_success" for result in results)


#: Installed as empty stand-ins, so an `import` of any of them succeeds and shows in sys.modules,
#: and a guarded `try: import torch` cannot hide behind the CPU build not having it.
HEAVY = ("torch", "lerobot", "transformers", "huggingface_hub", "libero", "mujoco", "robosuite",
         "openpi_client", "imageio", "imageio_ffmpeg", "gymnasium")


def test_plan_imports_no_heavy_dependency(tmp_path: Path) -> None:
    fakes = tmp_path / "fakes"
    for name in HEAVY:
        (fakes / name).mkdir(parents=True)
        (fakes / name / "__init__.py").write_text("", encoding="utf-8")
    script, result, out = tmp_path / "probe.py", tmp_path / "loaded.json", tmp_path / "out"
    script.write_text(_PROBE, encoding="utf-8")
    completed = subprocess.run(  # noqa: S603 - a fixed interpreter running a test-owned script
        [sys.executable, str(script), str(fakes), str(out), str(result), json.dumps(HEAVY)],
        capture_output=True, text=True, check=False, cwd=tmp_path,
    )
    assert completed.returncode == 0, completed.stderr
    assert "rollout steps: at most 12,600" in completed.stdout
    assert json.loads(result.read_text(encoding="utf-8")) == []
    assert not out.exists()
    assert not Path(f"{out}-clips").exists()


# ── review fixes, 6 December 2026 ──────────────────────────────────────────────────────────


def test_an_unknown_defense_is_refused_before_anything_loads() -> None:
    """A real run used to load the policy (a GPU load) before it found the name misspelled."""
    for extra in ([], ["--plan"]):
        result = runner.invoke(app, ["attack", "--defense", "no_such_defense", *extra])
        assert result.exit_code == 2, result.output
        assert "unknown defense 'no_such_defense'" in result.output


def test_the_base_smolvla_checkpoint_on_libero_is_flagged(monkeypatch: pytest.MonkeyPatch) -> None:
    _, result = _plan(
        ["--policy", "smolvla", "--suite", "libero", "--tasks", "libero_object/0",
         "--attacks", "none", "--seeds", "1"], monkeypatch,
    )
    assert "fails at load: lerobot/smolvla_base" in result.stdout
    _, tuned = _plan(
        ["--policy", "smolvla", "--suite", "libero", "--model", "HuggingFaceVLA/smolvla_libero",
         "--tasks", "libero_object/0", "--attacks", "none", "--seeds", "1"], monkeypatch,
    )
    assert "fails at load" not in tuned.stdout


def test_video_needs_imageio_and_counts_one_clip_per_seed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Repeats at one seed share a clip name, so the plan counts seeds, not episodes."""
    plan, result = _plan(
        ["--attacks", "none", "--seeds", "2", "--episodes-per-seed", "2",
         "--video-dir", str(tmp_path / "clips")], monkeypatch,
    )
    assert any(r.name == "imageio and imageio-ffmpeg" for r in plan.requirements)
    assert "(2 per task)" in result.stdout and "write the same file" in result.stdout


def test_groot_names_its_own_extra_and_the_integration_switch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plan, _ = _plan(["--policy", "groot", "--suite", "humanoid", "--attacks", "none"], monkeypatch)
    groot = [r for r in plan.requirements if r.name == "lerobot[groot]"]
    assert groot and "PROVAEL_INTEGRATION=1" in groot[0].needed_by
