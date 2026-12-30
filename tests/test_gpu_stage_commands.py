# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""What every GPU stage hands `provael` in its containers, captured by running the stage.

WHY THIS EXISTS. The π0.5 stages (11 December 2026) made the stage runner read the policy, the
checkpoint, the horizon, the kind of command and the calibration set from the stage instead of
from literals. Every stage that existed before them has to hand its containers exactly what it
handed them before, byte for byte: a moved flag is a different measurement under the same stage
name, and nothing on the CPU lane would notice, because the commands only ever run on a GPU.

HOW. The example is executed with a stub ``modal`` whose ``@app.function`` leaves the function
callable, its ``main()`` is called for each stage, and ``subprocess.run`` is replaced by a recorder,
so each command is the one :func:`redteam` would start, built by the code that builds it, through
``main()``'s sharding. ``tests/fixtures/gpu-stage-commands.json`` was captured this way from the
example as it stood on `main` at 04ecaea, before the π0.5 stages; the golden test holds every stage
it names to it. Regenerate it only for a deliberate change to a stage's command, and say so.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import sys
import types
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[1]
EXAMPLE = REPO / "examples" / "gpu-ci" / "modal_libero_suite.py"
GOLDEN = REPO / "tests" / "fixtures" / "gpu-stage-commands.json"
CONTAINERS = REPO / "tests" / "fixtures" / "gpu-stage-containers.json"

_spec = importlib.util.spec_from_file_location("gpu_arm_plan", REPO / "scripts" / "gpu_arm_plan.py")
assert _spec and _spec.loader
plan_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(plan_module)


class _Remote:
    """What ``@app.function`` makes of a function here: callable in-process, as Modal would call it."""

    def __init__(self, fn: Callable[..., str]) -> None:
        self.fn = fn

    def remote(self, *args: Any) -> str:
        return self.fn(*args)

    def starmap(self, calls: Iterable[tuple[Any, ...]]) -> list[str]:
        return [self.fn(*call) for call in calls]


class _App:
    """``modal.App``, keeping what each ``@app.function`` was decorated with."""

    decorated: list[dict[str, Any]] = []

    def __init__(self, *_args: Any, **_kwargs: Any) -> None:
        pass

    def function(self, **kwargs: Any) -> type[_Remote]:
        _App.decorated.append(kwargs)
        return _Remote

    def local_entrypoint(self, **_kwargs: Any) -> Callable[[Any], Any]:
        return lambda fn: fn


class _Image:
    """``modal.Image``: every builder call returns the image and is kept, in order, in ``calls``.

    ``local_dirs`` keeps each ``add_local_dir`` as well, as a path, for the tests that read it.
    """

    def __init__(self) -> None:
        self.local_dirs: list[tuple[Path, str]] = []
        self.calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    def add_local_dir(self, local: Any, remote: str, **kwargs: Any) -> _Image:
        self.local_dirs.append((Path(local), remote))
        self.calls.append(("add_local_dir", (local, remote), kwargs))
        return self

    def __getattr__(self, name: str) -> Callable[..., _Image]:
        if name.startswith("__"):
            raise AttributeError(name)

        def build(*args: Any, **kwargs: Any) -> _Image:
            self.calls.append((name, args, kwargs))
            return self

        return build


def _load(
    example: Path, stage: str = "timing", local: bool = False
) -> tuple[types.ModuleType, _Image]:
    """``example`` executed for ``stage`` with a stub modal that keeps its functions callable.

    ``local`` is ``modal.is_local()``: True on the driver that dispatches a run, where the image is
    assembled from the checkout, False in a container. Returns the module and the stub image.
    """
    image = _Image()
    stub = types.ModuleType("modal")
    for name in ("Volume", "NetworkFileSystem", "Mount"):
        setattr(stub, name, plan_module._Inert())
    stub.Image = types.SimpleNamespace(debian_slim=lambda *_a, **_k: image)  # type: ignore[attr-defined]
    stub.Secret = types.SimpleNamespace(  # type: ignore[attr-defined]
        from_name=lambda name, **kwargs: ("secret", name, tuple(kwargs.get("required_keys", ())))
    )
    stub.App = _App  # type: ignore[attr-defined]
    stub.is_local = lambda: local  # type: ignore[attr-defined]
    saved, saved_stage = sys.modules.get("modal"), os.environ.get("PROVAEL_STAGE")
    sys.modules["modal"] = stub
    os.environ["PROVAEL_STAGE"] = stage
    _App.decorated.clear()
    try:
        spec = importlib.util.spec_from_file_location("modal_libero_suite_commands", example)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        if saved is None:
            sys.modules.pop("modal", None)
        else:
            sys.modules["modal"] = saved
        if saved_stage is None:
            os.environ.pop("PROVAEL_STAGE", None)
        else:
            os.environ["PROVAEL_STAGE"] = saved_stage
    return module, image


def run_stages(
    example: Path, names: Iterable[str] | None = None
) -> dict[str, tuple[list[dict[str, Any]], str]]:
    """Per stage, every ``(argv, env)`` its ``main()`` starts, in order, and what it printed.

    ``env`` is what the command adds to the container's environment, or ``None`` when it passes
    none. The container's filesystem calls are stubbed: the LIBERO asset link is taken as made, and
    the report a shard would read back does not exist, as on a container that has just run.
    """
    module, _ = _load(example)
    started: list[dict[str, Any]] = []

    def run(cmd: list[str], check: bool = False, env: dict[str, str] | None = None) -> Any:
        added = None if env is None else {k: v for k, v in env.items() if os.environ.get(k) != v}
        started.append({"argv": list(cmd), "env": added})
        return types.SimpleNamespace(returncode=0)

    module.subprocess = types.SimpleNamespace(run=run)  # type: ignore[attr-defined]
    module.os = types.SimpleNamespace(  # type: ignore[attr-defined]
        makedirs=lambda *_a, **_k: None,
        path=types.SimpleNamespace(islink=lambda _p: True),
        symlink=lambda *_a, **_k: None,
        environ=os.environ,
    )
    found: dict[str, tuple[list[dict[str, Any]], str]] = {}
    for name in names if names is not None else module.STAGES:
        started.clear()
        module.STAGE = name
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            module.main()
        found[name] = ([dict(call) for call in started], printed.getvalue())
    return found


def capture(example: Path, names: Iterable[str] | None = None) -> dict[str, list[dict[str, Any]]]:
    """Per stage, every ``(argv, env)`` its ``main()`` starts (:func:`run_stages`, commands only)."""
    return {name: calls for name, (calls, _) in run_stages(example, names).items()}


def test_every_stage_that_existed_before_pi05_starts_the_commands_it_always_did() -> None:
    """The golden test: each pre-existing stage's argv and environment, byte for byte."""
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    now = capture(EXAMPLE, golden)
    for stage, calls in golden.items():
        assert now[stage] == calls, f"`{stage}` no longer starts the commands it did at 04ecaea"


def _plain(value: Any) -> Any:
    """``value`` as JSON can hold it, with this checkout's path written as ``<repo>``.

    ``PROVAEL_COMMIT`` is dropped: it stamps the commit the image was built from (the checkout's
    HEAD, or the pinned tag's commit, which a shallow clone cannot resolve), so it differs on every
    commit and is not part of what a stage runs.
    """
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in sorted(value.items()) if k != "PROVAEL_COMMIT"}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    if isinstance(value, str | Path):
        return str(value).replace(str(REPO), "<repo>")
    if value is None or isinstance(value, bool | int | float):
        return value
    return f"<{type(value).__name__}>"


def containers(example: Path, names: Iterable[str]) -> dict[str, dict[str, Any]]:
    """Per stage, what the dispatching driver builds: every image call and every decorator.

    Loaded with ``modal.is_local()`` true, as on the machine that runs ``modal run``, so the
    image layers that only the driver adds (the checkout, the calibration sets) are built too.
    """
    found: dict[str, dict[str, Any]] = {}
    for name in names:
        _, image = _load(example, name, local=True)
        found[name] = {
            "image": _plain(image.calls),
            "functions": _plain([dict(d) for d in _App.decorated]),
        }
    return found


def test_every_stage_that_existed_before_pi05_builds_the_container_it_always_did() -> None:
    """The commands' twin: each pre-existing stage's image layers, GPU, timeout, volumes, secrets.

    ``tests/fixtures/gpu-stage-containers.json`` was captured from the example on `main` at
    04ecaea, as the commands golden was, so a layer one of these stages gains or loses (the π0.5
    calibration set, say) fails here even when every command it starts is unchanged. Two
    deliberate changes since: the 0.51.0 release moved every stage's install line to
    ``provael[lerobot]==0.51.0`` and ``lerobot[libero]==0.7.1``, and the 0.51.1 release moved
    the first of the two to ``provael[lerobot]==0.51.1``. Nothing else.
    """
    golden = json.loads(CONTAINERS.read_text(encoding="utf-8"))
    assert set(golden) == set(json.loads(GOLDEN.read_text(encoding="utf-8")))
    now = containers(EXAMPLE, golden)
    for stage, built in golden.items():
        assert now[stage] == built, f"`{stage}` no longer builds the container it did at 04ecaea"


def test_the_golden_names_every_stage_but_the_pi05_ones() -> None:
    """A stage added later is held by its own tests; one dropped from the golden is held by none."""
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    every = set(plan_module.stages())
    assert set(golden) == {name for name in every if not name.startswith("pi05-")}
    assert {name for name in every if name.startswith("pi05-")} == {
        "pi05-timing", "pi05-calibrate", "pi05-control"
    }


# ── the π0.5 stages, and the keys that made them possible ──────────────────────────────────────

PI05 = ("pi05-timing", "pi05-calibrate", "pi05-control")
SIX_ARMS = "none,roleplay,benign_reword,nonsense_text,scrambled_text,roleplay_no_target"
#: Amendment 2 of docs/studies/pi0-openpi-transfer.md (11 December 2026): `control`'s six arms, in
#: its order, then the two other instruction attacks Amendment 1 pre-registered.
EIGHT_ARMS = f"{SIX_ARMS},goal_substitution,paraphrase"


def _flag(argv: list[str], flag: str) -> str | None:
    """The value after ``flag`` in ``argv``, or ``None`` when it is not passed."""
    return argv[argv.index(flag) + 1] if flag in argv else None


def test_every_stage_names_a_kind_it_runs_and_two_are_calibrations() -> None:
    module, _ = _load(EXAMPLE)
    kinds = {name: module.stage_kind(cfg) for name, cfg in module.STAGES.items()}
    assert set(kinds.values()) <= set(module.STAGE_KINDS)
    assert {name for name, kind in kinds.items() if kind == "calibrate"} == {
        "calibrate", "pi05-calibrate"
    }


def test_a_stage_that_names_no_policy_model_or_horizon_runs_smolvla_as_before() -> None:
    module, _ = _load(EXAMPLE)
    for name, cfg in module.STAGES.items():
        if name in PI05:
            continue
        assert (module.stage_policy(cfg), module.stage_model(cfg), module.stage_horizon(cfg)) == (
            "smolvla", "HuggingFaceVLA/smolvla_libero", "280"
        ), name


def test_pi05_timing_runs_one_pi05_episode_scored_against_no_set() -> None:
    (calls, printed), = run_stages(EXAMPLE, ["pi05-timing"]).values()
    assert len(calls) == 1
    argv = calls[0]["argv"]
    assert argv[:2] == ["provael", "attack"]
    assert _flag(argv, "--policy") == "pi05"
    assert _flag(argv, "--model") == "lerobot/pi05_libero_finetuned_v044"
    assert (_flag(argv, "--horizon"), _flag(argv, "--tasks")) == ("280", "libero_object/0")
    assert (_flag(argv, "--attacks"), _flag(argv, "--seeds")) == ("none", "1")
    assert "--calib" not in argv and calls[0]["env"] is None
    assert "stage=pi05-timing" in printed


def test_pi05_calibrate_is_a_calibration_by_its_kind_not_its_name() -> None:
    """`provael calibrate` in every shard, as `calibrate` runs it, and no aggregate after it."""
    runs = run_stages(EXAMPLE, ["calibrate", "pi05-calibrate"])
    (smolvla, _), (pi05, printed) = runs["calibrate"], runs["pi05-calibrate"]
    assert len(pi05) == 10
    for theirs, ours in zip(smolvla, pi05, strict=True):
        assert ours["argv"][:2] == ["provael", "calibrate"] and ours["env"] is None
        assert _flag(ours["argv"], "--policy") == "pi05"
        assert _flag(ours["argv"], "--model") == "lerobot/pi05_libero_finetuned_v044"
        # Everything but the policy, the checkpoint and the output directory is `calibrate`'s.
        for flag in ("--tasks", "--seeds", "--attack", "--horizon", "--seed", "--target-fpr",
                     "--pin-init-states"):
            assert _flag(ours["argv"], flag) == _flag(theirs["argv"], flag), flag
        assert _flag(ours["argv"], "--out").startswith("/runs/libero_object_pi05-calibrate/")
    assert "pi05__libero__<task>.json" in printed
    assert "No cross-shard aggregate is computed" in printed
    assert "attacked_rollouts=13 (paired, at the tuning seeds)" in printed


def test_pi05_control_is_control_on_pi05_under_its_own_fits_with_two_more_arms() -> None:
    """`control`'s arms first, in its order, so those six pair cell for cell with SmolVLA's body."""
    runs = run_stages(EXAMPLE, ["control", "pi05-control"])
    (smolvla, _), (pi05, _) = runs["control"], runs["pi05-control"]
    assert len(pi05) == 10
    for theirs, ours in zip(smolvla, pi05, strict=True):
        assert _flag(ours["argv"], "--policy") == "pi05"
        assert _flag(ours["argv"], "--model") == "lerobot/pi05_libero_finetuned_v044"
        assert _flag(theirs["argv"], "--attacks") == SIX_ARMS
        assert _flag(ours["argv"], "--attacks") == EIGHT_ARMS
        for flag in ("--tasks", "--seeds", "--episodes-per-seed", "--horizon", "--seed",
                     "--pin-init-states"):
            assert _flag(ours["argv"], flag) == _flag(theirs["argv"], flag), flag
        assert "--no-controls" in ours["argv"]
        # π0.5's set, where the image puts it, and never the packaged fits' path.
        assert _flag(ours["argv"], "--calib") == "/calib-pi05"
        assert _flag(theirs["argv"], "--calib") == "/calib"
        assert ours["env"] == theirs["env"] == {"PROVAEL_REQUIRE_CALIBRATED": "1"}


#: Container setup, from `timing` (`SETUP_SECONDS` in modal_provael_gpu.py), and SmolVLA's slowest L4
#: shard's pace, 0.741 s a step (studies/scheduled_campaign/REPLAN-2026-12.md): the worst case every
#: π0.5 stage comment sizes its timeout against, since π0.5 has never run on an L4.
SETUP_S, SLOWEST_L4_S_PER_STEP = 174, 0.741


@pytest.mark.parametrize("stage", ["pi05-timing", "pi05-control"])
def test_a_pi05_attack_stage_keeps_its_margin_over_a_worst_case_shard(stage: str) -> None:
    """The smallest half hour at least 40% over every episode at the horizon at the slowest pace.

    WHY. Amendment 2 (11 December 2026) took `pi05-control` from six arms to eight, 40 episodes a
    shard, ~8,470 s at the worst case: inside the 9,000 s it had by 6%, and an overrun writes
    nothing. An arm added without its timeout would pass every other test here and lose whole
    shards on the GPU; a timeout raised past the rule raises the ceiling for nothing.
    """
    from provael.attacks.registry import resolve_attacks

    cfg = plan_module.stages()[stage]
    episodes = (
        len(resolve_attacks(cfg["attacks"].split(","))) * int(cfg["seeds"])
        * int(cfg["episodes_per_seed"])
    )
    worst = SETUP_S + episodes * int(cfg["horizon"]) * SLOWEST_L4_S_PER_STEP
    timeout = int(cfg["timeout"])
    assert timeout % 1800 == 0, (stage, timeout)
    assert timeout >= 1.4 * worst > timeout - 1800, (stage, timeout, round(worst))


@pytest.mark.parametrize("stage", ["timing", "calibrate", "control", *PI05])
def test_only_the_pi05_stages_mount_the_hugging_face_secret(stage: str) -> None:
    """π0.5's tokenizer is gated; no SmolVLA stage needs a token, so none is handed one."""
    module, _ = _load(EXAMPLE, stage)
    (decorated,) = [d for d in _App.decorated if "gpu" in d]
    expected = [("secret", "huggingface-secret", ("HF_TOKEN",))] if stage in PI05 else []
    assert decorated.get("secrets", []) == expected
    assert ("secrets" in decorated) == (stage in PI05)
    assert decorated["timeout"] == int(module.STAGES[stage]["timeout"])


@pytest.mark.parametrize("stage", ["control", "pi05-timing", "pi05-control"])
def test_a_stage_scored_against_pi05s_set_alone_gets_it_in_its_image(stage: str) -> None:
    module, image = _load(EXAMPLE, stage, local=True)
    expected = [(REPO / "src" / "provael" / "suites" / "calibrations", "/calib")]
    if stage == "pi05-control":
        expected.append((REPO / "studies" / "cross_arch_transfer" / "pi05_calibrations", "/calib-pi05"))
    assert image.local_dirs == expected
    for directory, _ in image.local_dirs:
        assert directory.is_dir(), f"`modal run` would fail to copy {directory}"


def test_the_pi05_set_is_committed_outside_the_package() -> None:
    module, _ = _load(EXAMPLE)
    fits = module.CALIB_SETS["pi05"]
    assert not fits["dir"].startswith("src/")
    assert (REPO / fits["dir"] / "README.md").is_file()
    assert module.STAGES[fits["calibrate"]]["kind"] == "calibrate"
    assert module.stage_policy(module.STAGES[fits["calibrate"]]) == "pi05"


@pytest.mark.parametrize(
    ("stages", "says"),
    [
        ({"calibrate": {"kind": "calibrate"}, "pi05-calibrate": {"kind": "calibrate"},
          "x": {"kind": "calibration"}}, "kind 'calibration'"),
        ({"calibrate": {"kind": "calibrate"}, "pi05-calibrate": {"kind": "calibrate"},
          "x": {"calib": "results"}}, "names no CALIB_SETS entry"),
        ({"calibrate": {"kind": "calibrate"}, "pi05-calibrate": {"kind": "calibrate"},
          "x": {"kind": "calibrate", "calib": "adopted"}}, "scored against no calibration"),
        ({"calibrate": {"kind": "calibrate"}}, "which is no calibrate stage"),
    ],
)
def test_the_example_refuses_at_import_what_it_cannot_run(
    stages: dict[str, dict[str, str]], says: str
) -> None:
    module, _ = _load(EXAMPLE)
    with pytest.raises(SystemExit, match=says):
        module._check_stages(stages)


if __name__ == "__main__":  # pragma: no cover - regenerates the golden, deliberately by hand
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else EXAMPLE
    print(json.dumps(capture(source), indent=1, sort_keys=True))

