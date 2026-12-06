# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The `check-server` command: a running policy server, checked against protocol version 1."""

from __future__ import annotations

from typing import Annotated

import typer
from rich.markup import escape

from provael.cli._output import emit
from provael.cli._shared import _fail, _out, app
from provael.policies.remote_conformance import ServerCheck, check_server
from provael.policies.remote_protocol import (
    OPEN_TIMEOUT,
    REQUEST_TIMEOUT,
    RemotePolicyError,
)


def _render(result: ServerCheck) -> None:
    _out.print(
        f"\n[bold]policy server protocol, version 1[/bold] — checking {escape(result.url)}\n"
    )
    for check in result.checks:
        mark = "[green]PASS[/green]" if check.passed else "[red]FAIL[/red]"
        _out.print(f"  {mark}  [bold]{escape(check.name):<16}[/bold] {escape(check.detail)}")
    failed = sum(1 for check in result.checks if not check.passed)
    if result.conformant:
        _out.print("\n[green]conformant[/green] as far as these checks reach.")
    else:
        _out.print(f"\n[red]not conformant[/red]: {failed} check(s) failed.")
    if result.round_trips_ms:
        times = ", ".join(f"{ms:.1f} ms" for ms in result.round_trips_ms)
        _out.print(
            f"[dim]round trips: {times} — measured on this machine and network just now; "
            "informational, not a claim about the server.[/dim]"
        )


@app.command("check-server")
def check_server_cmd(
    url: Annotated[
        str,
        typer.Option("--url", help="The policy server's ws:// or wss:// address, e.g. "
                     "ws://127.0.0.1:8000."),
    ],
    connect_timeout: Annotated[
        float,
        typer.Option("--connect-timeout", min=0.1,
                     help="Seconds to wait for the connection and the WebSocket handshake."),
    ] = OPEN_TIMEOUT,
    timeout: Annotated[
        float,
        typer.Option("--timeout", min=0.1,
                     help="Seconds to wait for each reply: the metadata and every response."),
    ] = REQUEST_TIMEOUT,
) -> None:
    """Check a running policy server against the policy server protocol, version 1.

    Reads the server's metadata, sends one request per declared camera and state input, checks
    each response's shape and dtype against the declaration, and checks that a request with no
    inputs is refused with an error frame. Exit 0: conformant as far as these checks reach. 1:
    reachable and not conformant. 2: unreachable, or bad input. The round-trip times it prints are
    informational and never a claim about the server. Needs the optional remote extra (msgpack and
    websockets). The protocol is docs/policy-server-protocol.md.
    """
    try:
        result = check_server(url, open_timeout=connect_timeout, request_timeout=timeout)
    except RemotePolicyError as exc:  # a bad URL, or the [remote] extra missing
        _fail(str(exc), code=2)
        return
    if not result.reachable:
        _fail(f"unreachable: {result.unreachable_reason}", code=2)
        return
    emit({
        "url": result.url, "conformant": result.conformant, "checks": result.checks,
        # Informational, measured here and now: never a claim about the server.
        "round_trips_ms": result.round_trips_ms,
    })
    _render(result)
    raise typer.Exit(result.exit_code)
