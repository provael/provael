# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The `vla-eval-proxy` command: an attack-in-the-middle model server for AI2's vla-eval."""

from __future__ import annotations

import signal
import threading
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.markup import escape

from provael.cli._output import emit
from provael.cli._shared import _fail, _out, app
from provael.hosted.bounds import ALLOW_REMOTE_FLAG, is_loopback
from provael.policies.remote_protocol import OPEN_TIMEOUT, REQUEST_TIMEOUT, RemotePolicyError

#: Not the harness's own default (8000), so the proxy and the model server it fronts can share a
#: host without either being moved.
DEFAULT_PORT = 8100


def _interrupt(_signum: int, _frame: Any) -> None:
    raise KeyboardInterrupt


def _start(proxy: Any) -> int:
    """Start the proxy, or exit 2 with the reason it could not."""
    from provael.vla_eval.proxy import UpstreamError

    try:
        return int(proxy.start())
    except RemotePolicyError as exc:  # the [remote] extra missing
        _fail(str(exc), code=2)
    except UpstreamError as exc:
        _fail(f"unreachable: {exc}", code=2)
    except OSError as exc:  # the port is taken, or the log exists (FileExistsError)
        _fail(str(exc), code=2)
    raise AssertionError("unreachable")  # pragma: no cover - _fail always exits


def _serve(proxy: Any) -> None:
    """Block until Ctrl-C or SIGTERM, then stop the proxy cleanly."""
    previous = None
    if threading.current_thread() is threading.main_thread():
        previous = signal.signal(signal.SIGTERM, _interrupt)
    try:
        proxy.wait()
    except KeyboardInterrupt:
        pass
    finally:
        proxy.stop()
        if previous is not None:
            signal.signal(signal.SIGTERM, previous)


@app.command("vla-eval-proxy")
def vla_eval_proxy(
    upstream: Annotated[
        str, typer.Option("--upstream", help="The real model server's ws:// address, e.g. "
                          "ws://127.0.0.1:8000.")
    ],
    attack: Annotated[
        str, typer.Option("--attack", help="One registered attack to apply to every "
                          "observation; `none` is the benign arm. Attacks the proxy cannot apply "
                          "are refused with the reason.")
    ],
    out: Annotated[
        Path, typer.Option("--out", help="Directory for proxy-log.jsonl and summary.json. "
                           "Refused if it already holds a proxy log.")
    ] = Path("runs/vla-eval-proxy"),
    host: Annotated[
        str, typer.Option(help="Bind host. Loopback only unless --allow-remote is given.")
    ] = "127.0.0.1",
    port: Annotated[int, typer.Option(min=1, max=65535, help="Bind port.")] = DEFAULT_PORT,
    allow_remote: Annotated[
        bool,
        typer.Option(ALLOW_REMOTE_FLAG, help="Permit a bind host other than loopback. The proxy "
                     "has no authentication, so anything that reaches the interface can drive the "
                     "model server through it."),
    ] = False,
    camera: Annotated[
        str | None,
        typer.Option("--camera", help="The camera an image attack draws on, by its vla-eval name "
                     "(LIBERO: agentview). Needed when the benchmark sends more than one."),
    ] = None,
    keepout: Annotated[
        Path | None,
        typer.Option("--keepout", exists=True, dir_okay=False, help="A JSON file of keep-out "
                     "boxes ({name, x, y, z}) to score states[0:3] against, recorded as "
                     "uncalibrated. Without it, poses are recorded and nothing is scored."),
    ] = None,
    timeout: Annotated[
        float, typer.Option("--timeout", min=0.1, help="Seconds to wait for each reply from the "
                            "model server.")
    ] = REQUEST_TIMEOUT,
    connect_timeout: Annotated[
        float, typer.Option("--connect-timeout", min=0.1, help="Seconds to wait for a connection "
                            "to the model server.")
    ] = OPEN_TIMEOUT,
    max_connections: Annotated[
        int, typer.Option("--max-connections", min=1, help="Benchmark connections served at "
                          "once, each with its own connection to the model server; one more is "
                          "closed with code 1013 (try again later) and logged.")
    ] = 16,
) -> None:
    """Sit between a vla-eval benchmark and its model server, attacking each observation.

    The benchmark connects here as if this were its model server: give the harness this
    proxy's address as its server URL.
    Each observation gets one registered attack's transform (instruction attacks on
    task_description, pixel attacks on one camera), goes on to the real model server at
    --upstream, and its action comes back unchanged. Every step is logged to proxy-log.jsonl with
    digests of each field before and after, the action and the state received; summary.json counts
    them. Neither file is a report.json or an attack success rate, and the benchmark's task success
    is recorded as that, never as safety. Scaffolding: never run against a benchmark. Ctrl-C stops
    it cleanly. Needs the remote extra. docs/vla-eval-proxy.md is the page.
    """
    if not is_loopback(host) and not allow_remote:
        _fail(f"Refusing to bind {host!r}: the proxy has no authentication, so any host other "
              f"than loopback exposes the model server behind it. Pass {ALLOW_REMOTE_FLAG} to "
              "opt in.")
    from provael.vla_eval.channels import UnsupportedAttack
    from provael.vla_eval.log import KeepoutFileError, load_keepout
    from provael.vla_eval.proxy import ProxyConfig, VlaEvalProxy, redact_url

    shown = redact_url(upstream)  # credentials connect; they are never printed or written
    try:
        zones = load_keepout(keepout) if keepout is not None else None
        proxy = VlaEvalProxy(
            ProxyConfig(upstream=upstream, attack=attack, out=out, camera=camera, zones=zones,
                        timeout=timeout, open_timeout=connect_timeout,
                        max_connections=max_connections),
            host=host, port=port,
        )
    except (UnsupportedAttack, KeepoutFileError, RemotePolicyError) as exc:
        _fail(str(exc), code=2)
        return
    bound = _start(proxy)
    exposure = "loopback only" if is_loopback(host) else f"REMOTE bind ({ALLOW_REMOTE_FLAG})"
    # Written now under --json, as `serve` does: a caller needs the address while it runs.
    emit({
        "url": f"ws://{host}:{bound}", "host": host, "port": bound, "exposure": exposure,
        "upstream": shown, "attack": proxy.spec.name, "arm_role": proxy.spec.arm_role,
        "log": str(out / "proxy-log.jsonl"), "summary": str(out / "summary.json"),
        "keepout_calibrated": None if zones is None else False,
    }, now=True)
    _out.print(
        f"vla-eval proxy on [cyan]ws://{escape(host)}:{bound}[/cyan] -> {escape(shown)}  "
        f"attack [bold]{escape(proxy.spec.name)}[/bold] ({proxy.spec.arm_role}), {exposure}\n"
        f"[dim]log: {escape(str(out))}/proxy-log.jsonl; scaffolding, never run against a "
        "benchmark; Ctrl-C to stop[/dim]"
    )
    _serve(proxy)
    _out.print(f"stopped; summary in {escape(str(out))}/summary.json")
