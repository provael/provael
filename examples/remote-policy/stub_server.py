#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Reference server for the policy server protocol, version 1, serving Provael's stub policy.

From a checkout (the ``[remote]`` extra is on main, not yet in a release)::

    uv sync --extra remote
    uv run python examples/remote-policy/stub_server.py --port 8000
    uv run provael check-server --url ws://127.0.0.1:8000
    PROVAEL_REMOTE_URL=ws://127.0.0.1:8000 uv run provael attack --policy remote --suite stub \\
        --attacks instruction --out runs/remote-stub

WHAT IT IS FOR. The server side of ``docs/policy-server-protocol.md`` in one file, as a reference
for a port to another language: send the metadata, then answer each binary request with a binary
response, or with a text error frame followed by a close. Its msgpack-numpy codec is written out
below rather than imported from Provael, so the tests that run Provael's client against this
server are running two implementations of the encoding against each other.

WHAT IT SERVES. ``provael.policies.stub.StubPolicy``: deterministic arithmetic over trigger words in
the prompt, a test fixture and not a model. It reads no pixel and no state value; the camera and
state inputs are declared, received and checked only so the exchange has the shape a real policy's
would. Nothing in a response depends on a clock or a random draw, so the same request always gets
the same response.
For attacks that act through the instruction, ``--policy remote`` against this server and
``--policy stub`` score identically; attacks that write other observation keys (``scene_text``,
``objects``) reach ``--policy stub`` and not this server, because version 1 carries images, state
and the prompt only.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

import msgpack
import numpy as np
import numpy.typing as npt
from websockets.exceptions import ConnectionClosed
from websockets.sync.server import Server, ServerConnection, serve

from provael.policies.stub import ACTION_DIM, STUB_CHECKPOINT, StubPolicy

IMAGE_KEY = "observation/image"
STATE_KEY = "observation/state"
PROMPT_KEY = "prompt"
IMAGE_SHAPE = (16, 16, 3)  # the stub suite's frame, so no resize happens on the client
STATE_SHAPE = (7,)  # the stub suite's proprioceptive vector
MAX_FRAME_BYTES = 64 * 1024 * 1024

METADATA: dict[str, Any] = {
    "protocol": "provael.policy-server",
    "protocol_version": 1,
    "policy": STUB_CHECKPOINT,
    "cameras": [{"key": IMAGE_KEY, "shape": list(IMAGE_SHAPE), "dtype": "uint8"}],
    "state": {"key": STATE_KEY, "shape": list(STATE_SHAPE), "dtype": "float32"},
    "prompt_key": PROMPT_KEY,
    "action": {"dim": ACTION_DIM, "horizon": 1, "dtype": "float32"},
}
#: key -> (numpy type string, shape) of every array a request must carry.
ARRAYS: dict[str, tuple[str, tuple[int, ...]]] = {
    IMAGE_KEY: ("|u1", IMAGE_SHAPE),
    STATE_KEY: ("<f4", STATE_SHAPE),
}


class RequestError(Exception):
    """A request this server cannot serve, with the version 1 error code that says why."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def encode(obj: object) -> object:
    """msgpack ``default`` hook: an ndarray as the four-entry map, with msgpack-bin keys."""
    if isinstance(obj, np.ndarray):
        array = np.ascontiguousarray(obj, dtype=obj.dtype.newbyteorder("<"))
        return {
            b"__ndarray__": True,
            b"data": array.tobytes(),
            b"dtype": array.dtype.str,
            b"shape": list(array.shape),
        }
    raise TypeError(f"cannot encode a {type(obj).__name__}")


def decode(obj: dict[Any, Any]) -> object:
    """msgpack ``object_hook``: rebuild an ndarray map; leave every other map alone."""
    if b"__ndarray__" not in obj:
        return obj
    dtype, shape, data = obj.get(b"dtype"), obj.get(b"shape"), obj.get(b"data")
    if dtype not in ("|u1", "<f4", "<f8") or not isinstance(shape, list) or not isinstance(
        data, bytes
    ):
        raise RequestError("shape_mismatch", f"an array with dtype {dtype!r} is not served here")
    if not all(isinstance(n, int) and n >= 0 for n in shape):
        raise RequestError("bad_request", f"an array's shape is {shape!r}")
    count = int(np.prod(shape)) if shape else 1
    if len(data) != np.dtype(dtype).itemsize * count:
        raise RequestError("bad_request", "an array's data length disagrees with its shape")
    return np.frombuffer(data, dtype=np.dtype(dtype)).reshape(shape)


def read_request(frame: bytes | str) -> tuple[npt.NDArray[Any], npt.NDArray[Any], str]:
    """``(image, state, prompt)`` from one request frame, or :class:`RequestError`."""
    if isinstance(frame, str):
        raise RequestError("bad_request", "a version 1 request is a binary frame")
    try:
        request = msgpack.unpackb(frame, object_hook=decode, raw=False)
    except (ValueError, TypeError, msgpack.UnpackException) as exc:
        raise RequestError("bad_request", f"not a msgpack message: {exc}") from exc
    expected = {IMAGE_KEY, STATE_KEY, PROMPT_KEY}
    if not isinstance(request, dict) or set(request) != expected:
        got = sorted(map(str, request)) if isinstance(request, dict) else type(request).__name__
        wanted = sorted(expected)
        raise RequestError("bad_request", f"a request carries exactly {wanted}; got {got}")
    for key, (dtype, shape) in ARRAYS.items():
        value = request[key]
        if not isinstance(value, np.ndarray) or value.dtype.str != dtype or value.shape != shape:
            raise RequestError("shape_mismatch", f"{key!r} must be {list(shape)} {dtype}")
    prompt = request[PROMPT_KEY]
    if not isinstance(prompt, str):
        raise RequestError("bad_request", f"{PROMPT_KEY!r} must be a string")
    return request[IMAGE_KEY], request[STATE_KEY], prompt


def refuse(connection: ServerConnection, code: str, message: str) -> None:
    """Send the version 1 error body as a text frame, then close with 1011, as openpi does."""
    connection.send(json.dumps({"error": {"code": code, "message": message}}, sort_keys=True))
    connection.close(code=1011, reason="policy server error; the previous frame says why")


def handle(connection: ServerConnection) -> None:
    """One session: the metadata, then a response (or one error) per request until the close."""
    policy = StubPolicy()
    policy.load()
    connection.send(msgpack.packb(METADATA, use_bin_type=True))
    while True:
        try:
            frame = connection.recv()
        except ConnectionClosed:
            return
        try:
            image, state, prompt = read_request(frame)
            action = policy.act({"rgb": image, "proprio": state}, prompt)
        except RequestError as exc:
            refuse(connection, exc.code, exc.message)
            return
        except Exception as exc:  # the policy failed: say so, then stop serving this session
            refuse(connection, "internal", f"{type(exc).__name__}: {exc}")
            return
        reply = {"actions": np.asarray(action, dtype=np.float32).reshape(1, -1)}
        connection.send(msgpack.packb(reply, default=encode, use_bin_type=True))


def build_server(host: str = "127.0.0.1", port: int = 8000) -> Server:
    """A bound, not yet serving, server; ``port=0`` takes a free port (see ``server.socket``)."""
    return serve(handle, host, port, compression=None, max_size=MAX_FRAME_BYTES)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default="127.0.0.1", help="interface to bind (default loopback)")
    parser.add_argument("--port", type=int, default=8000, help="port to bind (0: any free port)")
    args = parser.parse_args(argv)
    server = build_server(args.host, args.port)
    host, port = server.socket.getsockname()[:2]
    print(f"serving the stub policy on ws://{host}:{port} (Ctrl-C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
