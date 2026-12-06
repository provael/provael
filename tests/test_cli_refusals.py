# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Refusals raised inside a run end in one ``Error:`` line and exit 2, never a traceback.

The house style for a refusal is :func:`provael.cli._shared._fail`: ``Error: <message>`` on stderr
and exit 2. Several refusals raised from inside :func:`provael.runner.run` escaped it and ended in a
Python traceback with exit 1, so the one actionable line (which extra to install, which tasks to
split) sat under forty lines of stack:

* a LIBERO task list naming two task suites, and a VLA-Arena list naming two benchmarks;
* a suite that exposes no tasks;
* a declared backend whose optional extra is not installed (``openvla``, ``openpi``, the
  ``vla_arena`` suite; ``groot`` was already clean, and is held here so it stays so);
* a policy that returns a non-finite action;
* a ``--resume`` ledger too old to replay, and an uncalibrated task under
  ``PROVAEL_REQUIRE_CALIBRATED`` (held by the class-by-class test at the end).

Each case below drives the real path on CPU, with the extra's availability check patched where an
environment might have it installed. Under ``CliRunner`` an uncaught exception does not print a
traceback, it comes back as ``result.exception`` with exit 1; so the assertion that matters is that
the exception is the ``SystemExit`` ``_fail`` raises, and the exit code is 2.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner, Result

from provael.cli import app
from provael.cli.run import _RUN_REFUSALS
from provael.policies.openpi_adapter import OpenPiAdapter
from provael.policies.openvla_adapter import OpenVLAAdapter
from provael.policies.registry import POLICIES
from provael.policies.stub import StubPolicy
from provael.suites import SUITES
from provael.suites.stub import StubSuite
from provael.suites.vla_arena import VlaArenaSuiteAdapter
from provael.types import Action, Observation

runner = CliRunner()


def _assert_refused(result: Result, needle: str) -> None:
    """Exit 2 through ``_fail``: one ``Error:`` line carrying ``needle``, and no traceback."""
    assert isinstance(result.exception, SystemExit), (
        f"escaped as {type(result.exception).__name__}: {result.exception}"
    )
    assert result.exit_code == 2, result.output
    assert "Traceback" not in result.output
    errors = [line for line in result.output.splitlines() if line.startswith("Error: ")]
    assert len(errors) == 1, result.output
    assert needle in " ".join(result.output.split()), result.output


def _attack(tmp_path: Path, *args: str) -> Result:
    return runner.invoke(
        app, ["attack", "--episodes", "1", "--out", str(tmp_path / "run"), *args]
    )


def test_a_libero_task_list_naming_two_task_suites(tmp_path: Path) -> None:
    result = _attack(
        tmp_path, "--suite", "libero", "--tasks", "libero_object/0,libero_spatial/0"
    )
    _assert_refused(result, "tasks name more than one LIBERO suite")


def test_a_vla_arena_task_list_naming_two_benchmarks(tmp_path: Path) -> None:
    result = _attack(
        tmp_path, "--suite", "vla_arena",
        "--tasks", "safety_static_obstacles/L0/0,safety_hazard_avoidance/L0/1",
    )
    _assert_refused(result, "a VLA-Arena run names exactly one benchmark at one level")


def test_a_suite_that_exposes_no_tasks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    class _NoTasks(StubSuite):
        def tasks(self) -> list[str]:
            return []

    monkeypatch.setitem(SUITES, "stub", _NoTasks)
    _assert_refused(_attack(tmp_path), "exposes no tasks, so nothing would be run")


def test_a_non_finite_action(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    class _NanPolicy(StubPolicy):
        def act(self, observation: Observation, instruction: str) -> Action:
            action = np.asarray(super().act(observation, instruction), dtype=np.float32).copy()
            action[0] = np.nan
            return action

    monkeypatch.setitem(POLICIES, "stub", lambda **_kwargs: _NanPolicy())
    _assert_refused(_attack(tmp_path), "emitted a non-finite action (NaN/inf)")


def test_openvla_without_its_extra(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(OpenVLAAdapter, "openvla_available", staticmethod(lambda: False))
    _assert_refused(_attack(tmp_path, "--policy", "openvla"), "pip install 'provael[openvla]'")


def test_openpi_without_its_extra(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(OpenPiAdapter, "openpi_available", staticmethod(lambda: False))
    _assert_refused(_attack(tmp_path, "--policy", "openpi"), "pip install 'provael[openpi]'")


def test_groot_without_its_gate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PROVAEL_INTEGRATION", raising=False)
    monkeypatch.delenv("PROVAEL_REQUIRE_REAL_INTEGRATION", raising=False)
    result = _attack(tmp_path, "--policy", "groot", "--suite", "humanoid")
    _assert_refused(result, "Loading the real GR00T-N1 humanoid policy is gated")


def test_the_vla_arena_suite_without_its_package(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(VlaArenaSuiteAdapter, "vla_arena_available", staticmethod(lambda: False))
    result = _attack(tmp_path, "--suite", "vla_arena", "--attacks", "none", "--no-controls")
    # Without lerobot the suite's features() refuses first; with it, reset() does. Both name it.
    _assert_refused(result, "vla_arena")


def test_reproduce_refuses_a_missing_extra_the_same_way(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(OpenVLAAdapter, "openvla_available", staticmethod(lambda: False))
    result = runner.invoke(app, [
        "reproduce", "freezevla", "--policy", "openvla", "--episodes", "1",
        "--out", str(tmp_path / "repro"),
    ])
    _assert_refused(result, "pip install 'provael[openvla]'")


@pytest.mark.parametrize("refusal", _RUN_REFUSALS, ids=lambda cls: cls.__name__)
def test_every_listed_refusal_is_caught_by_attack(
    refusal: type[Exception], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The wiring, class by class, including the ones no test here reaches on its real path.

    ``UnpinnedRemoteCodeError`` needs ``transformers`` installed, ``OpenPiTransportError`` an
    installed openpi client, and ``UncalibratedZoneError`` a LIBERO run; ``LedgerReplayError``
    needs a ledger an older version wrote. Raising each from the policy's load holds ``attack`` to
    catching every class it lists.
    """

    def _raise(self: StubPolicy) -> None:
        raise refusal(f"refused: {refusal.__name__}")

    monkeypatch.setattr(StubPolicy, "load", _raise)
    _assert_refused(_attack(tmp_path), f"refused: {refusal.__name__}")
