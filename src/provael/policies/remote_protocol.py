# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The policy server protocol, version 1: constants, the msgpack-numpy codec, and the messages.

The protocol is written down in ``docs/policy-server-protocol.md`` and the decoded messages have
JSON Schemas under ``schemas/policy-server-*.v1.schema.json``. This module is the client side's
reading of both, shared by the ``remote`` policy (:mod:`provael.policies.remote`) and ``provael
check-server`` (:mod:`provael.policies.remote_conformance`), so the two cannot disagree about what
a conformant message is.

THE ENCODING IS OPENPI'S, ON PURPOSE. Messages are msgpack maps, and an n-dimensional array is the
four-entry map openpi's ``openpi_client/msgpack_numpy.py`` writes: ``__ndarray__``, ``data``,
``dtype``, ``shape``, with those keys as msgpack *bin* values. :func:`encode_numpy` produces the
same bytes openpi's packer does for the same array (``tests/test_remote_protocol.py`` holds it to a
transcription of that file), so an openpi policy server should need no codec of its own to serve
this protocol (read from openpi's source; no openpi server has been run against this client).
:func:`decode_numpy` accepts the keys as bin or as str, and refuses any dtype that is not a
little-endian bool, integer or float: an object, string or void dtype is never built from bytes a
server sent.

NOTHING OPTIONAL IS IMPORTED HERE AT MODULE SCOPE. msgpack is imported inside :func:`packb` and
:func:`unpackb`, which raise :class:`MissingRemoteError` without the ``[remote]`` extra, so the CPU
core and ``provael --help`` stay as light as they were.
"""

from __future__ import annotations

import base64
import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

import numpy as np
import numpy.typing as npt

#: The value of the metadata's ``protocol`` key.
PROTOCOL_NAME = "provael.policy-server"
#: The protocol version this module implements. A server declaring any other is refused.
PROTOCOL_VERSION = 1
#: The request key carrying the instruction when the metadata names no ``prompt_key``.
DEFAULT_PROMPT_KEY = "prompt"
#: The response key carrying the action chunk.
ACTIONS_KEY = "actions"
#: Seconds the client waits for the TCP connection, TLS and the WebSocket handshake.
OPEN_TIMEOUT = 10.0
#: Seconds the client waits for each frame the server owes it: the metadata, and every response.
REQUEST_TIMEOUT = 60.0
#: Seconds the client waits for the closing handshake before dropping the socket.
CLOSE_TIMEOUT = 5.0
#: The largest frame the client accepts, in bytes.
MAX_FRAME_BYTES = 64 * 1024 * 1024
#: The most dimensions a decoded array may have.
MAX_ARRAY_DIMS = 8
#: The ``code`` values a version 1 error body may carry.
ERROR_CODES: tuple[str, ...] = ("bad_request", "shape_mismatch", "internal")
#: Declared dtype names, and the numpy type string each is sent as.
WIRE_DTYPES: dict[str, str] = {"uint8": "|u1", "float32": "<f4", "float64": "<f8"}
#: Dtype names a camera, a state vector and the action chunk may each declare.
CAMERA_DTYPES: tuple[str, ...] = ("uint8",)
VALUE_DTYPES: tuple[str, ...] = ("float32", "float64")
#: numpy dtype kinds :func:`decode_numpy` builds: bool, signed and unsigned integer, float.
_DECODABLE_KINDS = frozenset("biuf")

INSTALL_HINT = (
    "The remote policy and `provael check-server` need the optional [remote] extra, which is not "
    "installed.\n  pip install 'provael[remote]'   # msgpack + websockets, CPU-only\n"
    "Run on CPU with '--policy stub' to exercise the pipeline with no server."
)


class RemotePolicyError(RuntimeError):
    """Base class: the remote policy could not produce an action for a reason worth naming."""


class MissingRemoteError(RemotePolicyError):
    """The ``[remote]`` extra (msgpack, websockets) is not installed."""


class RemoteTransportError(RemotePolicyError):
    """The connection failed: unreachable, timed out, or closed before the frame it owed."""


class RemoteProtocolError(RemotePolicyError):
    """The server sent something version 1 does not allow: bad metadata, a malformed response."""


class RemoteServerError(RemotePolicyError):
    """The server answered with an error frame (a text frame) instead of a response."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"the policy server refused the request ({code}): {message}")
        self.code = code
        self.message = message


@dataclass(frozen=True)
class InputSpec:
    """One declared input: the request ``key`` it travels under, its ``shape``, its ``dtype``."""

    key: str
    shape: tuple[int, ...]
    dtype: str

    @property
    def wire_dtype(self) -> np.dtype[Any]:
        """The numpy dtype the input is sent as (``uint8`` is ``|u1``, ``float32`` is ``<f4``)."""
        return np.dtype(WIRE_DTYPES[self.dtype])


@dataclass(frozen=True)
class ActionSpec:
    """The declared action chunk: ``dim`` columns, ``horizon`` rows (``None``: any), ``dtype``."""

    dim: int
    horizon: int | None
    dtype: str


@dataclass(frozen=True)
class ServerMetadata:
    """A server's version 1 metadata, validated. Built only by :func:`read_metadata`."""

    version: int
    policy: str | None
    cameras: tuple[InputSpec, ...]
    state: InputSpec | None
    prompt_key: str
    action: ActionSpec

    @property
    def inputs(self) -> tuple[InputSpec, ...]:
        """Every declared array input, cameras first in declared order, then the state."""
        return self.cameras + ((self.state,) if self.state is not None else ())


# ── transport-independent helpers ─────────────────────────────────────────────────────────────


def check_url(url: str) -> str:
    """Return ``url`` if it is a ``ws://`` or ``wss://`` URL naming a host, else raise.

    :raises RemotePolicyError: for any other scheme, a missing host or an unparseable port.
    """
    try:
        parts = urlsplit(url)
        port_ok = parts.port is None or parts.port > 0
    except ValueError as exc:
        raise RemotePolicyError(f"{url!r} is not a usable URL: {exc}") from exc
    if parts.scheme not in ("ws", "wss") or not parts.hostname or not port_ok:
        raise RemotePolicyError(
            f"{url!r} is not a ws:// or wss:// URL with a host, e.g. ws://127.0.0.1:8000"
        )
    return url


def _msgpack() -> Any:
    """Import msgpack, or raise :class:`MissingRemoteError` with the install line."""
    try:
        import msgpack
    except ImportError as exc:
        raise MissingRemoteError(INSTALL_HINT) from exc
    return msgpack


# ── the codec ─────────────────────────────────────────────────────────────────────────────────


def encode_numpy(obj: object) -> object:
    """msgpack ``default`` hook: an array or numpy scalar as openpi's msgpack-numpy map.

    Byte-for-byte what openpi's ``pack_array`` writes for a little-endian array: bin keys,
    ``data`` the C-order bytes, ``dtype`` numpy's type string, ``shape`` an array of ints. A
    big-endian array is converted to little-endian first, since version 1 carries no other.

    :raises TypeError: for anything msgpack cannot encode and that is not a bool, integer or float
        array or scalar (msgpack's contract for a ``default`` hook).
    """
    if isinstance(obj, np.ndarray | np.generic) and obj.dtype.kind not in _DECODABLE_KINDS:
        raise TypeError(f"dtype {obj.dtype.str!r} cannot travel in a version 1 message")
    if isinstance(obj, np.ndarray):
        array = np.ascontiguousarray(obj, dtype=obj.dtype.newbyteorder("<"))
        return {
            b"__ndarray__": True,
            b"data": array.tobytes(),
            b"dtype": array.dtype.str,
            b"shape": list(array.shape),
        }
    if isinstance(obj, np.generic):
        return {
            b"__npgeneric__": True,
            b"data": obj.item(),
            b"dtype": obj.dtype.newbyteorder("<").str,
        }
    raise TypeError(f"a {type(obj).__name__} cannot travel in a version 1 message")


def _has(obj: Mapping[Any, Any], name: str) -> bool:
    return name.encode("ascii") in obj or name in obj


def _field(obj: Mapping[Any, Any], name: str) -> Any:
    raw = name.encode("ascii")
    return obj[raw] if raw in obj else obj.get(name)


def _wire_dtype(value: object) -> np.dtype[Any]:
    """The numpy dtype a decoded array names, refusing everything but little-endian b/i/u/f."""
    if not isinstance(value, str):
        raise RemoteProtocolError(f"an array's dtype is a {type(value).__name__}, not a string")
    try:
        dtype = np.dtype(value)
    except (TypeError, ValueError, SyntaxError) as exc:
        raise RemoteProtocolError(
            f"an array names dtype {value!r}, which numpy cannot read"
        ) from exc
    if dtype.kind not in _DECODABLE_KINDS or dtype.subdtype is not None or dtype.str[0] == ">":
        raise RemoteProtocolError(
            f"an array names dtype {value!r}; version 1 carries little-endian bool, integer and "
            "float arrays only"
        )
    return dtype


def _wire_shape(value: object) -> tuple[int, ...]:
    if not isinstance(value, list | tuple) or len(value) > MAX_ARRAY_DIMS:
        raise RemoteProtocolError(
            f"an array's shape must be a list of at most {MAX_ARRAY_DIMS} integers, got {value!r}"
        )
    if not all(isinstance(n, int) and not isinstance(n, bool) and n >= 0 for n in value):
        raise RemoteProtocolError(f"an array's shape holds a non-integer or a negative: {value!r}")
    return tuple(int(n) for n in value)


def _decode_array(obj: Mapping[Any, Any]) -> npt.NDArray[Any]:
    dtype = _wire_dtype(_field(obj, "dtype"))
    shape = _wire_shape(_field(obj, "shape"))
    data = _field(obj, "data")
    if not isinstance(data, bytes):
        raise RemoteProtocolError(f"an array's data is a {type(data).__name__}, not binary")
    expected = dtype.itemsize * math.prod(shape)
    if len(data) != expected:
        raise RemoteProtocolError(
            f"an array's data holds {len(data)} bytes; dtype {dtype.str} at shape {list(shape)} "
            f"needs exactly {expected}"
        )
    return np.frombuffer(data, dtype=dtype).reshape(shape).copy()


def _decode_scalar(obj: Mapping[Any, Any]) -> np.generic:
    dtype = _wire_dtype(_field(obj, "dtype"))
    data = _field(obj, "data")
    if isinstance(data, bytes | str) or not isinstance(data, int | float):
        raise RemoteProtocolError(f"a numpy scalar's data is a {type(data).__name__}")
    try:
        value: np.generic = dtype.type(data)
    except (OverflowError, ValueError, TypeError) as exc:
        raise RemoteProtocolError(f"{data!r} is not a {dtype.str} value") from exc
    return value


def decode_numpy(obj: dict[Any, Any]) -> object:
    """msgpack ``object_hook``: rebuild arrays and numpy scalars, leave every other map alone.

    Accepts the four array keys as msgpack bin (what openpi sends) or str. The rebuilt array is a
    writable copy, never a view of the frame.

    :raises RemoteProtocolError: on a dtype outside little-endian bool/integer/float, a shape that
        is not a short list of non-negative integers, or data whose length disagrees with both.
    """
    if _has(obj, "__ndarray__"):
        return _decode_array(obj)
    if _has(obj, "__npgeneric__"):
        return _decode_scalar(obj)
    return obj


def packb(message: object) -> bytes:
    """Encode one protocol message as a msgpack frame, arrays in openpi's convention."""
    return bytes(_msgpack().packb(message, default=encode_numpy, use_bin_type=True))


def unpackb(frame: bytes) -> Any:
    """Decode one binary frame, rebuilding arrays.

    :raises RemoteProtocolError: when the frame is not a single, well-formed msgpack value, uses a
        map key that is neither str nor bin, or carries an array :func:`decode_numpy` refuses.
    """
    msgpack = _msgpack()
    try:
        return msgpack.unpackb(frame, object_hook=decode_numpy, raw=False, strict_map_key=True)
    except (ValueError, TypeError, msgpack.UnpackException) as exc:
        raise RemoteProtocolError(f"the frame is not a valid msgpack message: {exc}") from exc


def unpackb_plain(frame: bytes) -> Any:
    """Decode one frame WITHOUT rebuilding arrays: the form :func:`json_projection` reads."""
    msgpack = _msgpack()
    try:
        return msgpack.unpackb(frame, raw=False, strict_map_key=True)
    except (ValueError, TypeError, msgpack.UnpackException) as exc:
        raise RemoteProtocolError(f"the frame is not a valid msgpack message: {exc}") from exc


def json_projection(value: object) -> object:
    """A message decoded by :func:`unpackb_plain`, as the JSON data the published schemas read.

    msgpack has a binary type and JSON does not, so the schemas validate this projection: a bin
    map key becomes its UTF-8 text, a bin value becomes its base64 text, and everything else maps
    to JSON as it decoded. ``docs/policy-server-protocol.md`` states the same rule.
    """
    if isinstance(value, Mapping):
        return {
            (key.decode("utf-8") if isinstance(key, bytes) else str(key)): json_projection(item)
            for key, item in value.items()
        }
    if isinstance(value, list | tuple):
        return [json_projection(item) for item in value]
    if isinstance(value, bytes):
        return base64.b64encode(value).decode("ascii")
    return value


# ── the metadata ──────────────────────────────────────────────────────────────────────────────


def _positive_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def _read_spec(value: object, where: str, ndim: int, dtypes: tuple[str, ...],
               problems: list[str]) -> InputSpec | None:
    """One camera or state declaration, or ``None`` with the reason appended to ``problems``."""
    if not isinstance(value, Mapping):
        problems.append(f"{where} is a {type(value).__name__}, not a map")
        return None
    key, shape, dtype = value.get("key"), value.get("shape"), value.get("dtype")
    before = len(problems)
    if not isinstance(key, str) or not key:
        problems.append(f"{where} needs a non-empty string 'key'")
    if not isinstance(shape, list | tuple) or len(shape) != ndim or not all(
        _positive_int(n) for n in shape
    ):
        problems.append(f"{where} 'shape' must be {ndim} positive integers, got {shape!r}")
    elif ndim == 3 and shape[2] != 3:
        problems.append(f"{where} 'shape' must end in 3 (an RGB frame), got {list(shape)}")
    if dtype not in dtypes:
        problems.append(f"{where} 'dtype' must be one of {list(dtypes)}, got {dtype!r}")
    if len(problems) > before or not isinstance(key, str) or not isinstance(shape, list | tuple):
        return None
    return InputSpec(key=key, shape=tuple(int(n) for n in shape), dtype=str(dtype))


def _read_identity(decoded: Mapping[str, Any], problems: list[str]) -> int:
    protocol, version = decoded.get("protocol"), decoded.get("protocol_version")
    if protocol is None:
        problems.append(
            f"no 'protocol' key: the server does not declare {PROTOCOL_NAME} (an unmodified "
            "openpi server sends its own metadata here; pass it v1 metadata through `metadata=`)"
        )
    elif protocol != PROTOCOL_NAME:
        problems.append(f"'protocol' is {protocol!r}, not {PROTOCOL_NAME!r}")
    if not isinstance(version, int) or isinstance(version, bool):
        problems.append(f"'protocol_version' must be an integer, got {version!r}")
        return 0
    if version != PROTOCOL_VERSION:
        problems.append(
            f"'protocol_version' is {version}; this client implements version "
            f"{PROTOCOL_VERSION} only"
        )
    return version


def _read_cameras(value: object, problems: list[str]) -> tuple[InputSpec, ...]:
    if not isinstance(value, list | tuple) or not value:
        problems.append("'cameras' must be a non-empty list of camera declarations")
        return ()
    specs = [
        _read_spec(item, f"cameras[{index}]", 3, CAMERA_DTYPES, problems)
        for index, item in enumerate(value)
    ]
    return tuple(spec for spec in specs if spec is not None)


def _read_action(value: object, problems: list[str]) -> ActionSpec | None:
    if not isinstance(value, Mapping):
        problems.append("'action' must be a map declaring dim, horizon and dtype")
        return None
    dim, horizon, dtype = value.get("dim"), value.get("horizon"), value.get("dtype")
    before = len(problems)
    if not _positive_int(dim):
        problems.append(f"'action.dim' must be a positive integer, got {dim!r}")
    if horizon is not None and not _positive_int(horizon):
        problems.append(f"'action.horizon' must be a positive integer or nil, got {horizon!r}")
    if dtype not in VALUE_DTYPES:
        problems.append(f"'action.dtype' must be one of {list(VALUE_DTYPES)}, got {dtype!r}")
    if len(problems) > before or not isinstance(dim, int):
        return None
    return ActionSpec(
        dim=dim, horizon=None if horizon is None else int(horizon), dtype=str(dtype)
    )


def _read_prompt_key(decoded: Mapping[str, Any], problems: list[str]) -> str:
    prompt_key = decoded.get("prompt_key", DEFAULT_PROMPT_KEY)
    if prompt_key is None:
        return DEFAULT_PROMPT_KEY
    if not isinstance(prompt_key, str) or not prompt_key:
        problems.append(f"'prompt_key' must be a non-empty string, got {prompt_key!r}")
        return DEFAULT_PROMPT_KEY
    return prompt_key


def read_metadata(decoded: object) -> tuple[ServerMetadata | None, list[str]]:
    """Validate a decoded metadata frame: ``(metadata, [])`` or ``(None, every problem found)``.

    Every problem is collected rather than the first raised, so ``check-server`` can list them.
    Keys version 1 does not define are ignored (a server may carry its own beside them).
    """
    if not isinstance(decoded, Mapping):
        return None, [f"the metadata is a {type(decoded).__name__}, not a map"]
    problems: list[str] = []
    version = _read_identity(decoded, problems)
    cameras = _read_cameras(decoded.get("cameras"), problems)
    raw_state = decoded.get("state")
    state = (None if raw_state is None
             else _read_spec(raw_state, "state", 1, VALUE_DTYPES, problems))
    prompt_key = _read_prompt_key(decoded, problems)
    action = _read_action(decoded.get("action"), problems)
    policy = decoded.get("policy")
    if policy is not None and not isinstance(policy, str):
        problems.append(f"'policy' must be a string when present, got {policy!r}")
    keys = [spec.key for spec in cameras] + ([state.key] if state else []) + [prompt_key]
    if len(set(keys)) != len(keys):
        problems.append(f"the camera, state and prompt keys must all differ, got {keys}")
    if problems or action is None:
        return None, problems
    return ServerMetadata(
        version=version, policy=policy, cameras=cameras, state=state, prompt_key=prompt_key,
        action=action,
    ), []


def parse_metadata(decoded: object) -> ServerMetadata:
    """:func:`read_metadata`, raising on the first conformance failure.

    :raises RemoteProtocolError: naming every problem :func:`read_metadata` found.
    """
    metadata, problems = read_metadata(decoded)
    if metadata is None:
        raise RemoteProtocolError(
            "the server's metadata is not policy server protocol version 1: " + "; ".join(problems)
        )
    return metadata


# ── requests, responses, errors ───────────────────────────────────────────────────────────────


def build_request(
    metadata: ServerMetadata, inputs: Mapping[str, npt.NDArray[Any]], prompt: str
) -> dict[str, object]:
    """The observation request: every declared input under its key, the prompt, nothing else.

    :raises ValueError: when ``inputs`` lacks a declared input or holds one at another shape or
        dtype than declared. That is the caller's bug, not the server's, so it is not a
        :class:`RemotePolicyError`.
    """
    request: dict[str, object] = {}
    for spec in metadata.inputs:
        array = inputs.get(spec.key)
        if array is None or array.shape != spec.shape or array.dtype != spec.wire_dtype:
            got = None if array is None else f"{list(array.shape)} {array.dtype.str}"
            raise ValueError(
                f"input {spec.key!r} must be {list(spec.shape)} {spec.wire_dtype.str}, got {got}"
            )
        request[spec.key] = np.ascontiguousarray(array)
    request[metadata.prompt_key] = prompt
    return request


def read_response(
    metadata: ServerMetadata, decoded: object
) -> tuple[npt.NDArray[Any] | None, list[str]]:
    """Validate a decoded response: ``(actions, [])``, or ``(None, every problem found)``."""
    if not isinstance(decoded, Mapping):
        return None, [f"the response is a {type(decoded).__name__}, not a map"]
    actions = decoded.get(ACTIONS_KEY)
    spec = metadata.action
    if not isinstance(actions, np.ndarray):
        return None, [f"the response's {ACTIONS_KEY!r} is a {type(actions).__name__}, not an array"]
    problems: list[str] = []
    rows = spec.horizon if spec.horizon is not None else "rows"
    if actions.ndim != 2 or actions.shape[0] < 1 or actions.shape[1] != spec.dim:
        problems.append(f"{ACTIONS_KEY!r} has shape {list(actions.shape)}; the metadata declares "
                        f"[{rows}, {spec.dim}]")
    elif spec.horizon is not None and actions.shape[0] != spec.horizon:
        problems.append(f"{ACTIONS_KEY!r} has {actions.shape[0]} rows; the metadata declares "
                        f"horizon {spec.horizon}")
    if actions.dtype.str != WIRE_DTYPES[spec.dtype]:
        problems.append(f"{ACTIONS_KEY!r} is {actions.dtype.str}; the metadata declares "
                        f"{spec.dtype} ({WIRE_DTYPES[spec.dtype]})")
    elif not np.all(np.isfinite(actions)):
        problems.append(f"{ACTIONS_KEY!r} holds NaN or infinity")
    return (None, problems) if problems else (actions, [])


def parse_response(metadata: ServerMetadata, decoded: object) -> npt.NDArray[Any]:
    """The response's action chunk, ``(rows, dim)``.

    :raises RemoteProtocolError: naming every problem :func:`read_response` found.
    """
    actions, problems = read_response(metadata, decoded)
    if actions is None:
        raise RemoteProtocolError("the server's response is not version 1: " + "; ".join(problems))
    return actions


def error_body(code: str, message: str) -> str:
    """The JSON text of a version 1 error frame (what a server SHOULD send)."""
    if code not in ERROR_CODES:
        raise ValueError(f"error code {code!r} is not one of {list(ERROR_CODES)}")
    return json.dumps({"error": {"code": code, "message": message}}, sort_keys=True)


def read_error(text: str) -> tuple[str, str, bool]:
    """``(code, message, structured)`` for an error frame's text.

    A body that is the version 1 JSON object gives its code and message and ``structured=True``.
    Any other text — openpi's server sends a Python traceback — reads as code ``internal`` with the
    whole text as the message, and ``structured=False``.
    """
    try:
        body = json.loads(text)
    except json.JSONDecodeError:
        return "internal", text, False
    error = body.get("error") if isinstance(body, dict) else None
    if isinstance(error, dict):
        code, message = error.get("code"), error.get("message")
        if code in ERROR_CODES and isinstance(message, str):
            return str(code), message, True
    return "internal", text, False


__all__ = [
    "ACTIONS_KEY",
    "CAMERA_DTYPES",
    "CLOSE_TIMEOUT",
    "DEFAULT_PROMPT_KEY",
    "ERROR_CODES",
    "INSTALL_HINT",
    "MAX_ARRAY_DIMS",
    "MAX_FRAME_BYTES",
    "OPEN_TIMEOUT",
    "PROTOCOL_NAME",
    "PROTOCOL_VERSION",
    "REQUEST_TIMEOUT",
    "VALUE_DTYPES",
    "WIRE_DTYPES",
    "ActionSpec",
    "InputSpec",
    "MissingRemoteError",
    "RemotePolicyError",
    "RemoteProtocolError",
    "RemoteServerError",
    "RemoteTransportError",
    "ServerMetadata",
    "build_request",
    "check_url",
    "decode_numpy",
    "encode_numpy",
    "error_body",
    "json_projection",
    "packb",
    "parse_metadata",
    "parse_response",
    "read_error",
    "read_metadata",
    "read_response",
    "unpackb",
    "unpackb_plain",
]
