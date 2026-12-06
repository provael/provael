# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""``provael mcp``: a READ-ONLY Model Context Protocol server over stdio.

It lets an MCP client (an editor agent, a chat assistant) ask provael what it already knows: its
version, the registered policies, suites and attacks with each one's evidence status, the coverage
counts, and the result of a run that already exists on disk. Every answer is built from the same
objects the CLI prints (:func:`~provael.policies.registry.policy_listing`,
:func:`~provael.suites.suite_listing`, :func:`~provael.attacks.registry.family_status`,
:func:`~provael.coverage.coverage_json`, :func:`~provael.scoring.asr.report_rates`,
:func:`~provael.scoring.asr.benign_control`, :func:`~provael.verdict.load_decision`), never
recomputed here, so the server and the terminal cannot disagree.

THE READ-ONLY CONTRACT. No tool runs an attack, loads a policy or a checkpoint, imports a plugin,
downloads anything, writes a file, or opens a network connection. :data:`ALLOWED_TOOLS` is the
complete list, :func:`build_server` refuses to start with any other set registered, and
``tests/test_mcp_server.py`` enumerates what the SDK actually registered against it. A run is
something a person starts from the CLI, where its cost and its side effects are visible.

THE PATH RULE. A path argument resolves against the server's root, which is the working directory
the server started in unless ``--root`` named another, and a path that resolves outside that root
(through ``..``, an absolute path or a symlink) is refused. The root is fixed at start; no tool can
move it. The rule is applied to every FILE a tool opens, not only to the argument: a run directory
inside the root whose ``report.json`` is a symlink to a file outside it is refused like ``..`` is.
Each file must also be a regular file (a FIFO or a device would block or stream forever) of at
most :data:`MAX_READ_BYTES`, checked on the open descriptor before anything is read.

The limits, stated so nobody reads more into "read-only" than it holds: a tool reads any file
under the root that the user running the server can read, and returns what a report holds to the
client, which may forward it to a model provider. A report's free-text fields come back word for
word, so a report someone else wrote can carry text aimed at the client's model. The guarantee is
about what the server does, not about where the client sends what it reads.

The server is built with ``subscriptions=False``: no tool emits change notifications, so the SDK's
``subscriptions/listen`` method is left unserved rather than open with nothing behind it.

The SDK (``mcp``, MIT) is imported only by :func:`build_server`, behind the ``[mcp]`` extra, so
this module imports with the CPU core alone, and it never imports torch or lerobot.
"""

from __future__ import annotations

import dataclasses
import functools
import json
import os
import stat
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pydantic import ValidationError

from provael import __version__

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

#: Every tool the server registers, in registration order. Adding one is a change to the
#: read-only contract: the test that enumerates the SDK's registered tools pins this tuple.
ALLOWED_TOOLS: tuple[str, ...] = (
    "version",
    "list_policies",
    "list_suites",
    "list_attacks",
    "coverage",
    "run_summary",
)

#: The largest file a tool reads, in bytes. The largest committed report.json is about 3.6 MB
#: (``results/smolvla_libero_object_families_2026-09-14/C``), so 64 MiB leaves room for a whole
#: unsharded suite in one report while refusing a file whose read alone would exhaust memory.
MAX_READ_BYTES = 64 * 1024 * 1024

#: The ``instructions`` string the server hands every client at initialisation.
INSTRUCTIONS_TEMPLATE = (
    "Provael's MCP server is READ-ONLY. Its tools report what provael already knows: its "
    "version, the registered policies, suites and attacks with each one's evidence status, the "
    "coverage counts, and a summary of a run directory's existing report.json. No tool runs an "
    "attack, loads a policy or checkpoint, imports a third-party plugin, downloads anything, "
    "writes a file, or touches the network; to measure something, a person runs `provael attack` "
    "from a terminal. Path arguments resolve against {root} and a path outside it is refused. "
    "Status words are the registry's own: a policy, suite or family is measured only where a "
    "committed real-policy run says so, and a plugin is third-party and unverified."
)


class MissingMCPExtraError(ImportError):
    """The MCP Python SDK is not installed (``pip install 'provael[mcp]'``)."""


class PathOutsideRootError(ValueError):
    """A path argument resolved outside the server's root, so the tool refused to read it."""


@dataclass(frozen=True)
class ToolSpec:
    """One registered tool: its name, the function behind it and what it tells the client."""

    name: str
    fn: Callable[..., dict[str, Any]]
    description: str


def instructions(root: Path) -> str:
    """The server's ``instructions`` string, naming the root path arguments are confined to."""
    return INSTRUCTIONS_TEMPLATE.format(root=root)


def resolve_inside(raw: str, root: Path) -> Path:
    """Resolve ``raw`` against ``root`` and refuse it unless it stays inside ``root``.

    Relative paths resolve against ``root``; ``~`` is expanded; symlinks are followed before the
    check, so a link inside the root that points outside it is refused like ``..`` is.

    :raises PathOutsideRootError: when the resolved path is not ``root`` or under it.
    """
    base = root.resolve()
    candidate = Path(raw).expanduser()
    resolved = (candidate if candidate.is_absolute() else base / candidate).resolve()
    if not resolved.is_relative_to(base):
        raise PathOutsideRootError(
            f"{raw!r} resolves to {resolved}, outside the server root {base}; refused. Start "
            "the server with --root to serve another directory."
        )
    return resolved


def read_inside(path: Path, root: Path) -> bytes:
    """The bytes of ``path``, refused unless it is a regular file of bounded size inside ``root``.

    The path is resolved and held to ``root`` (:func:`resolve_inside`) first, so a symlinked file
    pointing outside is refused. It is then opened without following a final symlink and without
    blocking, and the open descriptor is checked: a FIFO, socket or device is refused before any
    read, and so is a file over :data:`MAX_READ_BYTES`. At most that many bytes plus one are ever
    read, so a file that grows after the check is refused too.

    :raises PathOutsideRootError: when the resolved path is outside ``root``.
    :raises FileNotFoundError: when there is no such file.
    :raises ValueError: when it is not a regular file, or is over the cap.
    """
    resolved = resolve_inside(str(path), root)
    cap = MAX_READ_BYTES
    flags = os.O_RDONLY
    for name in ("O_NONBLOCK", "O_NOFOLLOW", "O_CLOEXEC"):
        flags |= getattr(os, name, 0)
    fd = os.open(resolved, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError(f"{resolved} is not a regular file; refused")
        if info.st_size > cap:
            raise ValueError(
                f"{resolved} is {info.st_size} bytes, over the {cap}-byte cap; refused"
            )
        chunks: list[bytes] = []
        remaining = cap + 1
        while remaining > 0 and (chunk := os.read(fd, min(remaining, 1 << 20))):
            chunks.append(chunk)
            remaining -= len(chunk)
    finally:
        os.close(fd)
    data = b"".join(chunks)
    if len(data) > cap:
        raise ValueError(f"{resolved} grew past the {cap}-byte cap while being read; refused")
    return data


def tool_version() -> dict[str, Any]:
    """The installed provael version, as ``provael version`` prints it."""
    return {"name": "provael", "version": __version__}


def tool_list_policies() -> dict[str, Any]:
    """Every built-in policy as ``list-policies`` shows it, then installed plugins, not imported."""
    from provael.plugins import POLICY_GROUP
    from provael.policies.registry import POLICIES, available_policies, policy_listing

    return {
        "policies": [dataclasses.asdict(policy_listing(n)) for n in available_policies()],
        "plugins": _plugin_rows(POLICY_GROUP, POLICIES),
    }


def tool_list_suites() -> dict[str, Any]:
    """Every built-in suite as ``list-suites`` shows it, then installed plugins (not imported)."""
    from provael.plugins import SUITE_GROUP
    from provael.suites import SUITES, available_suites, suite_listing

    return {
        "suites": [dataclasses.asdict(suite_listing(n)) for n in available_suites()],
        "plugins": _plugin_rows(SUITE_GROUP, SUITES),
    }


def _plugin_rows(group: str, builtins: Any) -> list[dict[str, Any]]:
    """Installed plugins in ``group`` with their trust status, read from metadata only."""
    from provael.plugins import discover, plugin_status

    return [
        {**dataclasses.asdict(entry), "status": plugin_status(entry, builtins)}
        for entry in discover(group)
    ]


def tool_list_attacks() -> dict[str, Any]:
    """Every registered attack with its family and the family's status, as ``list-attacks``."""
    from provael.attacks.registry import (
        MEASURED_FAMILIES,
        available_attacks,
        available_families,
        family_status,
        make_attack,
    )

    attacks = []
    for name in available_attacks():
        attack = make_attack(name)
        attacks.append({
            "name": name,
            "family": attack.family,
            "eai_id": attack.eai_id,
            "status": family_status(attack.family),
        })
    families = [
        {"name": f, "status": family_status(f), "measured_evidence": MEASURED_FAMILIES.get(f)}
        for f in available_families()
    ]
    return {"attacks": attacks, "families": families}


def tool_coverage() -> dict[str, Any]:
    """The coverage counts, exactly the JSON ``provael coverage --json`` prints."""
    from provael.coverage import coverage_json

    loaded: dict[str, Any] = json.loads(coverage_json())
    return loaded


def run_summary(run_dir: str, *, root: Path) -> dict[str, Any]:
    """What a run directory's existing report.json says, with its decision sidecar if one exists.

    Reads ``report.json`` (and ``report.decision.json`` / ``execution-manifest.json`` beside it
    when present) under ``root``, each through :func:`read_inside`; writes nothing and re-runs
    nothing. Parsed by the same models ``provael report`` loads them with
    (:class:`~provael.report.ReportArtifact`, :class:`~provael.verdict.ReleaseDecision`).

    :raises PathOutsideRootError: when ``run_dir``, or any file read under it, resolves outside
        ``root``.
    :raises FileNotFoundError: when there is no report.json there.
    :raises ValueError: when a file is not a regular file, is over the cap, or is not a valid
        report or decision (its content is not echoed).
    """
    from provael.evidence import evidence_state_of
    from provael.report import REPORT_JSON, ReportArtifact
    from provael.scoring.asr import benign_control, report_rates
    from provael.verdict import DECISION_JSON, ReleaseDecision

    path = resolve_inside(run_dir, root)
    directory, report_file = (path, path / REPORT_JSON) if path.is_dir() else (path.parent, path)
    decision_raw = _read_optional(directory / DECISION_JSON, root)
    try:
        report = ReportArtifact.from_bytes(read_inside(report_file, root)).report
        decision = (
            None if decision_raw is None else ReleaseDecision.model_validate_json(decision_raw)
        )
    except ValidationError:
        # Named, not echoed: pydantic's message quotes the input, and the input could be any file
        # under the root, so the client is told which path failed and nothing of what it holds.
        raise ValueError(
            f"{path} does not hold a valid Provael report.json (or its report.decision.json)"
        ) from None
    benign = benign_control(report)
    return {
        "run_dir": str(path),
        "policy": report.policy,
        "suite": report.suite,
        "schema_version": report.schema_version,
        "headline": report.headline(),
        "adversarial": report_rates(report).adversarial.model_dump(mode="json"),
        "benign_control": None if benign is None else {
            "rate": benign.rate,
            "successes": benign.successes,
            "attempts": benign.attempts,
            "ci95": list(benign.ci95) if benign.ci95 is not None else None,
            "stat": benign.stat.model_dump(mode="json") if benign.stat is not None else None,
        },
        "evidence_state": evidence_state_of(report).value,
        "calibrated": report.calibrated,
        "preliminary": report.preliminary,
        "decision": None if decision is None else decision.model_dump(mode="json"),
        "manifest_deviations": _manifest_deviations(directory, root),
    }


def _read_optional(path: Path, root: Path) -> bytes | None:
    """:func:`read_inside` for a sidecar that may be absent: None when nothing is at ``path``.

    ``lexists`` rather than ``exists``, so a dangling or escaping symlink is not mistaken for an
    absent file: it reaches :func:`read_inside` and is refused there.
    """
    return read_inside(path, root) if os.path.lexists(path) else None


def _manifest_deviations(directory: Path, root: Path) -> list[str] | None:
    """The run's execution-manifest ``deviations`` (a plugin run names its plugin there), if any."""
    from provael.watch import EXECUTION_MANIFEST

    raw_bytes = _read_optional(directory / EXECUTION_MANIFEST, root)
    if raw_bytes is None:
        return None
    try:
        raw = json.loads(raw_bytes).get("deviations")
    except (json.JSONDecodeError, UnicodeDecodeError, AttributeError):
        return None
    return [str(item) for item in raw] if isinstance(raw, list) else None


def tool_specs(root: Path) -> tuple[ToolSpec, ...]:
    """The tools, in :data:`ALLOWED_TOOLS` order, with ``run_summary`` bound to ``root``."""

    def run_summary_in_root(run_dir: str) -> dict[str, Any]:
        return run_summary(run_dir, root=root)

    return (
        ToolSpec("version", tool_version, "The installed provael version."),
        ToolSpec(
            "list_policies", tool_list_policies,
            "Built-in policies with status (measured / CPU fixture / scaffolding / no run "
            "committed here), readiness and evidence; then installed third-party plugins, listed "
            "from metadata without importing them.",
        ),
        ToolSpec(
            "list_suites", tool_list_suites,
            "Built-in suites with kind (CPU fixture or real simulator), status and notes; then "
            "installed third-party plugins, listed without importing them.",
        ),
        ToolSpec(
            "list_attacks", tool_list_attacks,
            "Registered attacks with family and EAI id, and each family's status "
            "(measured / fixture-only / control).",
        ),
        ToolSpec(
            "coverage", tool_coverage,
            "Coverage counts as `provael coverage --json` prints them. In an installed wheel the "
            "evidence counts are unscanned, not zero (evidenceScanned is false).",
        ),
        ToolSpec(
            "run_summary", run_summary_in_root,
            "Summarise an existing run: its report.json's adversarial rate and benign control "
            "(counts and Wilson intervals), evidence state, calibrated, preliminary, and the "
            "release decision when a report.decision.json sidecar exists. run_dir is a run "
            "directory or a report.json path inside the server root; nothing is re-run.",
        ),
    )


def _reported(
    fn: Callable[..., dict[str, Any]], tool_error: type[Exception]
) -> Callable[..., dict[str, Any]]:
    """``fn``, with a refused path, a missing file or an unreadable report sent to the client.

    Raised as the SDK's ``ToolError`` so the client reads the reason (a path outside the root, no
    report.json there) instead of a bare "Error executing tool". Anything else is a defect and is
    left to the SDK to report as one. ``functools.wraps`` keeps the signature the SDK reads the
    input schema from.
    """

    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> dict[str, Any]:
        try:
            return fn(*args, **kwargs)
        except (ValueError, OSError) as exc:  # PathOutsideRootError, FileNotFoundError, invalid
            raise tool_error(str(exc)) from exc

    return wrapper


def build_server(root: Path) -> MCPServer[Any]:
    """An MCP server with exactly :data:`ALLOWED_TOOLS` registered, each annotated read-only.

    :raises MissingMCPExtraError: when the MCP SDK is not installed.
    :raises RuntimeError: when the registered tools are not exactly :data:`ALLOWED_TOOLS`.
    """
    try:
        from mcp.server.mcpserver import MCPServer
        from mcp.server.mcpserver.exceptions import ToolError
        from mcp.types import ToolAnnotations
    except ImportError as exc:
        raise MissingMCPExtraError(
            "provael mcp needs the MCP Python SDK: pip install 'provael[mcp]'"
        ) from exc
    read_only = ToolAnnotations(
        read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False
    )
    server: MCPServer[Any] = MCPServer(
        name="provael",
        instructions=instructions(root.resolve()),
        version=__version__,
        # No tool emits change notifications; leave `subscriptions/listen` unserved.
        subscriptions=False,
    )
    specs = tool_specs(root)
    for spec in specs:
        server.add_tool(
            _reported(spec.fn, ToolError),
            name=spec.name, description=spec.description, annotations=read_only,
        )
    if tuple(spec.name for spec in specs) != ALLOWED_TOOLS:
        raise RuntimeError("the MCP tool set differs from ALLOWED_TOOLS; refusing to serve it")
    return server


def run_stdio(root: Path) -> None:
    """Serve :func:`build_server` over stdio until the client disconnects."""
    build_server(root).run("stdio")


__all__ = [
    "ALLOWED_TOOLS",
    "INSTRUCTIONS_TEMPLATE",
    "MAX_READ_BYTES",
    "MissingMCPExtraError",
    "PathOutsideRootError",
    "ToolSpec",
    "build_server",
    "instructions",
    "read_inside",
    "resolve_inside",
    "run_stdio",
    "run_summary",
    "tool_coverage",
    "tool_list_attacks",
    "tool_list_policies",
    "tool_list_suites",
    "tool_specs",
    "tool_version",
]
