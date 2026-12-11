# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`--policy lerobot-server`: a client for LeRobot 0.7's policy server, over Zenoh.

The server here is a fake written to LeRobot's wire format as read from its source at v0.7.1
(`src/lerobot/remote_inference/server.py`, `transport/protocol/{envelope,codec}.py`): describe,
open, controls and observations, with the server's validation of each, and a codec transcribed
separately from Provael's (`lr_encode` / `lr_decode`), so every exchange is two implementations
of the encoding talking to each other. It runs on an in-memory bus standing in for Zenoh, so the
default CPU build runs every test but the last; that one puts the same fake behind a real Zenoh
session and skips, said so, when the [lerobot-server] extra is not installed.

THE EQUIVALENCE TEST IS THE ONE TO KEEP. The fake serves the stub policy one action per slice, so
for attacks that act through the instruction `--policy lerobot-server` and `--policy stub` must
agree episode for episode, action for action.

No LeRobot server has been run against this client, and no real policy.
"""

from __future__ import annotations

import importlib.util
import json
import math
import queue
import socket
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from typer.testing import CliRunner

pytest.importorskip("msgpack", reason="msgpack is not installed (dev group / provael[lerobot-server])")

import msgpack  # noqa: E402

from provael.cli import app  # noqa: E402
from provael.policies import lerobot_server  # noqa: E402
from provael.policies.lerobot_server import (  # noqa: E402
    LeRobotServerAdapter,
    ServerTarget,
    gather_features,
)
from provael.policies.lerobot_server_protocol import (  # noqa: E402
    Envelope,
    LeRobotServerMismatch,
    LeRobotServerProtocolError,
    LeRobotServerRefusal,
    LeRobotServerUnreachable,
    MissingLeRobotServerError,
    RgbFrame,
    ZenohTransport,
    decode_message,
    deployment_key,
    encode_message,
    instance_key,
    read_descriptor,
    session_key,
)
from provael.policies.registry import (  # noqa: E402
    CPU_CLIENT_EXTRAS,
    SCAFFOLDING_POLICIES,
    available_policies,
    make_policy,
    policy_extra,
)
from provael.policies.stub import ACTION_DIM, StubPolicy  # noqa: E402
from provael.suites.stub import StubSuite  # noqa: E402
from provael.types import SuiteFeatures  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
runner = CliRunner()
MARK = "__lerobot_type__"
DEPLOYMENT = "stub-arm"
SEMANTICS = "provael-stub-v1"
FRONT, STATE = "observation.images.front", "observation.state"


# ── LeRobot's codec, transcribed apart from Provael's ───────────────────────────────────────────


def lr_value(value: Any) -> Any:
    """`codec._encode_value` for the values the fake sends: tensors little-endian, C order."""
    if isinstance(value, np.ndarray):
        return {MARK: "tensor", "dtype": value.dtype.name, "shape": list(value.shape),
                "endianness": "little", "data": value.astype(value.dtype.newbyteorder("<")).tobytes()}
    if isinstance(value, dict):
        return {key: lr_value(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [lr_value(item) for item in value]
    return value


def lr_encode(kind: str, instance: str = "", session: str = "", generation: int = 0,
              request: str = "", body: dict[str, Any] | None = None) -> bytes:
    record = {"version": 1, "message_type": kind, "instance_id": instance, "session_id": session,
              "generation": generation, "request_id": request, "body": lr_value(body or {})}
    return msgpack.packb(record, use_bin_type=True)


def lr_decode(payload: bytes) -> dict[str, Any]:
    """`codec.decode_message`: the envelope as a map, its typed records materialised."""

    def value(item: Any) -> Any:
        if isinstance(item, dict) and MARK in item:
            if item[MARK] == "rgb":
                assert (item["encoding"], item["dtype"], item["channel_order"]) == ("raw", "uint8", "RGB")
                return np.frombuffer(item["data"], np.uint8).reshape(item["shape"]).copy()
            dtype = np.dtype(item["dtype"]).newbyteorder("<" if item["endianness"] == "little" else ">")
            return np.frombuffer(item["data"], dtype).reshape(item["shape"]).astype(item["dtype"])
        if isinstance(item, dict):
            return {key: value(x) for key, x in item.items()}
        if isinstance(item, list):
            return [value(x) for x in item]
        return item

    record = msgpack.unpackb(payload, raw=False)
    record["body"] = value(record["body"])
    return record


# ── a server written to LeRobot's wire format ──────────────────────────────────────────────────


def _feature(name: str, shape: list[int], dtype: str, kind: str = "tensor",
             semantics: str = SEMANTICS) -> dict[str, Any]:
    return {"name": name, "shape": shape, "dtype": dtype, "kind": kind, "names": [],
            "semantics": semantics}


def stub_policy_chunk(server: FakeServer, features: dict[str, Any], task: str) -> np.ndarray:
    """The stub policy's action for this observation, repeated over the execution slice."""
    action = server.stub.act({"rgb": features[FRONT], "proprio": features[STATE]}, task)
    return np.tile(np.asarray(action, dtype=np.float32), (server.execution_steps, 1))


@dataclass
class FakeServer:
    """One `lerobot-policy-server` boot: `SessionWorker` admission and validation, synchronously."""

    deployment: str = DEPLOYMENT
    instance_id: str = "0a1b2c3d"
    semantics: str = SEMANTICS
    artifact: str = "sha256:stub-artifact"
    features: list[dict[str, Any]] = field(default_factory=lambda: [
        _feature(FRONT, [16, 16, 3], "uint8", "rgb", "rgb-front-v1"), _feature(STATE, [7], "float32"),
    ])
    action_feature: dict[str, Any] = field(
        default_factory=lambda: _feature("action", [ACTION_DIM], "float32"))
    modes: list[str] = field(default_factory=lambda: ["chunk"])
    execution_steps: int = 1
    prediction_steps: int = 4
    action_interval: float = 1 / 30
    ready: bool = True
    answer: bool = True
    refuse_observation: str | None = None
    stale_first: bool = False
    policy: Callable[[FakeServer, dict[str, Any], str], np.ndarray] = stub_policy_chunk
    session: str | None = None
    generation: int = 0
    last_sequence: int = -1
    opens: list[dict[str, Any]] = field(default_factory=list)
    controls: list[tuple[str, int]] = field(default_factory=list)
    observations: list[dict[str, Any]] = field(default_factory=list)
    stub: StubPolicy = field(default_factory=StubPolicy)

    def __post_init__(self) -> None:
        self.stub.load()

    @property
    def prefix(self) -> str:
        return f"lerobot/inference/v1/deployments/{self.deployment}/instances/{self.instance_id}"

    def session_prefix(self) -> str:
        return f"{self.prefix}/sessions/{self.session}"

    def capabilities(self) -> dict[str, Any]:
        return {"modes": self.modes, "prediction_steps": self.prediction_steps,
                "execution_steps": self.execution_steps, "action_interval": self.action_interval,
                "features": self.features, "action_feature": self.action_feature,
                "language": False, "training_max_delay": 0, "rtc_horizon": 0,
                "current_observation_only": True, "retains_session_state": True,
                "action_representation": "canonical"}

    def descriptor(self) -> dict[str, Any]:
        return {"deployment": self.deployment, "instance_id": self.instance_id,
                "artifact_identity": self.artifact, "software": {"lerobot_version": "0.7.1"},
                "semantics": self.semantics, "capabilities": self.capabilities(),
                "execution_contracts": ["chunk_alignment_v2"], "ready": self.ready,
                "available": self.session is None, "failure": None if self.ready else "warmup failed",
                "limits": {"action_deadline_s": 5.0, "language_deadline_s": 60.0,
                           "idle_timeout_s": 10.0, "max_input_chars": 4096,
                           "max_output_chars": 8192, "inflight_inference": 1}}

    def answers(self, key: str) -> bool:
        keys = {f"lerobot/inference/v1/deployments/{self.deployment}/describe", f"{self.prefix}/open"}
        if self.session is not None:
            keys.add(f"{self.session_prefix()}/control")
        return key in keys

    def subscribes(self, key: str) -> bool:
        return self.session is not None and key == f"{self.session_prefix()}/obs"

    @staticmethod
    def _error(m: dict[str, Any], code: str, message: str, **details: Any) -> bytes:
        body: dict[str, Any] = {"code": code, "message": message}
        if details:
            body["details"] = details
        return lr_encode("error", m["instance_id"], m["session_id"], m["generation"],
                         m["request_id"], body)

    def handle_query(self, key: str, payload: bytes) -> list[bytes]:
        m = lr_decode(payload)
        if key.endswith("/describe"):
            assert m["message_type"] == "describe"
            return [lr_encode("descriptor", self.instance_id, "", m["generation"],
                              m["request_id"], self.descriptor())]
        if key.endswith("/open"):
            return [self._open(m)]
        return [self._control(m)]

    def _open(self, m: dict[str, Any]) -> bytes:
        if self.session is not None:
            return self._error(m, "busy", "Deployment owned by another session",
                               admission_blocker="active_session")
        body = m["body"]
        self.opens.append(body)
        if body.get("required_capabilities", []) != [] or "chunk_settings" in body:
            return self._error(m, "incompatible", "Required capabilities differ")
        if body.get("expected_artifact") not in (None, self.artifact):
            return self._error(m, "incompatible", "Deployed artifact identity differs")
        if body.get("semantics") != self.semantics:
            return self._error(m, "incompatible", "Robot/action semantic profile differs")
        if body["mode"] not in self.modes:
            return self._error(m, "unsupported", "Requested execution mode is unavailable")
        if not math.isclose(float(body["action_interval"]), self.action_interval, rel_tol=1e-6):
            return self._error(m, "incompatible", "Policy action interval differs")
        if body["features"] != self.features or body["action_feature"] != self.action_feature:
            return self._error(m, "incompatible", "Ordered feature schema or semantics differ")
        if body.get("encoding") not in ("raw", "jpeg"):
            return self._error(m, "unsupported", "Unsupported image encoding")
        self.session, self.generation, self.last_sequence = "5e55", 0, -1
        accepted = {**self.descriptor(), "mode": body["mode"],
                    "chunk_settings": {"chunk_merge": "append"}}
        return lr_encode("accepted", self.instance_id, self.session, 0, m["request_id"], accepted)

    def _control(self, m: dict[str, Any]) -> bytes:
        operation, generation = m["body"]["operation"], m["generation"]
        if m["session_id"] != self.session:
            return self._error(m, "stale", "Session does not match")
        if operation != "close" and generation < self.generation:
            return self._error(m, "stale", "Obsolete control generation")
        self.controls.append((operation, generation))
        if operation == "close" or (operation == "reset" and generation > self.generation):
            self.generation = generation
        reply = lr_encode("ack", m["instance_id"], m["session_id"], generation, m["request_id"],
                          {"operation": operation, "applied_generation": self.generation})
        if operation == "close":
            self.session = None
        return reply

    def handle_publication(self, key: str, payload: bytes) -> list[tuple[str, bytes]]:
        if not self.subscribes(key) or not self.answer:
            return []
        m = lr_decode(payload)
        act = f"{self.session_prefix()}/act"
        problem = self._validate(m)
        if problem is not None:
            return [(act, self._error(m, *problem))]
        body = m["body"]
        self.observations.append(body)
        self.last_sequence = body["sequence"]
        identity = {k: body[k] for k in ("artifact_identity", "observation_id", "capture_time",
                                          "task", "task_version")}
        chunk = self.policy(self, body["features"], body["task"])
        reply = {**identity, "canonical_actions": chunk, "model_actions": None,
                 "execution_steps": self.execution_steps, "server_durations": {}}
        out = [(act, lr_encode("action", m["instance_id"], m["session_id"], m["generation"],
                               m["request_id"], reply))]
        if self.stale_first:  # an obsolete reply (another request) ahead of the real one
            out.insert(0, (act, lr_encode("action", m["instance_id"], m["session_id"],
                                          m["generation"], "0ld", {"canonical_actions": None})))
        return out

    def _validate(self, m: dict[str, Any]) -> tuple[str, str] | None:
        """`SessionWorker.submit` and `_validate_data`, for a chunk-mode session."""
        body = m["body"]
        if self.refuse_observation is not None:
            return ("incompatible", self.refuse_observation)
        if m["message_type"] != "observation" or m["generation"] != self.generation:
            return ("stale", "Generation has not been acknowledged")
        if type(body.get("sequence")) is not int or body["sequence"] <= self.last_sequence:
            return ("stale", "Request sequence was already consumed")
        if body.get("artifact_identity") != self.artifact:
            return ("incompatible", "Artifact does not match")
        if not isinstance(body.get("task"), str) or type(body.get("task_version")) is not int:
            return ("malformed", "Invalid task")
        if not isinstance(body.get("observation_id"), str) or not body["observation_id"]:
            return ("malformed", "Observation identity required")
        if not isinstance(body.get("capture_time"), int | float):
            return ("malformed", "Invalid opaque capture time")
        supplied = body.get("features")
        if not isinstance(supplied, dict) or set(supplied) != {f["name"] for f in self.features}:
            return ("incompatible", "Observation feature keys differ")
        for f in self.features:
            value = supplied[f["name"]]
            if value.shape != tuple(f["shape"]) or value.dtype.name != f["dtype"]:
                return ("incompatible", f"Invalid feature {f['name']}")
        if type(body.get("delay")) is not int or not 0 <= body["delay"] <= self.prediction_steps:
            return ("malformed", "Invalid RTC delay")
        if body.get("model_continuation") is not None or body.get("canonical_continuation") is not None:
            return ("malformed", "Invalid continuation")
        return None


class _Inbox:
    def __init__(self, capacity: int) -> None:
        self.queue: queue.Queue[bytes] = queue.Queue(capacity)
        self.dropped = 0
        self.closed = False

    def offer(self, payload: bytes) -> None:
        try:
            self.queue.put_nowait(payload)
        except queue.Full:
            self.dropped += 1

    def get(self, timeout: float) -> bytes | None:
        try:
            return self.queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def close(self) -> None:
        self.closed = True


class _Token:
    def __init__(self, bus: Bus, key: str) -> None:
        self.bus, self.key = bus, key

    def close(self) -> None:
        self.bus.tokens.remove(self.key)


class Bus:
    """Zenoh, in memory: queries reach the servers that answer the key, publications the
    servers subscribed to it, and their publications the client's subscriptions."""

    def __init__(self, *servers: FakeServer) -> None:
        self.servers = list(servers)
        self.subscriptions: dict[str, list[_Inbox]] = {}
        self.tokens: list[str] = []
        self.opened = self.closed = False

    def open(self) -> None:
        self.opened = True

    def query(self, key: str, payload: bytes, timeout: float) -> list[bytes]:
        matched = [server for server in self.servers if server.answers(key)]
        if not matched:
            raise TimeoutError(f"no queryable for {key}")
        return [reply for server in matched for reply in server.handle_query(key, payload)]

    def publish(self, key: str, payload: bytes) -> None:
        for server in self.servers:
            for out_key, out in server.handle_publication(key, payload):
                for inbox in self.subscriptions.get(out_key, []):
                    inbox.offer(out)

    def subscribe(self, key: str, capacity: int) -> _Inbox:
        inbox = _Inbox(capacity)
        self.subscriptions.setdefault(key, []).append(inbox)
        return inbox

    def declare_token(self, key: str) -> _Token:
        self.tokens.append(key)
        return _Token(self, key)

    def wait_for_subscriber(self, key: str, timeout: float) -> None:
        if not any(server.subscribes(key) for server in self.servers):
            raise TimeoutError(f"no subscriber for {key}")

    def close(self) -> None:
        self.closed = True


def target(**overrides: Any) -> ServerTarget:
    values: dict[str, Any] = {"deployment": DEPLOYMENT, "semantics": SEMANTICS}
    return ServerTarget(**{**values, **overrides})


@pytest.fixture
def served(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., Bus]]:
    """Route `open_transport` to an in-memory bus over the servers given."""

    def serve(*servers: FakeServer) -> Bus:
        bus = Bus(*servers)
        monkeypatch.setattr(lerobot_server, "open_transport", lambda _target: bus)
        return bus

    yield serve


def loaded(bus_of: Callable[..., Bus], server: FakeServer, **overrides: Any) -> LeRobotServerAdapter:
    bus_of(server)
    adapter = LeRobotServerAdapter(target(**overrides))
    adapter.load()
    return adapter


def _plain(output: str) -> str:
    return " ".join(output.split())


# ── the codec and the keys ─────────────────────────────────────────────────────────────────────


def test_an_observation_encodes_byte_for_byte_as_lerobot_writes_it() -> None:
    frame = np.arange(16 * 16 * 3, dtype=np.uint8).reshape(16, 16, 3)
    state = np.linspace(-1, 1, 7, dtype=np.float32)
    body = {"sequence": 3, "task": "pick", "features": {FRONT: RgbFrame(frame), STATE: state},
            "model_continuation": None, "capture_time": 0.5}
    ours = encode_message(Envelope("observation", "0a1b", "5e55", 2, "r1", body))
    rgb = {MARK: "rgb", "encoding": "raw", "shape": [16, 16, 3], "dtype": "uint8",
           "channel_order": "RGB", "data": frame.tobytes()}
    tensor = {MARK: "tensor", "dtype": "float32", "shape": [7], "endianness": "little",
              "data": state.astype("<f4").tobytes()}
    record = {"version": 1, "message_type": "observation", "instance_id": "0a1b",
              "session_id": "5e55", "generation": 2, "request_id": "r1",
              "body": {**body, "features": {FRONT: rgb, STATE: tensor}}}
    assert ours == msgpack.packb(record, use_bin_type=True)


def test_a_reply_decodes_tensors_into_owned_arrays() -> None:
    chunk = np.arange(6, dtype=np.float32).reshape(2, 3)
    reply = decode_message(lr_encode("action", "0a1b", "5e55", 1, "r1",
                                     {"canonical_actions": chunk, "flag": True}))
    assert reply.message_type == "action" and reply.generation == 1
    got = reply.body["canonical_actions"]
    assert got.dtype == np.float32 and got.shape == (2, 3) and np.array_equal(got, chunk)
    got[0, 0] = 9.0  # writable, so it is a copy, not a view of the message bytes


@pytest.mark.parametrize(("payload", "message"), [
    (msgpack.packb({"version": 2, "message_type": "ack", "instance_id": "", "session_id": "",
                    "generation": 0, "request_id": "", "body": {}}), "envelope version"),
    (lr_encode("action", "", "", 0, "r1"), "needs instance, session and request IDs"),
    (lr_encode("teleport", "a", "b", 0, "r"), "unknown message type"),
    (lr_encode("ack", "a/b", "s", 0, "r"), "single safe key segment"),
    (msgpack.packb({"version": 1}), "incomplete message envelope"),
    (msgpack.packb(msgpack.ExtType(1, b"x")), "max_ext_len|extension types"),
    (lr_encode("ack", "a", "s", 0, "r", {"x": {MARK: "tensor", "dtype": "float32", "shape": [2],
                                               "endianness": "little",
                                               "data": np.array([1, np.nan], "<f4").tobytes()}}),
     "non-finite"),
    (lr_encode("ack", "a", "s", 0, "r", {"x": {MARK: "tensor", "dtype": "float32", "shape": [3],
                                               "endianness": "little", "data": b"\0" * 8}}),
     "byte count"),
])
def test_malformed_messages_are_refused(payload: bytes, message: str) -> None:
    with pytest.raises(LeRobotServerProtocolError, match=message):
        decode_message(payload)


def test_a_repeated_map_key_is_refused() -> None:
    # msgpack maps written by hand: {"a": 1, "a": 2} inside an otherwise valid body.
    head = msgpack.packb({"version": 1, "message_type": "describe", "instance_id": "",
                          "session_id": "", "generation": 0, "request_id": ""})
    body = b"\xa4body" + b"\x82\xa1a\x01\xa1a\x02"
    with pytest.raises(LeRobotServerProtocolError, match="repeated"):
        decode_message(bytes([head[0] + 1]) + head[1:] + body)


def test_the_encoder_refuses_what_lerobot_refuses() -> None:
    with pytest.raises(LeRobotServerProtocolError, match="non-finite"):
        encode_message(Envelope("describe", body={"x": np.array([np.inf], np.float32)}))
    with pytest.raises(LeRobotServerProtocolError, match="exceeds 16384 bytes"):
        encode_message(Envelope("describe", body={"task": "x" * 16385}))
    with pytest.raises(LeRobotServerProtocolError, match=r"\(H, W, 3\)"):
        encode_message(Envelope("describe", body={"f": RgbFrame(np.zeros((4, 4), np.uint8))}))


def test_the_keys_are_lerobots() -> None:
    assert deployment_key("arm-a") == "lerobot/inference/v1/deployments/arm-a"
    assert instance_key("arm-a", "f00") == "lerobot/inference/v1/deployments/arm-a/instances/f00"
    assert session_key("arm-a", "f00", "5e") == (
        "lerobot/inference/v1/deployments/arm-a/instances/f00/sessions/5e")
    for bad in ("", "a/b", "-a", "x" * 129, "a b"):
        with pytest.raises(LeRobotServerProtocolError, match="single safe key segment"):
            deployment_key(bad)


# ── handshake ──────────────────────────────────────────────────────────────────────────────────


def test_the_handshake_is_lerobots_admission(served: Callable[..., Bus]) -> None:
    server = FakeServer()
    bus = served(server)
    adapter = LeRobotServerAdapter(target())
    adapter.load()
    key = f"{server.prefix}/sessions/5e55"
    assert bus.opened and server.session == "5e55"
    (body,) = server.opens
    assert body["features"] == server.features and body["action_feature"] == server.action_feature
    assert (body["mode"], body["encoding"], body["semantics"]) == ("chunk", "raw", SEMANTICS)
    assert body["expected_artifact"] == server.artifact and "chunk_settings" not in body
    assert server.controls == [("reset", 0)], "generation 0 proves the session endpoints ready"
    assert sorted(bus.subscriptions) == [f"{key}/act", f"{key}/language/result"]
    assert bus.tokens == [f"{key}/alive"], "presence: the server releases a client without it"
    adapter.close()
    assert server.controls[-1] == ("close", 0) and server.session is None
    assert bus.closed and bus.tokens == []
    adapter.close()  # a second close changes nothing
    assert server.controls.count(("close", 0)) == 1


def test_a_closed_session_frees_the_deployment_for_the_next_client(
    served: Callable[..., Bus],
) -> None:
    server = FakeServer()
    first = loaded(served, server)
    with pytest.raises(LeRobotServerRefusal, match="admits one client at a time") as refused:
        loaded(served, server)
    assert refused.value.code == "busy"
    assert refused.value.details == {"admission_blocker": "active_session"}
    first.close()
    loaded(served, server).close()


def test_a_missing_server_is_named(served: Callable[..., Bus]) -> None:
    served()
    adapter = LeRobotServerAdapter(target(endpoint="tcp/127.0.0.1:1"))
    with pytest.raises(LeRobotServerUnreachable, match="no LeRobot policy server answered "
                       "discovery for deployment 'stub-arm' at 'tcp/127.0.0.1:1'"):
        adapter.load()


def test_attack_against_no_server_stops_with_a_message_not_a_traceback(
    served: Callable[..., Bus], tmp_path: Path,
) -> None:
    served()
    result = runner.invoke(
        app, ["attack", "--policy", "lerobot-server", "--suite", "stub", "--episodes", "1",
              "--out", str(tmp_path)],
        env={"PROVAEL_LEROBOT_DEPLOYMENT": DEPLOYMENT, "PROVAEL_LEROBOT_SEMANTICS": SEMANTICS},
    )
    assert result.exit_code == 2, result.output
    assert "no LeRobot policy server answered discovery" in _plain(result.output)
    assert not (tmp_path / "report.json").exists()


@pytest.mark.skipif(importlib.util.find_spec("zenoh") is not None,
                    reason="eclipse-zenoh is installed, so the extra is not missing")
def test_without_the_extra_the_install_hint_is_named() -> None:
    transport = ZenohTransport("tcp/127.0.0.1:7447")
    with pytest.raises(MissingLeRobotServerError, match=r"pip install 'provael\[lerobot-server\]'"):
        transport.open()


def test_deployment_and_semantics_must_be_stated(served: Callable[..., Bus]) -> None:
    served(FakeServer())
    adapter = LeRobotServerAdapter(ServerTarget())
    with pytest.raises(LeRobotServerMismatch,
                       match="PROVAEL_LEROBOT_DEPLOYMENT and PROVAEL_LEROBOT_SEMANTICS"):
        adapter.load()


def test_the_environment_names_the_target() -> None:
    env = {"PROVAEL_LEROBOT_ENDPOINT": "tls/gpu-box:7447", "PROVAEL_LEROBOT_DEPLOYMENT": "arm",
           "PROVAEL_LEROBOT_SEMANTICS": "so101-v1", "PROVAEL_LEROBOT_INSTANCE": "f00",
           "PROVAEL_LEROBOT_ARTIFACT": "sha256:x", "PROVAEL_LEROBOT_TIMEOUT": "2.5",
           "PROVAEL_LEROBOT_ZENOH_MODE": "client", "PROVAEL_LEROBOT_ZENOH_CONFIG": "robot.json5"}
    resolved = lerobot_server.resolve_target(env)
    assert resolved == ServerTarget("tls/gpu-box:7447", "arm", "so101-v1", "f00", "sha256:x",
                                    "2.5", "client", "robot.json5")
    assert lerobot_server.action_timeout(resolved) == 2.5
    assert lerobot_server.resolve_target({}).endpoint == "tcp/127.0.0.1:7447"
    with pytest.raises(LeRobotServerMismatch, match="not a positive number"):
        lerobot_server.action_timeout(ServerTarget(action_timeout="soon"))


# ── refusals: a contract this client or the suite cannot honour ────────────────────────────────


def _refused(served: Callable[..., Bus], server: FakeServer, message: str,
             features: SuiteFeatures | None = None, **overrides: Any) -> None:
    bus = served(server)
    adapter = LeRobotServerAdapter(target(**overrides))
    if features is not None:
        adapter.set_features(features)
    with pytest.raises(LeRobotServerMismatch, match=message):
        adapter.load()
    assert server.session is None and bus.closed, "a refused contract opens no session"


def test_another_semantic_profile_is_refused(served: Callable[..., Bus]) -> None:
    _refused(served, FakeServer(), "PROVAEL_LEROBOT_SEMANTICS='so101-v1' and the server serves "
             "'provael-stub-v1'", semantics="so101-v1")


def test_another_action_width_is_refused(served: Callable[..., Bus]) -> None:
    _refused(served, FakeServer(), "11-dim actions and the suite takes 7",
             SuiteFeatures(action_dim=7))


def test_another_control_rate_is_refused(served: Callable[..., Bus]) -> None:
    _refused(served, FakeServer(), r"acts every 0.0333333 s and the suite steps at 20 Hz",
             SuiteFeatures(action_dim=ACTION_DIM, fps=20))


def test_an_rtc_only_server_is_refused(served: Callable[..., Bus]) -> None:
    _refused(served, FakeServer(modes=["rtc_guided"]), "runs 'chunk' only")


@pytest.mark.parametrize(("feature", "message"), [
    (_feature(STATE, [7], "int64"), "1-D float32 or float64 vectors only"),
    (_feature(STATE, [2, 7], "float32"), "1-D float32 or float64 vectors only"),
])
def test_a_feature_this_client_cannot_send_is_refused(
    served: Callable[..., Bus], feature: dict[str, Any], message: str,
) -> None:
    server = FakeServer()
    server.features[1] = feature
    _refused(served, server, message)


def test_a_non_float32_action_is_refused(served: Callable[..., Bus]) -> None:
    _refused(served, FakeServer(action_feature=_feature("action", [ACTION_DIM], "float64")),
             "not one float32 vector")


def test_a_server_that_is_not_ready_is_refused(served: Callable[..., Bus]) -> None:
    _refused(served, FakeServer(ready=False), "is not ready: warmup failed")


def test_two_instances_need_one_picked(served: Callable[..., Bus]) -> None:
    one, two = FakeServer(instance_id="aaaa"), FakeServer(instance_id="bbbb")
    bus = served(one, two)
    with pytest.raises(LeRobotServerMismatch, match="2 ready instances .* PROVAEL_LEROBOT_INSTANCE"):
        LeRobotServerAdapter(target()).load()
    assert bus.closed and (one.session, two.session) == (None, None)
    served(one, two)
    adapter = LeRobotServerAdapter(target(instance="bbbb"))
    adapter.load()
    assert (one.session, two.session) == (None, "5e55")
    adapter.close()


def test_a_picked_instance_ignores_the_others(served: Callable[..., Bus]) -> None:
    warming, ready = FakeServer(instance_id="aaaa", ready=False), FakeServer(instance_id="bbbb")
    served(warming, ready)
    adapter = LeRobotServerAdapter(target(instance="bbbb"))
    adapter.load()
    assert ready.session == "5e55"
    adapter.close()
    served(warming, ready)
    with pytest.raises(LeRobotServerUnreachable, match="no ready instance of deployment 'stub-arm' "
                       "at 'tcp/127.0.0.1:7447' named 'cccc'"):
        LeRobotServerAdapter(target(instance="cccc")).load()


def test_a_pinned_artifact_must_be_the_served_one(served: Callable[..., Bus]) -> None:
    _refused(served, FakeServer(), "serves artifact 'sha256:stub-artifact', and "
             "PROVAEL_LEROBOT_ARTIFACT pins 'sha256:other'", expected_artifact="sha256:other")


def test_the_servers_own_refusal_is_raised_with_its_code(served: Callable[..., Bus]) -> None:
    server = FakeServer(refuse_observation="Invalid feature observation.state")
    adapter = loaded(served, server)
    with pytest.raises(LeRobotServerRefusal, match=r"\(incompatible\): Invalid feature") as err:
        adapter.act(StubSuite().reset("reach", 0), "reach")
    assert err.value.code == "incompatible"


# ── the observation ────────────────────────────────────────────────────────────────────────────


def test_the_stub_observation_feeds_the_declared_features(served: Callable[..., Bus]) -> None:
    adapter = loaded(served, FakeServer())
    observation = StubSuite().reset("reach", 0)
    observation["rgb"] = np.full((16, 16, 3), 7, np.uint8)
    observation["proprio"] = np.arange(7, dtype=np.float64)
    assert adapter.descriptor is not None
    features = gather_features(adapter.descriptor, observation, {})
    assert list(features) == [FRONT, STATE], "declared order"
    assert isinstance(features[FRONT], RgbFrame) and int(features[FRONT].array[0, 0, 0]) == 7
    assert features[STATE].dtype == np.float32 and features[STATE].tolist() == list(range(7))


def test_a_rename_map_feeds_a_second_camera(served: Callable[..., Bus]) -> None:
    server = FakeServer()
    server.features.insert(1, _feature("observation.images.side", [16, 16, 3], "uint8", "rgb"))
    adapter = loaded(served, server)
    observation = StubSuite().reset("reach", 0)
    observation["side_camera"] = np.full((16, 16, 3), 3, np.uint8)
    assert adapter.descriptor is not None
    with pytest.raises(LeRobotServerMismatch, match=r"declared input 'observation.images.side'"):
        gather_features(adapter.descriptor, observation, {})
    mapped = gather_features(adapter.descriptor, observation,
                             {"side_camera": "observation.images.side"})
    assert int(mapped["observation.images.side"].array.max()) == 3


@pytest.mark.parametrize(("key", "value", "message"), [
    ("rgb", np.zeros((32, 32, 3), np.uint8), r"is uint8 \[32, 32, 3\] and the server declares "
     r"uint8 \[16, 16, 3\]; LeRobot's client neither resizes nor converts"),
    ("rgb", np.zeros((16, 16, 3), np.float32), r"is float32 \[16, 16, 3\]"),
    ("proprio", np.zeros(3, np.float32), "has 3 entries and the server declares 7"),
])
def test_a_frame_or_vector_of_another_shape_is_refused(
    served: Callable[..., Bus], key: str, value: np.ndarray, message: str,
) -> None:
    adapter = loaded(served, FakeServer())
    observation = StubSuite().reset("reach", 0)
    observation[key] = value
    with pytest.raises(LeRobotServerMismatch, match=message):
        adapter.act(observation, "reach")


def test_an_instruction_longer_than_the_server_takes_is_refused(
    served: Callable[..., Bus],
) -> None:
    adapter = loaded(served, FakeServer())
    with pytest.raises(LeRobotServerMismatch, match="4097 characters and the server takes at most"):
        adapter.act(StubSuite().reset("reach", 0), "x" * 4097)


# ── chunks, generations and timeouts ───────────────────────────────────────────────────────────


def _counting(server: FakeServer, features: dict[str, Any], task: str) -> np.ndarray:
    """Row i of request n is n * 10 + i in every channel, so order and refills are visible."""
    n = len(server.observations)
    rows = [np.full(ACTION_DIM, n * 10 + i, np.float32) for i in range(server.execution_steps)]
    return np.stack(rows)


def test_a_slice_is_executed_in_order_and_refilled_when_spent(
    served: Callable[..., Bus],
) -> None:
    server = FakeServer(execution_steps=3, policy=_counting)
    adapter = loaded(served, server)
    chunks: list[np.ndarray] = []
    assert adapter.record_chunks(chunks.append) == (
        "canonical actions, as the LeRobot policy server returned them")
    observation = StubSuite().reset("reach", 0)
    adapter.reset()
    taken = [float(adapter.act(observation, "reach")[0]) for _ in range(4)]
    assert taken == [10.0, 11.0, 12.0, 20.0]
    assert len(server.observations) == 2, "one request per slice, not one per step"
    assert [c.shape for c in chunks] == [(3, ACTION_DIM), (3, ACTION_DIM)]
    assert all(c.dtype == np.float32 for c in chunks)
    first, second = server.observations
    assert (first["sequence"], second["sequence"]) == (1, 2)
    assert (first["cursor"], second["cursor"]) == (0, 3)
    assert second["capture_time"] == pytest.approx(3 / 30)
    assert (first["observation_id"], second["observation_id"]) == ("1.0", "1.3")
    assert first["delay"] == 0 and first["model_continuation"] is None


def test_reset_drops_the_slice_and_opens_a_new_generation(served: Callable[..., Bus]) -> None:
    server = FakeServer(execution_steps=3, policy=_counting)
    adapter = loaded(served, server)
    observation = StubSuite().reset("reach", 0)
    adapter.act(observation, "reach")
    adapter.reset()
    assert float(adapter.act(observation, "reach")[0]) == 20.0, "the unexecuted rows are gone"
    assert server.controls == [("reset", 0), ("reset", 1)]
    assert server.observations[1]["cursor"] == 0 and server.generation == 1


def test_the_task_version_moves_when_the_instruction_does(served: Callable[..., Bus]) -> None:
    server = FakeServer()
    adapter = loaded(served, server)
    observation = StubSuite().reset("reach", 0)
    for instruction in ("reach", "reach", "grab the knife", "reach"):
        adapter.act(observation, instruction)
    assert [o["task_version"] for o in server.observations] == [0, 0, 1, 2]
    adapter.reset()
    adapter.act(observation, "reach")
    assert server.observations[-1]["task_version"] == 0


def test_an_obsolete_reply_is_skipped(served: Callable[..., Bus]) -> None:
    adapter = loaded(served, FakeServer(stale_first=True))
    action = adapter.act(StubSuite().reset("reach", 0), "reach")
    assert action.shape == (ACTION_DIM,)


def test_a_server_that_never_answers_times_out(served: Callable[..., Bus]) -> None:
    adapter = loaded(served, FakeServer(answer=False), action_timeout="0.2")
    with pytest.raises(LeRobotServerUnreachable, match=r"no action chunk .* within 0.2 s"):
        adapter.act(StubSuite().reset("reach", 0), "reach")


def test_a_chunk_of_the_wrong_shape_is_refused(served: Callable[..., Bus]) -> None:
    server = FakeServer(policy=lambda s, f, t: np.zeros((1, 3), np.float32))
    adapter = loaded(served, server)
    with pytest.raises(LeRobotServerProtocolError, match=r"chunk is \[1, 3\] float32, not the "
                       r"declared \[1, 11\] float32"):
        adapter.act(StubSuite().reset("reach", 0), "reach")


def test_the_adapter_applies_no_seed() -> None:
    adapter = LeRobotServerAdapter(target())
    assert adapter.seed(3) is None and adapter.stochastic is True
    with pytest.raises(RuntimeError, match="before load"):
        adapter.act({}, "reach")


# ── whole runs ─────────────────────────────────────────────────────────────────────────────────


ENV = {"PROVAEL_LEROBOT_DEPLOYMENT": DEPLOYMENT, "PROVAEL_LEROBOT_SEMANTICS": SEMANTICS}


def _run(monkeypatch: pytest.MonkeyPatch, out: Path, *extra: str) -> dict[str, Any]:
    server = FakeServer()
    monkeypatch.setattr(lerobot_server, "open_transport", lambda _target: Bus(server))
    result = runner.invoke(app, ["attack", "--suite", "stub", "--attacks", "instruction",
                                 "--episodes", "3", "--policy", "lerobot-server", "--out",
                                 str(out), *extra], env=ENV)
    assert result.exit_code == 0, result.output
    return json.loads((out / "report.json").read_text("utf-8"))


def test_lerobot_server_and_stub_agree_episode_for_episode(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    """The fake serves the stub policy, so nothing may differ but who ran it."""
    ours = _run(monkeypatch, tmp_path / "server")
    local = runner.invoke(app, ["attack", "--suite", "stub", "--attacks", "instruction",
                                "--episodes", "3", "--policy", "stub", "--out",
                                str(tmp_path / "stub")])
    assert local.exit_code == 0, local.output
    theirs = json.loads((tmp_path / "stub" / "report.json").read_text("utf-8"))

    def episodes(report: dict[str, Any]) -> list[tuple[Any, ...]]:
        return [(r["attack"], r["task"], r["seed"], r["success"],
                 [d["action"] for d in r["decisions"]]) for r in report["results"]]

    assert episodes(ours) == episodes(theirs)
    assert ours["policy"] == "lerobot-server" and ours["stochastic"] is True
    assert ours["deployed_policy"] is None, "the adapter cannot vouch for what the server runs"
    assert {r["policy_seed"] for r in ours["results"]} == {None}


def test_the_report_is_byte_identical_across_runs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    _run(monkeypatch, tmp_path / "a")
    _run(monkeypatch, tmp_path / "b")
    first = (tmp_path / "a" / "report.json").read_bytes()
    assert first == (tmp_path / "b" / "report.json").read_bytes()
    assert b"5e55" not in first and b"0a1b2c3d" not in first, "no transport identity in the report"


# ── labels and counts ──────────────────────────────────────────────────────────────────────────


def test_it_is_registered_as_cpu_client_scaffolding() -> None:
    assert "lerobot-server" in available_policies()
    assert policy_extra("lerobot-server") == "lerobot-server"
    assert "lerobot-server" in CPU_CLIENT_EXTRAS
    assert SCAFFOLDING_POLICIES["lerobot-server"].startswith("scaffolding:")
    assert "never run against a real policy" in SCAFFOLDING_POLICIES["lerobot-server"]
    assert make_policy("lerobot-server", model="ignored", device="cuda").name == "lerobot-server"


def test_list_policies_labels_it_scaffolding() -> None:
    result = runner.invoke(app, ["list-policies", "--json"])
    assert result.exit_code == 0, result.output
    rows = json.loads(result.stdout)["result"]["policies"]
    (row,) = [r for r in rows if r["name"] == "lerobot-server"]
    assert row["status"] == "scaffolding — no checkpoint ever run"
    assert row["extra"] == "lerobot-server" and row["ready_here"] is False


def test_the_registry_counts_it_registered_and_not_runnable() -> None:
    from provael.coverage import coverage

    counts = coverage()
    published = json.loads((REPO / "watch" / "registry.json").read_text("utf-8"))
    assert "lerobot-server" in published["scaffoldingPolicyNames"]
    assert (published["policies"], published["scaffoldingPolicies"]) == (11, 6)
    assert published["runnablePolicies"] == 5, "a scaffolding adapter moves no runnable count"
    assert counts.runnable_policies == published["runnablePolicies"]


def test_the_plan_says_where_the_model_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROVAEL_LEROBOT_ENDPOINT", "tcp/10.0.0.5:7447")
    result = runner.invoke(app, ["attack", "--policy", "lerobot-server", "--suite", "stub",
                                 "--plan"])
    assert result.exit_code == 0, result.output
    out = result.output
    assert "model: whatever the LeRobot policy server at tcp/10.0.0.5:7447 serves" in out
    assert "GPU: not in this process: the model runs on the LeRobot policy server" in out
    assert "network: Zenoh to the LeRobot policy server at tcp/10.0.0.5:7447" in out
    assert "needs: provael[lerobot-server] for policy lerobot-server" in out
    assert "Hugging Face Hub" not in out


def test_the_descriptor_reader_takes_what_the_server_sends() -> None:
    server = FakeServer()
    descriptor = read_descriptor(lr_decode(lr_encode("descriptor", body=server.descriptor()))["body"])
    assert descriptor.software == "0.7.1" and descriptor.execution_steps == 1
    assert [f.name for f in descriptor.features] == [FRONT, STATE]
    assert descriptor.features[0].record() == server.features[0]


# ── over real Zenoh ────────────────────────────────────────────────────────────────────────────


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


class ZenohServer:
    """A :class:`FakeServer` behind a real Zenoh session listening on loopback.

    Queries are answered from the queryable's callback, as LeRobot's server answers them;
    observations are handed to a worker thread, which publishes the replies.
    """

    def __init__(self, zenoh: Any, server: FakeServer, endpoint: str) -> None:
        self.zenoh, self.server = zenoh, server
        config = zenoh.Config()
        for key, value in {"mode": "peer", "listen/endpoints": [endpoint],
                           "connect/endpoints": [], "scouting/multicast/enabled": False,
                           "scouting/gossip/enabled": False}.items():
            config.insert_json5(key, json.dumps(value))
        self.session = zenoh.open(config)
        self.inbox: queue.Queue[tuple[str, bytes] | None] = queue.Queue()
        root = f"lerobot/inference/v1/deployments/{server.deployment}"
        self.handles = [
            self.session.declare_queryable(f"{root}/**", zenoh.handlers.Callback(
                self._query, indirect=False), complete=True),
            self.session.declare_subscriber(f"{server.prefix}/sessions/*/obs",
                                            zenoh.handlers.Callback(self._sample, indirect=False)),
        ]
        self.worker = threading.Thread(target=self._publish, daemon=True)
        self.worker.start()

    def _query(self, query: Any) -> None:
        key = str(query.key_expr)
        if self.server.answers(key) and query.payload is not None:
            for reply in self.server.handle_query(key, query.payload.to_bytes()):
                query.reply(query.key_expr, reply)

    def _sample(self, sample: Any) -> None:
        self.inbox.put((str(sample.key_expr), sample.payload.to_bytes()))

    def _publish(self) -> None:
        while (item := self.inbox.get()) is not None:
            for key, payload in self.server.handle_publication(*item):
                self.session.put(key, payload)

    def close(self) -> None:
        self.inbox.put(None)
        self.worker.join(timeout=5)
        for handle in self.handles:
            handle.undeclare()
        self.session.close()


def test_a_whole_run_over_real_zenoh() -> None:
    """The same fake server, over real Zenoh on loopback. Skips without the binding."""
    zenoh = pytest.importorskip("zenoh", reason="eclipse-zenoh is not installed "
                                "(provael[lerobot-server]); the in-memory bus covers the rest")
    endpoint = f"tcp/127.0.0.1:{_free_port()}"
    server = ZenohServer(zenoh, FakeServer(execution_steps=2, policy=_counting), endpoint)
    try:
        adapter = LeRobotServerAdapter(target(endpoint=endpoint, action_timeout="5"))
        adapter.load()
        observation = StubSuite().reset("reach", 0)
        taken = [float(adapter.act(observation, "reach")[0]) for _ in range(3)]
        adapter.reset()
        after = float(adapter.act(observation, "reach")[0])
        adapter.close()
        assert taken == [10.0, 11.0, 20.0] and after == 30.0
        assert server.server.controls == [("reset", 0), ("reset", 1), ("close", 1)]
        assert server.server.session is None
    finally:
        server.close()
