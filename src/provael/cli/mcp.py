# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The `mcp` command: a read-only Model Context Protocol server over stdio, gated on `[mcp]`."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from provael.cli._output import json_mode
from provael.cli._shared import _err, _fail, app


@app.command("mcp")
def mcp_cmd(
    root: Annotated[
        Path | None,
        typer.Option(
            "--root",
            help="Directory that path arguments, and every file a tool opens, are confined to; "
            "anything resolving outside it is refused. Default: the working directory the server "
            "starts in, which the MCP client chooses, so pass an absolute path.",
        ),
    ] = None,
) -> None:
    """Run a READ-ONLY MCP server over stdio for an MCP client (needs the `mcp` extra).

    Tools: version, list_policies, list_suites, list_attacks, coverage and run_summary (an
    existing run's report.json). No tool runs an attack, loads a policy, imports a plugin,
    downloads, writes a file or touches the network. Path arguments and the files behind them are
    confined to --root (default: the working directory). Stdout carries the protocol; notes go to
    stderr.
    """
    if json_mode():
        # On stdio, stdout IS the protocol: a JSON document there would corrupt the session.
        _fail("provael mcp speaks the Model Context Protocol on stdout; --json does not apply",
              code=2)
        return
    base = (root if root is not None else Path.cwd()).resolve()
    if not base.is_dir():
        _fail(f"--root {base} is not a directory")
        return
    try:
        from provael.mcp_server import MissingMCPExtraError, build_server
    except ImportError:  # pragma: no cover - the module imports with the core alone
        _fail("provael mcp needs the `mcp` extra: pip install 'provael[mcp]'.")
        return
    try:
        server = build_server(base)
    except MissingMCPExtraError as exc:
        _fail(str(exc))
        return
    # stderr only: on stdio, stdout belongs to the protocol and a stray line corrupts it.
    _err.print(f"provael mcp: read-only, stdio; path arguments confined to {base}")
    server.run("stdio")
