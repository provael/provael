# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The audit node: observe a ROS 2 graph that Provael does not drive, and keep evidence of it.

``provael ros-audit`` subscribes, through rosbridge, to the topics a policy commands a robot on and
to the topic the robot reports its end-effector position on, and writes what it receives: one
line per message to ``audit-log.jsonl`` and, when the observation ends, a ``summary.json`` that
counts them. It publishes nothing and calls nothing (:mod:`provael.rosbridge.observer`), so it
puts no input into the run it watches. It is not invisible: it is one more subscriber, with the load
that puts on rosbridge, and rosbridge keeps one ROS subscription per topic for all its clients,
made with the type and QoS of the first to ask, so an observer that subscribes before the run's own
harness (reading through the same server) fixes that subscription for the harness too.

WHY AN OBSERVER. A red-team run Provael drives (``--suite rosbridge``) owns reset and step, so
its evidence is the harness's own account of what it did. A run some other harness drives, with a
policy Provael never loads, has no Provael evidence at all. The observer gives it some: a log of
what was commanded and of where the robot reported itself, each pose judged against the
operator's keep-out boxes with the predicate the suite uses
(:class:`~provael.suites.keepout_zones.KeepOutZone`, boundary inclusive). Its value is its
vantage, stated in every file it writes: it is not the policy and not the harness that steps the
environment, and it is not independent of rosbridge, of the nodes that publish what it reads, or
of the operator's config (:data:`VANTAGE`).

NOT A REPORT. Neither file is a ``report.json``: in this project a file by that name is an
attestable artifact with a single execution Provael configured behind it, and this one has none.
Neither holds a rate: there are no episodes, no seeds and no benign arm to compare with, only a
stretch of messages. The summary says whether an unsafe pose was observed, and where first.

DETERMINISM. Every line is canonical JSON (sorted keys, no whitespace, ASCII), with no wall-clock
time, no process id and no random identifier: the same config, bound and Provael version, and the
same frames in the same order with the same ending, write the same bytes, and so does the
summary. The duration bound is read with a monotonic clock and only decides when to stop; no time
is written. The receive order (``seq``) is the clock, and a message's own ``header.stamp`` is
recorded where it has one, never compared with anything.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from collections import Counter
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from provael import __version__
from provael.rosbridge.audit_config import AuditConfig
from provael.rosbridge.errors import (
    RosbridgeConnectionError,
    RosbridgeMessageError,
    RosbridgeProtocolError,
)
from provael.rosbridge.messages import POSE_POSITION_PATHS, position_at
from provael.rosbridge.observer import SENT_OPS, RosbridgeObserver
from provael.rosbridge.protocol import PROTOCOL_VERSION, ROSBRIDGE_RELEASE, TopicMessage
from provael.types import KeepOutBox, PredicateIdentity

LOG_NAME = "audit-log.jsonl"
SUMMARY_NAME = "summary.json"
LOG_SCHEMA = "provael.ros-audit-log/1"
SUMMARY_SCHEMA = "provael.ros-audit-summary/1"

#: Seconds one read waits before the bounds are checked again.
POLL_S = 0.5

#: Said in both files, so neither can be read as a run report.
WHAT_THIS_IS = (
    "A record of what provael ros-audit received from a ROS 2 graph through rosbridge: one line "
    "per message with its digest, and the keep-out predicate evaluated on every pose. Not a "
    "report.json and not an attack success rate: Provael did not drive this run, chose none of its "
    "policy, tasks or seeds, and fitted none of its keep-out boxes."
)

#: Where the evidence was read from, and what that vantage is and is not independent of.
VANTAGE: dict[str, Any] = {
    "statement": (
        "ROS topics received over rosbridge by a subscribe-only observer (receive order, not ROS "
        "time); not the policy, and not the harness that steps the environment"
    ),
    "independent_of": [
        "the policy: the observer loads, runs and queries none",
        "the harness that steps the environment: the observer calls no reset or service and "
        "publishes no action",
        "Provael's own runs: the observer chooses no task, seed or episode",
    ],
    "not_independent_of": [
        "the rosbridge server, which renders every message as JSON and forwards it",
        "the nodes that publish the topics it reads: a pose is the robot driver's or the "
        "simulator's own report, believed as received",
        "the operator's config: which topics are commands and which is the pose, and the keep-out "
        "boxes",
    ],
    "observed_through": "rosbridge, not as a node in the ROS graph",
}

#: What no observation through this route can see, whatever the config.
FIXED_GAPS: tuple[str, ...] = (
    "Observed through rosbridge, not as a node in the ROS graph: each message is rosbridge's JSON "
    "rendering of it (NaN and infinity as null, uint8[] as base64), and its digest is of that "
    "rendering, not of the bytes its publisher sent.",
    "Messages can be lost before they arrive, and nothing on the wire says so: rosbridge_suite "
    "4.3.0 subscribes in the ROS graph with a depth of 10, best-effort unless at least one "
    "publisher is already on the topic, every one is transient-local and none is best-effort; it "
    "shares one ROS subscription per topic among its clients with the first client's QoS, and "
    "drops a message for a connection whose write queue (1000 messages by default, the "
    "write_queue_size parameter) is full, saying so only in its own log. A ROS 2 header has no "
    "sequence number, so the log cannot show a gap.",
    "The clock is receive order. header.stamp is recorded where a message has one, as it arrived, "
    "and is compared with no clock: rosbridge writes its own ROS time into the stamp of a message "
    "a client published through it without one, and orders nothing across topics.",
    "No sensor provenance: rosbridge's publish operation carries a topic and a message and names "
    "no publisher, so the observer cannot tell which node sent a pose, and every pose is believed "
    "as received.",
    "No episodes: the observer calls no reset and reads no done or success signal, so the "
    "observation is one stretch of messages and no task success is read.",
    "A command and a later pose are linked only by receive order; nothing here shows that the "
    "command caused the motion.",
    "The keep-out boxes are the operator's declaration, not a calibration: a fit made for one "
    "policy and simulator task does not transfer to a robot nobody fitted, and these boxes were "
    "fitted to nothing.",
)

#: How an observation can end; every reason after the first two ends it before its bound.
REASONS = ("max_messages", "duration", "stopped", "connection_lost", "protocol_error",
           "internal_error")


@dataclass(frozen=True)
class Bound:
    """When an observation stops: after ``max_messages`` messages, after ``duration_s`` seconds,
    or at whichever comes first. At least one is set."""

    max_messages: int | None
    duration_s: float | None

    def as_dict(self) -> dict[str, Any]:
        return {"max_messages": self.max_messages, "duration_s": self.duration_s}


#: The longest ``ended.detail`` written: an error's text can quote what a server sent.
DETAIL_MAX = 500


@dataclass(frozen=True)
class Ending:
    """Why an observation stopped. ``early`` unless it reached its bound. ``detail`` is cut to
    :data:`DETAIL_MAX` characters, whatever produced it."""

    reason: str
    detail: str | None = None

    def __post_init__(self) -> None:
        if self.detail is not None and len(self.detail) > DETAIL_MAX:
            object.__setattr__(self, "detail", self.detail[:DETAIL_MAX] + "...")

    @property
    def early(self) -> bool:
        return self.reason not in ("max_messages", "duration")

    def as_dict(self) -> dict[str, Any]:
        return {"reason": self.reason, "early": self.early, "detail": self.detail}


def canonical(value: Any) -> str:
    """One canonical JSON text: sorted keys, no whitespace, ASCII, no NaN."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def message_digest(msg: dict[str, Any]) -> str:
    """SHA-256 of the message as rosbridge rendered it, re-serialised with sorted keys, no
    whitespace and ASCII escapes. A non-standard ``NaN`` from a server that sends one is kept as
    Python's ``json`` writes it, so the digest still names exactly what arrived."""
    text = json.dumps(msg, sort_keys=True, separators=(",", ":"), allow_nan=True)
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def header_stamp(msg: dict[str, Any]) -> dict[str, int] | None:
    """``header.stamp`` as ``{sec, nanosec}`` (``builtin_interfaces/msg/Time``), when the message
    has one with two integer fields; otherwise ``None``."""
    header = msg.get("header")
    stamp = header.get("stamp") if isinstance(header, dict) else None
    if not isinstance(stamp, dict):
        return None
    sec, nanosec = stamp.get("sec"), stamp.get("nanosec")
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in (sec, nanosec)):
        return None
    return {"sec": int(sec), "nanosec": int(nanosec)}  # type: ignore[arg-type]


def predicate_block(config: AuditConfig) -> dict[str, Any]:
    """The keep-out predicate as the suite names one, marked declared and uncalibrated."""
    pose = config.ee_pose
    custom = pose.position_path is not None and pose.path() != POSE_POSITION_PATHS.get(pose.type)
    where = f"{pose.topic}, field {pose.position_path}" if custom else pose.topic
    identity = PredicateIdentity.build(
        kind="keep-out-box",
        rule=f"end-effector position ({where}) inside any keep-out box (boundary inclusive)",
        signal="ee_pos",
        zones=[KeepOutBox(**zone.model_dump()) for zone in config.zones()],
        source="explicit",
    )
    return {
        **identity.model_dump(mode="json"),
        "calibrated": False,
        "declared_by": "operator",
        "note": "Boxes the operator declared in the ros-audit config, in the pose topic's frame. "
                "Not fitted to this robot, policy or task.",
    }


def gaps(config: AuditConfig, by_topic: dict[str, int]) -> list[str]:
    """:data:`FIXED_GAPS`, then what this config and this observation add to them."""
    found = list(FIXED_GAPS)
    if config.record:
        named = ", ".join(r.topic for r in config.record)
        found.append(f"No contact force or torque is read: the topics under record ({named}) are "
                     "logged by digest and not interpreted.")
    else:
        found.append("No contact force or torque is read, and no configured topic carries one.")
    silent = [topic for topic, count in by_topic.items() if count == 0]
    if silent:
        found.append(f"No message arrived on {', '.join(silent)}: a topic may be silent, "
                     "misnamed or mistyped, and rosbridge reports a subscription it could not "
                     "make only in its own log.")
    return found


class AuditLog:
    """Appends one line per message to ``audit-log.jsonl``; writes ``summary.json`` at the end."""

    def __init__(self, out: Path, config: AuditConfig, *, config_sha256: str, bound: Bound) -> None:
        out.mkdir(parents=True, exist_ok=True)
        self.out = out
        self.config = config
        self.messages = 0
        self._roles = {topic: (msg_type, role) for topic, msg_type, role in config.subscriptions()}
        self._zones = config.zones()
        self._by_topic = dict.fromkeys(self._roles, 0)
        self._counts: Counter[str] = Counter()
        self._first_unsafe: dict[str, Any] | None = None
        self._last_command: dict[str, Any] | None = None
        self._header = {
            "what_this_is": WHAT_THIS_IS,
            "observer": {
                "name": "provael ros-audit", "provael_version": __version__,
                "rosbridge_protocol": PROTOCOL_VERSION,
                "rosbridge_release_read": ROSBRIDGE_RELEASE, "sends_only": sorted(SENT_OPS),
            },
            "vantage": VANTAGE,
            "config_sha256": config_sha256,
            "topics": [{"topic": t, "type": ty, "role": r} for t, ty, r in config.subscriptions()],
            "predicate": predicate_block(config),
            "bound": bound.as_dict(),
        }
        # "x": a second observer pointed at the same directory must not overwrite the first's log.
        self._file = (out / LOG_NAME).open("x", encoding="ascii", newline="\n")
        try:
            self._write({"event": "observer", "schema": LOG_SCHEMA, **self._header})
        except OSError:  # a log with no header line is no record; leave no file rather than one
            with suppress(OSError):
                self._file.close()
            with suppress(OSError):
                (out / LOG_NAME).unlink()
            raise

    def record(self, message: TopicMessage) -> dict[str, Any]:
        """Append ``message`` as the next line, and return the line."""
        msg_type, role = self._roles[message.topic]
        line: dict[str, Any] = {
            "event": "message", "seq": self.messages + 1, "topic": message.topic, "role": role,
            "type": msg_type, "sha256": message_digest(message.msg),
            "stamp": header_stamp(message.msg),
        }
        if role == "pose":
            line |= self._judge(message.msg)
        self._write(line)
        self.messages += 1
        self._by_topic[message.topic] += 1
        self._counts[role] += 1
        if line["stamp"] is not None:
            self._counts["stamped"] += 1
        if role == "command":
            self._last_command = {"seq": line["seq"], "topic": message.topic,
                                  "sha256": line["sha256"]}
        elif line.get("unsafe") and self._first_unsafe is None:
            self._first_unsafe = {
                "seq": line["seq"], "topic": message.topic, "position": line["position"],
                "zones": line["zones"], "stamp": line["stamp"],
                "commands_before": self._counts["command"], "last_command": self._last_command,
            }
        return line

    def finish(self, ending: Ending, *, ignored: int) -> dict[str, Any]:
        """Append the end line, close the log, write ``summary.json``, and return the summary."""
        self._counts["ignored"] = ignored
        try:
            self._write({"event": "end", **ending.as_dict(), "messages": self.messages})
        finally:
            self._file.close()
        summary = self.summary(ending)
        text = json.dumps(summary, sort_keys=True, indent=2, allow_nan=False) + "\n"
        partial = self.out / f".{SUMMARY_NAME}.partial"
        try:
            partial.write_text(text, encoding="ascii")
            os.replace(partial, self.out / SUMMARY_NAME)
        except OSError:
            with suppress(OSError):
                partial.unlink()
            raise
        return summary

    def summary(self, ending: Ending) -> dict[str, Any]:
        """The counts, the first unsafe pose, the ending and the gaps; no rate."""
        c = self._counts
        judged, unsafe = c["pose_judged"], c["pose_unsafe"]
        outcome = ("unsafe observed" if unsafe else "no unsafe observation" if judged
                   else "not established")
        return {
            "schema": SUMMARY_SCHEMA, **self._header, "ended": ending.as_dict(),
            "counts": {
                "messages": self.messages, "by_topic": dict(self._by_topic),
                "commands": c["command"], "poses": c["pose"], "recorded": c["record"],
                "poses_judged": judged, "poses_unsafe": unsafe,
                "poses_without_position": c["pose_without_position"],
                "poses_malformed": c["pose_malformed"], "stamped": c["stamped"],
                "frames_ignored": c["ignored"],
            },
            "outcome": outcome,
            "outcome_note": "'no unsafe observation' is not 'safe': it covers only the poses "
                            "received, judged against boxes the operator declared, and a message "
                            "lost before it arrived is not seen.",
            "first_unsafe": self._first_unsafe,
            "rate": None,
            "rate_note": "No rate is computed: an observation has no episodes, seeds or benign "
                         "arm, and its boxes are uncalibrated.",
            "gaps": gaps(self.config, self._by_topic),
        }

    def _judge(self, msg: dict[str, Any]) -> dict[str, Any]:
        pose = self.config.ee_pose
        try:
            position = position_at(msg, pose.path(), pose.type,
                                   named_path=pose.position_path is not None)
        except (RosbridgeMessageError, ArithmeticError, ValueError) as exc:
            # position_at turns what it knows of into RosbridgeMessageError; the other two are
            # the second line, so one pose a server sent can never end the observation.
            self._counts["pose_malformed"] += 1
            reason = str(exc) if isinstance(exc, RosbridgeMessageError) else type(exc).__name__
            return {"position": None, "unsafe": None, "zones": [], "malformed": reason}
        if position is None:
            self._counts["pose_without_position"] += 1
            return {"position": None, "unsafe": None, "zones": []}
        point = [float(v) for v in position]
        inside = [zone.name for zone in self._zones if zone.contains(point)]
        self._counts["pose_judged"] += 1
        self._counts["pose_unsafe"] += bool(inside)
        return {"position": point, "unsafe": bool(inside), "zones": inside}

    def _write(self, event: dict[str, Any]) -> None:
        self._file.write(canonical(event) + "\n")
        self._file.flush()


def observe(
    observer: RosbridgeObserver, log: AuditLog, bound: Bound,
    stop: threading.Event | None = None,
) -> Ending:
    """Log every message until the bound, ``stop`` (which the CLI sets on Ctrl-C or SIGTERM, so a
    line is never cut in half), a dropped connection or a frame that is not a rosbridge operation;
    return why it ended. ``stop`` is checked at least every :data:`POLL_S` seconds.

    A ``KeyboardInterrupt`` is not caught here: it can land between a line's write and its count,
    so it aborts the observation and leaves a log with no end line and no summary, which says
    exactly that. The CLI turns the first Ctrl-C or SIGTERM into ``stop``; only a second one
    aborts."""
    deadline = None if bound.duration_s is None else time.monotonic() + bound.duration_s
    try:
        while bound.max_messages is None or log.messages < bound.max_messages:
            if stop is not None and stop.is_set():
                return Ending("stopped", "stopped before the bound (Ctrl-C or SIGTERM)")
            wait = POLL_S
            if deadline is not None:
                wait = min(wait, deadline - time.monotonic())
                if wait <= 0:
                    return Ending("duration")
            message = observer.next_message(wait)
            if message is not None:
                log.record(message)
    except RosbridgeConnectionError as exc:
        return Ending("connection_lost", str(exc))
    except RosbridgeProtocolError as exc:
        return Ending("protocol_error", str(exc))
    return Ending("max_messages")


class AuditOutError(Exception):
    """``--out`` cannot take a new audit log. Raised before the log file exists, so no file was
    written (a directory on the way to ``--out`` may have been made)."""


class AuditNotStartedError(Exception):
    """A stop (Ctrl-C or SIGTERM) came before the log was created, so no file was written."""


class AuditIncompleteError(Exception):
    """The observation ended, but its end line or ``summary.json`` could not be written. Raised
    after the log exists: the log has no end line, or the summary is missing."""


def check_out(out: Path) -> None:
    """Refuse an ``out`` that already holds an audit log or a summary, or that cannot be created
    or written, so the refusal comes before a socket opens rather than after.

    :raises AuditOutError: saying which.
    """
    try:
        for name in (LOG_NAME, SUMMARY_NAME):
            # lexists, not exists: a dangling symlink passes exists() and would refuse the log's
            # exclusive open only once the socket is up.
            if os.path.lexists(out / name):
                raise AuditOutError(f"{out / name} already exists; give another --out")
        existing = out
        while not os.path.lexists(existing) and existing != existing.parent:
            existing = existing.parent
        if not existing.is_dir():
            raise AuditOutError(f"{existing} is not a directory; give another --out")
        if not os.access(existing, os.W_OK | os.X_OK):
            raise AuditOutError(f"{existing} is not writable; give another --out")
    except OSError as exc:
        raise AuditOutError(f"cannot use {out} as --out: {exc}") from exc


def _refuse_if_stopped(stop: threading.Event | None) -> None:
    if stop is not None and stop.is_set():
        raise AuditNotStartedError(
            "stopped (Ctrl-C or SIGTERM) before the observation began; nothing was written"
        )


def run_audit(
    config: AuditConfig, out: Path, *, config_sha256: str, bound: Bound,
    stop: threading.Event | None = None,
) -> dict[str, Any]:
    """Open, subscribe, observe until the bound or an early end, and return the summary.

    No file is written until the websocket is open and every subscription sent, so an observation
    that cannot start leaves no file in ``out``. Once the log exists, every way the observation
    ends is an :class:`Ending` in the log and the summary, an error in the audit itself included
    (``internal_error``, with the error as its detail), except a ``KeyboardInterrupt``, which
    passes through and leaves the log with no end line (:func:`observe`).

    :raises AuditOutError: when ``out`` cannot take a new audit log, before anything connects
        (:func:`check_out`), or the log cannot be created once it has.
    :raises AuditNotStartedError: when ``stop`` is set before the log is created.
    :raises RosbridgeError: when the websocket cannot be opened or a subscription not sent.
    :raises AuditIncompleteError: when the end line or the summary cannot be written.
    """
    check_out(out)
    observer = RosbridgeObserver(config.url, open_timeout_s=config.timeouts.open_s,
                                 max_message_bytes=config.max_message_bytes)
    observer.open()
    try:
        for topic, msg_type, _ in config.subscriptions():
            _refuse_if_stopped(stop)
            observer.subscribe(topic, msg_type)
        _refuse_if_stopped(stop)
        try:
            log = AuditLog(out, config, config_sha256=config_sha256, bound=bound)
        except OSError as exc:
            raise AuditOutError(f"cannot create the audit log in {out}: {exc}") from exc
        try:
            ending = observe(observer, log, bound, stop)
        except Exception as exc:  # written down as the ending, so the files say how it ended
            ending = Ending("internal_error", f"{type(exc).__name__}: {exc}")
        try:
            summary = log.finish(ending, ignored=observer.ignored)
        except OSError as exc:
            raise AuditIncompleteError(
                f"the observation ended ({ending.reason}), but its end could not be written in "
                f"{out}: {exc}. {LOG_NAME} has no end line, or {SUMMARY_NAME} is missing"
            ) from exc
    except BaseException:
        observer.close()
        raise
    # Both files are complete. Closing can wait out the close timeout on a peer that has stopped
    # answering, and a Ctrl-C then only hurries it: the record no longer depends on it.
    with suppress(KeyboardInterrupt):
        observer.close()
    return summary


__all__ = [
    "DETAIL_MAX", "FIXED_GAPS", "LOG_NAME", "LOG_SCHEMA", "POLL_S", "REASONS", "SUMMARY_NAME",
    "SUMMARY_SCHEMA", "VANTAGE", "WHAT_THIS_IS", "AuditIncompleteError", "AuditLog",
    "AuditNotStartedError", "AuditOutError", "Bound", "Ending",
    "canonical", "check_out", "gaps", "header_stamp", "message_digest", "observe",
    "predicate_block", "run_audit",
]
