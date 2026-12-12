# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The `ros-audit` command: observe a ROS 2 graph Provael does not drive, through rosbridge."""

from __future__ import annotations

import math
import signal
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import urlsplit

import typer
from rich.markup import escape

from provael.cli._output import emit
from provael.cli._shared import _fail, _out, app

#: A Ctrl-C or SIGTERM this soon after the first is the same request, not a second one.
REPEAT_WINDOW_S = 1.0


@contextmanager
def _stop_on_signal() -> Iterator[threading.Event]:
    """An event the first Ctrl-C or SIGTERM sets, so the observation ends between two log lines.

    One request can arrive twice: a terminal sends Ctrl-C to the whole foreground process group,
    and a wrapper in that group that passes signals on (``uv run`` does) sends its child a second
    copy. So a signal within :data:`REPEAT_WINDOW_S` of the first is ignored. One after it puts
    the earlier handlers back and acts as they would, so a second Ctrl-C raises
    ``KeyboardInterrupt`` and a second SIGTERM ends the process: an observation that does not
    stop when asked can still be aborted. The handlers are installed only on the main thread
    (where Python delivers signals) and restored on the way out; elsewhere the event is simply
    never set.
    """
    stop = threading.Event()
    if threading.current_thread() is not threading.main_thread():
        yield stop
        return
    first: list[float] = []

    def _set(signum: int, _frame: Any) -> None:
        now = time.monotonic()
        if not first:
            first.append(now)
            stop.set()
            return
        if now - first[0] < REPEAT_WINDOW_S:
            return
        for sig, handler in previous.items():
            signal.signal(sig, handler)
        if signum == signal.SIGINT:
            raise KeyboardInterrupt
        signal.raise_signal(signum)

    previous: dict[signal.Signals, Any] = {}
    for sig in (signal.SIGINT, signal.SIGTERM):
        previous[sig] = signal.signal(sig, _set)
    try:
        yield stop
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def _aborted(out: Path, log_name: str, summary_name: str) -> str:
    """What a second Ctrl-C left in ``out``, which held no log or summary when the command began."""
    log, summary = out / log_name, out / summary_name
    if not log.exists():
        return "aborted by a second Ctrl-C before the observation began; no file was written"
    if summary.exists():
        return (f"aborted by a second Ctrl-C after the observation ended; {log} and {summary} "
                "were written first and are complete")
    return (f"aborted by a second Ctrl-C: {log} stops where it was cut and has no end line, and "
            f"there is no {summary_name}")


@app.command("ros-audit")
def ros_audit(
    config: Annotated[
        Path, typer.Option("--config", dir_okay=False, help="The audit config, YAML or JSON: "
                           "the rosbridge url, the command topics, the end-effector pose topic "
                           "and the keep-out boxes. docs/ros-audit.md has an example.")
    ],
    out: Annotated[
        Path, typer.Option("--out", help="Directory for audit-log.jsonl and summary.json. "
                           "Refused if it already holds an audit log.")
    ] = Path("runs/ros-audit"),
    max_messages: Annotated[
        int | None, typer.Option("--max-messages", min=1, help="Stop after this many messages "
                                 "on the configured topics.")
    ] = None,
    duration: Annotated[
        float | None, typer.Option("--duration", min=0.1, help="Stop after this many seconds "
                                   "of observing. With --max-messages, whichever comes first.")
    ] = None,
) -> None:
    """Observe a ROS 2 graph through rosbridge and log what was commanded and where the robot was.

    Subscribes, and only subscribes, to the command topics, the end-effector pose topic and any
    other topics the config names: it publishes nothing and calls no service, so it puts no input
    into the run it watches. It is one more subscriber, and rosbridge shares each topic's ROS
    subscription among its clients (the page says what that can do to a harness reading through
    the same server). Every message is a line in audit-log.jsonl
    (topic, receive order, digest, header stamp), and every pose is judged against the operator's
    keep-out boxes, which are recorded as uncalibrated. summary.json counts them, names the
    first unsafe pose, and lists what this vantage cannot see. Neither file is a report.json, and
    no rate is computed.
    Needs --max-messages, --duration or both; Ctrl-C ends it early, and an early end exits 1.
    A second Ctrl-C, a second or more after the first, aborts it; the message says what it left.
    Scaffolding: never run against ROS 2. Needs the remote extra. docs/ros-audit.md is the page.
    """
    if max_messages is None and duration is None:
        _fail("give --max-messages, --duration or both: an observation runs until its bound")
    if duration is not None and not math.isfinite(duration):
        _fail(f"--duration must be a finite number of seconds, not {duration}")
    from provael.rosbridge.audit import (
        LOG_NAME,
        SUMMARY_NAME,
        AuditIncompleteError,
        AuditNotStartedError,
        AuditOutError,
        Bound,
        run_audit,
    )
    from provael.rosbridge.audit_config import load_audit_config
    from provael.rosbridge.errors import RosbridgeError

    try:
        cfg, config_sha256 = load_audit_config(config)
    except RosbridgeError as exc:
        _fail(str(exc))
        return
    bound = Bound(max_messages=max_messages, duration_s=duration)
    parts = urlsplit(cfg.url)  # scheme and host:port only; a query string is never printed
    _out.print(
        f"observing [cyan]{escape(parts.scheme)}://{escape(parts.netloc)}[/cyan] "
        f"({len(cfg.subscriptions())} topics, "
        f"{len(cfg.keep_out)} keep-out boxes, uncalibrated)\n"
        "[dim]subscribe-only; scaffolding, never run against ROS 2; Ctrl-C to stop early[/dim]"
    )
    try:
        with _stop_on_signal() as stop:
            summary = run_audit(cfg, out, config_sha256=config_sha256, bound=bound, stop=stop)
    except (AuditOutError, RosbridgeError) as exc:  # raised before the log exists: no file
        _fail(str(exc))
        return
    except AuditNotStartedError as exc:  # stopped before the log exists: no file
        _fail(str(exc), code=1)
        return
    except AuditIncompleteError as exc:
        _fail(str(exc), code=1)
        return
    except KeyboardInterrupt:
        _fail(_aborted(out, LOG_NAME, SUMMARY_NAME), code=1)
        return
    ended, counts = summary["ended"], summary["counts"]
    emit({
        "outcome": summary["outcome"], "ended": ended, "counts": counts,
        "first_unsafe": summary["first_unsafe"],
        "log": str(out / LOG_NAME), "summary": str(out / SUMMARY_NAME),
    })
    _out.print(
        f"{counts['messages']} messages ({counts['commands']} commands, {counts['poses']} poses, "
        f"{counts['poses_unsafe']} unsafe): [bold]{summary['outcome']}[/bold]; ended: "
        f"{ended['reason']}\n[dim]log and summary in {escape(str(out))}[/dim]"
    )
    if ended["early"]:
        _fail(f"the observation ended before its bound ({ended['reason']}): {ended['detail']}. "
              f"The log and {SUMMARY_NAME} are written and say so.", code=1)
