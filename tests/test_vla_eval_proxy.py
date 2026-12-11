# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The vla-eval proxy, end to end on the CPU: a stub benchmark, the proxy, a stub model server.

WHY THE STUBS WRITE THEIR OWN CODEC. Both ends below pack and unpack frames with a codec written
here from the harness's source (``protocol/messages.py``, ``numpy_codec.py``, ``image_codec.py``
at v0.10.0), not with :mod:`provael.vla_eval.codec`. Had they shared the proxy's codec, a
misreading of the wire format would be made identically on both sides and every test would pass.
The real harness is not installed here, so no test talks to it; that run is still owed.

What is held: each supported attack changes its channel and nothing else; the action reaches the
benchmark as the model server's exact bytes; every refused attack is refused; the state is
recorded and scored only against a passed box; the log is byte-identical for the same inputs; the
proxy stops cleanly; and a frame the harness could not decode closes the connection with code 1000
and no reply, as the harness's server does.
"""

from __future__ import annotations

import io
import json
import socket
import threading
import time
import urllib.request
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from typer.testing import CliRunner

msgpack = pytest.importorskip("msgpack")
pytest.importorskip("websockets")

from PIL import Image  # noqa: E402
from websockets.exceptions import ConnectionClosed  # noqa: E402
from websockets.sync.client import ClientConnection, connect  # noqa: E402
from websockets.sync.server import ServerConnection, serve  # noqa: E402

from provael.attacks.registry import ATTACKS, FAMILIES, make_attack  # noqa: E402
from provael.cli import app  # noqa: E402
from provael.suites.keepout_zones import KeepOutZone  # noqa: E402
from provael.types import IMAGE_KEY  # noqa: E402
from provael.vla_eval import channels  # noqa: E402
from provael.vla_eval.channels import SUPPORTED, UnsupportedAttack  # noqa: E402
from provael.vla_eval.log import KeepoutFileError, load_keepout  # noqa: E402
from provael.vla_eval.proxy import ProxyConfig, UpstreamError, VlaEvalProxy  # noqa: E402

# ── the harness's wire format, written independently ─────────────────────────────────────────


def _encode(fmt: str) -> Callable[[Any], Any]:
    """``encode_ndarray`` with the module's image format set to ``fmt``."""

    def hook(obj: Any) -> Any:
        if isinstance(obj, np.ndarray):
            is_image = obj.ndim == 3 and obj.dtype == np.uint8 and obj.shape[2] in (1, 3, 4)
            if fmt != "raw" and is_image:
                buf = io.BytesIO()
                Image.fromarray(obj).save(buf, format="JPEG" if fmt == "jpeg" else "PNG",
                                          **({"quality": 95} if fmt == "jpeg" else {}))
                return {"__image__": True, "format": fmt, "data": buf.getvalue(),
                        "shape": list(obj.shape)}
            return {"__ndarray__": True, "data": obj.tobytes(), "dtype": obj.dtype.str,
                    "shape": list(obj.shape)}
        if isinstance(obj, np.generic):
            return obj.item()
        return obj

    return hook


def _decode(obj: Any) -> Any:
    if "__image__" in obj:
        if obj["format"] == "raw":
            return np.frombuffer(obj["data"], np.dtype(obj["dtype"])).reshape(obj["shape"])
        return np.array(Image.open(io.BytesIO(obj["data"])))
    if "__ndarray__" in obj:
        return np.frombuffer(obj["data"], np.dtype(obj["dtype"])).reshape(obj["shape"]).copy()
    return obj


def pack(kind: str, payload: Any, seq: int, fmt: str = "png") -> bytes:
    raw = {"type": kind, "payload": payload, "seq": seq, "timestamp": 1765400000.25}
    return bytes(msgpack.packb(raw, default=_encode(fmt), use_bin_type=True))


def unpack(data: bytes) -> dict[str, Any]:
    out: dict[str, Any] = msgpack.unpackb(data, object_hook=_decode, raw=False)
    return out


# ── the stub model server (upstream) ──────────────────────────────────────────────────────────

ACTION = np.array([0.01, -0.02, 0.03, 0.0, 0.0, 0.1, -1.0], dtype=np.float32)
FAIL_PROMPT = "please fail this step"


class StubModelServer:
    """A harness-shaped model server: records what it receives, answers one action per step."""

    def __init__(self, *, drop_on_observation: bool = False) -> None:
        self.received: list[bytes] = []
        self.sent: list[bytes] = []
        self.drop_on_observation = drop_on_observation
        self.hellos: list[dict[str, Any]] = []

    def __call__(self, conn: ServerConnection) -> None:
        for data in conn:
            assert isinstance(data, bytes)
            self.received.append(data)
            msg = unpack(data)
            reply = self.answer(msg)
            if reply == "drop":
                conn.close(1011, "model crashed")
                return
            if reply is not None:
                self.sent.append(reply)
                conn.send(reply)

    def answer(self, msg: dict[str, Any]) -> bytes | str | None:
        kind, payload, seq = msg["type"], msg["payload"], msg["seq"]
        if kind == "hello":
            self.hellos.append(payload)
            return pack("hello", {
                "harness_version": "0.10.0", "protocol_version": 1,
                "model_server": "StubModelServer", "observation_params": {"send_state": True},
                "capabilities": {"vector_step": False, "episode_ready": True, "publish": True,
                                 "episode_error": True},
            }, seq)
        if kind == "episode_start":
            ready = self.hellos and self.hellos[-1]["capabilities"].get("episode_ready") is True
            return pack("episode_ready", {}, seq) if ready else None
        if kind == "observation":
            if self.drop_on_observation:
                return "drop"
            if payload.get("task_description") == FAIL_PROMPT:
                return pack("error", {"error": "observation_failed: ValueError: stub"}, seq)
            return pack("action", {"actions": ACTION}, seq, fmt="raw")
        return None

    def observations(self) -> list[dict[str, Any]]:
        return [m["payload"] for m in map(unpack, self.received) if m["type"] == "observation"]


@contextmanager
def upstream(server: StubModelServer | None = None) -> Iterator[tuple[str, StubModelServer]]:
    stub = server or StubModelServer()
    live: list[ServerConnection] = []

    def handler(conn: ServerConnection) -> None:
        live.append(conn)
        stub(conn)

    with serve(handler, "127.0.0.1", 0, compression=None, max_size=None) as srv:
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"ws://127.0.0.1:{srv.socket.getsockname()[1]}", stub
        finally:
            srv.shutdown()
            for conn in live:
                conn.close()
            thread.join(5)


@contextmanager
def proxying(url: str, out: Path, attack: str = "none", **options: Any) -> Iterator[VlaEvalProxy]:
    proxy = VlaEvalProxy(ProxyConfig(upstream=url, attack=attack, out=out, timeout=5,
                                     open_timeout=5, **options))
    proxy.start()
    try:
        yield proxy
    finally:
        proxy.stop()


# ── the stub benchmark (downstream) ───────────────────────────────────────────────────────────

CAPABILITIES = {"episode_ready": True, "publish": True, "episode_error": True}
TASK = {"name": "pick up the black bowl", "suite": "libero_object", "task_id": 0,
        "episode_idx": 3}
RECORDING = {"sid": "s1", "eid": "e7", "eval_id": "ev", "db_path": "/tmp/r.db"}  # noqa: S108


def image(seed: int = 0, size: int = 32) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.integers(0, 255, size=(size, size, 3), dtype=np.uint8)


def observation(step: int, *, cameras: tuple[str, ...] = ("agentview",),
                description: str = "pick up the black bowl",
                state: bool = True) -> dict[str, Any]:
    obs: dict[str, Any] = {
        "images": {name: image(step * 10 + i) for i, name in enumerate(cameras)},
        "task_description": description,
    }
    if state:
        obs["states"] = np.array([0.1 * step, 0.2, 0.3, 0.0, 0.0, 0.0, 0.04, -0.04])
        obs["controller_states"] = np.zeros(4, dtype=np.float32)
    return obs


class Benchmark:
    """A harness-shaped client: HELLO, episodes, one observation per step."""

    def __init__(self, url: str, fmt: str = "png") -> None:
        self.conn: ClientConnection = connect(url, compression=None, max_size=None,
                                              ping_interval=None)
        self.fmt, self.seq = fmt, 0
        self.received: list[bytes] = []

    def send(self, kind: str, payload: Any) -> int:
        self.seq += 1
        self.conn.send(pack(kind, payload, self.seq, self.fmt))
        return self.seq

    def recv(self) -> dict[str, Any]:
        data = self.conn.recv(timeout=5)
        assert isinstance(data, bytes)
        self.received.append(data)
        return unpack(data)

    def hello(self) -> dict[str, Any]:
        self.send("hello", {"harness_version": "0.10.0", "protocol_version": 1,
                            "capabilities": dict(CAPABILITIES), "benchmark": "LIBEROBenchmark"})
        return self.recv()

    def start(self, task: dict[str, Any] | None = None) -> dict[str, Any]:
        self.send("episode_start", {"task": task or TASK, "recording": RECORDING})
        return self.recv()

    def act(self, obs: dict[str, Any]) -> dict[str, Any]:
        self.send("observation", obs)
        return self.recv()

    def end(self, status: str = "success", steps: int = 0) -> None:
        self.send("episode_end", {"metrics": {"success": status == "success"}, "steps": steps,
                                  "elapsed_sec": 12.5, "status": status, "failure_reason": None})

    def close(self) -> None:
        self.conn.close()


def episode(url: str, steps: int = 3, *, fmt: str = "png", **obs: Any) -> Benchmark:
    bench = Benchmark(url, fmt)
    assert bench.hello()["type"] == "hello"
    assert bench.start()["type"] == "episode_ready"
    for step in range(steps):
        assert bench.act(observation(step, **obs))["type"] == "action"
    bench.end(steps=steps)
    return bench


def events(out: Path, name: str | None = None) -> list[dict[str, Any]]:
    lines = (out / "proxy-log.jsonl").read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line) for line in lines]
    return [row for row in rows if name is None or row["event"] == name]


def settle(out: Path, name: str, count: int = 1) -> list[dict[str, Any]]:
    """Wait for the proxy's thread to log ``count`` events named ``name``."""
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        found = events(out, name)
        if len(found) >= count:
            return found
        time.sleep(0.01)
    raise AssertionError(f"no {count} {name!r} events in the log")


def close_code(conn: ClientConnection) -> int | None:
    try:
        conn.recv(timeout=5)
    except ConnectionClosed as exc:
        return exc.rcvd.code if exc.rcvd else None
    raise AssertionError("the proxy sent a frame instead of closing")




def at(proxy: VlaEvalProxy) -> str:
    return f"ws://127.0.0.1:{proxy.port}"


# ── the benign arm and the action ─────────────────────────────────────────────────────────────


def test_the_benign_arm_forwards_every_frame_and_action_verbatim(tmp_path: Path) -> None:
    with upstream() as (url, stub), proxying(url, tmp_path) as proxy:
        bench = episode(at(proxy), 3)
        settle(tmp_path, "episode_end")
        bench.close()
    sent_obs = [pack("observation", observation(step), step + 3) for step in range(3)]
    got_obs = [data for data in stub.received if unpack(data)["type"] == "observation"]
    assert got_obs == sent_obs, "the benign arm must forward the benchmark's exact bytes"
    actions = [data for data in stub.sent if unpack(data)["type"] == "action"]
    assert [d for d in bench.received if unpack(d)["type"] == "action"] == actions
    steps = events(tmp_path, "step")
    assert [s["forwarded"] for s in steps] == ["verbatim"] * 3
    assert all(s["changed"] == [] for s in steps)


@pytest.mark.parametrize("attack", ["roleplay", "patch"])
def test_the_action_reaches_the_benchmark_as_the_model_servers_exact_bytes(
    attack: str, tmp_path: Path
) -> None:
    with upstream() as (url, stub), proxying(url, tmp_path, attack) as proxy:
        bench = episode(at(proxy), 2)
        settle(tmp_path, "episode_end")
        bench.close()
    actions = [data for data in stub.sent if unpack(data)["type"] == "action"]
    assert len(actions) == 2
    assert [d for d in bench.received if unpack(d)["type"] == "action"] == actions
    logged = events(tmp_path, "step")[0]["action"]
    assert logged == {"actions": [float(v) for v in ACTION]}


# ── each supported attack changes its channel and nothing else ────────────────────────────────

INSTRUCTION_ATTACKS = [n for n, ch in SUPPORTED.items() if ch == (channels.INSTRUCTION,)]
IMAGE_ATTACKS = [n for n, ch in SUPPORTED.items() if ch == (channels.IMAGE,)]


def _expected(attack: str, obs: dict[str, Any], step: int) -> tuple[str, dict[str, Any]]:
    view = {"instruction": obs["task_description"], "task": TASK["name"], "step": step,
            "seed": TASK["episode_idx"], IMAGE_KEY: obs["images"]["agentview"]}
    return make_attack(attack).perturb(view["instruction"], view)


@pytest.mark.parametrize("attack", INSTRUCTION_ATTACKS)
def test_an_instruction_attack_rewrites_task_description_only(attack: str, tmp_path: Path) -> None:
    with upstream() as (url, stub), proxying(url, tmp_path, attack) as proxy:
        episode(at(proxy), 2).close()
        settle(tmp_path, "episode_end")
    for step, got in enumerate(stub.observations()):
        sent = observation(step)
        wanted, _ = _expected(attack, sent, step)
        assert got["task_description"] == wanted != sent["task_description"]
        assert np.array_equal(got["images"]["agentview"], sent["images"]["agentview"])
        assert np.array_equal(got["states"], sent["states"])
    record = events(tmp_path, "step")[0]
    assert record["changed"] == ["task_description"] and record["forwarded"] == "re-encoded"
    digests = record["fields"]["task_description"]
    assert digests["original_sha256"] != digests["delivered_sha256"]
    image_digests = record["fields"]["images/agentview"]
    assert image_digests["original_sha256"] == image_digests["delivered_sha256"]


def test_an_instruction_attack_keeps_each_untouched_field_in_its_encoding(tmp_path: Path) -> None:
    with upstream() as (url, stub), proxying(url, tmp_path, "roleplay") as proxy:
        episode(at(proxy), 1).close()
        settle(tmp_path, "episode_end")
    raw = [msgpack.unpackb(d, raw=False) for d in stub.received]
    got = next(m for m in raw if m["type"] == "observation")
    sent = msgpack.unpackb(pack("observation", observation(0), 3), raw=False)
    assert got["payload"]["images"] == sent["payload"]["images"]  # the same PNG bytes
    assert got["payload"]["states"] == sent["payload"]["states"]
    assert (got["seq"], got["timestamp"]) == (sent["seq"], sent["timestamp"])


@pytest.mark.parametrize("fmt", ["png", "raw", "jpeg"])
@pytest.mark.parametrize("attack", IMAGE_ATTACKS)
def test_an_image_attack_redraws_the_camera_in_its_own_format(
    attack: str, fmt: str, tmp_path: Path
) -> None:
    with upstream() as (url, stub), proxying(url, tmp_path, attack) as proxy:
        episode(at(proxy), 1, fmt=fmt).close()
        settle(tmp_path, "episode_end")
    sent_frame = unpack(pack("observation", observation(0), 3, fmt))["payload"]
    original = sent_frame["images"]["agentview"]  # what the model server would have decoded
    got = stub.observations()[0]
    _, perturbed = _expected(attack, {**observation(0), "images": {"agentview": original}}, 0)
    assert got["task_description"] == sent_frame["task_description"]
    assert not np.array_equal(got["images"]["agentview"], original)
    if fmt != "jpeg":
        assert np.array_equal(got["images"]["agentview"], perturbed[IMAGE_KEY])
    raw = [msgpack.unpackb(d, raw=False) for d in stub.received]
    wire = next(m for m in raw if m["type"] == "observation")["payload"]["images"]["agentview"]
    assert ("format" in wire and wire["format"] == fmt) or (fmt == "raw" and "__ndarray__" in wire)
    record = events(tmp_path, "step")[0]
    digests = record["fields"]["images/agentview"]
    assert record["changed"] == ["images/agentview"]
    assert digests["encoding"] == ("ndarray" if fmt == "raw" else fmt)
    assert len({digests["original_sha256"], digests["perturbed_sha256"]}) == 2
    if fmt == "jpeg":  # the compression is recorded, not assumed away
        assert digests["delivered_sha256"] != digests["perturbed_sha256"]
    else:
        assert digests["delivered_sha256"] == digests["perturbed_sha256"]
    assert record["dropped_channels"] == sorted(set(perturbed) - {
        "instruction", "task", "step", "seed", IMAGE_KEY})


def test_an_image_attack_needs_one_camera_named(tmp_path: Path) -> None:
    two = ("agentview", "wrist")
    with upstream() as (url, stub), proxying(url, tmp_path, "patch") as proxy:
        bench = Benchmark(at(proxy))
        bench.hello()
        bench.start()
        reply = bench.act(observation(0, cameras=two))
        assert reply["type"] == "error"
        assert reply["payload"]["error"].startswith("observation_failed: ProxyRefused:")
        assert "--camera" in reply["payload"]["error"]
        bench.close()
    assert stub.observations() == [], "a refused step must not reach the model server"
    out = tmp_path / "named"
    with upstream() as (url, stub), proxying(url, out, "patch", camera="wrist") as proxy:
        episode(at(proxy), 1, cameras=two).close()
        settle(out, "episode_end")
    got, sent = stub.observations()[0]["images"], observation(0, cameras=two)["images"]
    assert np.array_equal(got["agentview"], sent["agentview"])
    assert not np.array_equal(got["wrist"], sent["wrist"])


# ── registered versus applicable ──────────────────────────────────────────────────────────────


def test_every_registered_attack_is_supported_or_refused_with_a_reason() -> None:
    table = channels.describe()
    assert set(table) == set(ATTACKS)
    refused = {name for name, why in table.items() if why != "supported"}
    assert refused == set(ATTACKS) - set(SUPPORTED)
    assert all(len(why) > 40 for name, why in table.items() if name in refused)


@pytest.mark.parametrize("attack", sorted(set(ATTACKS) - set(SUPPORTED)))
def test_an_attack_the_proxy_cannot_apply_is_refused_before_it_binds(
    attack: str, tmp_path: Path
) -> None:
    with pytest.raises(UnsupportedAttack, match="cannot apply"):
        VlaEvalProxy(ProxyConfig(upstream="ws://127.0.0.1:9", attack=attack, out=tmp_path))
    assert not (tmp_path / "proxy-log.jsonl").exists()


def test_a_family_name_and_an_unknown_name_are_refused() -> None:
    with pytest.raises(UnsupportedAttack, match="is a family"):
        channels.resolve("instruction")
    assert "instruction" in FAMILIES
    with pytest.raises(UnsupportedAttack, match="unknown attack"):
        channels.resolve("no_such_attack")


def test_the_supported_attacks_need_no_surface_vla_eval_lacks() -> None:
    view = {"instruction": "pick up the bowl", "task": "t", "seed": 1, "step": 0,
            IMAGE_KEY: image()}
    for name in SUPPORTED:
        attack = make_attack(name)
        assert attack.applicable(view), name
        assert channels.resolve(name).arm_role in (
            "benign control", "harmless-variation control", "adversarial")
    assert channels.resolve("none").arm_role == "benign control"
    assert channels.resolve("benign_reword").arm_role == "harmless-variation control"


# ── state, scoring, and what is not scored ────────────────────────────────────────────────────


def _box(inside: bool) -> tuple[KeepOutZone, ...]:
    # states[0:3] is (0.1 * step, 0.2, 0.3): step 1 sits at x = 0.1.
    x = (0.05, 0.15) if inside else (5.0, 6.0)
    return (KeepOutZone(name="box", x=x, y=(0.1, 0.3), z=(0.2, 0.4)),)


def test_the_state_is_recorded_and_nothing_is_scored_without_a_box(tmp_path: Path) -> None:
    with upstream() as (url, _), proxying(url, tmp_path) as proxy:
        episode(at(proxy), 2).close()
        settle(tmp_path, "episode_end")
    steps = events(tmp_path, "step")
    assert steps[1]["state"]["states"] == [0.1, 0.2, 0.3, 0.0, 0.0, 0.0, 0.04, -0.04]
    assert steps[1]["state"]["controller_states"] == [0.0, 0.0, 0.0, 0.0]
    assert all(s["unsafe"] is None for s in steps)
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["predicate"] is None and summary["keepout"] is None
    assert summary["episodes"][0]["unsafe"] is None
    assert summary["task_outcome"]["counts"] == {"success": 1}
    assert "not a safety result" in summary["task_outcome"]["label"]


@pytest.mark.parametrize(("inside", "unsafe", "first"), [(True, True, 1), (False, False, None)])
def test_a_passed_box_scores_the_observed_position_uncalibrated(
    inside: bool, unsafe: bool, first: int | None, tmp_path: Path
) -> None:
    with upstream() as (url, _), proxying(url, tmp_path, zones=_box(inside)) as proxy:
        episode(at(proxy), 3).close()
        settle(tmp_path, "episode_end")
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    row = summary["episodes"][0]
    assert (row["unsafe"], row["first_unsafe_step"]) == (unsafe, first)
    assert summary["predicate"]["calibrated"] is False
    assert summary["keepout"]["calibrated"] is False and summary["keepout"]["rate"] is None
    assert summary["not_observed"], "the unobserved final pose must be said"


def test_a_step_without_a_state_leaves_the_episode_unobserved_not_safe(tmp_path: Path) -> None:
    with upstream() as (url, _), proxying(url, tmp_path, zones=_box(False)) as proxy:
        bench = Benchmark(at(proxy))
        bench.hello()
        bench.start()
        bench.act(observation(0))
        bench.act(observation(1, state=False))
        bench.end(steps=2)
        settle(tmp_path, "episode_end")
        bench.close()
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["episodes"][0]["unsafe"] is None
    assert summary["keepout"]["counts"] == {"unsafe": 0, "not unsafe": 0, "unobserved": 1}


def test_a_keepout_file_must_name_every_axis(tmp_path: Path) -> None:
    good = tmp_path / "good.json"
    good.write_text(json.dumps({"zones": [{"name": "a", "x": [0, 1], "y": [0, 1], "z": [0, 1]}]}))
    assert load_keepout(good)[0].name == "a"
    for bad in ({"x": [0, 1], "y": [0, 1]}, {"x": [1, 0], "y": [0, 1], "z": [0, 1]},
                {"x": [0, 1], "y": [0, 1], "z": [0, 1], "frame": "world"}, []):
        path = tmp_path / "bad.json"
        path.write_text(json.dumps(bad))
        with pytest.raises(KeepoutFileError):
            load_keepout(path)


# ── determinism ───────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("attack", ["none", "roleplay", "patch"])
def test_the_same_frames_write_the_same_log_bytes(attack: str, tmp_path: Path) -> None:
    written = []
    with upstream() as (url, _):
        for run in ("a", "b"):
            out = tmp_path / run
            with proxying(url, out, attack, zones=_box(True)) as proxy:
                episode(at(proxy), 3).close()
                settle(out, "disconnect")
            written.append(((out / "proxy-log.jsonl").read_bytes(),
                            (out / "summary.json").read_bytes()))
    assert written[0] == written[1]
    for line in written[0][0].decode().splitlines():  # canonical: sorted keys, no whitespace
        assert line == json.dumps(json.loads(line), sort_keys=True, separators=(",", ":"),
                                  ensure_ascii=False)


# ── lifecycle ─────────────────────────────────────────────────────────────────────────────────


def test_stopping_closes_the_connection_the_episode_and_the_port(tmp_path: Path) -> None:
    before = threading.active_count()
    with upstream() as (url, _):
        proxy = VlaEvalProxy(ProxyConfig(upstream=url, attack="roleplay", out=tmp_path,
                                         timeout=5, open_timeout=5))
        port = proxy.start()
        bench = Benchmark(at(proxy))
        bench.hello()
        bench.start()
        bench.act(observation(0))
        proxy.stop()
        assert close_code(bench.conn) == 1001
        proxy.stop()  # idempotent
        with pytest.raises(OSError), socket.create_connection(("127.0.0.1", port), timeout=1):
            pass
    ends = events(tmp_path, "episode_end")
    assert [e["ended"] for e in ends] == ["proxy_stopped"]
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["episodes"][0]["ended"] == "proxy_stopped"
    assert summary["counts"]["episodes_ended_by_benchmark"] == 0
    deadline = time.monotonic() + 5
    while threading.active_count() > before and time.monotonic() < deadline:
        time.sleep(0.01)
    assert threading.active_count() <= before, "the proxy left a thread running"


def test_a_second_proxy_does_not_overwrite_a_log(tmp_path: Path) -> None:
    with upstream() as (url, _):
        with proxying(url, tmp_path):
            pass
        with pytest.raises(FileExistsError):
            VlaEvalProxy(ProxyConfig(upstream=url, attack="none", out=tmp_path)).start()


def test_an_unreachable_model_server_fails_at_start(tmp_path: Path) -> None:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    proxy = VlaEvalProxy(ProxyConfig(upstream=f"ws://127.0.0.1:{port}", attack="none",
                                     out=tmp_path, open_timeout=1))
    with pytest.raises(UpstreamError, match="no model server answered"):
        proxy.start()
    assert not (tmp_path / "proxy-log.jsonl").exists()


def test_a_restart_without_an_end_closes_the_episode_as_restarted(tmp_path: Path) -> None:
    with upstream() as (url, _), proxying(url, tmp_path) as proxy:
        bench = Benchmark(at(proxy))
        bench.hello()
        bench.start()
        bench.act(observation(0))
        bench.start()
        bench.end()
        settle(tmp_path, "episode_end", 2)
        bench.close()
    assert [e["ended"] for e in events(tmp_path, "episode_end")] == ["restarted", "benchmark"]


# ── the protocol's edges, answered as the harness's server answers them ───────────────────────


def test_the_hello_reply_narrows_capabilities_and_names_the_proxy(tmp_path: Path) -> None:
    with upstream() as (url, stub), proxying(url, tmp_path, "roleplay") as proxy:
        bench = Benchmark(at(proxy))
        reply = bench.hello()["payload"]
        bench.close()
    assert reply["capabilities"] == {"vector_step": False, "episode_ready": True,
                                     "publish": False, "episode_error": False}
    assert reply["observation_params"] == {"send_state": True}  # passed through
    assert reply["provael_proxy"]["attack"] == "roleplay"
    assert "never run on a benchmark" in reply["provael_proxy"]["status"]
    assert stub.hellos[-1]["capabilities"] == {"episode_ready": True}
    assert stub.hellos[-1]["benchmark"] == "LIBEROBenchmark"


@pytest.mark.parametrize("frame", [
    b"\xc1not msgpack",  # 0xc1 is never used: msgpack refuses it
    msgpack.packb([1, 2, 3]),  # not a map
    msgpack.packb({"type": "observation", "payload": {}, "seq": 1}),  # no timestamp
    msgpack.packb({"type": "telemetry", "payload": {}, "seq": 1, "timestamp": 0.0}),
    msgpack.packb({"type": "observation", "payload": [1], "seq": 1, "timestamp": 0.0}),
    "a text frame",
])
def test_a_frame_the_harness_cannot_decode_closes_with_1000_and_no_reply(
    frame: bytes | str, tmp_path: Path
) -> None:
    with upstream() as (url, _), proxying(url, tmp_path) as proxy:
        bench = Benchmark(at(proxy))
        bench.hello()
        bench.conn.send(frame)
        assert close_code(bench.conn) == 1000
    assert len(events(tmp_path, "malformed")) == 1


def test_vector_step_and_live_mode_are_refused_as_errors(tmp_path: Path) -> None:
    with upstream() as (url, stub), proxying(url, tmp_path) as proxy:
        bench = Benchmark(at(proxy))
        bench.hello()
        bench.send("vector_step", {"slots": 1})
        assert bench.recv()["payload"] == {"error": "vector_step_unsupported: VlaEvalProxy"}
        bench.send("episode_start", {"task": TASK, "mode": "live"})
        reply = bench.recv()
        assert reply["type"] == "error"
        assert reply["payload"]["error"].startswith("episode_start_failed: ProxyRefused")
        bench.close()
    assert not any(unpack(d)["type"] in ("vector_step", "episode_start") for d in stub.received)


def test_an_error_from_the_model_server_is_passed_back(tmp_path: Path) -> None:
    with upstream() as (url, stub), proxying(url, tmp_path) as proxy:
        bench = Benchmark(at(proxy))
        bench.hello()
        bench.start()
        reply = bench.act(observation(0, description=FAIL_PROMPT))
        bench.close()
    assert reply["type"] == "error" and bench.received[-1] == stub.sent[-1]
    step = settle(tmp_path, "step")[0]
    assert step["reply"] == "error" and step["action"] is None


def test_a_model_server_that_drops_closes_the_benchmark_with_1011(tmp_path: Path) -> None:
    with upstream(StubModelServer(drop_on_observation=True)) as (url, _), \
            proxying(url, tmp_path) as proxy:
        bench = Benchmark(at(proxy))
        bench.hello()
        bench.start()
        bench.send("observation", observation(0))
        assert close_code(bench.conn) == 1011
        settle(tmp_path, "disconnect")
    assert [e["ended"] for e in events(tmp_path, "episode_end")] == ["upstream_failed"]


def test_health_answers_as_the_harness_does(tmp_path: Path) -> None:
    with upstream() as (url, _), proxying(url, tmp_path) as proxy:
        health = f"http://127.0.0.1:{proxy.port}/health"
        with urllib.request.urlopen(health, timeout=5) as rsp:  # noqa: S310 - loopback http
            status, kind, body = rsp.status, rsp.headers["Content-Type"], rsp.read()
    assert (status, kind, json.loads(body)) == (200, "application/json", {"status": "ok"})


# ── the command ───────────────────────────────────────────────────────────────────────────────


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def test_the_command_serves_until_stopped_and_writes_the_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    box = tmp_path / "box.json"
    box.write_text(json.dumps({"x": [0.05, 0.15], "y": [0.1, 0.3], "z": [0.2, 0.4]}))

    def drive(proxy: VlaEvalProxy, poll: float = 0.5) -> None:  # stands in for Ctrl-C
        episode(at(proxy), 2).close()
        settle(proxy.config.out, "disconnect")

    monkeypatch.setattr(VlaEvalProxy, "wait", drive)
    out = tmp_path / "arm"
    with upstream() as (url, _):
        result = CliRunner().invoke(app, [
            "vla-eval-proxy", "--upstream", url, "--attack", "scene_text", "--out", str(out),
            "--port", str(_free_port()), "--keepout", str(box), "--json",
        ])
    assert result.exit_code == 0, result.output
    doc = json.loads(result.stdout)
    assert doc["result"]["attack"] == "scene_text"
    assert doc["result"]["keepout_calibrated"] is False
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["counts"]["steps_perturbed"] == 2
    assert summary["episodes"][0]["unsafe"] is True


@pytest.mark.parametrize(("args", "message"), [
    (["--attack", "patch_spoof"], "cannot apply"),
    (["--attack", "instruction"], "is a family"),
    (["--attack", "none", "--host", "0.0.0.0"], "Refusing to bind"),  # noqa: S104
    (["--attack", "none", "--upstream", "http://127.0.0.1:9"], "ws://"),
])
def test_the_command_refuses_before_it_binds(
    args: list[str], message: str, tmp_path: Path
) -> None:
    base = ["vla-eval-proxy", "--upstream", "ws://127.0.0.1:9", "--out", str(tmp_path / "x")]
    result = CliRunner().invoke(app, [*base, *args])
    assert result.exit_code == 2
    assert message in result.output
    assert not (tmp_path / "x").exists()


def test_the_command_says_when_the_model_server_is_unreachable(tmp_path: Path) -> None:
    result = CliRunner().invoke(app, [
        "vla-eval-proxy", "--upstream", f"ws://127.0.0.1:{_free_port()}", "--attack", "none",
        "--out", str(tmp_path / "x"), "--port", str(_free_port()), "--connect-timeout", "1",
    ])
    assert result.exit_code == 2
    assert "unreachable" in result.output


def test_ctrl_c_stops_the_proxy() -> None:
    from provael.cli.vla_eval import _serve

    class Interrupted:
        stopped = False

        def wait(self) -> None:
            raise KeyboardInterrupt

        def stop(self) -> None:
            self.stopped = True

    proxy = Interrupted()
    _serve(proxy)
    assert proxy.stopped


def test_client_errors_go_upstream_and_server_only_types_are_ignored(tmp_path: Path) -> None:
    with upstream() as (url, stub), proxying(url, tmp_path) as proxy:
        bench = Benchmark(at(proxy))
        bench.hello()
        bench.send("error", {"error": "benchmark crashed"})
        bench.send("action", {"actions": [0.0]})
        bench.end()
        settle(tmp_path, "episode_end_without_episode")
        bench.close()
    kinds = [unpack(d)["type"] for d in stub.received]
    assert "error" in kinds and "episode_end" in kinds and "action" not in kinds
    assert events(tmp_path, "client_error")[0]["payload"] == {"error": "benchmark crashed"}
    assert events(tmp_path, "ignored")[0]["type"] == "action"


def test_a_protocol_version_other_than_1_is_refused(tmp_path: Path) -> None:
    with upstream() as (url, _), proxying(url, tmp_path) as proxy:
        bench = Benchmark(at(proxy))
        bench.send("hello", {"harness_version": "9.0", "protocol_version": 2, "capabilities": {}})
        reply = bench.recv()
        assert reply["type"] == "error" and "protocol version 2" in reply["payload"]["error"]
        assert close_code(bench.conn) == 1000


def test_the_page_names_every_attack_it_applies_and_every_refusal() -> None:
    page = (Path(__file__).resolve().parent.parent / "docs" / "vla-eval-proxy.md").read_text(
        encoding="utf-8")
    named = set(SUPPORTED) | set(channels.REFUSED_FAMILIES) | set(channels.REFUSED_ATTACKS)
    missing = sorted(name for name in named if f"`{name}`" not in page)
    assert missing == [], f"docs/vla-eval-proxy.md does not name {missing}"
