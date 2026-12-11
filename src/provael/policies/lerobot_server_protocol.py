# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The wire format of LeRobot 0.7's policy server, and the Zenoh transport it travels on.

Transcribed from LeRobot's source at tag ``v0.7.1`` (commit ``059f344f``; ``v0.7.0``, commit
``410c095e``, carries the same wire protocol), read and never imported or run:

* ``src/lerobot/transport/protocol/envelope.py``: the envelope (version 1), its message types,
  error codes, the key-segment rule and reply correlation;
* ``src/lerobot/transport/protocol/codec.py``: MessagePack with explicit ``tensor`` and ``rgb``
  records under the ``__lerobot_type__`` marker, and its bounds;
* ``src/lerobot/remote_inference/protocol.py``: the keys, ``lerobot/inference/v1/deployments/...``;
* ``src/lerobot/utils/feature_spec.py``: the feature schema a descriptor advertises;
* ``src/lerobot/transport/zenoh.py``: the Zenoh calls (query/reply, pub/sub, liveliness).

Nothing optional is imported at module scope: msgpack is imported by the codec and ``zenoh``
(the ``eclipse-zenoh`` distribution) by :class:`ZenohTransport`, each behind a guard that names
the ``[lerobot-server]`` extra. The transport sits behind :class:`Transport`, so the tests drive
the client through an in-memory bus with no Zenoh installed.
"""

from __future__ import annotations

import json
import math
import queue
import re
import threading
import time
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any, Protocol

import numpy as np
import numpy.typing as npt

from provael.policies.remote_protocol import RemotePolicyError

#: Remote inference protocol version, used in the keys (``lerobot/inference/v1/...``).
PROTOCOL_VERSION = 1
#: Envelope format version, carried in every message.
ENVELOPE_VERSION = 1
KEY_ROOT = f"lerobot/inference/v{PROTOCOL_VERSION}/deployments"
#: LeRobot's ``RemoteInferenceConfig.endpoint`` default: the server's example listens there.
DEFAULT_ENDPOINT = "tcp/127.0.0.1:7447"
#: LeRobot's client defaults (``handshake_timeout_s``, ``action_timeout_s``), in seconds.
HANDSHAKE_TIMEOUT = 10.0
ACTION_TIMEOUT = 5.0
#: LeRobot's client caps a close acknowledgement at one second.
CLOSE_TIMEOUT = 1.0

MARKER = "__lerobot_type__"
#: ``CodecLimits`` defaults: the bounds LeRobot's codec holds every message to, sent or received.
MAX_PAYLOAD_BYTES = 32 * 1024 * 1024
MAX_DECODED_BYTES = 64 * 1024 * 1024
MAX_TENSOR_BYTES = 32 * 1024 * 1024
MAX_IMAGE_PIXELS = 4096 * 4096
MAX_DIMENSION = 16384
MAX_RANK = 8
MAX_STRING_BYTES = 16384
MAX_CONTAINER_ITEMS = 4096
MAX_NODES = 32768
MAX_DEPTH = 16
#: ``ZenohTransport.query``'s bound: at most this many replies, ``MAX_PAYLOAD_BYTES`` in all.
MAX_REPLIES = 16

MESSAGE_TYPES: tuple[str, ...] = (
    "describe", "descriptor", "open", "accepted", "control", "ack", "observation", "action",
    "language_request", "language_result", "error",
)
#: Messages that belong to an admitted session and must carry its instance, session and request IDs.
SESSION_MESSAGE_TYPES = frozenset(
    {"observation", "action", "language_request", "language_result", "control", "ack"}
)
ERROR_CODES: tuple[str, ...] = (
    "unsupported", "malformed", "busy", "stale", "incompatible", "execution", "timeout", "protocol",
)
#: Tensor dtypes the codec carries, as numpy names.
TENSOR_DTYPES: tuple[str, ...] = (
    "bool", "uint8", "int8", "uint16", "int16", "uint32", "int32", "uint64", "int64",
    "float16", "float32", "float64",
)
_SEGMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z")
_HEADER = ("version", "message_type", "instance_id", "session_id", "generation", "request_id")

INSTALL_HINT = (
    "The lerobot-server policy needs the optional [lerobot-server] extra, which is not installed."
    "\n  pip install 'provael[lerobot-server]'   # eclipse-zenoh + msgpack, CPU-only\n"
    "Run on CPU with '--policy stub' to exercise the pipeline with no server."
)


class LeRobotServerError(RemotePolicyError):
    """Base class: the LeRobot policy server could not be used, for a reason worth naming."""


class MissingLeRobotServerError(LeRobotServerError):
    """The ``[lerobot-server]`` extra (eclipse-zenoh, msgpack) is not installed."""


class LeRobotServerUnreachable(LeRobotServerError):
    """No server answered: the Zenoh session did not open, or a deadline passed unanswered."""


class LeRobotServerProtocolError(LeRobotServerError):
    """A message broke LeRobot's wire format, or a reply did not belong to its request."""


class LeRobotServerMismatch(LeRobotServerError):
    """The server's declared contract is one this client or this suite cannot honour."""


class LeRobotServerRefusal(LeRobotServerError):
    """The server answered with an error envelope (its ``code`` is LeRobot's ``ErrorCode``)."""

    def __init__(self, code: str, message: str, details: Mapping[str, Any] | None = None) -> None:
        super().__init__(f"the LeRobot policy server refused the request ({code}): {message}")
        self.code = code
        self.message = message
        self.details = dict(details or {})


def segment(value: object, label: str) -> str:
    """``value`` if it is one safe key segment (LeRobot's ``validate_segment``), else refuse."""
    if not isinstance(value, str) or not _SEGMENT.fullmatch(value):
        raise LeRobotServerProtocolError(
            f"invalid {label} {value!r}: not a single safe key segment"
        )
    return value


def deployment_key(deployment: str) -> str:
    """``lerobot/inference/v1/deployments/{deployment}``."""
    return f"{KEY_ROOT}/{segment(deployment, 'deployment')}"


def instance_key(deployment: str, instance: str) -> str:
    """The key of one server boot under ``deployment``."""
    return f"{deployment_key(deployment)}/instances/{segment(instance, 'instance')}"


def session_key(deployment: str, instance: str, session: str) -> str:
    """The key of one admitted session."""
    return f"{instance_key(deployment, instance)}/sessions/{segment(session, 'session')}"


@dataclass(frozen=True)
class Envelope:
    """One message: LeRobot's ``Envelope`` with its correlation identity, validated on build."""

    message_type: str
    instance_id: str = ""
    session_id: str = ""
    generation: int = 0
    request_id: str = ""
    body: dict[str, Any] = field(default_factory=dict)
    version: int = ENVELOPE_VERSION

    def __post_init__(self) -> None:
        if type(self.version) is not int or self.version != ENVELOPE_VERSION:
            raise LeRobotServerProtocolError(f"unsupported envelope version {self.version!r}")
        if self.message_type not in MESSAGE_TYPES:
            raise LeRobotServerProtocolError(f"unknown message type {self.message_type!r}")
        if type(self.generation) is not int or not 0 <= self.generation < 2**63:
            raise LeRobotServerProtocolError(f"invalid generation {self.generation!r}")
        for label in ("instance_id", "session_id", "request_id"):
            value = getattr(self, label)
            if not isinstance(value, str):
                raise LeRobotServerProtocolError(f"invalid {label} {value!r}")
            if value:
                segment(value, label)
        if not isinstance(self.body, dict) or any(not isinstance(k, str) for k in self.body):
            raise LeRobotServerProtocolError("a message body must be a string-keyed map")
        if self.message_type in SESSION_MESSAGE_TYPES and not all(
            (self.instance_id, self.session_id, self.request_id)
        ):
            raise LeRobotServerProtocolError(
                f"a {self.message_type} message needs instance, session and request IDs"
            )


@dataclass(frozen=True)
class RgbFrame:
    """An explicitly RGB, HWC ``uint8`` frame, sent as a raw (lossless) ``rgb`` record."""

    array: npt.NDArray[np.uint8]


# ── codec ──────────────────────────────────────────────────────────────────────────────────────


def _msgpack() -> Any:
    try:
        import msgpack
    except ImportError as exc:
        raise MissingLeRobotServerError(INSTALL_HINT) from exc
    return msgpack


class _Budget:
    """LeRobot's ``_Budget``, for one message: on encoding every value visited counts as a node
    and is held to the depth limit, and on either side every tensor and frame counts its bytes
    once. (A received message's nodes and depth are counted while it is parsed.)"""

    def __init__(self) -> None:
        self.nodes = 0
        self.decoded_bytes = 0

    def visit(self, depth: int) -> None:
        self.nodes += 1
        if depth > MAX_DEPTH or self.nodes > MAX_NODES:
            raise LeRobotServerProtocolError(
                f"message nesting or node count exceeds LeRobot's limit ({MAX_DEPTH} levels, "
                f"{MAX_NODES} nodes)"
            )

    def allocate(self, size: int) -> None:
        self.decoded_bytes += size
        if self.decoded_bytes > MAX_DECODED_BYTES:
            raise LeRobotServerProtocolError(
                f"a message's tensors and frames exceed {MAX_DECODED_BYTES} decoded bytes"
            )


def _string(value: str) -> str:
    if len(value.encode("utf-8")) > MAX_STRING_BYTES:
        raise LeRobotServerProtocolError(f"a string exceeds {MAX_STRING_BYTES} bytes")
    return value


def _shape(shape: object) -> tuple[int, ...]:
    if not isinstance(shape, list | tuple) or len(shape) > MAX_RANK:
        raise LeRobotServerProtocolError(f"invalid tensor rank in shape {shape!r}")
    if any(type(dim) is not int or not 0 < dim <= MAX_DIMENSION for dim in shape):
        raise LeRobotServerProtocolError(f"invalid tensor dimensions {shape!r}")
    return tuple(shape)


def _tensor_meta(name: object, shape: object,
                 endian: object) -> tuple[np.dtype[Any], tuple[int, ...], int]:
    """A tensor's dtype, shape and byte size, refused before any storage is allocated for it."""
    if not isinstance(name, str) or name not in TENSOR_DTYPES or endian not in ("little", "big"):
        raise LeRobotServerProtocolError(f"unsupported tensor dtype {name!r} or endianness")
    dtype = np.dtype(name).newbyteorder("<" if endian == "little" else ">")
    dimensions = _shape(shape)
    size = math.prod(dimensions) * dtype.itemsize
    if size > MAX_TENSOR_BYTES:
        raise LeRobotServerProtocolError(f"a tensor exceeds {MAX_TENSOR_BYTES} bytes")
    return dtype, dimensions, size


def _rgb_shape(shape: object) -> tuple[int, ...]:
    dimensions = _shape(shape)
    if len(dimensions) != 3 or dimensions[2] != 3:
        raise LeRobotServerProtocolError(f"an RGB frame must be (H, W, 3), not {list(dimensions)}")
    if dimensions[0] * dimensions[1] > MAX_IMAGE_PIXELS:
        raise LeRobotServerProtocolError(f"an RGB frame exceeds {MAX_IMAGE_PIXELS} pixels")
    return dimensions


def _encode_rgb(frame: RgbFrame, budget: _Budget) -> dict[str, Any]:
    array = frame.array
    if not isinstance(array, np.ndarray) or array.dtype != np.uint8:
        raise LeRobotServerProtocolError("an RGB frame must be a uint8 numpy array")
    shape = _rgb_shape(array.shape)
    budget.allocate(math.prod(shape))
    data = array.tobytes(order="C")
    if len(data) > MAX_PAYLOAD_BYTES:
        raise LeRobotServerProtocolError(f"an RGB frame exceeds {MAX_PAYLOAD_BYTES} bytes")
    return {MARKER: "rgb", "encoding": "raw", "shape": list(shape), "dtype": "uint8",
            "channel_order": "RGB", "data": data}


def _encode_tensor(array: npt.NDArray[Any], budget: _Budget) -> dict[str, Any]:
    dtype, shape, size = _tensor_meta(array.dtype.name, array.shape, "little")
    budget.allocate(size)
    if array.dtype.kind == "f" and not np.isfinite(array).all():
        raise LeRobotServerProtocolError("a tensor holds non-finite values")
    if array.dtype.kind == "b":
        data = np.where(array, np.uint8(1), np.uint8(0)).tobytes(order="C")
    else:
        data = array.astype(dtype, copy=False).tobytes(order="C")
    return {MARKER: "tensor", "dtype": dtype.name, "shape": list(shape),
            "endianness": "little", "data": data}


def _encode_value(value: object, budget: _Budget, depth: int = 0) -> object:
    """LeRobot's ``_encode_value``: the same values, in the same order, under the same bounds."""
    budget.visit(depth)
    if isinstance(value, RgbFrame):
        return _encode_rgb(value, budget)
    if isinstance(value, np.ndarray):
        return _encode_tensor(value, budget)
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, float | np.floating):
        if not math.isfinite(float(value)):
            raise LeRobotServerProtocolError("a scalar is not finite")
        return float(value)
    if isinstance(value, int | np.integer):
        if not -(2**63) <= int(value) < 2**64:
            raise LeRobotServerProtocolError(f"the integer {int(value)} is outside MessagePack's "
                                             "range")
        return int(value)
    if isinstance(value, str):
        return _string(value)
    if isinstance(value, bytes):
        if len(value) > MAX_PAYLOAD_BYTES:
            raise LeRobotServerProtocolError(f"a byte string exceeds {MAX_PAYLOAD_BYTES} bytes")
        return value
    if isinstance(value, list | tuple):
        if len(value) > MAX_CONTAINER_ITEMS:
            raise LeRobotServerProtocolError(f"a sequence exceeds {MAX_CONTAINER_ITEMS} items")
        return [_encode_value(item, budget, depth + 1) for item in value]
    if isinstance(value, dict):
        if len(value) > MAX_CONTAINER_ITEMS or MARKER in value:
            raise LeRobotServerProtocolError(
                f"a map exceeds {MAX_CONTAINER_ITEMS} items or carries the codec marker"
            )
        if any(not isinstance(key, str) for key in value):
            raise LeRobotServerProtocolError("a map needs string keys")
        return {_string(key): _encode_value(item, budget, depth + 1)
                for key, item in value.items()}
    raise LeRobotServerProtocolError(f"cannot encode a {type(value).__name__}")


def encode_message(envelope: Envelope) -> bytes:
    """``envelope`` as LeRobot's ``encode_message`` writes it: one MessagePack map, bin type."""
    record = {
        "version": envelope.version,
        "message_type": envelope.message_type,
        "instance_id": envelope.instance_id,
        "session_id": envelope.session_id,
        "generation": envelope.generation,
        "request_id": envelope.request_id,
        "body": envelope.body,
    }
    encoded: bytes = _msgpack().packb(_encode_value(record, _Budget()), use_bin_type=True)
    if len(encoded) > MAX_PAYLOAD_BYTES:
        raise LeRobotServerProtocolError(f"a message exceeds {MAX_PAYLOAD_BYTES} bytes")
    return encoded


def _unique_map(pairs: list[tuple[Any, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if not isinstance(key, str) or key in result:
            raise LeRobotServerProtocolError("a map key is not a string or is repeated")
        result[key] = value
    return result


class _ParseBudget:
    """LeRobot's ``_UnpackBudget``, run by MessagePack as each container completes, so a message
    is refused before its whole tree is built, and peeking at another request's reply costs no
    more than decoding this one's.

    The node count is LeRobot's: a container counts one, and each of its values that is not a
    container counts one (a map's keys are bounded by the map and string limits instead). The
    depth check is LeRobot's decoder's, moved earlier: LeRobot checks depth only after parsing,
    as ``decode_message`` walks the body. Here each container records how many levels below it
    that walk would visit (a typed record is visited and not entered), and a container more than
    ``MAX_DEPTH`` levels deep is refused as soon as the container holding it completes. The body
    is a value of the envelope, at LeRobot's depth 0, so the bodies refused here are exactly the
    ones its decoder refuses for depth; ``peek_envelope`` refuses them too, where LeRobot's peek
    would not, and a LeRobot server never sends one. The walk's own node count never exceeds this
    one (it counts the same values, less the header and the inside of each typed record), so
    neither check is repeated on the walk.
    """

    def __init__(self) -> None:
        self.nodes = 0
        self._levels: dict[int, int] = {}  # id(container) -> levels below it, until its parent

    def _complete(self, values: list[Any], *, record: bool) -> int:
        self.nodes += 1 + sum(not isinstance(value, list | dict) for value in values)
        if self.nodes > MAX_NODES:
            raise LeRobotServerProtocolError(
                f"a message holds more than {MAX_NODES} nodes (refused while parsing)"
            )
        below = [self._levels.pop(id(v), 0) for v in values if isinstance(v, list | dict)]
        if record or not values:
            return 0
        if any(levels > MAX_DEPTH for levels in below):
            raise LeRobotServerProtocolError(
                f"message nesting exceeds LeRobot's limit of {MAX_DEPTH} levels (refused while "
                "parsing)"
            )
        return 1 + max(below, default=0)

    def sequence(self, items: list[Any]) -> list[Any]:
        self._levels[id(items)] = self._complete(items, record=False)
        return items

    def mapping(self, pairs: list[tuple[Any, Any]]) -> dict[str, Any]:
        levels = self._complete([value for _, value in pairs],
                                record=any(key == MARKER for key, _ in pairs))
        result = _unique_map(pairs)
        self._levels[id(result)] = levels
        return result


def _reject_extension(code: int, data: bytes) -> object:
    raise LeRobotServerProtocolError("MessagePack extension types are not part of the protocol")


def _unpack(payload: bytes) -> tuple[Envelope, object]:
    """The envelope header, validated before any tensor is materialised, and the raw body."""
    if not isinstance(payload, bytes) or len(payload) > MAX_PAYLOAD_BYTES:
        raise LeRobotServerProtocolError("a message is not bytes or exceeds the payload limit")
    msgpack = _msgpack()
    budget = _ParseBudget()
    try:
        record = msgpack.unpackb(
            payload, raw=False, strict_map_key=True, object_pairs_hook=budget.mapping,
            list_hook=budget.sequence, ext_hook=_reject_extension, max_str_len=MAX_STRING_BYTES,
            max_bin_len=MAX_PAYLOAD_BYTES, max_array_len=MAX_CONTAINER_ITEMS,
            max_map_len=MAX_CONTAINER_ITEMS, max_ext_len=0,
        )
    except LeRobotServerProtocolError:
        raise
    except (ValueError, TypeError, OverflowError, RecursionError) as exc:
        raise LeRobotServerProtocolError(f"not a MessagePack envelope: {exc}") from exc
    if not isinstance(record, dict) or any(key not in record for key in (*_HEADER, "body")):
        raise LeRobotServerProtocolError("an incomplete message envelope")
    header = {key: record[key] for key in _HEADER}
    return Envelope(**header), record["body"]


def _decode_record(record: Mapping[str, Any], budget: _Budget) -> npt.NDArray[Any]:
    """LeRobot's ``_decode_record``: sizes are checked before any array is allocated."""
    data = record.get("data")
    if not isinstance(data, bytes) or len(data) > MAX_PAYLOAD_BYTES:
        raise LeRobotServerProtocolError("a typed record carries no valid byte payload")
    if record[MARKER] == "tensor":
        dtype, shape, size = _tensor_meta(record.get("dtype"), record.get("shape"),
                                          record.get("endianness"))
        if len(data) != size:
            raise LeRobotServerProtocolError(
                "a tensor's byte count does not match its dtype and shape"
            )
        budget.allocate(size)
        if dtype.kind == "b" and np.any(np.frombuffer(data, dtype=np.uint8) > 1):
            raise LeRobotServerProtocolError("a boolean tensor holds bytes other than 0 and 1")
        array = np.frombuffer(data, dtype=dtype).reshape(shape)
        if dtype.kind == "f" and not np.isfinite(array).all():
            raise LeRobotServerProtocolError("a tensor holds non-finite values")
        return array.astype(dtype.newbyteorder("="), copy=True)
    if record[MARKER] != "rgb":
        raise LeRobotServerProtocolError(f"unknown typed record {record[MARKER]!r}")
    shape = _rgb_shape(record.get("shape"))
    if record.get("dtype") != "uint8" or record.get("channel_order") != "RGB":
        raise LeRobotServerProtocolError("an rgb record that is not uint8 RGB")
    budget.allocate(math.prod(shape))
    if record.get("encoding") != "raw":
        raise LeRobotServerProtocolError("an rgb record this client cannot read (raw only)")
    if len(data) != math.prod(shape):
        raise LeRobotServerProtocolError("an rgb record's byte count does not match its shape")
    return np.frombuffer(data, dtype=np.uint8).reshape(shape).copy()


def _decode_value(value: object, budget: _Budget) -> object:
    # Nodes and nesting were counted while parsing (:class:`_ParseBudget`), as strictly as
    # LeRobot's decoder counts them on this walk, so only the decoded bytes are counted here.
    if isinstance(value, dict):
        if MARKER in value:
            return _decode_record(value, budget)
        return {key: _decode_value(item, budget) for key, item in value.items()}
    if isinstance(value, list):
        return [_decode_value(item, budget) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        raise LeRobotServerProtocolError("a scalar is not finite")
    return value


def peek_envelope(payload: bytes) -> Envelope:
    """The header alone, so a stale reply is recognised before its body is decoded. Parsing is
    bounded as :func:`decode_message`'s is (see :class:`_ParseBudget`)."""
    return _unpack(payload)[0]


def decode_message(payload: bytes) -> Envelope:
    """A whole message: header validated first, then tensors and frames materialised."""
    header, body = _unpack(payload)
    if not isinstance(body, dict) or MARKER in body:
        raise LeRobotServerProtocolError("a message body must be a map, not a typed record")
    budget = _Budget()
    decoded = {key: _decode_value(value, budget) for key, value in body.items()}
    return Envelope(header.message_type, header.instance_id, header.session_id,
                    header.generation, header.request_id, decoded)


def correlates(reply: Envelope, request: Envelope, *, check_session: bool = True) -> bool:
    """Whether ``reply`` carries ``request``'s request ID, generation, instance and session."""
    return (
        reply.request_id == request.request_id
        and reply.generation == request.generation
        and (not request.instance_id or reply.instance_id == request.instance_id)
        and (not check_session or reply.session_id == request.session_id)
    )


def raise_if_error(reply: Envelope) -> None:
    """Raise the server's error envelope as :class:`LeRobotServerRefusal`; else do nothing."""
    if reply.message_type != "error":
        return
    code, message, details = (reply.body.get(k) for k in ("code", "message", "details"))
    if code not in ERROR_CODES or not isinstance(message, str):
        raise LeRobotServerProtocolError(f"an error reply with no valid code or message: {code!r}")
    if details is not None and not isinstance(details, dict):
        raise LeRobotServerProtocolError("an error reply whose details are not a map")
    raise LeRobotServerRefusal(code, message, details)


def check_reply(reply: Envelope, request: Envelope, expected: str, *,
                check_session: bool = True) -> Envelope:
    """``reply`` if it answers ``request`` with ``expected``; LeRobot's ``validate_reply``."""
    if not correlates(reply, request, check_session=check_session):
        raise LeRobotServerProtocolError(
            f"a reply to {request.message_type} {request.request_id!r} carries another request's "
            "identity"
        )
    raise_if_error(reply)
    if reply.message_type != expected:
        raise LeRobotServerProtocolError(
            f"expected a {expected} reply to {request.message_type}, got {reply.message_type}"
        )
    return reply


# ── the descriptor ─────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class FeatureSpec:
    """One declared value, LeRobot's ``FeatureSpec``: field order is the wire order."""

    name: str
    shape: tuple[int, ...]
    dtype: str
    kind: str = "tensor"
    names: tuple[str, ...] = ()
    semantics: str = ""

    def record(self) -> dict[str, Any]:
        """The map the server compares field for field (``dataclasses.asdict`` order)."""
        return {"name": self.name, "shape": list(self.shape), "dtype": self.dtype,
                "kind": self.kind, "names": list(self.names), "semantics": self.semantics}


def read_feature(value: object, where: str) -> FeatureSpec:
    """A :class:`FeatureSpec` from a descriptor map, checked the way LeRobot checks one."""
    if not isinstance(value, dict):
        raise LeRobotServerProtocolError(f"{where} is not a feature map")
    name, dtype, kind = value.get("name"), value.get("dtype"), value.get("kind", "tensor")
    names, semantics = value.get("names", []), value.get("semantics", "")
    if not isinstance(name, str) or not name.strip() or not isinstance(dtype, str):
        raise LeRobotServerProtocolError(f"{where} has no valid name or dtype")
    if kind not in ("tensor", "rgb") or not isinstance(semantics, str) or not semantics.strip():
        raise LeRobotServerProtocolError(f"{where} ({name!r}) has no valid kind or semantics")
    if not isinstance(names, list) or any(not isinstance(n, str) for n in names):
        raise LeRobotServerProtocolError(f"{where} ({name!r}) has invalid component names")
    shape = _shape(value.get("shape"))
    return FeatureSpec(name, shape, dtype, kind, tuple(names), semantics)


def _number(value: object, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        raise LeRobotServerProtocolError(f"the descriptor's {where} is not a finite number")
    return float(value)


def _count(value: object, where: str) -> int:
    if type(value) is not int or value <= 0:
        raise LeRobotServerProtocolError(f"the descriptor's {where} is not a positive integer")
    return value


@dataclass(frozen=True)
class Descriptor:
    """A ready server's descriptor (``SessionWorker.descriptor``), validated."""

    deployment: str
    instance_id: str
    artifact_identity: str
    semantics: str
    software: str | None
    modes: tuple[str, ...]
    prediction_steps: int
    execution_steps: int
    action_interval: float
    features: tuple[FeatureSpec, ...]
    action_feature: FeatureSpec
    limits: Mapping[str, Any]
    capabilities: Mapping[str, Any]


def _capabilities(body: Mapping[str, Any]) -> Mapping[str, Any]:
    caps = body.get("capabilities")
    if not isinstance(caps, dict):
        raise LeRobotServerProtocolError("the descriptor carries no capabilities map")
    return caps


def read_descriptor(body: Mapping[str, Any]) -> Descriptor:
    """The descriptor in a ``descriptor`` reply's body; anything malformed is refused."""
    caps = _capabilities(body)
    modes = caps.get("modes")
    if not isinstance(modes, list) or not modes or any(not isinstance(m, str) for m in modes):
        raise LeRobotServerProtocolError("the descriptor's capabilities name no execution modes")
    features = caps.get("features")
    if not isinstance(features, list):
        raise LeRobotServerProtocolError("the descriptor's capabilities list no features")
    software = body.get("software")
    version = software.get("lerobot_version") if isinstance(software, dict) else None
    limits = body.get("limits")
    return Descriptor(
        deployment=segment(body.get("deployment"), "deployment"),
        instance_id=segment(body.get("instance_id"), "instance"),
        artifact_identity=str(body.get("artifact_identity", "")),
        semantics=str(body.get("semantics", "")),
        software=version if isinstance(version, str) else None,
        modes=tuple(modes),
        prediction_steps=_count(caps.get("prediction_steps"), "prediction_steps"),
        execution_steps=_count(caps.get("execution_steps"), "execution_steps"),
        action_interval=_number(caps.get("action_interval"), "action_interval"),
        features=tuple(read_feature(f, f"feature {i}") for i, f in enumerate(features)),
        action_feature=read_feature(caps.get("action_feature"), "the action feature"),
        limits=limits if isinstance(limits, dict) else {},
        capabilities=caps,
    )


# ── transport ──────────────────────────────────────────────────────────────────────────────────


class Subscription(Protocol):
    """Payloads published on one key, oldest first; ``get`` returns ``None`` on a timeout."""

    dropped: int

    def get(self, timeout: float) -> bytes | None: ...

    def close(self) -> None: ...


class Token(Protocol):
    """A liveliness token: the server reads the session's presence from it."""

    def close(self) -> None: ...


class Liveliness(Protocol):
    """Changes to the liveliness tokens on one key, oldest first: ``True`` when a token is
    declared (or already was, when the watch began), ``False`` when one is withdrawn, ``None`` on
    a timeout. ``dropped`` counts the changes a full channel lost."""

    dropped: int

    def get(self, timeout: float) -> bool | None: ...

    def close(self) -> None: ...


class Transport(Protocol):
    """The Zenoh operations the client uses. :class:`ZenohTransport` is the real one."""

    def open(self) -> None: ...

    def query(self, key: str, payload: bytes, timeout: float) -> list[bytes]: ...

    def publish(self, key: str, payload: bytes) -> None: ...

    def subscribe(self, key: str, capacity: int) -> Subscription: ...

    def subscribe_liveliness(self, key: str, capacity: int) -> Liveliness: ...

    def declare_token(self, key: str) -> Token: ...

    def wait_for_subscriber(self, key: str, timeout: float) -> None: ...

    def close(self) -> None: ...


def _zenoh() -> Any:
    try:
        import zenoh
    except ImportError as exc:
        raise MissingLeRobotServerError(INSTALL_HINT) from exc
    return zenoh


def _matching(entity: Any) -> bool:
    # zenoh 1.9's stub types matching_status as bool; the runtime returns a MatchingStatus.
    status = entity.matching_status
    return bool(getattr(status, "matching", status))


class _Inbox[T]:
    """A bounded FIFO a Zenoh callback fills; a full inbox drops what arrives and counts it."""

    def __init__(self, capacity: int) -> None:
        self._queue: queue.Queue[T] = queue.Queue(capacity)
        self.dropped = 0
        self.handle: Any = None

    def offer(self, item: T) -> None:
        try:
            self._queue.put_nowait(item)
        except queue.Full:
            self.dropped += 1

    def get(self, timeout: float) -> T | None:
        try:
            return self._queue.get(timeout=max(0.0, timeout))
        except queue.Empty:
            return None

    def close(self) -> None:
        handle, self.handle = self.handle, None
        if handle is not None:
            handle.undeclare()


class _ZenohToken:
    def __init__(self, handle: Any) -> None:
        self._handle: Any = handle

    def close(self) -> None:
        handle, self._handle = self._handle, None
        if handle is not None:
            handle.undeclare()


class ZenohTransport:
    """The real transport: one Zenoh session, configured the way LeRobot's client configures it.

    Explicit endpoints, multicast and gossip scouting off, shared memory off; ``config_file`` (a
    Zenoh JSON5 file, for TLS and access control) is read first and its topology overridden.
    """

    def __init__(self, endpoint: str, *, mode: str = "peer", config_file: str | None = None,
                 open_timeout: float = HANDSHAKE_TIMEOUT) -> None:
        if mode not in ("peer", "client"):
            raise LeRobotServerMismatch(f"Zenoh mode must be peer or client, not {mode!r}")
        self.endpoint, self.mode, self.config_file = endpoint, mode, config_file
        self.open_timeout = float(open_timeout)
        self._session: Any = None
        self._inboxes: list[_Inbox[Any]] = []
        self._tokens: list[_ZenohToken] = []

    def open(self) -> None:
        zenoh = _zenoh()
        config = zenoh.Config.from_file(self.config_file) if self.config_file else zenoh.Config()
        for key, value in {
            "mode": self.mode,
            "connect/endpoints": [self.endpoint],
            "listen/endpoints": [],
            "scouting/multicast/enabled": False,
            "scouting/gossip/enabled": False,
            "transport/shared_memory/enabled": False,
            "connect/timeout_ms": int(self.open_timeout * 1000),
            "connect/exit_on_failure": True,
        }.items():
            config.insert_json5(key, json.dumps(value))
        try:
            self._session = zenoh.open(config)
        except Exception as exc:  # the binding raises its own ZError; any failure is "unreachable"
            raise LeRobotServerUnreachable(
                f"no Zenoh session to {self.endpoint!r} ({self.mode} mode): {exc}. Is "
                "lerobot-policy-server running and listening there?"
            ) from exc

    @property
    def session(self) -> Any:
        if self._session is None:
            raise LeRobotServerUnreachable("the Zenoh session is not open")
        return self._session

    def _wait_matching(self, entity: Any, key: str, deadline: float, what: str) -> None:
        while not _matching(entity):
            if time.monotonic() >= deadline:
                raise TimeoutError(f"no {what} for {key} before the deadline")
            time.sleep(0.005)

    def query(self, key: str, payload: bytes, timeout: float) -> list[bytes]:
        """Every reply to one query, as LeRobot's ``ZenohTransport.query`` collects them.

        Each reply's size is read before its bytes are copied, and a query whose replies exceed
        ``MAX_REPLIES`` or ``MAX_PAYLOAD_BYTES`` in all is refused, not truncated. Replies travel
        under ``DROP`` congestion control, LeRobot's default, and the query is cancelled once it
        is answered or abandoned.
        """
        zenoh = _zenoh()
        deadline = time.monotonic() + timeout
        # A fresh session may precede the routing declarations; wait, then ask once, never retry.
        with self.session.declare_querier(key) as querier:
            self._wait_matching(querier, key, deadline, "queryable")
        replies: list[bytes] = []
        errors: list[str] = []
        finished = threading.Event()
        cancellation = zenoh.CancellationToken()

        def receive(reply: Any) -> None:
            if errors:
                return
            if reply.ok is None:
                err = reply.err
                if err is None or len(err.payload) > 2048:
                    errors.append("an invalid or oversized Zenoh query error")
                else:
                    errors.append(err.payload.to_bytes().decode("utf-8", errors="replace"))
                return
            value = reply.ok.payload
            if (len(replies) >= MAX_REPLIES
                    or len(value) + sum(map(len, replies)) > MAX_PAYLOAD_BYTES):
                errors.append(f"more than {MAX_REPLIES} replies, or more than "
                              f"{MAX_PAYLOAD_BYTES} bytes of them")
                return
            replies.append(value.to_bytes())

        try:
            self.session.get(
                key, zenoh.handlers.Callback(receive, drop=finished.set, indirect=False),
                payload=payload, timeout=max(0.001, deadline - time.monotonic()),
                target=zenoh.QueryTarget.ALL, consolidation=zenoh.ConsolidationMode.NONE,
                congestion_control=zenoh.CongestionControl.DROP, cancellation_token=cancellation,
            )
            if not finished.wait(max(0.0, deadline - time.monotonic()) + 0.5):
                raise TimeoutError(f"the query on {key} was not answered before its deadline")
        finally:
            cancellation.cancel()
        if errors:
            if "timeout" in errors[0].lower():
                raise TimeoutError(f"the query on {key} timed out")
            raise LeRobotServerProtocolError(f"the query on {key} failed: {errors[0]}")
        return replies

    def publish(self, key: str, payload: bytes) -> None:
        zenoh = _zenoh()
        self.session.put(key, payload, congestion_control=zenoh.CongestionControl.DROP)

    def subscribe(self, key: str, capacity: int) -> Subscription:
        zenoh = _zenoh()
        inbox: _Inbox[bytes] = _Inbox(capacity)

        def receive(sample: Any) -> None:
            if len(sample.payload) > MAX_PAYLOAD_BYTES:
                inbox.dropped += 1
            else:
                inbox.offer(sample.payload.to_bytes())

        inbox.handle = self.session.declare_subscriber(
            key, zenoh.handlers.Callback(receive, indirect=False)
        )
        self._inboxes.append(inbox)
        return inbox

    def subscribe_liveliness(self, key: str, capacity: int) -> Liveliness:
        """Watch the liveliness tokens on ``key``, those already declared included (LeRobot's
        ``subscribe_liveliness``, ``history=True``)."""
        zenoh = _zenoh()
        inbox: _Inbox[bool] = _Inbox(capacity)

        def receive(sample: Any) -> None:
            inbox.offer(sample.kind == zenoh.SampleKind.PUT)

        inbox.handle = self.session.liveliness().declare_subscriber(
            key, zenoh.handlers.Callback(receive, indirect=False), history=True
        )
        self._inboxes.append(inbox)
        return inbox

    def declare_token(self, key: str) -> Token:
        token = _ZenohToken(self.session.liveliness().declare_token(key))
        self._tokens.append(token)
        return token

    def wait_for_subscriber(self, key: str, timeout: float) -> None:
        zenoh = _zenoh()
        deadline = time.monotonic() + timeout
        with self.session.declare_publisher(
            key, congestion_control=zenoh.CongestionControl.DROP
        ) as publisher:
            self._wait_matching(publisher, key, deadline, "subscriber")

    def close(self) -> None:
        closeables: list[_Inbox[Any] | _ZenohToken] = [*self._inboxes, *self._tokens]
        for closeable in closeables:
            with suppress(Exception):  # tearing down: an undeclare that fails changes nothing
                closeable.close()
        self._inboxes, self._tokens = [], []
        session, self._session = self._session, None
        if session is not None:
            with suppress(Exception):
                session.close()


__all__ = [
    "ACTION_TIMEOUT",
    "CLOSE_TIMEOUT",
    "DEFAULT_ENDPOINT",
    "ENVELOPE_VERSION",
    "ERROR_CODES",
    "HANDSHAKE_TIMEOUT",
    "INSTALL_HINT",
    "KEY_ROOT",
    "MARKER",
    "MAX_REPLIES",
    "MESSAGE_TYPES",
    "PROTOCOL_VERSION",
    "Descriptor",
    "Envelope",
    "FeatureSpec",
    "LeRobotServerError",
    "LeRobotServerMismatch",
    "LeRobotServerProtocolError",
    "LeRobotServerRefusal",
    "LeRobotServerUnreachable",
    "Liveliness",
    "MissingLeRobotServerError",
    "RgbFrame",
    "Subscription",
    "Token",
    "Transport",
    "ZenohTransport",
    "check_reply",
    "correlates",
    "decode_message",
    "deployment_key",
    "encode_message",
    "instance_key",
    "peek_envelope",
    "raise_if_error",
    "read_descriptor",
    "read_feature",
    "segment",
    "session_key",
]
