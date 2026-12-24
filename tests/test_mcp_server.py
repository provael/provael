# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`provael mcp` is read-only, and these tests are what make that a property rather than a promise.

The contract (provael.mcp_server): no tool runs an attack, loads a policy, imports a plugin,
downloads anything, writes a file or touches the network, and a path argument outside the server
root is refused. Held here by:

* enumerating the tools the SDK actually registered and asserting they are exactly the allow-list,
  each annotated read-only, with no resources or prompts beside them;
* importing the server module in a fresh interpreter, calling every tool, and asserting torch,
  lerobot and transformers never entered `sys.modules`;
* calling every tool with the runner, the policy and suite factories, the plugin loader and the
  socket constructor all booby-trapped, inside a directory whose contents must not change;
* checking each tool's answer against the object the CLI prints it from, so the two cannot drift.

The SDK is in the dev group so CI runs the enumeration; without it those tests skip and say why.
"""

from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from provael.cli import app
from provael.config import RunConfig
from provael.coverage import coverage_json
from provael.evidence import evidence_state_of
from provael.mcp_server import (
    ALLOWED_TOOLS,
    MAX_READ_BYTES,
    PathOutsideRootError,
    instructions,
    read_inside,
    resolve_inside,
    run_summary,
    tool_coverage,
    tool_list_attacks,
    tool_list_policies,
    tool_list_suites,
    tool_specs,
    tool_version,
)
from provael.policies.registry import available_policies, policy_status
from provael.report import write_report
from provael.runner import run
from provael.scoring.asr import benign_control, report_rates
from provael.suites import available_suites, suite_status
from provael.verdict import load_decision, release_verdict, write_decision

try:
    import mcp  # noqa: F401

    HAVE_SDK = True
except ImportError:
    HAVE_SDK = False

needs_sdk = pytest.mark.skipif(
    not HAVE_SDK,
    reason="the MCP SDK is not installed (pip install 'provael[mcp]'); the dev group installs it, "
    "so CI runs these",
)

#: Stated as a literal so a reviewer reads the allow-list here, and adding a tool means editing
#: this line in the same change that adds it.
EXPECTED_TOOLS = (
    "version", "list_policies", "list_suites", "list_attacks", "coverage", "run_summary",
)

HEAVY = ("torch", "lerobot", "transformers")

runner = CliRunner()


def _stub_run(out: Path, *, decided: bool) -> Path:
    report = run(RunConfig(policy="stub", suite="stub", attacks=["none", "instruction"], episodes=4))
    write_report(report, out)
    if decided:
        write_decision(release_verdict(report), out)
    return out


def test_the_allow_list_is_the_literal() -> None:
    assert ALLOWED_TOOLS == EXPECTED_TOOLS
    assert tuple(spec.name for spec in tool_specs(Path.cwd())) == EXPECTED_TOOLS


@needs_sdk
def test_the_sdk_registers_exactly_the_allow_list_read_only(tmp_path: Path) -> None:
    from provael.mcp_server import build_server

    server = build_server(tmp_path)
    tools = asyncio.run(server.list_tools())
    assert tuple(t.name for t in tools) == EXPECTED_TOOLS
    for tool in tools:
        hints = tool.annotations
        assert hints is not None, tool.name
        assert hints.read_only_hint is True, tool.name
        assert hints.destructive_hint is False, tool.name
        assert hints.open_world_hint is False, tool.name
    assert asyncio.run(server.list_resources()) == []
    assert asyncio.run(server.list_resource_templates()) == []
    assert asyncio.run(server.list_prompts()) == []
    # Built with subscriptions=False: the listen method is unserved, not open with nothing behind
    # it. `_lowlevel_server` is the SDK's own attribute; the public accessor sits on it.
    lowlevel = server._lowlevel_server
    for method in ("subscriptions/listen", "resources/subscribe"):
        assert lowlevel.get_request_handler(method) is None, method
    assert lowlevel.get_request_handler("tools/call") is not None


@needs_sdk
def test_the_server_states_the_contract_to_every_client(tmp_path: Path) -> None:
    from provael.mcp_server import build_server

    text = build_server(tmp_path).instructions or ""
    for phrase in (
        "READ-ONLY", "No tool runs an attack", "loads a policy", "downloads anything",
        "writes a file", "touches the network", str(tmp_path.resolve()),
    ):
        assert phrase in text, phrase
    assert text == instructions(tmp_path.resolve())


def test_the_module_imports_and_answers_without_the_heavy_stack(tmp_path: Path) -> None:
    """Importable stand-ins for torch, lerobot and transformers sit on the path, so the check is
    not vacuous on a CPU box where the real packages are absent: an import of any of them would
    succeed and show up in `sys.modules`."""
    run_dir = _stub_run(tmp_path / "run", decided=False)
    decoys = tmp_path / "decoys"
    for name in HEAVY:
        (decoys / name).mkdir(parents=True)
        (decoys / name / "__init__.py").write_text("", encoding="utf-8")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, [
        str(decoys), os.environ.get("PYTHONPATH", "")
    ]))}
    probe = (
        "import sys, json\n"
        "from pathlib import Path\n"
        "import importlib.util\n"
        "assert importlib.util.find_spec('torch') is not None, 'decoy not on the path'\n"
        "import provael.mcp_server as m\n"
        f"heavy = {HEAVY!r}\n"
        "at_import = sorted(k for k in sys.modules if k.split('.')[0] in heavy)\n"
        "root = Path(sys.argv[1])\n"
        "for spec in m.tool_specs(root):\n"
        "    spec.fn(run_dir='run') if spec.name == 'run_summary' else spec.fn()\n"
        "after = sorted(k for k in sys.modules if k.split('.')[0] in heavy)\n"
        "print(json.dumps({'import': at_import, 'after': after}))\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", probe, str(run_dir.parent)],
        capture_output=True, text=True, check=True, env=env,
    )
    seen = json.loads(done.stdout.strip().splitlines()[-1])
    assert seen == {"import": [], "after": []}


def test_no_tool_runs_loads_imports_a_plugin_connects_or_writes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _stub_run(tmp_path / "run", decided=True)

    def refuse(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("a read-only tool reached a side-effecting call")

    import provael.plugins
    import provael.policies.registry
    import provael.runner
    import provael.suites

    monkeypatch.setattr(provael.runner, "run", refuse)
    monkeypatch.setattr(provael.policies.registry, "make_policy", refuse)
    monkeypatch.setattr(provael.suites, "make_suite", refuse)
    monkeypatch.setattr(provael.plugins, "load_plugin", refuse)
    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.chdir(tmp_path)

    def tree() -> dict[str, tuple[int, int]]:
        return {
            str(p.relative_to(tmp_path)): (p.stat().st_size, p.stat().st_mtime_ns)
            for p in sorted(tmp_path.rglob("*"))
        }

    before = tree()
    for spec in tool_specs(tmp_path):
        answer = spec.fn(run_dir="run") if spec.name == "run_summary" else spec.fn()
        json.dumps(answer)  # every answer is plain JSON
    assert tree() == before, "a read-only tool changed the directory it was pointed at"


def test_paths_outside_the_root_are_refused(tmp_path: Path) -> None:
    root = tmp_path / "root"
    (root / "inside").mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "link").symlink_to(outside, target_is_directory=True)

    assert resolve_inside("inside", root) == (root / "inside").resolve()
    assert resolve_inside(str(root / "inside"), root) == (root / "inside").resolve()
    assert resolve_inside(".", root) == root.resolve()
    for escape in ("..", "../outside", str(outside), "link", "inside/../../outside"):
        with pytest.raises(PathOutsideRootError, match="outside the server root"):
            resolve_inside(escape, root)

    # The rule holds for every FILE a tool opens, not only the argument: a run directory inside
    # the root whose report.json, decision sidecar or manifest is a symlink to a file outside it.
    _stub_run(outside / "real", decided=True)
    (outside / "real" / "execution-manifest.json").write_text(
        '{"deviations": ["outside-secret"]}', encoding="utf-8"
    )
    for name in ("report.json", "report.decision.json", "execution-manifest.json"):
        run_dir = root / f"run-{name}"
        _stub_run(run_dir, decided=False)
        target = run_dir / name
        target.unlink(missing_ok=True)
        target.symlink_to(outside / "real" / name)
        with pytest.raises(PathOutsideRootError, match="outside the server root"):
            run_summary(run_dir.name, root=root)
        with pytest.raises(PathOutsideRootError, match="outside the server root"):
            read_inside(target, root)
    # A symlinked file that stays inside the root is read like any other.
    _stub_run(root / "kept", decided=False)
    (root / "aliased").mkdir()
    (root / "aliased" / "report.json").symlink_to(root / "kept" / "report.json")
    assert run_summary("aliased", root=root)["policy"] == "stub"


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs os.mkfifo (POSIX)")
def test_a_fifo_named_report_json_is_refused_without_blocking(tmp_path: Path) -> None:
    import threading

    fifo = tmp_path / "run" / "report.json"
    fifo.parent.mkdir()
    os.mkfifo(fifo)
    outcome: list[BaseException | None] = []

    def call() -> None:
        try:
            run_summary("run", root=tmp_path)
            outcome.append(None)
        except BaseException as exc:  # the assertion below names what came back
            outcome.append(exc)

    try:
        worker = threading.Thread(target=call, daemon=True)
        worker.start()
        worker.join(timeout=10)
        assert not worker.is_alive(), "reading a FIFO named report.json blocked"
        assert isinstance(outcome[0], ValueError)
        assert "not a regular file" in str(outcome[0])
    finally:
        # pytest keeps recent basetemp folders; a FIFO left in one makes Finder refuse to trash it.
        fifo.unlink(missing_ok=True)


def test_a_file_over_the_cap_is_refused_before_it_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import provael.mcp_server as server_module

    assert MAX_READ_BYTES >= 16 * 3_585_677, "the cap must sit well above the largest committed report"
    (tmp_path / "huge").mkdir()
    with (tmp_path / "huge" / "report.json").open("wb") as sparse:
        sparse.truncate(MAX_READ_BYTES + 1)  # sparse: no disk, and no read may touch it
    with pytest.raises(ValueError, match="over the .*-byte cap"):
        run_summary("huge", root=tmp_path)

    # The same rule on a small cap, with a real report on either side of it.
    _stub_run(tmp_path / "run", decided=False)
    size = (tmp_path / "run" / "report.json").stat().st_size
    monkeypatch.setattr(server_module, "MAX_READ_BYTES", size)
    assert run_summary("run", root=tmp_path)["policy"] == "stub"
    monkeypatch.setattr(server_module, "MAX_READ_BYTES", size - 1)
    with pytest.raises(ValueError, match="over the .*-byte cap"):
        run_summary("run", root=tmp_path)


def test_run_summary_reads_the_objects_the_cli_prints(tmp_path: Path) -> None:
    from provael.report import load_report

    decided = _stub_run(tmp_path / "decided", decided=True)
    plain = _stub_run(tmp_path / "plain", decided=False)
    report = load_report(decided)
    summary = run_summary("decided", root=tmp_path)
    assert summary["headline"] == report.headline()
    assert summary["adversarial"] == report_rates(report).adversarial.model_dump(mode="json")
    benign = benign_control(report)
    assert benign is not None and benign.stat is not None
    assert summary["benign_control"]["successes"] == benign.successes
    assert summary["benign_control"]["attempts"] == benign.attempts
    assert summary["benign_control"]["stat"] == benign.stat.model_dump(mode="json")
    assert summary["evidence_state"] == evidence_state_of(report).value
    assert summary["calibrated"] is report.calibrated
    assert summary["preliminary"] is report.preliminary
    stored = load_decision(decided)
    assert stored is not None
    assert summary["decision"] == stored.model_dump(mode="json")
    # No sidecar, no decision: never a default gate's answer passed off as one.
    assert run_summary(str(plain / "report.json"), root=tmp_path)["decision"] is None
    with pytest.raises(FileNotFoundError):
        run_summary("missing", root=tmp_path)
    # A file under the root that is not a report is named, and none of its content is echoed back.
    (tmp_path / "notes.txt").write_text("private-token-4242", encoding="utf-8")
    with pytest.raises(ValueError, match="does not hold a valid Provael report.json") as refused:
        run_summary("notes.txt", root=tmp_path)
    assert "private-token-4242" not in str(refused.value)


def test_the_list_tools_answer_from_the_registry() -> None:
    policies = tool_list_policies()["policies"]
    assert [p["name"] for p in policies] == available_policies()
    assert all(p["status"] == policy_status(p["name"]) for p in policies)
    suites = tool_list_suites()["suites"]
    assert [s["name"] for s in suites] == available_suites()
    assert all(s["status"] == suite_status(s["name"]) for s in suites)
    attacks = tool_list_attacks()
    assert {a["family"] for a in attacks["attacks"]} == {f["name"] for f in attacks["families"]}
    assert tool_coverage() == json.loads(coverage_json())
    assert tool_version()["version"] == runner.invoke(app, ["version"]).output.split()[-1]


@needs_sdk
def test_a_refused_path_reaches_the_client_as_a_reason(tmp_path: Path) -> None:
    from mcp.server.mcpserver.exceptions import ToolError

    from provael.mcp_server import build_server

    server = build_server(tmp_path)
    with pytest.raises(ToolError, match="outside the server root"):
        asyncio.run(server.call_tool("run_summary", {"run_dir": "/"}))


def test_the_cli_refuses_a_root_that_is_not_a_directory(tmp_path: Path) -> None:
    result = runner.invoke(app, ["mcp", "--root", str(tmp_path / "absent")])
    assert result.exit_code != 0
    # Rich wraps the long tmp path at the terminal's width (80 columns in CI), so match on words.
    assert "is not a directory" in " ".join(result.output.split())


def test_the_cli_names_the_extra_when_the_sdk_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import provael.mcp_server

    def missing(_root: Path) -> Any:
        raise provael.mcp_server.MissingMCPExtraError(
            "provael mcp needs the MCP Python SDK: pip install 'provael[mcp]'"
        )

    monkeypatch.setattr(provael.mcp_server, "build_server", missing)
    result = runner.invoke(app, ["mcp", "--root", str(tmp_path)])
    assert result.exit_code != 0
    assert "provael[mcp]" in result.output


@needs_sdk
@pytest.mark.skipif(os.name == "nt", reason="stdio subprocess probe written for POSIX")
def test_the_stdio_server_answers_a_real_client(tmp_path: Path) -> None:
    from mcp.client.session import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    _stub_run(tmp_path / "run", decided=False)

    async def converse() -> tuple[list[str], dict[str, Any], bool]:
        params = StdioServerParameters(
            command=sys.executable,
            args=["-c", "from provael.cli import app; app()", "mcp"],
            cwd=str(tmp_path),
        )
        async with (
            stdio_client(params) as streams,
            ClientSession(streams[0], streams[1]) as session,
        ):
            await session.initialize()
            names = [t.name for t in (await session.list_tools()).tools]
            ok = await session.call_tool("run_summary", {"run_dir": "run"})
            refused = await session.call_tool("run_summary", {"run_dir": ".."})
            return names, json.loads(ok.content[0].text), bool(refused.is_error)

    names, summary, refused = asyncio.run(converse())
    assert tuple(names) == EXPECTED_TOOLS
    assert summary["policy"] == "stub"
    assert refused
