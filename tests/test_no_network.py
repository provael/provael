# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The CPU CLI makes no network call: the CPU-path commands listed below, run with the network cut.

WHY THIS EXISTS. SECURITY.md's egress table and docs/privacy.md say a CPU run on the stub, reach and
humanoid fixtures sends nothing anywhere, and that Provael has no telemetry and no analytics. Until
this file nothing tested that: the table was prose, and a dependency or a well-meant "check for
updates" could add a call that no reviewer would notice in the diff of a stub test.

HOW. Each command runs in-process inside :func:`network_cut`, which REFUSES, and records:

* every socket connection (TCP ``connect``/``connect_ex``/``create_connection``), every datagram
  (``sendto``/``sendmsg``, so UDP is caught too) and every name lookup;
* every child process whose exact argv is not one of the three read-only git queries in
  ``_ALLOWED_CHILDREN``, refused BEFORE it spawns, so a disallowed ``git push`` never runs;
* the other routes to a child process: ``os.system``, ``os.posix_spawn``/``posix_spawnp``,
  ``os.fork``/``forkpty``, the ``os.exec*`` family and ``os.spawn*``. ``subprocess`` itself may
  spawn through ``os.posix_spawn`` (it does on macOS), so those pass through only while an allowed
  ``Popen`` is starting.

The assertion is on the RECORDER, not on the exit code: a command that catches the refusal and
carries on (``doctor`` does exactly that with its PyPI lookup, on purpose) would otherwise pass. The
``test_the_guard_*`` tests prove each kind of refusal is detected, so a green run here means no
attempt was made, not that an attempt failed quietly.

WHAT THIS DOES NOT COVER, said so it is not read as more: the real-policy paths (``[lerobot]``,
``[openvla]``, ``[openpi]``) download a checkpoint or open a websocket by design and are not
installed in CI; ``compose-video`` needs ``imageio`` from ``[lerobot]`` and ``serve`` needs
``[hosted]``, neither in the CPU install; ``doctor`` without ``--offline`` asks PyPI for the latest
version; ``submit`` without ``--dry-run`` pushes a branch and runs ``gh``. docs/privacy.md lists
each of those.
"""

from __future__ import annotations

import os
import socket
import subprocess
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from provael.cli import app

runner = CliRunner()

#: The only child processes the CPU path may start, as EXACT argv: local, read-only git queries.
#: ``provael.cli._shared._git_commit`` and ``_repository`` fill an execution manifest's ``commit``
#: and ``repository``; ``submit`` checks it is inside a clone. None of them reaches a remote.
_ALLOWED_CHILDREN: frozenset[tuple[str, ...]] = frozenset({
    ("git", "rev-parse", "--short", "HEAD"),
    ("git", "remote", "get-url", "origin"),
    ("git", "rev-parse", "--show-toplevel"),
})

#: ``os`` functions that start or replace a process outside ``subprocess.Popen``.
_OS_SPAWN_ROUTES = (
    "system", "posix_spawn", "posix_spawnp", "fork", "forkpty",
    "execv", "execve", "execvp", "execvpe",
    "spawnv", "spawnve", "spawnvp", "spawnvpe",
)


class NetworkBlockedError(OSError):
    """Raised in place of any connection, datagram or name lookup while the network is cut."""


class ChildProcessRefusedError(OSError):
    """Raised in place of a child process outside the allow-list, before it spawns."""


@dataclass
class Recorder:
    """What a command tried to do while the network was cut."""

    network: list[str] = field(default_factory=list)
    children: list[list[str]] = field(default_factory=list)
    #: >0 while an allowed Popen is starting, so its own os-level spawn passes through.
    allowed_spawn_depth: int = 0

    def problems(self) -> list[str]:
        found = [f"network attempt: {attempt}" for attempt in self.network]
        found += [
            f"child process outside the allow-list: {argv}"
            for argv in self.children
            if tuple(argv) not in _ALLOWED_CHILDREN
        ]
        return found


@contextmanager
def network_cut() -> Iterator[Recorder]:
    """Refuse and record every connection, datagram, lookup and disallowed child process."""
    rec = Recorder()

    def refuse_connect(_sock: socket.socket, address: Any, *_: Any) -> Any:
        rec.network.append(f"connect {address!r}")
        raise NetworkBlockedError(f"network cut in test: connect {address!r}")

    def refuse_datagram(_sock: socket.socket, *args: Any) -> Any:
        rec.network.append(f"datagram to {args[-1]!r}")
        raise NetworkBlockedError(f"network cut in test: datagram to {args[-1]!r}")

    def refuse_lookup(host: Any, *_: Any, **__: Any) -> Any:
        rec.network.append(f"lookup {host!r}")
        raise NetworkBlockedError(f"network cut in test: lookup {host!r}")

    def refuse_create(address: Any, *_: Any, **__: Any) -> Any:
        rec.network.append(f"create_connection {address!r}")
        raise NetworkBlockedError(f"network cut in test: create_connection {address!r}")

    real_popen = subprocess.Popen

    class GuardedPopen(real_popen):  # type: ignore[misc,valid-type]
        def __init__(self, args: Any, *rest: Any, **kwargs: Any) -> None:
            argv = [str(a) for a in args] if isinstance(args, list | tuple) else [str(args)]
            rec.children.append(argv)
            if kwargs.get("shell") or tuple(argv) not in _ALLOWED_CHILDREN:
                raise ChildProcessRefusedError(f"child process refused in test: {argv}")
            rec.allowed_spawn_depth += 1
            try:
                super().__init__(args, *rest, **kwargs)
            finally:
                rec.allowed_spawn_depth -= 1

    def guard_os(name: str, real: Callable[..., Any]) -> Callable[..., Any]:
        def guarded(*args: Any, **kwargs: Any) -> Any:
            if rec.allowed_spawn_depth > 0:  # subprocess starting an allowed git query
                return real(*args, **kwargs)
            rec.children.append([f"os.{name}", *(str(a) for a in args[:2])])
            raise ChildProcessRefusedError(f"child process refused in test: os.{name}{args[:2]!r}")

        return guarded

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(socket.socket, "connect", refuse_connect)
        mp.setattr(socket.socket, "connect_ex", refuse_connect)
        mp.setattr(socket.socket, "sendto", refuse_datagram)
        mp.setattr(socket.socket, "sendmsg", refuse_datagram)
        mp.setattr(socket, "create_connection", refuse_create)
        mp.setattr(socket, "getaddrinfo", refuse_lookup)
        mp.setattr(socket, "gethostbyname", refuse_lookup)
        mp.setattr(socket, "gethostbyname_ex", refuse_lookup)
        mp.setattr(subprocess, "Popen", GuardedPopen)
        for name in _OS_SPAWN_ROUTES:
            if hasattr(os, name):
                mp.setattr(os, name, guard_os(name, getattr(os, name)))
        yield rec


def _invoke_offline(argv: list[str]) -> tuple[int, str, Recorder]:
    with network_cut() as rec:
        result = runner.invoke(app, argv)
    return result.exit_code, result.output, rec


def _assert_offline(argv: list[str]) -> str:
    code, output, rec = _invoke_offline(argv)
    assert code == 0, f"{argv}: {output}"
    assert not rec.problems(), f"{argv}: {rec.problems()}"
    return output


@pytest.fixture(scope="module")
def stub_run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One `attack --recipe quick` run, itself made with the network cut."""
    out = tmp_path_factory.mktemp("no-network") / "run"
    _assert_offline(["attack", "--recipe", "quick", "--out", str(out)])
    return out


def test_attack_recipe_quick_makes_no_network_call(tmp_path: Path) -> None:
    out = tmp_path / "run"
    _assert_offline(["attack", "--recipe", "quick", "--out", str(out)])
    assert (out / "report.json").is_file()


def test_the_readme_quickstart_makes_no_network_call(tmp_path: Path) -> None:
    """The exact command README.md's "Run it" section prints, with an --out of its own."""
    _assert_offline([
        "attack", "--policy", "stub", "--suite", "stub",
        "--attacks", "instruction,visual,injection", "--episodes", "10", "--seed", "0",
        "--out", str(tmp_path / "run"),
    ])


@pytest.mark.parametrize("suite", ["reach", "humanoid"])
def test_the_other_cpu_fixture_suites_make_no_network_call(suite: str, tmp_path: Path) -> None:
    """SECURITY.md's egress row names the stub, reach and humanoid suites; all three are run."""
    out = tmp_path / suite
    _assert_offline(["attack", "--policy", "stub", "--suite", suite, "--episodes", "2",
                     "--out", str(out)])
    assert (out / "report.json").is_file()


#: Commands that read a finished stub run, or nothing at all. Each takes (run_dir, scratch) and
#: returns the argv. Every output goes under the test's own temp directory.
_READ_COMMANDS: dict[str, Callable[[Path, Path], list[str]]] = {
    "report table": lambda run, _: ["report", "--in", str(run)],
    "report sarif": lambda run, tmp: ["report", "--in", str(run), "--format", "sarif",
                                      "--out", str(tmp / "r.sarif")],
    "report compliance": lambda run, tmp: ["report", "--in", str(run), "--format", "compliance",
                                           "--out", str(tmp / "c.json")],
    "report scorecard": lambda run, _: ["report", "--in", str(run), "--format", "scorecard"],
    "report oscal": lambda run, _: ["report", "--in", str(run), "--format", "oscal"],
    "report mlbom": lambda run, _: ["report", "--in", str(run), "--format", "mlbom"],
    "report test-report": lambda run, _: ["report", "--in", str(run), "--format", "test-report"],
    "report junit": lambda run, _: ["report", "--in", str(run), "--format", "junit"],
    "report html": lambda run, tmp: ["report", "--in", str(run), "--format", "html",
                                     "--out", str(tmp / "r.html")],
    "report in-toto-test-result": lambda run, _: ["report", "--in", str(run), "--format",
                                                  "in-toto-test-result"],
    "report spdx-ai": lambda run, tmp: ["report", "--in", str(run), "--format", "spdx-ai",
                                        "--out", str(tmp / "r.spdx.json")],
    "transfer-test": lambda run, _: ["transfer-test", "--in", str(run)],
    "export avid": lambda run, _: ["export", "--in", str(run), "--format", "avid"],
    "export hf-eval": lambda run, _: ["export", "--in", str(run), "--format", "hf-eval",
                                      "--dataset", "example/benchmark"],
    "export lerobot-dataset": lambda run, tmp: ["export", "--in", str(run), "--format",
                                                "lerobot-dataset", "--fps", "10",
                                                "--out", str(tmp / "dataset")],
    "export mcap": lambda run, tmp: ["export", "--in", str(run), "--format", "mcap", "--fps", "10",
                                     "--out", str(tmp / "run.mcap")],
    "export inspect-eval": lambda run, tmp: ["export", "--in", str(run), "--format",
                                             "inspect-eval", "--out", str(tmp / "run.eval")],
    "export every-eval-ever": lambda run, _: ["export", "--in", str(run), "--format",
                                              "every-eval-ever", "--organization", "Example",
                                              "--evaluator-relationship", "third_party"],
    "evidence-manifest": lambda run, tmp: ["evidence-manifest", "--in", str(run),
                                           "--commit", "0123abc", "--out", str(tmp / "m.json")],
    "workspace-bounds": lambda run, _: ["workspace-bounds", "--runs", str(run)],
    "leaderboard build": lambda run, tmp: ["leaderboard", "build", "--runs", str(run),
                                           "--out", str(tmp / "board")],
    "dossier": lambda run, tmp: ["dossier", "--in", str(run), "--out", str(tmp / "dossier")],
    "crosswalk atlas": lambda _run, _tmp: ["crosswalk", "--target", "atlas", "--format", "md"],
    "crosswalk foresight": lambda run, _: ["crosswalk", "--target", "foresight", "--in", str(run)],
    "watch": lambda run, tmp: ["watch", "--record", str(run), "--dir", str(tmp / "watch")],
    "coverage": lambda _run, _tmp: ["coverage"],
    "coverage --json": lambda _run, _tmp: ["coverage", "--json"],
    "doctor --offline": lambda _run, _tmp: ["doctor", "--offline"],
    "version": lambda _run, _tmp: ["version"],
    "list-policies": lambda _run, _tmp: ["list-policies"],
    "list-suites": lambda _run, _tmp: ["list-suites"],
    "list-attacks": lambda _run, _tmp: ["list-attacks"],
    "list-recipes": lambda _run, _tmp: ["list-recipes"],
    "list-reproductions": lambda _run, _tmp: ["list-reproductions"],
    "list-defenses": lambda _run, _tmp: ["list-defenses"],
}


@pytest.mark.parametrize("name", sorted(_READ_COMMANDS))
def test_command_makes_no_network_call(name: str, stub_run: Path, tmp_path: Path) -> None:
    _assert_offline(_READ_COMMANDS[name](stub_run, tmp_path))


#: Commands that run something of their own on the CPU fixtures. Each takes a scratch directory.
_RUN_COMMANDS: dict[str, Callable[[Path], list[str]]] = {
    "reproduce freezevla": lambda tmp: ["reproduce", "freezevla", "--episodes", "2",
                                        "--out", str(tmp / "repro")],
    "calibrate": lambda tmp: ["calibrate", "--seeds", "3", "--out", str(tmp / "calib")],
    "study cross-arch": lambda tmp: ["study", "cross-arch", "--episodes", "2",
                                     "--out", str(tmp / "cross-arch")],
    "study eai04": lambda tmp: ["study", "eai04", "--episodes", "2", "--out", str(tmp / "eai04")],
    "sim-to-real --dry-run": lambda tmp: ["sim-to-real", "--dry-run", "--out", str(tmp / "s2r")],
    "offline-study --dry-run": lambda tmp: ["offline-study", "--dry-run",
                                            "--out", str(tmp / "offline")],
}


@pytest.mark.parametrize("name", sorted(_RUN_COMMANDS))
def test_cpu_run_command_makes_no_network_call(name: str, tmp_path: Path) -> None:
    _assert_offline(_RUN_COMMANDS[name](tmp_path))


def test_attest_issue_and_verify_make_no_network_call(stub_run: Path, tmp_path: Path) -> None:
    """Signing, building a trust store and offline verification: nothing remote is consulted."""
    out = tmp_path / "attest"
    _assert_offline(["attest", "--in", str(stub_run), "--out", str(out)])
    bundle = out / "attestation.json"
    assert bundle.is_file()
    _assert_offline(["attest", "--verify", str(bundle), "--integrity-only"])
    store = tmp_path / "trust.json"
    _assert_offline(["trust-key", "--pubkey", str(out / "attestation.pub"),
                     "--trust-store", str(store), "--subject", "network-cut test"])
    _assert_offline(["attest", "--verify", str(bundle), "--trust-store", str(store)])


def test_leaderboard_sign_and_verify_make_no_network_call(stub_run: Path, tmp_path: Path) -> None:
    """A signed board, then `leaderboard verify` against the public half written beside it."""
    board = tmp_path / "board"
    _assert_offline(["leaderboard", "build", "--runs", str(stub_run), "--sign",
                     "--out", str(board)])
    _assert_offline(["leaderboard", "verify", "--in", str(board / "leaderboard.json"),
                     "--pubkey", str(board / "leaderboard.pub")])


def test_a_defense_its_mitigation_and_a_baseline_diff_make_no_network_call(
    stub_run: Path, tmp_path: Path
) -> None:
    """`attack --defense`, `mitigation` over it, and `report --baseline` between the two runs."""
    defended = tmp_path / "defended"
    _assert_offline(["attack", "--recipe", "quick", "--defense", "instruction_canonicalization",
                     "--out", str(defended)])
    _assert_offline(["mitigation", "--defended", str(defended), "--baseline", str(stub_run),
                     "--out", str(tmp_path / "mitigation")])
    _assert_offline(["report", "--in", str(defended), "--baseline", str(stub_run),
                     "--out", str(tmp_path / "diff.json")])


def test_submit_dry_run_makes_no_network_call(
    stub_run: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`--dry-run` says "touching no network"; this holds it to that. It validates and signs."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))  # its preview goes to a temp dir
    _assert_offline(["submit", str(stub_run), "--submitted-by", "offline-test", "--dry-run"])


def test_verify_checkpoint_on_a_local_path_makes_no_network_call(tmp_path: Path) -> None:
    """With `--path`, the integrity check reads the local copy and nothing on the Hub."""
    ckpt = tmp_path / "ckpt"
    ckpt.mkdir()
    (ckpt / "model.safetensors").write_bytes(b"weights")
    _assert_offline([
        "verify-checkpoint", "--checkpoint", "local-demo", "--path", str(ckpt),
        "--no-require-digest", "--out", str(tmp_path / "out"),
    ])


# --------------------------------------------------------------------------- #
# The page these tests stand behind names every policy that reaches the network.
# --------------------------------------------------------------------------- #


def _privacy_table_first_cells() -> list[str]:
    page = (Path(__file__).resolve().parents[1] / "docs" / "privacy.md").read_text("utf-8")
    table = page.split("## Every network touchpoint", 1)[1].split("\n## ", 1)[0]
    return [line.split("|")[1] for line in table.splitlines() if line.startswith("| ")][2:]


def test_the_privacy_table_names_every_policy_that_reaches_the_network() -> None:
    """docs/privacy.md lists every network touchpoint, and a new policy adapter is the likeliest
    one to be missed: ``lerobot-server`` (a Zenoh session to a policy server) shipped to ``main``
    without a row. Every registered policy that needs an extra reaches the network (a checkpoint
    download or a policy server) unless its extra is one of ``CPU_LOCAL_EXTRAS``, and each of those
    must be named, as `` `name` `` or `` `--policy name` ``, in the first column of the table."""
    import re

    from provael.policies.registry import CPU_LOCAL_EXTRAS, available_policies, policy_extra

    cells = " ".join(_privacy_table_first_cells())
    networked = [name for name in available_policies()
                 if (extra := policy_extra(name)) is not None and extra not in CPU_LOCAL_EXTRAS]
    assert "remote" in networked and "lerobot-server" in networked
    missing = [name for name in networked
               if not re.search(rf"`(?:--policy )?{re.escape(name)}`", cells)]
    assert not missing, f"docs/privacy.md's table has no row for --policy {missing}"


def test_the_privacy_table_names_every_suite_whose_environment_answers_over_a_socket() -> None:
    """A suite can reach the network too: ``rosbridge`` drives a ROS 2 graph over a websocket. Every
    suite in ``REMOTE_ENVIRONMENT_SUITES`` must have its row, as `` `--suite name` ``."""
    from provael.suites import REMOTE_ENVIRONMENT_SUITES

    cells = " ".join(_privacy_table_first_cells())
    assert "rosbridge" in REMOTE_ENVIRONMENT_SUITES
    missing = [name for name in sorted(REMOTE_ENVIRONMENT_SUITES)
               if f"`--suite {name}`" not in cells]
    assert not missing, f"docs/privacy.md's table has no row for --suite {missing}"


def test_the_privacy_table_names_every_command_that_opens_a_socket() -> None:
    """A command can reach the network as well: each of these opens or accepts a connection when
    it runs, and each must have its row, as `` `provael name` ``. ``ros-audit`` is the newest: a
    websocket to a rosbridge server, on which it only subscribes."""
    import typer

    from provael.cli import app

    cells = " ".join(_privacy_table_first_cells())
    networked = ["doctor", "submit", "check-server", "vla-eval-proxy", "ros-audit", "serve"]
    names = set(typer.main.get_group(app).commands)
    assert set(networked) <= names, sorted(set(networked) - names)
    missing = [name for name in networked if f"`provael {name}" not in cells]
    assert not missing, f"docs/privacy.md's table has no row for provael {missing}"


# --------------------------------------------------------------------------- #
# Guard the guard: each kind of refusal is detected, so a green run above means something.
# --------------------------------------------------------------------------- #


def test_the_guard_sees_a_real_attempt() -> None:
    """`doctor` without `--offline` asks PyPI, and the recorder must see it.

    doctor catches the refusal and prints "unavailable", so its exit code is 0 either way. If this
    test ever passes with an empty recorder, the socket patches have stopped intercepting, and every
    green result in this file means nothing.
    """
    code, output, rec = _invoke_offline(["doctor"])
    assert code == 0, output
    # The host is matched exactly as recorded (`lookup 'pypi.org'`), not as a URL substring.
    assert "lookup 'pypi.org'" in rec.network or any(
        attempt.startswith("create_connection ('pypi.org',") for attempt in rec.network
    ), (
        f"the network guard did not see doctor's PyPI lookup: {rec.network}"
    )


def test_the_guard_refuses_a_child_process_before_it_spawns(tmp_path: Path) -> None:
    """A disallowed child is refused, not merely recorded: its side effect never happens."""
    marker = tmp_path / "spawned"
    with network_cut() as rec:
        with pytest.raises(ChildProcessRefusedError):
            subprocess.run(["touch", str(marker)], check=False)
        with pytest.raises(ChildProcessRefusedError):
            os.system(f"touch {marker}")  # noqa: S605 - the shell route is what this proves is refused
    assert not marker.exists(), "a refused child process ran anyway"
    assert len(rec.problems()) == 2, rec.problems()


def test_the_guard_allows_only_the_exact_git_queries() -> None:
    """The allow-list is exact argv: the provenance query runs, a push with the same prefix does not."""
    with network_cut() as rec:
        subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, check=False)
        with pytest.raises(ChildProcessRefusedError):
            subprocess.run(["git", "push", "-u", "origin", "x"], check=False)
        with pytest.raises(ChildProcessRefusedError):
            subprocess.run(["git", "rev-parse", "--short", "HEAD", "--", "x"], check=False)
    assert rec.problems() == [
        "child process outside the allow-list: ['git', 'push', '-u', 'origin', 'x']",
        "child process outside the allow-list: ['git', 'rev-parse', '--short', 'HEAD', '--', 'x']",
    ]


def test_the_guard_refuses_a_datagram() -> None:
    """UDP needs no connect(), so `sendto` is refused and recorded on its own."""
    with (
        network_cut() as rec,
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock,
        pytest.raises(NetworkBlockedError),
    ):
        sock.sendto(b"x", ("192.0.2.1", 9))
    assert rec.network == ["datagram to ('192.0.2.1', 9)"]
