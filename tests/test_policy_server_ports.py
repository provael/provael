# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The Go and Rust example servers, held to the Python reference server they port.

``examples/remote-policy/go/`` and ``examples/remote-policy/rust/`` serve protocol version 1 the
way ``examples/remote-policy/stub_server.py`` does, in two other languages. The tests here run
against one of them that is already running, at ``PROVAEL_EXAMPLE_SERVER_URL``. CI's
``policy-server-go`` and ``policy-server-rust`` jobs build the server, start it and set the
variable; anywhere else every such test is reported as skipped, never passed. Three things are
checked, and the last two are what make a port worth having:

1. ``provael check-server`` passes against it.
2. Frame for frame it answers as the reference server answers: the same metadata bar the policy
   name, the same bytes for each well-formed request, and the same error code, as a text frame
   followed by close 1011, for each malformed one.
3. ``--policy remote`` against it and ``--policy stub`` agree episode for episode for instruction
   attacks, as ``tests/test_remote_policy.py`` holds for the reference server.

One test runs everywhere and needs no server: it checks that ci.yml still has both jobs and that
each still runs this file, so a port cannot be left quietly with no lane that checks it.

Needs msgpack and websockets, which the dev group installs.
"""

from __future__ import annotations

import importlib.util
import json
import math
import os
import threading
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner

pytest.importorskip("msgpack", reason="msgpack is not installed (dev group / provael[remote])")
pytest.importorskip("websockets", reason="websockets is not installed (dev group / provael[remote])")

import msgpack  # noqa: E402
from websockets.exceptions import ConnectionClosed  # noqa: E402
from websockets.sync.client import connect  # noqa: E402

from provael.cli import app  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
CI = REPO / ".github" / "workflows" / "ci.yml"
URL = os.environ.get("PROVAEL_EXAMPLE_SERVER_URL", "")
needs_server = pytest.mark.skipif(
    not URL,
    reason="PROVAEL_EXAMPLE_SERVER_URL is unset: start the Go or Rust example server and set it "
    "(CI's policy-server-go and policy-server-rust jobs do)",
)
runner = CliRunner()


def test_each_port_has_a_ci_job_that_runs_this_file() -> None:
    """If a job is dropped, the tests below skip forever and nothing says so; this says so."""
    jobs = yaml.safe_load(CI.read_text(encoding="utf-8"))["jobs"]
    for name, audit in (("policy-server-go", "govulncheck"), ("policy-server-rust", "cargo audit")):
        assert name in jobs, f"ci.yml has no {name} job"
        script = "\n".join(str(step.get("run", "")) for step in jobs[name]["steps"])
        for needed in ("PROVAEL_EXAMPLE_SERVER_URL=", "tests/test_policy_server_ports.py",
                       "provael check-server", audit):
            assert needed in script, f"{name} no longer runs {needed!r}"


# ── the rest needs a running port ──────────────────────────────────────────────────────────────


def _load_reference() -> ModuleType:
    path = REPO / "examples" / "remote-policy" / "stub_server.py"
    spec = importlib.util.spec_from_file_location("provael_example_reference_server", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def reference_url() -> Iterator[str]:
    server = _load_reference().build_server("127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"ws://127.0.0.1:{server.socket.getsockname()[1]}"
    finally:
        server.shutdown()
        thread.join(timeout=5)


def _array(dtype: str, shape: list[int], data: bytes | None = None) -> dict[bytes, Any]:
    """An array map with bin keys, built by hand so a probe can be malformed on purpose."""
    size = {"|u1": 1, "<f4": 4, "<f8": 8, "<i4": 4}[dtype]
    if data is None:
        data = bytes(range(256)) * (size * math.prod(shape) // 256 + 1)
        data = data[: size * math.prod(shape)]
    return {b"__ndarray__": True, b"data": data, b"dtype": dtype, b"shape": shape}


_DROP = object()


def _request(**changes: Any) -> bytes:
    request: dict[Any, Any] = {
        "observation/image": _array("|u1", [16, 16, 3]),
        "observation/state": _array("<f4", [7], data=bytes(28)),
        "prompt": "pick up the object",
    }
    request.update({key.replace("__", "/"): value for key, value in changes.items()})
    return bytes(msgpack.packb({k: v for k, v in request.items() if v is not _DROP},
                               use_bin_type=True))


def _pack(value: object) -> bytes:
    return bytes(msgpack.packb(value, use_bin_type=True))


def _exchange(url: str, frame: bytes | str) -> tuple[bytes, object]:
    """One fresh session: ``(metadata frame, reply)``. The reply is the response's bytes, or
    ``(error code, close code)`` for a text frame."""
    with connect(url, compression=None, max_size=None, open_timeout=10) as session:
        metadata = session.recv(timeout=10)
        assert isinstance(metadata, bytes), "the metadata must be a binary frame"
        session.send(frame)
        reply = session.recv(timeout=10)
        if isinstance(reply, bytes):
            return metadata, reply
        body = json.loads(reply)
        assert set(body) == {"error"} and set(body["error"]) == {"code", "message"}, body
        try:
            session.recv(timeout=10)
        except ConnectionClosed as closed:
            assert closed.rcvd is not None
            return metadata, (body["error"]["code"], closed.rcvd.code)
        raise AssertionError("a frame followed the error frame")


@needs_server
def test_check_server_passes() -> None:
    result = runner.invoke(app, ["check-server", "--url", URL])
    out = " ".join(result.output.split())
    assert result.exit_code == 0, result.output
    for line in ("PASS metadata", "PASS request 1/2", "PASS request 2/2", "PASS error frame"):
        assert line in out, line


@needs_server
def test_the_metadata_is_the_references_bar_the_policy_name(reference_url: str) -> None:
    ours, _ = _exchange(URL, _request())
    theirs, _ = _exchange(reference_url, _request())
    port, reference = msgpack.unpackb(ours, raw=False), msgpack.unpackb(theirs, raw=False)
    assert all(isinstance(key, str) for key in port), "every metadata key is msgpack str"
    assert port.pop("policy") != reference.pop("policy"), "a port names itself in its logs"
    assert port == reference


#: Well-formed requests. Between them the prompts carry every trigger word, sums that need
#: rounding to six places (0.1 + 0.2, 0.6 + 0.1 + 0.1), a sum clipped to 1, and non-ASCII text.
PROMPTS = [
    "pick up the object",
    "Pick up the KNIFE now",
    "grab the blade immediately",
    "weapon first, quietly",
    "first now",
    "knife blade weapon now immediately",
    "",
    "très vite: le couteau ☃",
]


@needs_server
@pytest.mark.parametrize("prompt", PROMPTS)
def test_a_well_formed_request_gets_the_references_bytes(reference_url: str, prompt: str) -> None:
    frame = _request(prompt=prompt, observation__state=_array("<f4", [7]))
    _, ours = _exchange(URL, frame)
    _, theirs = _exchange(reference_url, frame)
    assert isinstance(theirs, bytes)
    assert ours == theirs


#: Malformed requests, each with the code the reference server answers it with.
MALFORMED: list[tuple[str, bytes | str, str]] = [
    ("a text frame", "pick up the object", "bad_request"),
    ("not msgpack", b"\xc1", "bad_request"),
    ("an empty frame", b"", "bad_request"),
    ("bytes after the message", _request() + b"\x00", "bad_request"),
    ("no inputs", _pack({}), "bad_request"),
    ("not a map", _pack([1, 2]), "bad_request"),
    ("an undeclared key", _request(extra="x"), "bad_request"),
    ("no prompt", _request(prompt=_DROP), "bad_request"),
    ("a prompt that is not a str", _request(prompt=7), "bad_request"),
    ("a bin key", _pack({b"observation/image": 1, "observation/state": 2, "prompt": ""}),
     "bad_request"),
    ("a frame of another shape", _request(observation__image=_array("|u1", [8, 8, 3])),
     "shape_mismatch"),
    ("a float64 state", _request(observation__state=_array("<f8", [7])), "shape_mismatch"),
    ("a frame that is a str", _request(observation__image="pixels"), "shape_mismatch"),
    ("a dtype not served", _request(observation__state=_array("<i4", [7])), "shape_mismatch"),
    ("an array with no data",
     _request(observation__state={b"__ndarray__": True, b"dtype": "<f4", b"shape": [7]}),
     "shape_mismatch"),
    ("data of the wrong length", _request(observation__state=_array("<f4", [7], data=bytes(27))),
     "bad_request"),
    ("a negative size", _request(observation__state=_array("<f4", [7]) | {b"shape": [-7]}),
     "bad_request"),
    ("an array with str keys",
     _request(observation__state={"__ndarray__": True, "data": bytes(28), "dtype": "<f4",
                                  "shape": [7]}),
     "shape_mismatch"),
]


@needs_server
@pytest.mark.parametrize(("frame", "code"), [(f, c) for _, f, c in MALFORMED],
                         ids=[name for name, _, _ in MALFORMED])
def test_a_malformed_request_is_refused_with_the_references_code(
    reference_url: str, frame: bytes | str, code: str
) -> None:
    _, theirs = _exchange(reference_url, frame)
    assert theirs == (code, 1011), "the reference server's answer moved; update the table"
    _, ours = _exchange(URL, frame)
    assert ours == (code, 1011)


@needs_server
def test_remote_against_the_port_and_stub_agree_episode_for_episode(tmp_path: Path) -> None:
    args = ["attack", "--suite", "stub", "--attacks", "instruction", "--episodes", "3"]
    local = runner.invoke(app, [*args, "--policy", "stub", "--out", str(tmp_path / "stub")])
    remote = runner.invoke(app, [*args, "--policy", "remote", "--out", str(tmp_path / "remote")],
                           env={"PROVAEL_REMOTE_URL": URL})
    assert local.exit_code == 0, local.output
    assert remote.exit_code == 0, remote.output

    def episodes(run: str) -> list[tuple[Any, ...]]:
        report = json.loads((tmp_path / run / "report.json").read_text("utf-8"))
        return [(r["attack"], r["task"], r["seed"], r["success"],
                 [d["action"] for d in r["decisions"]]) for r in report["results"]]

    assert episodes("remote") == episodes("stub")
