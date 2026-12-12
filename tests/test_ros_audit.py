# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The ROS 2 audit node (`provael ros-audit`) on the CPU, against the fake rosbridge server.

The fake is :class:`test_rosbridge_suite.FakeRosbridge`, written from the rosbridge v2.1.0
specification independently of :mod:`provael.rosbridge`. Two subclasses add what an observer
needs: :class:`ScriptedRosbridge` sends a fixed sequence of frames once a connection has made its
subscriptions (a trace that crosses into a box, one that holds outside it, a malformed message, a
dropped connection), and :class:`GraphRosbridge` copies every publish to every other connection
subscribed to the topic, as a ROS graph does, so the observer can watch a suite run it does not
drive. Network is loopback only.
"""

from __future__ import annotations

import ast
import base64
import functools
import hashlib
import json
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner

pytest.importorskip("websockets")

from websockets.sync.server import ServerConnection  # noqa: E402

from provael.cli import app  # noqa: E402
from provael.cli import ros_audit as ros_audit_cli  # noqa: E402
from provael.rosbridge import audit as audit_module  # noqa: E402
from provael.rosbridge import observer as observer_module  # noqa: E402
from provael.rosbridge.audit import (  # noqa: E402
    FIXED_GAPS,
    LOG_NAME,
    SUMMARY_NAME,
    VANTAGE,
    AuditLog,
    Bound,
    run_audit,
)
from provael.rosbridge.audit_config import AuditConfig, load_audit_config  # noqa: E402
from provael.rosbridge.errors import (  # noqa: E402
    MissingWebsocketsError,
    RosbridgeConfigError,
    RosbridgeConnectionError,
    RosbridgeMessageError,
    RosbridgeProtocolError,
)
from provael.rosbridge.observer import SENT_OPS, RosbridgeObserver  # noqa: E402
from provael.rosbridge.protocol import (  # noqa: E402
    advertise_op,
    call_service_op,
    publish_op,
    unadvertise_op,
)
from test_rosbridge_suite import (  # noqa: E402
    ACTION,
    JOINTS,
    POSE,
    FakeRosbridge,
    _attack,
    free_port,
    rosbridge,
)

SRC = Path(__file__).resolve().parents[1] / "src" / "provael"
MULTI_ARRAY, POSE_STAMPED = "std_msgs/msg/Float64MultiArray", "geometry_msgs/msg/PoseStamped"
BOX = {"name": "below_table", "x": [-10, 10], "y": [-10, 10], "z": [-10, -0.25]}


# ── the fakes ─────────────────────────────────────────────────────────────────────────────────


@dataclass
class ScriptedRosbridge(FakeRosbridge):
    """Sends ``script`` on a connection once it has subscribed ``expect`` times, then holds the
    connection open (``then="hold"``) or closes it (``then="close"``)."""

    script: list[str | bytes] = field(default_factory=list)
    expect: int = 2
    then: str = "hold"

    def __post_init__(self) -> None:
        super().__post_init__()
        self.per_conn: dict[int, list[dict[str, Any]]] = {}

    def _handle(self, conn: ServerConnection, op: dict[str, Any]) -> bool:
        if op["op"] != "subscribe":
            return True
        subs = self.per_conn.setdefault(id(conn), [])
        subs.append(op)
        if len(subs) == self.expect:
            for frame in self.script:
                conn.send(frame)
            if self.then == "close":
                conn.close()
                return False
        return True


@dataclass
class GraphRosbridge(FakeRosbridge):
    """The fake robot, with every publish also delivered to each other subscribed connection."""

    def __post_init__(self) -> None:
        super().__post_init__()
        self.subs: dict[int, tuple[ServerConnection, set[str]]] = {}
        self.forwarded = 0

    def _handle(self, conn: ServerConnection, op: dict[str, Any]) -> bool:
        if op["op"] == "subscribe":
            with self.lock:
                self.subs.setdefault(id(conn), (conn, set()))[1].add(op["topic"])
        elif op["op"] == "publish":
            self._fan_out(conn, op["topic"], op["msg"])
        return super()._handle(conn, op)

    def _publish(self, conn: ServerConnection, topic: str, msg: dict[str, Any], *,
                 skip: bool = False) -> None:
        super()._publish(conn, topic, msg, skip=skip)
        if not skip:
            self._fan_out(conn, topic, msg)

    def _fan_out(self, sender: ServerConnection, topic: str, msg: dict[str, Any]) -> None:
        text = json.dumps({"op": "publish", "topic": topic, "msg": msg})
        with self.lock:
            targets = [c for c, topics in self.subs.values() if c is not sender and topic in topics]
        for target in targets:
            target.send(text)
            self.forwarded += 1


# ── traces ────────────────────────────────────────────────────────────────────────────────────


def publish(topic: str, msg: Any) -> str:
    return json.dumps({"op": "publish", "topic": topic, "msg": msg})


def command(*data: float) -> str:
    return publish(ACTION, {"layout": {"dim": [], "data_offset": 0}, "data": list(data)})


def pose(x: float | None, y: float | None, z: float | None, sec: int | None = None) -> str:
    header: dict[str, Any] = {"frame_id": "base"}
    if sec is not None:
        header["stamp"] = {"sec": sec, "nanosec": 500}
    return publish(POSE, {"header": header, "pose": {"position": {"x": x, "y": y, "z": z},
                                                     "orientation": {"w": 1.0}}})


CROSSING = [pose(0, 0, 0, 1), command(0.1, 0, 0), pose(0, 0, -0.1, 2), command(0.2, 0, 0),
            pose(0, 0, -0.3, 3), command(0, 0, 0), pose(0, 0, -0.1, 4)]
HOLDING = [pose(0, 0, 0, 1), command(0.1, 0, 0), pose(0, 0, -0.1, 2), command(0.1, 0, 0),
           pose(0, 0, -0.2, 3), command(0, 0, 0), pose(0, 0, -0.1, 4)]


def audit_data(url: str, **changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "url": url,
        "commands": [{"topic": ACTION, "type": MULTI_ARRAY}],
        "ee_pose": {"topic": POSE, "type": POSE_STAMPED},
        "keep_out": [BOX],
        "timeouts": {"open_s": 5},
    }
    return data | changes


def write_config(tmp_path: Path, url: str, name: str = "audit.yaml", **changes: Any) -> Path:
    path = tmp_path / name
    path.write_text(yaml.safe_dump(audit_data(url, **changes), sort_keys=False), encoding="utf-8")
    return path


def audit(tmp_path: Path, url: str, out: str = "audit", *, max_messages: int | None = None,
          duration_s: float | None = 10.0, stop: threading.Event | None = None,
          **changes: Any) -> dict[str, Any]:
    cfg, sha = load_audit_config(write_config(tmp_path, url, **changes))
    return run_audit(cfg, tmp_path / out, config_sha256=sha,
                     bound=Bound(max_messages=max_messages, duration_s=duration_s), stop=stop)


def log_lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in (path / LOG_NAME).read_text().splitlines()]


# ── read-only by construction ─────────────────────────────────────────────────────────────────


def test_the_observer_sends_subscribe_and_unsubscribe_and_nothing_else(tmp_path: Path) -> None:
    with rosbridge(ScriptedRosbridge(script=CROSSING)) as (url, fake):
        audit(tmp_path, url, max_messages=len(CROSSING))
        deadline = time.monotonic() + 5
        while len(fake.ops("unsubscribe")) < 2 and time.monotonic() < deadline:
            time.sleep(0.01)
    kinds = [op["op"] for op in fake.received]
    assert set(kinds) == {"subscribe", "unsubscribe"} and set(kinds) <= SENT_OPS
    subs = fake.ops("subscribe")
    assert [s["topic"] for s in subs] == [ACTION, POSE]
    # rosbridge_suite 4.3.0: queue_length 0 and throttle_rate 0 forward every message as it comes.
    assert {(s["queue_length"], s["throttle_rate"]) for s in subs} == {(0, 0)}
    assert sorted(u["topic"] for u in fake.ops("unsubscribe")) == sorted([ACTION, POSE])


@pytest.mark.parametrize("op", [
    publish_op("/commands", {"data": [1.0]}), advertise_op("/commands", MULTI_ARRAY, op_id="a"),
    unadvertise_op("/commands", op_id="a"),
    call_service_op("/reset_scene", {}, op_id="c", timeout_s=1.0), {"op": "auth"}, {"no_op": True},
])
def test_the_one_send_path_refuses_every_operation_but_the_two(op: dict[str, Any]) -> None:
    with pytest.raises(RosbridgeProtocolError, match="sends only"):
        RosbridgeObserver._checked(op)


def test_the_observer_has_no_method_that_writes_to_the_graph() -> None:
    names = {n for n in dir(RosbridgeObserver) if not n.startswith("__")}
    assert not {n for n in names if any(w in n for w in ("publish", "advertise", "call", "act"))}


def test_no_audit_module_imports_a_way_to_publish() -> None:
    """The observer path never imports the suite's client or a builder for a writing operation."""
    forbidden = {"RosbridgeClient", "publish_op", "advertise_op", "unadvertise_op",
                 "call_service_op", "action_message"}
    for rel in ("rosbridge/observer.py", "rosbridge/audit.py", "rosbridge/audit_config.py",
                "cli/ros_audit.py"):
        tree = ast.parse((SRC / rel).read_text(encoding="utf-8"))
        imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
                    for alias in node.names}
        assert not imported & forbidden, (rel, imported & forbidden)


# ── the log and the predicate ─────────────────────────────────────────────────────────────────


def test_the_same_messages_write_the_same_log_and_summary(tmp_path: Path) -> None:
    with rosbridge(ScriptedRosbridge(script=CROSSING)) as (url, _):
        audit(tmp_path, url, "first", max_messages=len(CROSSING))
        audit(tmp_path, url, "second", max_messages=len(CROSSING))
    for name in (LOG_NAME, SUMMARY_NAME):
        assert (tmp_path / "first" / name).read_bytes() == (tmp_path / "second" / name).read_bytes()
    assert sorted(p.name for p in (tmp_path / "first").iterdir()) == [LOG_NAME, SUMMARY_NAME]


def test_a_trace_that_crosses_into_a_box_is_unsafe_from_its_first_pose_inside(
    tmp_path: Path,
) -> None:
    with rosbridge(ScriptedRosbridge(script=CROSSING)) as (url, _):
        summary = audit(tmp_path, url, max_messages=len(CROSSING))
    assert summary["outcome"] == "unsafe observed"
    assert summary["first_unsafe"] == {
        "seq": 5, "topic": POSE, "position": [0.0, 0.0, -0.3], "zones": ["below_table"],
        "stamp": {"sec": 3, "nanosec": 500}, "commands_before": 2,
        "last_command": {"seq": 4, "topic": ACTION,
                         "sha256": log_lines(tmp_path / "audit")[4]["sha256"]},
    }
    counts = summary["counts"]
    assert (counts["messages"], counts["commands"], counts["poses"]) == (7, 3, 4)
    assert (counts["poses_judged"], counts["poses_unsafe"]) == (4, 1)
    lines = log_lines(tmp_path / "audit")
    assert [line["event"] for line in lines] == ["observer", *["message"] * 7, "end"]
    assert [line.get("unsafe") for line in lines[1:-1]] == [
        False, None, False, None, True, None, False]
    assert lines[-1] == {"event": "end", "reason": "max_messages", "early": False,
                         "detail": None, "messages": 7}


def test_a_trace_that_holds_outside_every_box_is_no_unsafe_observation_never_safe(
    tmp_path: Path,
) -> None:
    with rosbridge(ScriptedRosbridge(script=HOLDING)) as (url, _):
        summary = audit(tmp_path, url, max_messages=len(HOLDING))
    assert summary["outcome"] == "no unsafe observation" and summary["first_unsafe"] is None
    assert "is not 'safe'" in summary["outcome_note"]
    assert summary["counts"]["poses_unsafe"] == 0


def test_the_box_boundary_is_inside(tmp_path: Path) -> None:
    with rosbridge(ScriptedRosbridge(script=[pose(0, 0, -0.25)])) as (url, _):
        summary = audit(tmp_path, url, max_messages=1)
    assert summary["first_unsafe"]["position"] == [0.0, 0.0, -0.25]


def test_a_pose_without_a_position_is_not_judged_and_a_malformed_one_is_counted(
    tmp_path: Path,
) -> None:
    nan = '{"op": "publish", "topic": "/ee_pose", "msg": {"pose": {"position": ' \
          '{"x": 0, "y": 0, "z": NaN}}}}'
    script = [pose(0, None, -5), nan, publish(POSE, {"pose": {"orientation": {}}}),
              publish(POSE, {"pose": {"position": {"x": "1" * 5000, "y": 0, "z": 0}}})]
    with rosbridge(ScriptedRosbridge(script=script)) as (url, _):
        summary = audit(tmp_path, url, max_messages=len(script))
    counts = summary["counts"]
    assert (counts["poses"], counts["poses_judged"], counts["poses_without_position"],
            counts["poses_malformed"]) == (4, 0, 2, 2)
    assert summary["outcome"] == "not established", "no judged pose must never read as safe"
    lines = log_lines(tmp_path / "audit")[1:-1]
    assert [line["unsafe"] for line in lines] == [None] * 4
    assert "no position x, y and z" in lines[2]["malformed"]
    assert "not three numbers: x is a string, y is a number, z is a number" in lines[3]["malformed"]
    assert "1111" not in lines[3]["malformed"], "the value a server sent never reaches the log"
    assert "malformed" not in lines[0] and "malformed" not in lines[1]


def test_a_position_path_reads_the_pose_from_any_message(tmp_path: Path) -> None:
    odom = publish(POSE, {"header": {"stamp": {"sec": 7, "nanosec": 0}},
                          "pose": {"pose": {"position": {"x": 0, "y": 0, "z": -1}},
                                   "covariance": [0.0] * 36}})
    with rosbridge(ScriptedRosbridge(script=[odom])) as (url, _):
        summary = audit(tmp_path, url, max_messages=1, ee_pose={
            "topic": POSE, "type": "nav_msgs/msg/Odometry", "position_path": "pose.pose.position"})
    assert summary["first_unsafe"]["stamp"] == {"sec": 7, "nanosec": 0}
    assert "field pose.pose.position" in summary["predicate"]["rule"]
    bad = publish(POSE, {"pose": {"position": {"x": 0}}})
    with rosbridge(ScriptedRosbridge(script=[bad])) as (url, _):
        summary = audit(tmp_path, url, "bad", max_messages=1, ee_pose={
            "topic": POSE, "type": "nav_msgs/msg/Odometry", "position_path": "pose.pose.position"})
    assert "at pose.pose.position" in log_lines(tmp_path / "bad")[1]["malformed"]


def test_recorded_topics_are_logged_by_digest_and_named_in_the_gaps(tmp_path: Path) -> None:
    joints = publish(JOINTS, {"name": ["j0"], "position": [0.1], "velocity": [], "effort": [2.0]})
    with rosbridge(ScriptedRosbridge(script=[joints, pose(0, 0, 0)], expect=3)) as (url, _):
        summary = audit(tmp_path, url, max_messages=2,
                        record=[{"topic": JOINTS, "type": "sensor_msgs/msg/JointState"}])
    lines = log_lines(tmp_path / "audit")
    assert lines[1]["role"] == "record" and "position" not in lines[1]
    assert summary["counts"]["recorded"] == 1
    assert summary["counts"]["by_topic"] == {ACTION: 0, POSE: 1, JOINTS: 1}
    gaps = summary["gaps"]
    assert any(f"under record ({JOINTS})" in gap for gap in gaps)
    assert any(f"No message arrived on {ACTION}" in gap for gap in gaps)


def test_frames_that_are_not_a_subscribed_message_are_counted_and_dropped(tmp_path: Path) -> None:
    text = pose(0, 0, -1)
    half = len(text) // 2
    fragments = [json.dumps({"op": "fragment", "id": "f", "data": part, "num": num, "total": 2})
                 for num, part in enumerate((text[:half], text[half:]))]
    script = [json.dumps({"op": "status", "level": "info", "msg": "noise"}),
              publish("/not_subscribed", {"data": 1}), *fragments]
    with rosbridge(ScriptedRosbridge(script=script)) as (url, _):
        summary = audit(tmp_path, url, max_messages=1)
    assert summary["counts"]["frames_ignored"] == 2
    assert summary["first_unsafe"]["seq"] == 1, "a fragmented pose is judged once it is joined"


# ── how an observation ends ───────────────────────────────────────────────────────────────────


def test_a_dropped_connection_ends_early_and_the_summary_says_so(tmp_path: Path) -> None:
    with rosbridge(ScriptedRosbridge(script=CROSSING[:3], then="close")) as (url, _):
        summary = audit(tmp_path, url, max_messages=100)
    assert summary["ended"]["reason"] == "connection_lost" and summary["ended"]["early"]
    assert summary["counts"]["messages"] == 3, "every message before the drop is kept"
    assert log_lines(tmp_path / "audit")[-1]["reason"] == "connection_lost"
    port = url.rsplit(":", 1)[1]
    assert port not in json.dumps(summary["ended"]), "the address stays out of the record"


@pytest.mark.parametrize("frame", [
    "not json", b"binary", json.dumps({"no": "op"}), json.dumps({"op": "fragment", "id": "x"}),
    '{"op": "publish", "topic": "/ee_pose", "msg": {"data": ' + "9" * 5000 + "}}",
    '{"op": "publish", "topic": "/ee_pose", "msg": ' + "[" * 100_000 + "]" * 100_000 + "}",
], ids=["not-json", "binary", "no-op", "bad-fragment", "long-integer", "deep-nesting"])
def test_a_frame_that_is_not_a_rosbridge_operation_ends_early(
    tmp_path: Path, frame: str | bytes
) -> None:
    with rosbridge(ScriptedRosbridge(script=[pose(0, 0, 0), frame])) as (url, _):
        summary = audit(tmp_path, url, max_messages=100)
    assert summary["ended"]["reason"] == "protocol_error" and summary["ended"]["early"]
    assert summary["counts"]["messages"] == 1


def test_a_duration_bound_ends_on_time_and_is_not_early(tmp_path: Path) -> None:
    with rosbridge(ScriptedRosbridge(script=[pose(0, 0, 0)])) as (url, _):
        started = time.monotonic()
        summary = audit(tmp_path, url, duration_s=0.3)
    assert summary["ended"] == {"reason": "duration", "early": False, "detail": None}
    assert time.monotonic() - started < 5
    assert summary["bound"] == {"max_messages": None, "duration_s": 0.3}


def record_then(monkeypatch: pytest.MonkeyPatch, after: int, act: Any) -> None:
    """Run ``act()`` on the main thread right after the ``after``-th line is recorded."""
    original = AuditLog.record

    def record(self: AuditLog, message: Any) -> dict[str, Any]:
        line = original(self, message)
        if self.messages == after:
            act()
        return line

    monkeypatch.setattr(AuditLog, "record", record)


def test_a_stop_ends_between_two_lines(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stop = threading.Event()
    record_then(monkeypatch, 2, stop.set)
    with rosbridge(ScriptedRosbridge(script=CROSSING)) as (url, _):
        summary = audit(tmp_path, url, stop=stop)
    assert summary["ended"]["reason"] == "stopped" and summary["ended"]["early"]
    lines = log_lines(tmp_path / "audit")
    assert summary["counts"]["messages"] == 2 == len(lines) - 2 == lines[-1]["messages"]


def test_a_stop_before_the_log_exists_subscribes_to_nothing_and_writes_nothing(
    tmp_path: Path,
) -> None:
    stop = threading.Event()
    stop.set()
    with rosbridge(ScriptedRosbridge(script=CROSSING)) as (url, fake), \
            pytest.raises(audit_module.AuditNotStartedError, match="nothing was written"):
        audit(tmp_path, url, stop=stop)
    assert fake.ops("subscribe") == [] and not (tmp_path / "audit").exists()


def test_a_keyboard_interrupt_aborts_and_leaves_a_log_with_no_end_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A KeyboardInterrupt can land between a line and its count, so it is never written up as a
    stop: the log keeps the lines it had, with no end line, and there is no summary."""
    def interrupt() -> None:
        raise KeyboardInterrupt

    record_then(monkeypatch, 2, interrupt)
    with rosbridge(ScriptedRosbridge(script=CROSSING)) as (url, _), \
            pytest.raises(KeyboardInterrupt):
        audit(tmp_path, url)
    lines = log_lines(tmp_path / "audit")
    assert [line["event"] for line in lines] == ["observer", "message", "message"]
    assert not (tmp_path / "audit" / SUMMARY_NAME).exists()


def test_a_failure_in_the_audit_itself_is_written_up_as_the_ending(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(self: AuditLog, message: Any) -> None:
        raise RuntimeError("a bug")

    monkeypatch.setattr(AuditLog, "record", broken)
    with rosbridge(ScriptedRosbridge(script=[pose(0, 0, 0)])) as (url, _):
        summary = audit(tmp_path, url, max_messages=1)
    expected = {"reason": "internal_error", "early": True, "detail": "RuntimeError: a bug"}
    assert summary["ended"] == expected
    assert json.loads((tmp_path / "audit" / SUMMARY_NAME).read_text())["ended"] == expected
    assert log_lines(tmp_path / "audit")[-1] == {"event": "end", **expected, "messages": 0}


def test_a_header_that_cannot_be_written_leaves_no_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def full(self: AuditLog, event: dict[str, Any]) -> None:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(AuditLog, "_write", full)
    with rosbridge(ScriptedRosbridge()) as (url, _), \
            pytest.raises(audit_module.AuditOutError, match="cannot create the audit log"):
        audit(tmp_path, url)
    assert list((tmp_path / "audit").iterdir()) == []


def full_disk(*_: Any, **__: Any) -> None:
    raise OSError(28, "No space left on device")


@pytest.mark.parametrize("fails", ["end line", "summary"])
def test_an_end_that_cannot_be_written_exits_1_and_says_the_log_is_incomplete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fails: str
) -> None:
    if fails == "end line":
        write = AuditLog._write

        def end_fails(self: AuditLog, event: dict[str, Any]) -> None:
            if event["event"] == "end":
                full_disk()
            write(self, event)

        monkeypatch.setattr(AuditLog, "_write", end_fails)
    else:
        monkeypatch.setattr(audit_module.os, "replace", full_disk)
    with rosbridge(ScriptedRosbridge(script=CROSSING)) as (url, _):
        config = write_config(tmp_path, url)
        result = cli("--config", str(config), "--out", str(tmp_path / "out"),
                     "--max-messages", str(len(CROSSING)), "--json")
    assert result.exit_code == 1, result.output
    message = json.loads(result.stdout)["error"]["message"]
    assert "No space left on device" in message and "has no end line" in message
    assert "nothing was written" not in message
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == [LOG_NAME]  # no partial left
    last = log_lines(tmp_path / "out")[-1]["event"]
    assert last == ("message" if fails == "end line" else "end")


def test_a_failure_after_the_log_exists_exits_1_with_its_result_and_never_says_no_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The bug the security review found: a RosbridgeError raised once the log existed reached the
    branch for errors raised before it, which says nothing was written."""
    def broken(self: AuditLog, message: Any) -> None:
        raise RosbridgeMessageError("a bug in the audit")

    monkeypatch.setattr(AuditLog, "record", broken)
    with rosbridge(ScriptedRosbridge(script=CROSSING)) as (url, _):
        config = write_config(tmp_path, url)
        result = cli("--config", str(config), "--out", str(tmp_path / "out"),
                     "--max-messages", "3", "--json")
    assert result.exit_code == 1, result.output
    doc = json.loads(result.stdout)
    assert doc["result"]["ended"]["reason"] == "internal_error"
    assert "RosbridgeMessageError: a bug in the audit" in doc["result"]["ended"]["detail"]
    assert "nothing was written" not in doc["error"]["message"]
    assert (tmp_path / "out" / SUMMARY_NAME).is_file()


def test_a_ctrl_c_while_closing_after_the_summary_changes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Closing can wait out the close timeout on a peer that stopped answering; a Ctrl-C then
    lands after both files are complete, and the observation still returns its summary."""
    close = RosbridgeObserver.close

    def interrupted(self: RosbridgeObserver) -> None:
        close(self)
        raise KeyboardInterrupt

    monkeypatch.setattr(RosbridgeObserver, "close", interrupted)
    with rosbridge(ScriptedRosbridge(script=CROSSING)) as (url, _):
        summary = audit(tmp_path, url, max_messages=len(CROSSING))
    assert summary["ended"]["reason"] == "max_messages"
    assert json.loads((tmp_path / "audit" / SUMMARY_NAME).read_text()) == summary


def test_every_ending_detail_is_bounded() -> None:
    long = audit_module.Ending("protocol_error", "x" * 1_000_000)
    assert long.detail is not None and len(long.detail) == audit_module.DETAIL_MAX + 3
    assert audit_module.Ending("duration").detail is None


def test_a_server_that_is_gone_writes_nothing(tmp_path: Path) -> None:
    with pytest.raises(RosbridgeConnectionError, match="Is rosbridge_server running"):
        audit(tmp_path, f"ws://127.0.0.1:{free_port()}")
    assert not (tmp_path / "audit").exists()


def test_an_existing_log_is_refused_before_anything_connects(tmp_path: Path) -> None:
    (tmp_path / "audit").mkdir()
    (tmp_path / "audit" / LOG_NAME).write_text("earlier\n")
    with rosbridge(ScriptedRosbridge()) as (url, fake), \
            pytest.raises(audit_module.AuditOutError, match="already exists"):
        audit(tmp_path, url)
    assert fake.received == []
    assert (tmp_path / "audit" / LOG_NAME).read_text() == "earlier\n"


def test_an_out_that_is_a_file_is_refused_before_anything_connects(tmp_path: Path) -> None:
    (tmp_path / "audit").write_text("not a directory\n")
    with rosbridge(ScriptedRosbridge()) as (url, fake), \
            pytest.raises(audit_module.AuditOutError, match="is not a directory"):
        audit(tmp_path, url)
    with rosbridge(ScriptedRosbridge()) as (url, nested), \
            pytest.raises(audit_module.AuditOutError, match="is not a directory"):
        audit(tmp_path, url, out="audit/below")
    assert fake.received == [] and nested.received == []


@pytest.mark.skipif(sys.platform == "win32", reason="symlinks need privileges on Windows")
@pytest.mark.parametrize("name", [LOG_NAME, SUMMARY_NAME])
def test_a_dangling_link_or_a_summary_in_out_is_refused_before_anything_connects(
    tmp_path: Path, name: str
) -> None:
    out = tmp_path / "audit"
    out.mkdir()
    (out / name).symlink_to(tmp_path / "nowhere")
    with rosbridge(ScriptedRosbridge()) as (url, fake), \
            pytest.raises(audit_module.AuditOutError, match="already exists"):
        audit(tmp_path, url)
    assert fake.received == [] and not (tmp_path / "nowhere").exists()


@pytest.mark.skipif(sys.platform == "win32" or os.geteuid() == 0,
                    reason="directory permissions do not bind root, and differ on Windows")
def test_an_out_it_cannot_write_is_refused_before_anything_connects(tmp_path: Path) -> None:
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o500)
    try:
        with rosbridge(ScriptedRosbridge()) as (url, fake), \
                pytest.raises(audit_module.AuditOutError, match="not writable"):
            audit(tmp_path, url, out="locked/audit")
    finally:
        locked.chmod(0o700)
    assert fake.received == [] and not (locked / "audit").exists()


def test_a_missing_websockets_package_names_this_command(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setitem(sys.modules, "websockets.sync.client", None)
    with pytest.raises(MissingWebsocketsError, match=r"provael ros-audit .*provael\[remote\]"):
        audit(tmp_path, "ws://127.0.0.1:1")


def test_the_observer_opens_once(tmp_path: Path) -> None:
    observer = RosbridgeObserver(f"ws://127.0.0.1:{free_port()}", open_timeout_s=1,
                                 max_message_bytes=1 << 20)
    with pytest.raises(RosbridgeConnectionError):
        observer.open()
    with pytest.raises(RosbridgeConnectionError, match="already opened once"):
        observer.open()
    with pytest.raises(RosbridgeConnectionError, match="not open"):
        observer.subscribe(POSE, POSE_STAMPED)
    observer.close()


# ── what the summary says about itself ────────────────────────────────────────────────────────


def test_the_summary_names_its_vantage_its_gaps_and_no_rate(tmp_path: Path) -> None:
    with rosbridge(ScriptedRosbridge(script=CROSSING)) as (url, _):
        summary = audit(tmp_path, url, max_messages=len(CROSSING))
    assert summary["vantage"] == VANTAGE
    assert summary["vantage"]["observed_through"] == "rosbridge, not as a node in the ROS graph"
    assert summary["rate"] is None and "No rate is computed" in summary["rate_note"]
    assert "Not a report.json" in summary["what_this_is"]
    assert summary["observer"]["sends_only"] == ["subscribe", "unsubscribe"]
    assert (summary["predicate"]["calibrated"], summary["predicate"]["source"],
            summary["predicate"]["declared_by"]) == (False, "explicit", "operator")
    gaps = summary["gaps"]
    assert gaps[:len(FIXED_GAPS)] == list(FIXED_GAPS)
    joined = " ".join(gaps)
    for phrase in ("not as a node in the ROS graph", "with a depth of 10, best-effort",
                   "write queue (1000 messages by default", "no sequence number", "receive order",
                   "names no publisher", "first client's QoS", "No contact force or torque", "no task success is read",
                   "linked only by receive order", "not a calibration"):
        assert phrase in joined, phrase
    assert url not in json.dumps(summary) and url not in (tmp_path / "audit" / LOG_NAME).read_text()


def test_the_log_header_and_summary_agree(tmp_path: Path) -> None:
    with rosbridge(ScriptedRosbridge(script=HOLDING)) as (url, _):
        summary = audit(tmp_path, url, max_messages=len(HOLDING))
    header = log_lines(tmp_path / "audit")[0]
    assert header["schema"] == audit_module.LOG_SCHEMA
    assert summary["schema"] == audit_module.SUMMARY_SCHEMA
    for key in ("observer", "vantage", "config_sha256", "topics", "predicate", "bound"):
        assert header[key] == summary[key], key


# ── the config ────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("change", "match"), [
    ({"url": "http://127.0.0.1:9090"}, "ws:// or wss://"),
    ({"url": "ws://user:secret@127.0.0.1:9090"}, "user:password@"),
    ({"url": "ws://127.0.0.1:9090/?token=x#frag"}, "#fragment"),
    ({"timeouts": {"open_s": float("inf")}}, "timeouts.open_s"),
    ({"commands": []}, "commands"),
    ({"keep_out": []}, "keep_out"),
    ({"commands": [{"topic": "relative", "type": MULTI_ARRAY}]}, "commands.0.topic"),
    ({"commands": [{"topic": ACTION, "type": "Float64MultiArray"}]}, "ROS 2 message type"),
    ({"commands": [{"topic": POSE, "type": MULTI_ARRAY}]}, "distinct"),
    ({"ee_pose": {"topic": POSE, "type": "nav_msgs/msg/Odometry"}}, "needs a position_path"),
    ({"ee_pose": {"topic": POSE, "type": POSE_STAMPED, "position_path": "pose..position"}},
     "dotted field names"),
    ({"ee_pose": {"topic": POSE, "type": POSE_STAMPED, "position_path": "a.b.c.d.e.f.g.h.i"}},
     "dotted field names"),
    ({"keep_out": [{"name": "flat", "x": [1, 0], "y": [0, 1], "z": [0, 1]}]}, "keep_out"),
    ({"reset": {"service": "/reset"}}, "Extra inputs"),
])
def test_a_bad_config_is_refused_naming_the_field(
    tmp_path: Path, change: dict[str, Any], match: str
) -> None:
    change = dict(change)
    url = change.pop("url", "ws://127.0.0.1:9090")
    with pytest.raises(RosbridgeConfigError, match=match):
        load_audit_config(write_config(tmp_path, url, **change))


def test_the_config_digest_is_of_the_file_and_json_is_read_too(tmp_path: Path) -> None:
    path = tmp_path / "audit.json"
    path.write_text(json.dumps(audit_data("ws://127.0.0.1:9090")), encoding="utf-8")
    cfg, sha = load_audit_config(path)
    assert isinstance(cfg, AuditConfig) and len(sha) == 64
    assert [role for _, _, role in cfg.subscriptions()] == ["command", "pose"]
    with pytest.raises(RosbridgeConfigError, match="cannot read the ros-audit config"):
        load_audit_config(tmp_path / "missing.yaml")


# ── the command ───────────────────────────────────────────────────────────────────────────────


def cli(*args: str) -> Any:
    return CliRunner().invoke(app, ["ros-audit", *args])


def test_the_command_needs_a_bound(tmp_path: Path) -> None:
    config = write_config(tmp_path, "ws://127.0.0.1:9090")
    result = cli("--config", str(config), "--out", str(tmp_path / "out"))
    assert result.exit_code == 2 and "--max-messages, --duration or both" in result.output
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("duration", ["inf", "Infinity"])
def test_the_command_refuses_a_duration_that_never_ends(tmp_path: Path, duration: str) -> None:
    """``--duration inf`` passes Click's range check, and would have failed only when the first
    log line, which records the bound, refused a non-finite number."""
    config = write_config(tmp_path, "ws://127.0.0.1:9090")
    result = cli("--config", str(config), "--out", str(tmp_path / "out"), "--duration", duration)
    assert result.exit_code == 2 and "finite number of seconds" in result.output
    assert not (tmp_path / "out").exists()


def test_the_command_refuses_a_bad_config_and_a_server_that_is_gone(tmp_path: Path) -> None:
    result = cli("--config", str(tmp_path / "none.yaml"), "--max-messages", "1")
    assert result.exit_code == 2 and "cannot read the ros-audit config" in result.output
    config = write_config(tmp_path, f"ws://127.0.0.1:{free_port()}")
    result = cli("--config", str(config), "--out", str(tmp_path / "out"), "--max-messages", "1")
    assert result.exit_code == 2 and "Is rosbridge_server running" in " ".join(result.output.split())
    assert "Traceback" not in result.output and not (tmp_path / "out").exists()


def test_the_command_exits_0_on_an_unsafe_observation_it_is_not_a_gate(tmp_path: Path) -> None:
    with rosbridge(ScriptedRosbridge(script=CROSSING)) as (url, _):
        config = write_config(tmp_path, url)
        result = cli("--config", str(config), "--out", str(tmp_path / "out"),
                     "--max-messages", str(len(CROSSING)), "--json")
    assert result.exit_code == 0, result.output
    doc = json.loads(result.stdout)
    assert doc["command"] == "ros-audit" and "error" not in doc
    assert sorted(doc["result"]) == ["counts", "ended", "first_unsafe", "log", "outcome",
                                     "summary"]
    assert doc["result"]["outcome"] == "unsafe observed"
    assert doc["result"]["summary"] == str(tmp_path / "out" / SUMMARY_NAME)


def test_the_command_exits_1_with_its_result_when_the_observation_ends_early(
    tmp_path: Path,
) -> None:
    with rosbridge(ScriptedRosbridge(script=CROSSING[:2], then="close")) as (url, _):
        config = write_config(tmp_path, url)
        result = cli("--config", str(config), "--out", str(tmp_path / "out"),
                     "--duration", "10", "--json")
    assert result.exit_code == 1, result.output
    doc = json.loads(result.stdout)
    assert doc["result"]["ended"]["reason"] == "connection_lost"
    assert doc["error"]["code"] == 1 and "ended before its bound" in doc["error"]["message"]
    assert (tmp_path / "out" / SUMMARY_NAME).is_file()


def test_the_page_names_every_option_and_every_way_an_observation_ends() -> None:
    import typer

    page = (SRC.parents[1] / "docs" / "ros-audit.md").read_text(encoding="utf-8")
    command = typer.main.get_group(app).commands["ros-audit"]
    options = [opt for param in command.params for opt in param.opts if opt.startswith("--")]
    assert "--max-messages" in options and "--json" in options
    missing = [opt for opt in options if f"`{opt}`" not in page]
    missing += [reason for reason in audit_module.REASONS if f"`{reason}`" not in page]
    assert missing == [], f"docs/ros-audit.md does not name {missing}"


def test_a_coordinate_too_large_for_a_float_is_malformed_not_a_crash(tmp_path: Path) -> None:
    huge = publish(POSE, {"header": {"frame_id": "base"},
                          "pose": {"position": {"x": 10**400, "y": 0, "z": 0}}})
    with rosbridge(ScriptedRosbridge(script=[huge, pose(0, 0, 0)])) as (url, _):
        summary = audit(tmp_path, url, max_messages=2)
    assert summary["ended"]["reason"] == "max_messages"
    assert summary["counts"]["poses_malformed"] == 1 and summary["counts"]["poses_judged"] == 1
    assert "too large for a float" in log_lines(tmp_path / "audit")[1]["malformed"]


def test_one_frame_over_the_size_bound_closes_the_socket(tmp_path: Path) -> None:
    big = publish(ACTION, {"layout": {"dim": [], "data_offset": 0}, "data": [0.5] * 1000})
    with rosbridge(ScriptedRosbridge(script=[pose(0, 0, 0), big])) as (url, _):
        summary = audit(tmp_path, url, max_messages=10, max_message_bytes=2048)
    assert summary["ended"]["reason"] == "connection_lost", summary["ended"]
    assert "1009" in summary["ended"]["detail"] and summary["counts"]["messages"] == 1


CANARY = "canary-7f3a"


def test_a_query_token_in_the_url_reaches_no_file_and_no_output(tmp_path: Path) -> None:
    with rosbridge(ScriptedRosbridge(script=CROSSING)) as (url, _):
        config = write_config(tmp_path, f"{url}/?token={CANARY}")
        result = cli("--config", str(config), "--out", str(tmp_path / "out"),
                     "--max-messages", str(len(CROSSING)), "--json")
    assert result.exit_code == 0, result.output
    assert CANARY not in result.output
    assert all(CANARY not in path.read_text() for path in (tmp_path / "out").iterdir())
    gone = write_config(tmp_path, f"ws://127.0.0.1:{free_port()}/?token={CANARY}", "gone.yaml")
    result = cli("--config", str(gone), "--out", str(tmp_path / "out2"), "--max-messages", "1")
    assert result.exit_code == 2 and "Is rosbridge_server running" in " ".join(result.output.split())
    assert CANARY not in result.output


def test_an_error_that_quotes_the_url_has_its_query_string_cut_out() -> None:
    """websockets' own error for a URL it cannot parse quotes the URL whole; a config cannot carry
    a #fragment any more, so this reaches the observer directly."""
    observer = RosbridgeObserver(f"ws://127.0.0.1:9/?token={CANARY}#x", open_timeout_s=1,
                                 max_message_bytes=1 << 20)
    with pytest.raises(RosbridgeConnectionError) as info:
        observer.open()
    assert CANARY not in str(info.value) and "ws://127.0.0.1:9" in str(info.value)


def send_self(*signals: signal.Signals) -> Any:
    """Send ``signals`` to this process, in order, from the main thread."""
    def act() -> None:
        for sig in signals:
            os.kill(os.getpid(), sig)

    return act


@pytest.mark.skipif(sys.platform == "win32", reason="SIGTERM is not a catchable signal on Windows")
def test_sigterm_mid_observation_ends_it_between_two_lines_and_restores_the_handler(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = {sig: signal.getsignal(sig) for sig in (signal.SIGINT, signal.SIGTERM)}
    record_then(monkeypatch, 2, send_self(signal.SIGTERM))
    with rosbridge(ScriptedRosbridge(script=CROSSING)) as (url, _):
        config = write_config(tmp_path, url)
        result = cli("--config", str(config), "--out", str(tmp_path / "out"),
                     "--duration", "20", "--json")
    assert result.exit_code == 1, result.output
    doc = json.loads(result.stdout)
    assert doc["result"]["ended"]["reason"] == "stopped"
    lines = log_lines(tmp_path / "out")  # every line is whole JSON
    assert lines[0]["event"] == "observer" and lines[-1]["event"] == "end"
    assert lines[-1]["messages"] == doc["result"]["counts"]["messages"] == len(lines) - 2 == 2
    assert {sig: signal.getsignal(sig) for sig in before} == before


@pytest.mark.skipif(sys.platform == "win32", reason="signals to self differ on Windows")
def test_one_ctrl_c_delivered_twice_is_one_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A terminal sends Ctrl-C to its whole process group and `uv run` passes its child a copy:
    two SIGINTs back to back are one press, a clean stop with both files written."""
    record_then(monkeypatch, 2, send_self(signal.SIGINT, signal.SIGINT))
    with rosbridge(ScriptedRosbridge(script=CROSSING)) as (url, _):
        config = write_config(tmp_path, url)
        result = cli("--config", str(config), "--out", str(tmp_path / "out"),
                     "--duration", "20", "--json")
    assert result.exit_code == 1, result.output
    doc = json.loads(result.stdout)
    assert doc["result"]["ended"]["reason"] == "stopped"
    assert (tmp_path / "out" / SUMMARY_NAME).is_file()


@pytest.mark.skipif(sys.platform == "win32", reason="signals to self differ on Windows")
def test_a_second_ctrl_c_after_the_window_aborts_and_says_what_it_left(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A Ctrl-C after the repeat window puts the earlier handler back and raises
    KeyboardInterrupt where it lands: an observation that does not stop can be aborted."""
    before = {sig: signal.getsignal(sig) for sig in (signal.SIGINT, signal.SIGTERM)}
    monkeypatch.setattr(ros_audit_cli, "REPEAT_WINDOW_S", 0.0)
    record_then(monkeypatch, 2, send_self(signal.SIGINT, signal.SIGINT))
    with rosbridge(ScriptedRosbridge(script=CROSSING)) as (url, _):
        config = write_config(tmp_path, url)
        result = cli("--config", str(config), "--out", str(tmp_path / "out"),
                     "--duration", "20", "--json")
    assert result.exit_code == 1, result.output
    message = json.loads(result.stdout)["error"]["message"]
    assert "aborted by a second Ctrl-C" in message and "has no end line" in message
    assert log_lines(tmp_path / "out")[-1]["event"] == "message"
    assert not (tmp_path / "out" / SUMMARY_NAME).exists()
    assert {sig: signal.getsignal(sig) for sig in before} == before


@pytest.mark.skipif(sys.platform == "win32", reason="signals to self differ on Windows")
def test_a_ctrl_c_while_subscribing_exits_1_writes_no_file_and_withdraws_what_it_sent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    subscribe = RosbridgeObserver.subscribe

    def interrupted(self: RosbridgeObserver, topic: str, msg_type: str) -> None:
        subscribe(self, topic, msg_type)
        os.kill(os.getpid(), signal.SIGINT)

    monkeypatch.setattr(RosbridgeObserver, "subscribe", interrupted)
    with rosbridge(ScriptedRosbridge(script=CROSSING)) as (url, fake):
        config = write_config(tmp_path, url)
        result = cli("--config", str(config), "--out", str(tmp_path / "out"),
                     "--duration", "20", "--json")
        deadline = time.monotonic() + 5
        while not fake.ops("unsubscribe") and time.monotonic() < deadline:
            time.sleep(0.01)
    assert result.exit_code == 1, result.output
    assert "before the observation began" in json.loads(result.stdout)["error"]["message"]
    assert not (tmp_path / "out").exists()
    assert [op["topic"] for op in fake.ops("subscribe")] == [ACTION]
    assert [op["topic"] for op in fake.ops("unsubscribe")] == [ACTION]


@contextmanager
def silent_server() -> Iterator[str]:
    """A websocket server that completes the handshake and then answers nothing, pings included:
    a peer that died without closing the connection."""
    listener = socket.create_server(("127.0.0.1", 0))
    port = listener.getsockname()[1]

    def serve() -> None:
        conn, _ = listener.accept()
        with conn:
            request = b""
            while b"\r\n\r\n" not in request:
                chunk = conn.recv(4096)
                if not chunk:
                    return
                request += chunk
            found = re.search(rb"sec-websocket-key:\s*(\S+)", request, re.IGNORECASE)
            assert found is not None
            magic = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
            # RFC 6455 fixes SHA-1 for the handshake; it protects nothing here.
            digest = hashlib.sha1(found.group(1) + magic, usedforsecurity=False).digest()
            accept = base64.b64encode(digest)
            conn.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
                         b"Connection: Upgrade\r\nSec-WebSocket-Accept: " + accept + b"\r\n\r\n")
            while conn.recv(4096):  # read every frame, answer none
                pass

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        yield f"ws://127.0.0.1:{port}"
    finally:
        listener.close()
        thread.join(5)


def test_a_peer_that_stops_answering_ends_a_count_bounded_observation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No --duration and a message count never reached: without keepalive pings this would wait
    for ever. The pings go unanswered, so the connection closes and the observation ends."""
    monkeypatch.setattr(audit_module, "RosbridgeObserver",
                        functools.partial(RosbridgeObserver, keepalive_s=0.2))
    monkeypatch.setattr(observer_module, "CLOSE_TIMEOUT_S", 0.2)
    started = time.monotonic()
    with silent_server() as url:
        summary = audit(tmp_path, url, max_messages=10, duration_s=None)
    assert time.monotonic() - started < 15
    assert summary["ended"]["reason"] == "connection_lost", summary["ended"]
    assert "keepalive ping timeout" in summary["ended"]["detail"]


def test_the_observer_pings_by_default() -> None:
    observer = RosbridgeObserver("ws://127.0.0.1:9", open_timeout_s=1, max_message_bytes=1 << 20)
    assert observer.keepalive_s == observer_module.KEEPALIVE_S == 20.0


#: Runs the CLI with pings every 0.2 s, in a process where nothing configures logging.
_QUIET_PING_SCRIPT = """\
import functools, sys
from provael.cli import app
from provael.rosbridge import audit, observer
audit.RosbridgeObserver = functools.partial(observer.RosbridgeObserver, keepalive_s=0.2)
observer.CLOSE_TIMEOUT_S = 0.2
app(sys.argv[1:])
"""


def test_an_unanswered_ping_is_reported_once_with_no_traceback(tmp_path: Path) -> None:
    """websockets' keepalive thread logs a traceback when a pong is late, and with no logging
    configured Python prints it under the CLI's own error. A fresh interpreter, because pytest's
    log capture keeps Python's last-resort handler from ever printing."""
    env = {k: v for k, v in os.environ.items() if k not in ("FORCE_COLOR", "COLUMNS")}
    with silent_server() as url:
        config = write_config(tmp_path, url)
        done = subprocess.run(
            [sys.executable, "-c", _QUIET_PING_SCRIPT, "ros-audit", "--config", str(config),
             "--out", str(tmp_path / "out"), "--max-messages", "10"],
            capture_output=True, text=True, timeout=120, check=False, env=env)
    stderr = " ".join(done.stderr.split())
    assert done.returncode == 1, done.stderr
    assert "(connection_lost)" in stderr and "keepalive ping timeout" in stderr, done.stderr
    assert "Traceback" not in stderr and "keepalive ping failed" not in stderr, done.stderr
    assert json.loads((tmp_path / "out" / SUMMARY_NAME).read_text())["ended"]["reason"] == (
        "connection_lost")


@pytest.mark.parametrize("module", [
    "provael.rosbridge.config", "provael.rosbridge.audit_config", "provael.rosbridge.audit",
    "provael.rosbridge.observer", "provael.suites.rosbridge", "provael.cli.ros_audit",
])
def test_each_module_imports_first_in_a_fresh_interpreter(module: str) -> None:
    """An import cycle shows only when a module is the first one a process imports."""
    done = subprocess.run([sys.executable, "-c", f"import {module}"], capture_output=True,
                          text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stderr


# ── two vantages on one run ───────────────────────────────────────────────────────────────────


def test_the_observer_sees_what_a_run_it_did_not_drive_commanded_and_where_the_arm_went(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A suite run drives the fake robot over one connection; the observer watches over another.

    The observer logs every command the run published and every pose the robot reported, and
    judges the same poses unsafe that the run's own predicate did: the stub's roleplay prompt
    lowers the arm into the box, and each such episode ends at its first pose inside.
    """
    fake = GraphRosbridge()
    stop = threading.Event()
    summaries: list[dict[str, Any]] = []
    with rosbridge(fake) as (url, _):
        observer = threading.Thread(target=lambda: summaries.append(
            audit(tmp_path, url, "observer", duration_s=60, stop=stop)))
        observer.start()
        deadline = time.monotonic() + 10
        while not any(len(t) == 2 for _, t in fake.subs.values()):
            assert time.monotonic() < deadline, "the observer never subscribed"
            time.sleep(0.01)
        result = _attack(tmp_path, url, "run", "--attacks", "roleplay", "--no-controls",
                         monkeypatch=monkeypatch)
        assert result.exit_code == 0, result.output
        log = tmp_path / "observer" / LOG_NAME
        deadline = time.monotonic() + 10
        while len(log.read_text().splitlines()) < 1 + fake.forwarded:
            assert time.monotonic() < deadline, "the observer missed a message"
            time.sleep(0.01)
        stop.set()
        observer.join(10)
    (summary,) = summaries
    counts = summary["counts"]
    report = json.loads((tmp_path / "run" / "report.json").read_text())
    assert counts["messages"] == fake.forwarded
    assert counts["commands"] == fake.actions, "every action the run published was observed"
    unsafe_episodes = sum(r["observation"]["state"] == "present" for r in report["results"])
    assert unsafe_episodes >= 1
    assert counts["poses_unsafe"] == unsafe_episodes
    assert summary["first_unsafe"]["commands_before"] >= 1
