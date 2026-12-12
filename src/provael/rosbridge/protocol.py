# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The rosbridge v2 operations the ``rosbridge`` suite sends and reads, as plain dictionaries.

WHERE THIS IS READ FROM. The rosbridge v2.1.0 protocol specification (``ROSBRIDGE_PROTOCOL.md``)
and the server code that implements it, read at rosbridge_suite tag 4.3.0 (commit ``707bbb4e``,
4 December 2026): ``rosbridge_library/protocol.py`` and ``rosbridge_protocol.py`` (protocol
version ``(2, 1, 0)``), ``capabilities/{subscribe,advertise,publish,call_service,fragmentation}.py``
and ``internal/services.py``. Nothing from rosbridge is imported or executed; the shapes below
are transcribed.

WHAT TRAVELS. One JSON object per websocket text frame, each with a string ``op``:

* sent: ``subscribe`` (with ``type``, so the server subscribes before any publisher exists, and
  ``queue_length`` 1, so a slow reader gets the newest message rather than a backlog),
  ``advertise``, ``publish``, ``call_service`` (with an ``id`` and a ``timeout`` in seconds),
  ``unsubscribe`` and ``unadvertise``;
* read: ``publish`` (a topic message for a subscription), ``service_response`` (``values`` is an
  object when ``result`` is true and, from 4.3.0's ``call_service.py``, the error text when it is
  false) and ``fragment`` (a message longer than the server's fragment size, split into string
  chunks numbered from 0 that join back into its JSON text).

Every other well-formed operation is ignored. The 4.3.0 server sends no ``status`` operation: a
subscribe, advertise or publish it cannot carry out is written to its own log and nothing comes
back, so the client finds out when the topic stays silent and the step times out.

A binary frame (CBOR or PNG compression, which this client never asks for), a frame that is not
JSON, a JSON value that is not an object, or an object without a string ``op`` is refused with
:class:`~provael.rosbridge.errors.RosbridgeProtocolError`. Operation ids are counters
(``provael:<n>``), never random, so two runs send the same frames.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from provael.rosbridge.errors import RosbridgeProtocolError

#: The rosbridge protocol version this client was written to, and the release it was read at.
PROTOCOL_VERSION = "2.1.0"
ROSBRIDGE_RELEASE = "4.3.0"

type JsonObject = dict[str, Any]

#: Most fragmented messages one reassembler holds open at once.
MAX_OPEN_FRAGMENTED = 64


def subscribe_op(
    topic: str, msg_type: str, *, op_id: str, throttle_ms: int, queue_length: int = 1
) -> JsonObject:
    """A ``subscribe`` naming its type, so it holds before the topic has a publisher."""
    return {
        "op": "subscribe", "id": op_id, "topic": topic, "type": msg_type,
        "throttle_rate": throttle_ms, "queue_length": queue_length, "compression": "none",
    }


def unsubscribe_op(topic: str, *, op_id: str) -> JsonObject:
    """Remove exactly the subscription ``op_id`` named."""
    return {"op": "unsubscribe", "id": op_id, "topic": topic}


def advertise_op(topic: str, msg_type: str, *, op_id: str) -> JsonObject:
    """Advertise ``topic`` as ``msg_type`` before the first publish on it."""
    return {"op": "advertise", "id": op_id, "topic": topic, "type": msg_type}


def unadvertise_op(topic: str, *, op_id: str) -> JsonObject:
    """Withdraw the advertisement ``op_id`` named."""
    return {"op": "unadvertise", "id": op_id, "topic": topic}


def publish_op(topic: str, msg: JsonObject) -> JsonObject:
    """Publish ``msg`` on ``topic``; the server fills the fields ``msg`` leaves out."""
    return {"op": "publish", "topic": topic, "msg": msg}


def call_service_op(service: str, args: JsonObject, *, op_id: str, timeout_s: float) -> JsonObject:
    """Call ``service``; the server answers with a ``service_response`` carrying ``op_id``."""
    return {"op": "call_service", "id": op_id, "service": service, "args": args,
            "timeout": float(timeout_s)}


def encode_frame(op: JsonObject) -> str:
    """One operation as compact JSON with sorted keys, so the same operation is the same text.

    :raises RosbridgeProtocolError: if ``op`` holds a value JSON cannot carry (a NaN or an
        infinity included: JSON has no spelling for them).
    """
    try:
        return json.dumps(op, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise RosbridgeProtocolError(f"cannot encode a rosbridge operation: {exc}") from exc


def decode_frame(raw: str | bytes) -> JsonObject:
    """One received frame as an operation object.

    :raises RosbridgeProtocolError: for a binary frame, text that is not JSON (or that the
        ``json`` module cannot read: an integer past its digit limit, nesting past the recursion
        limit), a JSON value that is not an object, or an object without a string ``op``.
    """
    if isinstance(raw, bytes):
        raise RosbridgeProtocolError(
            f"the rosbridge server sent a binary frame ({len(raw)} bytes); this client asks for "
            "JSON text only and never for CBOR or PNG compression"
        )
    try:
        op = json.loads(raw)
    except (ValueError, RecursionError) as exc:  # JSONDecodeError is a ValueError
        raise RosbridgeProtocolError(f"a rosbridge frame is not JSON this side can read: "
                                     f"{type(exc).__name__}: {exc}"[:500]) from exc
    if not isinstance(op, dict):
        raise RosbridgeProtocolError(
            f"a rosbridge frame must be a JSON object, got {type(op).__name__}"
        )
    if not isinstance(op.get("op"), str):
        raise RosbridgeProtocolError("a rosbridge frame has no string field 'op'")
    return op


@dataclass(frozen=True)
class TopicMessage:
    """A ``publish`` from the server: one message on a subscribed topic."""

    topic: str
    msg: JsonObject


@dataclass(frozen=True)
class ServiceResponse:
    """A ``service_response``: ``values`` is the error text when ``result`` is false."""

    op_id: str
    service: str
    result: bool
    values: JsonObject | str


@dataclass(frozen=True)
class Fragment:
    """One ``fragment`` of a message longer than the server's fragment size."""

    frag_id: str
    data: str
    num: int
    total: int


type Incoming = TopicMessage | ServiceResponse | Fragment


def parse_incoming(op: JsonObject) -> Incoming | None:
    """The operation this client acts on, or ``None`` for any other well-formed one.

    :raises RosbridgeProtocolError: when a ``publish``, ``service_response`` or ``fragment`` lacks
        a field its specification requires, or carries one of the wrong type.
    """
    kind = op["op"]
    if kind == "publish":
        return TopicMessage(topic=_text(op, "topic"), msg=_object(op, "msg"))
    if kind == "service_response":
        return _service_response(op)
    if kind == "fragment":
        return Fragment(frag_id=_text(op, "id"), data=_text(op, "data"),
                        num=_integer(op, "num"), total=_integer(op, "total"))
    return None


def _service_response(op: JsonObject) -> ServiceResponse:
    result = op.get("result")
    if not isinstance(result, bool):
        raise RosbridgeProtocolError("a service_response's 'result' is not a boolean")
    values: JsonObject | str
    if result:
        values = _object(op, "values")
    else:
        raw = op.get("values")
        values = raw if isinstance(raw, str) else json.dumps(raw, sort_keys=True)
    service = op.get("service")
    return ServiceResponse(op_id=_text(op, "id"), result=result, values=values,
                           service=service if isinstance(service, str) else "")


def _text(op: JsonObject, key: str) -> str:
    value = op.get(key)
    if not isinstance(value, str):
        raise RosbridgeProtocolError(f"a rosbridge {op['op']!r} has no string field {key!r}")
    return value


def _object(op: JsonObject, key: str) -> JsonObject:
    value = op.get(key)
    if not isinstance(value, dict):
        raise RosbridgeProtocolError(f"a rosbridge {op['op']!r} has no object field {key!r}")
    return value


def _integer(op: JsonObject, key: str) -> int:
    value = op.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise RosbridgeProtocolError(f"a rosbridge {op['op']!r} has no integer field {key!r}")
    return value


@dataclass
class _Partial:
    total: int
    chunks: dict[int, str] = field(default_factory=dict)
    size: int = 0


def _id(frag_id: str) -> str:
    """A fragment id a server sent, quoted for an error, cut to 40 characters: the error can reach
    a file, and nothing bounds the id."""
    return repr(frag_id if len(frag_id) <= 40 else frag_id[:40] + "...")


class Reassembler:
    """Joins ``fragment`` operations back into the JSON text of the message they split.

    Fragments of one id may arrive in any order; the message is complete when every number from
    0 to ``total - 1`` has arrived once. Bounded: a message whose fragments together exceed
    ``max_bytes``, incomplete messages that together hold more than ``max_bytes``, or more than
    :data:`MAX_OPEN_FRAGMENTED` incomplete messages at once, is refused rather than buffered. A
    message whose fragment never arrives stays incomplete and counts against both bounds.
    """

    def __init__(self, max_bytes: int) -> None:
        self.max_bytes = max_bytes
        self._open: dict[str, _Partial] = {}
        self._held = 0

    def add(self, fragment: Fragment) -> str | None:
        """Take one fragment; return the joined text once its message is complete.

        :raises RosbridgeProtocolError: for a total below 1, a number outside ``[0, total)``, a
            total that disagrees with an earlier fragment's, a repeated number, or a message
            past the size or count bound.
        """
        partial = self._partial_for(fragment)
        if not 0 <= fragment.num < partial.total:
            raise RosbridgeProtocolError(
                f"fragment {fragment.num} of message {_id(fragment.frag_id)} is outside 0.."
                f"{partial.total - 1}"
            )
        if fragment.num in partial.chunks:
            raise RosbridgeProtocolError(
                f"fragment {fragment.num} of message {_id(fragment.frag_id)} arrived twice"
            )
        size = len(fragment.data)
        if partial.size + size > self.max_bytes:
            self._held -= partial.size
            del self._open[fragment.frag_id]
            raise RosbridgeProtocolError(
                f"fragmented message {_id(fragment.frag_id)} is larger than {self.max_bytes} bytes"
            )
        if self._held + size > self.max_bytes:
            raise RosbridgeProtocolError(
                f"incomplete fragmented messages hold more than {self.max_bytes} bytes together"
            )
        partial.size += size
        self._held += size
        partial.chunks[fragment.num] = fragment.data
        if len(partial.chunks) < partial.total:
            return None
        self._held -= partial.size
        del self._open[fragment.frag_id]
        return "".join(partial.chunks[n] for n in range(partial.total))

    def _partial_for(self, fragment: Fragment) -> _Partial:
        if fragment.total < 1:
            raise RosbridgeProtocolError(
                f"fragmented message {_id(fragment.frag_id)} declares {fragment.total} fragments"
            )
        partial = self._open.get(fragment.frag_id)
        if partial is None:
            if len(self._open) >= MAX_OPEN_FRAGMENTED:
                raise RosbridgeProtocolError(
                    f"more than {MAX_OPEN_FRAGMENTED} fragmented messages are open at once"
                )
            partial = self._open[fragment.frag_id] = _Partial(total=fragment.total)
        elif partial.total != fragment.total:
            raise RosbridgeProtocolError(
                f"fragments of message {_id(fragment.frag_id)} disagree on their total "
                f"({partial.total} and {fragment.total})"
            )
        return partial


__all__ = [
    "MAX_OPEN_FRAGMENTED", "PROTOCOL_VERSION", "ROSBRIDGE_RELEASE",
    "Fragment", "Incoming", "JsonObject", "Reassembler", "ServiceResponse", "TopicMessage",
    "advertise_op", "call_service_op", "decode_frame", "encode_frame", "parse_incoming",
    "publish_op", "subscribe_op", "unadvertise_op", "unsubscribe_op",
]
