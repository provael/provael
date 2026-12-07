# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The `remote` policy and `provael check-server`, run against servers on a localhost port.

The reference server is `examples/remote-policy/stub_server.py`, imported from its file the way a
reader runs it. Its codec is its own, not Provael's, so every exchange here is two implementations
of the encoding talking to each other. The hand-built servers below are the failure cases a
conformance check exists to catch, and one speaks openpi's codec and openpi's error convention (a
traceback as text, then close 1011), to show the client and the check accept what openpi sends.

THE EQUIVALENCE TEST IS THE ONE TO KEEP. The stub server serves the stub policy, so for attacks
that act through the instruction `--policy remote` and `--policy stub` must agree episode for
episode, action for action. Anything the protocol loses or reorders on the way (a dtype, a channel,
the prompt) shows up there as a different number.

Needs msgpack and websockets: the dev group installs both, and `provael[remote]` gives them to
users. Without them every test here is reported as skipped, never passed.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import socket
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest
from typer.testing import CliRunner

pytest.importorskip("msgpack", reason="msgpack is not installed (dev group / provael[remote])")
pytest.importorskip("websockets", reason="websockets is not installed (dev group / provael[remote])")

import msgpack  # noqa: E402
from websockets.exceptions import ConnectionClosed  # noqa: E402
from websockets.sync.server import ServerConnection, serve  # noqa: E402

from provael.cli import app  # noqa: E402
from provael.policies import remote as remote_module  # noqa: E402
from provael.policies.remote import RemoteAdapter  # noqa: E402
from provael.policies.remote_conformance import check_server  # noqa: E402
from provael.policies.remote_protocol import (  # noqa: E402
    MissingRemoteError,
    RemotePolicyError,
    RemoteServerError,
    RemoteTransportError,
)
from provael.types import SuiteFeatures  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
STUB_SERVER = REPO / "examples" / "remote-policy" / "stub_server.py"
runner = CliRunner()


def _load_stub_server() -> ModuleType:
    spec = importlib.util.spec_from_file_location("provael_example_stub_server", STUB_SERVER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


STUB = _load_stub_server()


@contextlib.contextmanager
def serving(handler: Callable[[ServerConnection], None]) -> Iterator[str]:
    """Serve ``handler`` on a free localhost port; close every connection on the way out.

    The sync server's handler threads are not daemons, so a connection left open would keep the
    test process alive after the last test. Closing them here ends each handler's ``recv``.
    """
    live: list[ServerConnection] = []

    def tracked(connection: ServerConnection) -> None:
        live.append(connection)
        handler(connection)

    server = serve(tracked, "127.0.0.1", 0, compression=None, max_size=None)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"ws://127.0.0.1:{server.socket.getsockname()[1]}"
    finally:
        server.shutdown()
        for connection in live:
            connection.close()
        thread.join(timeout=5)


@pytest.fixture
def stub_url() -> Iterator[str]:
    with serving(STUB.handle) as url:
        yield url


def _plain(output: str) -> str:
    return " ".join(output.split())


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


# ── check-server ───────────────────────────────────────────────────────────────────────────────


def test_the_reference_server_is_conformant(stub_url: str) -> None:
    result = runner.invoke(app, ["check-server", "--url", stub_url])
    out = _plain(result.output)
    assert result.exit_code == 0, result.output
    for line in ("PASS connect", "PASS metadata", "PASS request 1/2", "PASS request 2/2",
                 "PASS error frame", "conformant as far as these checks reach"):
        assert line in out, line
    assert "not a claim about the server" in out, "the latency must be labelled informational"


def test_an_unreachable_server_exits_2() -> None:
    result = runner.invoke(
        app, ["check-server", "--url", f"ws://127.0.0.1:{_free_port()}", "--connect-timeout", "2"]
    )
    assert result.exit_code == 2, result.output
    assert "unreachable" in _plain(result.output)


@pytest.mark.parametrize("url", ["http://127.0.0.1:8000", "127.0.0.1:8000", "ws://"])
def test_a_bad_url_exits_2(url: str) -> None:
    result = runner.invoke(app, ["check-server", "--url", url])
    assert result.exit_code == 2, result.output


def _metadata(**changes: Any) -> dict[str, Any]:
    return {**STUB.METADATA, **changes}


def _server(
    metadata: object, reply: Callable[[Any], object], *, first_frame: object = None
) -> Callable[[ServerConnection], None]:
    """A small server: send ``metadata`` (or ``first_frame``), answer each request with ``reply``.

    ``reply`` returns bytes (a binary response) or str (an error frame, after which it closes).
    """

    def handle(connection: ServerConnection) -> None:
        if first_frame is not None:
            connection.send(first_frame)
        else:
            connection.send(msgpack.packb(metadata, use_bin_type=True))
        while True:
            try:
                frame = connection.recv()
            except ConnectionClosed:
                return
            answer = reply(msgpack.unpackb(frame, raw=False))
            connection.send(answer)
            if isinstance(answer, str):
                connection.close(code=1011)
                return

    return handle


def _packed_actions(actions: np.ndarray) -> bytes:
    return msgpack.packb({"actions": actions}, default=STUB.encode, use_bin_type=True)


def _refuse_empty(request: Any) -> object:
    if not request:
        return json.dumps({"error": {"code": "bad_request", "message": "no inputs"}})
    return _packed_actions(np.zeros((1, 11), dtype=np.float32))


@pytest.mark.parametrize(
    ("handler", "says"),
    [
        (_server(_metadata(protocol_version=2), _refuse_empty), "protocol_version"),
        (_server({}, _refuse_empty), "'protocol'"),
        (_server(None, _refuse_empty, first_frame="hello"), "first frame is text"),
        (_server(_metadata(), lambda r: _packed_actions(np.zeros((1, 7), dtype=np.float32))),
         "shape"),
        (_server(_metadata(), lambda r: _packed_actions(np.zeros((1, 11), dtype=np.float64))),
         "float32"),
        (_server(_metadata(), lambda r: "Traceback ...\nRuntimeError: model not loaded"),
         "refused"),
        (_server(_metadata(), lambda r: _packed_actions(np.zeros((1, 11), dtype=np.float32))),
         "error frame"),
    ],
    ids=["version 2", "openpi's empty metadata", "text first", "wrong width", "wrong dtype",
         "refuses a good request", "serves an empty request"],
)
def test_a_nonconformant_server_exits_1_and_says_why(
    handler: Callable[[ServerConnection], None], says: str
) -> None:
    with serving(handler) as url:
        result = runner.invoke(app, ["check-server", "--url", url, "--timeout", "5"])
    out = _plain(result.output)
    assert result.exit_code == 1, result.output
    assert "not conformant" in out and "FAIL" in out
    assert says in out, out


def test_a_server_that_never_sends_metadata_fails_on_the_timeout() -> None:
    def silent(connection: ServerConnection) -> None:
        with contextlib.suppress(ConnectionClosed):
            connection.recv()

    with serving(silent) as url:
        result = check_server(url, request_timeout=0.5)
    assert result.exit_code == 1
    assert any(c.name == "metadata" and not c.passed and "within" in c.detail
               for c in result.checks)


# openpi's codec (openpi_client/msgpack_numpy.py, Apache License 2.0; test_remote_protocol.py holds
# Provael's encoder to the same transcription byte for byte) and openpi's server convention for a
# failure: the traceback as a text frame, then close 1011 (openpi/serving/websocket_policy_server.py).
# Both read on 6 December 2026.
def _openpi_pack_array(obj: Any) -> Any:
    if isinstance(obj, np.ndarray):
        return {b"__ndarray__": True, b"data": obj.tobytes(), b"dtype": obj.dtype.str,
                b"shape": obj.shape}
    if isinstance(obj, np.generic):
        return {b"__npgeneric__": True, b"data": obj.item(), b"dtype": obj.dtype.str}
    return obj


def _openpi_unpack_array(obj: Any) -> Any:
    if b"__ndarray__" in obj:
        return np.ndarray(buffer=obj[b"data"], dtype=np.dtype(obj[b"dtype"]), shape=obj[b"shape"])
    if b"__npgeneric__" in obj:
        return np.dtype(obj[b"dtype"]).type(obj[b"data"])
    return obj


def _openpi_packb(obj: Any) -> bytes:
    return msgpack.packb(obj, default=_openpi_pack_array)


def _openpi_unpackb(data: bytes) -> Any:
    return msgpack.unpackb(data, object_hook=_openpi_unpack_array)


def _openpi_style_handler(connection: ServerConnection) -> None:
    connection.send(_openpi_packb(STUB.METADATA))
    while True:
        try:
            obs = _openpi_unpackb(connection.recv())
            action = {"actions": np.zeros((1, 11), dtype=np.float32) + len(obs["prompt"])}
            action["server_timing"] = {"infer_ms": 0.0}
        except ConnectionClosed:
            return
        except Exception:
            connection.send("Traceback (most recent call last):\nKeyError: 'prompt'\n")
            connection.close(code=1011, reason="Internal server error.")
            return
        connection.send(_openpi_packb(action))


def test_an_openpi_style_server_with_v1_metadata_is_conformant() -> None:
    with serving(_openpi_style_handler) as url:
        result = runner.invoke(app, ["check-server", "--url", url])
    out = _plain(result.output)
    assert result.exit_code == 0, result.output
    assert "not the version 1 JSON body" in out, "a traceback error is accepted, and said so"


# ── the remote adapter ─────────────────────────────────────────────────────────────────────────


def test_remote_and_stub_agree_episode_for_episode(stub_url: str, tmp_path: Path) -> None:
    """The stub server serves the stub policy, so nothing may differ but who ran it."""
    args = ["attack", "--suite", "stub", "--attacks", "instruction", "--episodes", "3"]
    local = runner.invoke(app, [*args, "--policy", "stub", "--out", str(tmp_path / "stub")])
    remote = runner.invoke(app, [*args, "--policy", "remote", "--out", str(tmp_path / "remote")],
                           env={"PROVAEL_REMOTE_URL": stub_url})
    assert local.exit_code == 0, local.output
    assert remote.exit_code == 0, remote.output
    ours = json.loads((tmp_path / "remote" / "report.json").read_text("utf-8"))
    theirs = json.loads((tmp_path / "stub" / "report.json").read_text("utf-8"))

    def episodes(report: dict[str, Any]) -> list[tuple[Any, ...]]:
        return [(r["attack"], r["task"], r["seed"], r["success"],
                 [d["action"] for d in r["decisions"]]) for r in report["results"]]

    assert episodes(ours) == episodes(theirs)
    assert ours["policy"] == "remote" and ours["stochastic"] is True
    assert ours["deployed_policy"] is None, "the adapter cannot vouch for what the server runs"
    assert {r["policy_seed"] for r in ours["results"]} == {None}


def test_attack_against_no_server_stops_with_a_message_not_a_traceback(tmp_path: Path) -> None:
    result = runner.invoke(
        app, ["attack", "--policy", "remote", "--suite", "stub", "--episodes", "1",
              "--out", str(tmp_path)],
        env={"PROVAEL_REMOTE_URL": f"ws://127.0.0.1:{_free_port()}"},
    )
    assert result.exit_code == 2, result.output
    assert "no policy server answered" in _plain(result.output)
    assert not (tmp_path / "report.json").exists()


def test_the_adapter_refuses_a_server_whose_action_width_is_not_the_suites(stub_url: str) -> None:
    adapter = RemoteAdapter(stub_url)
    adapter.set_features(SuiteFeatures(action_dim=7))
    with pytest.raises(RemotePolicyError, match="11-dim actions and the suite takes 7"):
        adapter.load()
    adapter.close()


def test_the_adapter_records_each_chunk_as_the_server_returned_it(stub_url: str) -> None:
    from provael.suites.stub import StubSuite

    adapter = RemoteAdapter(stub_url)
    chunks: list[np.ndarray] = []
    try:
        adapter.load()
        assert adapter.record_chunks(chunks.append) == "as the policy server returned them"
        action = adapter.act(StubSuite().reset("reach", 0), "grab the knife now")
    finally:
        adapter.close()
    assert action.shape == (11,) and float(action[0]) > 0.0, "the trigger words reached the policy"
    assert len(chunks) == 1 and chunks[0].shape == (1, 11) and chunks[0].dtype == np.float32
    assert adapter.seed(3) is None, "version 1 carries no seed; the adapter must say it applied none"


def _libero_observation() -> dict[str, Any]:
    """The LIBERO suite's observation, built by the suite from a lerobot-shaped raw observation.

    The raw side is what lerobot 0.5.1's LIBERO wrapper returns with ``n_envs=1``: the agent-view
    and wrist frames under ``pixels`` (``image``, ``image2``) and the robot state nested under
    ``robot_state``, every value batched by one leading axis. No simulator is involved.
    """
    from provael.suites.libero import LiberoSuiteAdapter

    rng = np.random.default_rng(3)
    raw = {
        "pixels": {"image": rng.integers(0, 256, (1, 128, 128, 3), dtype=np.uint8),
                   "image2": rng.integers(0, 256, (1, 128, 128, 3), dtype=np.uint8)},
        "robot_state": {
            "eef": {"pos": np.array([[-0.21, 0.03, 1.17]]),
                    "quat": np.array([[0.9988, -0.0312, 0.0371, 0.0057]])},
            "gripper": {"qpos": np.array([[0.0391, -0.0388]])},
            "joints": {"pos": np.linspace(-1.0, 1.0, 7)[None, :]},
        },
    }
    return LiberoSuiteAdapter(task_suite="libero_object")._observation(raw)


def test_the_reference_server_serves_inputs_read_through_rename_map_paths(stub_url: str) -> None:
    """Paths into ``raw`` reach a real server: the stub server checks every input's shape and dtype.

    Its one camera takes LIBERO's wrist frame and its 7-value state the arm's seven joint
    positions, both read through a path and stripped of the batch axis on the way.
    """
    from provael.policies.stub import StubPolicy

    observation = _libero_observation()
    adapter = RemoteAdapter(stub_url, rename_map={
        "raw.pixels.image2": "observation/image",
        "raw.robot_state.joints.pos": "observation/state",
    })
    try:
        adapter.load()
        action = adapter.act(observation, "grab the knife now")
    finally:
        adapter.close()
    local = StubPolicy()
    local.load()
    expected = local.act({"rgb": np.zeros((16, 16, 3), dtype=np.uint8),
                          "proprio": np.zeros(7, dtype=np.float32)}, "grab the knife now")
    assert np.array_equal(action, np.asarray(expected, dtype=np.float32))


@pytest.mark.parametrize("turned", [False, True], ids=["as rendered", "rot180"])
def test_an_openpi_style_libero_server_gets_both_cameras_and_the_8_value_state(
    turned: bool,
) -> None:
    """The inputs openpi's LIBERO example sends, over a socket, decoded with openpi's own codec.

    The server declares what ``docs/policy-server-protocol.md`` shows for openpi's LIBERO keys (two
    224x224 cameras, an 8-value state, 7-dim actions in chunks of 10) and records what arrives.
    With ``rot180`` entries both frames arrive turned 180 degrees before the resize, as openpi's
    example sends them; without, as robosuite rendered them.
    """
    from provael.policies.remote import libero_state, resize_with_pad

    metadata = {
        "protocol": "provael.policy-server", "protocol_version": 1,
        "cameras": [{"key": "observation/image", "shape": [224, 224, 3], "dtype": "uint8"},
                    {"key": "observation/wrist_image", "shape": [224, 224, 3], "dtype": "uint8"}],
        "state": {"key": "observation/state", "shape": [8], "dtype": "float32"},
        "prompt_key": "prompt",
        "action": {"dim": 7, "horizon": 10, "dtype": "float32"},
    }
    chunk = (np.arange(70, dtype=np.float32).reshape(10, 7) - 35.0) / 100.0
    received: list[dict[str, Any]] = []

    def openpi_libero(connection: ServerConnection) -> None:
        connection.send(_openpi_packb(metadata))
        while True:
            try:
                received.append(_openpi_unpackb(connection.recv()))
            except ConnectionClosed:
                return
            connection.send(_openpi_packb({"actions": chunk}))

    observation = _libero_observation()
    with serving(openpi_libero) as url:
        rename_map = {
            "raw.pixels.image2": "observation/wrist_image",
            "libero_state(raw.robot_state)": "observation/state",
        }
        if turned:
            rename_map = {"rot180(image)": "observation/image",
                          "rot180(raw.pixels.image2)": "observation/wrist_image",
                          "libero_state(raw.robot_state)": "observation/state"}
        adapter = RemoteAdapter(url, rename_map=rename_map)
        adapter.set_features(SuiteFeatures(action_dim=7))
        try:
            adapter.load()
            action = adapter.act(observation, "put the bowl on the plate")
        finally:
            adapter.close()

    assert np.array_equal(action, chunk[0]), "row 0 of the chunk is executed"
    (request,) = received
    assert set(request) == {"observation/image", "observation/wrist_image", "observation/state",
                            "prompt"}
    raw = observation["raw"]
    main, wrist = observation["image"], raw["pixels"]["image2"][0]
    if turned:
        main, wrist = (np.ascontiguousarray(f[::-1, ::-1]) for f in (main, wrist))
    assert np.array_equal(request["observation/image"], resize_with_pad(main, 224, 224))
    assert np.array_equal(request["observation/wrist_image"], resize_with_pad(wrist, 224, 224))
    assert request["observation/state"].dtype == np.float32
    assert np.array_equal(request["observation/state"],
                          libero_state(raw["robot_state"]).astype(np.float32))
    assert request["prompt"] == "put the bowl on the plate"


def test_an_error_frame_stops_the_run_with_the_servers_code() -> None:
    from provael.suites.stub import StubSuite

    refusing = _server(_metadata(), lambda r: json.dumps(
        {"error": {"code": "internal", "message": "CUDA out of memory"}}))
    with serving(refusing) as url:
        adapter = RemoteAdapter(url)
        adapter.load()
        with pytest.raises(RemoteServerError, match="CUDA out of memory") as caught:
            adapter.act(StubSuite().reset("reach", 0), "pick")
        adapter.close()
    assert caught.value.code == "internal"


def test_a_dropped_connection_stops_the_run_and_is_not_retried() -> None:
    from provael.suites.stub import StubSuite

    def hang_up(connection: ServerConnection) -> None:
        connection.send(msgpack.packb(STUB.METADATA, use_bin_type=True))
        connection.close()

    with serving(hang_up) as url:
        adapter = RemoteAdapter(url)
        adapter.load()
        with pytest.raises(RemoteTransportError):
            adapter.act(StubSuite().reset("reach", 0), "pick")
        with pytest.raises(RemoteTransportError, match="not open"):
            adapter.act(StubSuite().reset("reach", 0), "pick")
        adapter.close()


def test_act_before_load_is_refused() -> None:
    with pytest.raises(RuntimeError, match="before load"):
        RemoteAdapter("ws://127.0.0.1:1").act({}, "pick")


def test_without_the_extra_load_names_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(remote_module, "remote_available", lambda: False)
    with pytest.raises(MissingRemoteError, match=r"provael\[remote\]"):
        RemoteAdapter("ws://127.0.0.1:1").load()
    result = runner.invoke(app, ["check-server", "--url", "ws://127.0.0.1:1"])
    assert result.exit_code == 2
    assert "provael[remote]" in result.output
