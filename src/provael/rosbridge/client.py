# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""A small synchronous rosbridge v2 client over one websocket, read on the caller's thread.

WHY NOT ROSLIBPY. roslibpy speaks the same protocol through autobahn and twisted, an event loop
the runner would have to host on a thread of its own. The suite needs six operations and one
wait (:mod:`provael.rosbridge.protocol`), so this client is written on ``websockets``' sync
client, the package the ``[remote]`` extra and the dev group already install: the lock does not
move. ``websockets`` is imported lazily, on :meth:`RosbridgeClient.open`.

THE MODEL. Every topic message received is stamped with an arrival counter and kept as that
topic's latest message; nothing older is kept. A step reads freshness from the counter: it marks
it, publishes the action, then waits until each topic it needs has a message received after the
mark. That is receive order, not ROS time: a frame sampled just before the action and received just
after it counts as fresh, and the first pose after an action may predate the action's effect.

FAILURE IS LOUD. A dropped connection, a timeout or a malformed frame raises a
:class:`~provael.rosbridge.errors.RosbridgeError` subclass and leaves the client closed; nothing
is retried or reconnected. Every operation id is a counter, never random, so two runs against the
same server send the same frames.
"""

from __future__ import annotations

import time
from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from provael.rosbridge.errors import (
    MissingWebsocketsError,
    RosbridgeConnectionError,
    RosbridgeError,
    RosbridgeProtocolError,
    RosbridgeServiceError,
    RosbridgeTimeoutError,
)
from provael.rosbridge.protocol import (
    Fragment,
    JsonObject,
    Reassembler,
    ServiceResponse,
    TopicMessage,
    advertise_op,
    call_service_op,
    decode_frame,
    encode_frame,
    parse_incoming,
    publish_op,
    subscribe_op,
    unadvertise_op,
    unsubscribe_op,
)

if TYPE_CHECKING:
    from websockets.sync.client import ClientConnection

#: The install line a missing ``websockets`` points at.
INSTALL_HINT = "--suite rosbridge needs the websockets package: pip install 'provael[remote]'"

#: Seconds a close waits for the server's closing handshake.
CLOSE_TIMEOUT_S = 2.0

#: The most frames one :meth:`RosbridgeClient.drain` reads.
DRAIN_LIMIT = 4096


@dataclass(frozen=True)
class Received:
    """A topic's latest message and the arrival counter it was stamped with."""

    seq: int
    msg: JsonObject


class RosbridgeClient:
    """One websocket to a rosbridge server, its subscriptions, and each topic's latest message."""

    def __init__(self, url: str, *, open_timeout_s: float, max_message_bytes: int) -> None:
        self.url = url
        self.open_timeout_s = open_timeout_s
        self.max_message_bytes = max_message_bytes
        self._conn: ClientConnection | None = None
        self._closed = False
        self._next_id = 0
        self._seq = 0
        self._latest: dict[str, Received] = {}
        self._last_true: dict[str, int] = {}
        self._responses: dict[str, ServiceResponse] = {}
        self._subscribed: list[tuple[str, str]] = []
        self._topics: set[str] = set()
        self._advertised: list[tuple[str, str]] = []
        self._reassembler = Reassembler(max_message_bytes)

    # ── the connection ────────────────────────────────────────────────────────────────────────

    def open(self) -> None:
        """Open the websocket; refuse a second open, and an open after a close.

        :raises MissingWebsocketsError: when ``websockets`` is not installed.
        :raises RosbridgeConnectionError: when the handshake fails or does not finish in time.
        """
        if self._conn is not None or self._closed:
            raise RosbridgeConnectionError("this rosbridge client was already opened once")
        connect = _connect_function()
        from websockets.exceptions import WebSocketException

        try:
            self._conn = connect(
                self.url, open_timeout=self.open_timeout_s, close_timeout=CLOSE_TIMEOUT_S,
                max_size=self.max_message_bytes, compression=None, ping_interval=None,
            )
        except (OSError, TimeoutError, WebSocketException) as exc:
            self._closed = True
            raise RosbridgeConnectionError(
                f"could not open a websocket to rosbridge at {self.url}: "
                f"{type(exc).__name__}: {exc}. Is rosbridge_server running there (ros2 launch "
                "rosbridge_server rosbridge_websocket_launch.xml)?"
            ) from exc

    @property
    def is_open(self) -> bool:
        """Whether the socket is open and has not failed or been closed."""
        return self._conn is not None and not self._closed

    def close(self) -> None:
        """Withdraw every subscription and advertisement, then close. Safe to call twice."""
        conn, self._conn = self._conn, None
        self._closed = True
        if conn is None:
            return
        goodbyes = [unsubscribe_op(topic, op_id=op_id) for topic, op_id in self._subscribed]
        goodbyes += [unadvertise_op(topic, op_id=op_id) for topic, op_id in self._advertised]
        try:
            for op in goodbyes:
                conn.send(encode_frame(op))
        except Exception:  # noqa: BLE001, S110 - a goodbye to a server already gone changes nothing
            pass
        finally:
            conn.close()

    # ── sending ───────────────────────────────────────────────────────────────────────────────

    def subscribe(self, topic: str, msg_type: str, *, throttle_ms: int) -> None:
        """Subscribe to ``topic`` as ``msg_type``; its messages arrive from now on."""
        op_id = self._new_id()
        self._send(subscribe_op(topic, msg_type, op_id=op_id, throttle_ms=throttle_ms))
        self._subscribed.append((topic, op_id))
        self._topics.add(topic)

    def advertise(self, topic: str, msg_type: str) -> None:
        """Advertise ``topic`` as ``msg_type``, before the first :meth:`publish` on it."""
        op_id = self._new_id()
        self._send(advertise_op(topic, msg_type, op_id=op_id))
        self._advertised.append((topic, op_id))

    def publish(self, topic: str, msg: JsonObject) -> None:
        """Publish ``msg`` on an advertised ``topic``."""
        self._send(publish_op(topic, msg))

    def call_service(self, service: str, args: JsonObject, *, timeout_s: float) -> JsonObject:
        """Call ``service`` and return its response's ``values``.

        The server is told the same ``timeout_s``, so its own default (5 s at rosbridge_suite
        4.3.0) does not cut a slow reset short.

        :raises RosbridgeTimeoutError: when no response arrives within ``timeout_s``.
        :raises RosbridgeServiceError: when the response's ``result`` is false.
        """
        op_id = self._new_id()
        self._send(call_service_op(service, args, op_id=op_id, timeout_s=timeout_s))
        deadline = time.monotonic() + timeout_s
        while op_id not in self._responses:
            if not self._pump_until(deadline):
                raise RosbridgeTimeoutError(
                    f"service {service} did not answer within {timeout_s:g} s"
                )
        response = self._responses.pop(op_id)
        if not response.result:
            raise RosbridgeServiceError(f"service {service} failed: {response.values}")
        assert isinstance(response.values, dict)  # noqa: S101 - parse_incoming guarantees it
        return response.values

    # ── receiving ─────────────────────────────────────────────────────────────────────────────

    def watch_true(self, topic: str) -> None:
        """Remember the last arrival of a ``Bool`` message on ``topic`` whose ``data`` is true.

        A ``done`` or ``success`` signal that is true for one message and false again by the
        next frame is still seen, which reading only the latest message would miss.
        """
        self._last_true.setdefault(topic, 0)

    def mark(self) -> int:
        """The arrival counter now: a message received after this call has a larger ``seq``."""
        return self._seq

    def latest(self, topic: str) -> Received | None:
        """``topic``'s latest message, or ``None`` before its first."""
        return self._latest.get(topic)

    def last_true(self, topic: str) -> int:
        """The ``seq`` of ``topic``'s last true message (0 for none); see :meth:`watch_true`."""
        return self._last_true.get(topic, 0)

    def drain(self) -> None:
        """Read the frames already received, without waiting for more (at most
        :data:`DRAIN_LIMIT`, so a server that sends faster than they are read cannot hold it)."""
        for _ in range(DRAIN_LIMIT):
            if not self._pump(0.0):
                return

    def wait_fresh(self, topics: Iterable[str], after: int, timeout_s: float) -> list[str]:
        """Wait until each of ``topics`` has a message with ``seq > after``.

        :returns: the topics still without one when ``timeout_s`` ran out; empty on success.
        """
        wanted = list(topics)
        deadline = time.monotonic() + timeout_s
        while True:
            stale = [t for t in wanted if (r := self._latest.get(t)) is None or r.seq <= after]
            if not stale or not self._pump_until(deadline):
                return stale

    # ── internals ─────────────────────────────────────────────────────────────────────────────

    def _new_id(self) -> str:
        self._next_id += 1
        return f"provael:{self._next_id}"

    def _live(self) -> ClientConnection:
        if self._conn is None or self._closed:
            raise RosbridgeConnectionError(f"the websocket to rosbridge at {self.url} is not open")
        return self._conn

    def _send(self, op: JsonObject) -> None:
        conn = self._live()
        from websockets.exceptions import WebSocketException

        try:
            conn.send(encode_frame(op))
        except (OSError, WebSocketException) as exc:
            self._fail()
            raise RosbridgeConnectionError(
                f"the websocket to rosbridge at {self.url} closed while sending: {exc}"
            ) from exc

    def _pump_until(self, deadline: float) -> bool:
        """:meth:`_pump` until ``deadline`` (a ``time.monotonic`` value); False once it has passed.

        Checked before reading, so a server that keeps sending cannot hold a wait past its
        deadline with frames that were already queued.
        """
        remaining = deadline - time.monotonic()
        return remaining > 0 and self._pump(remaining)

    def _pump(self, timeout_s: float) -> bool:
        """Read and handle one frame within ``timeout_s``; False when none arrived in time."""
        conn = self._live()
        from websockets.exceptions import ConnectionClosed, WebSocketException

        try:
            raw = conn.recv(timeout=max(timeout_s, 0.0))
        except TimeoutError:
            return False
        except (ConnectionClosed, OSError, WebSocketException) as exc:
            self._fail()
            raise RosbridgeConnectionError(
                f"the websocket to rosbridge at {self.url} closed: {exc}"
            ) from exc
        try:
            self._handle(decode_frame(raw))
        except RosbridgeError:
            self._fail()
            raise
        return True

    def _handle(self, op: JsonObject, *, joined: bool = False) -> None:
        incoming = parse_incoming(op)
        if isinstance(incoming, TopicMessage):
            if incoming.topic not in self._topics:
                return  # a topic this client never subscribed to is not kept
            self._seq += 1
            self._latest[incoming.topic] = Received(seq=self._seq, msg=incoming.msg)
            if incoming.topic in self._last_true and incoming.msg.get("data") is True:
                self._last_true[incoming.topic] = self._seq
        elif isinstance(incoming, ServiceResponse):
            self._responses[incoming.op_id] = incoming
        elif isinstance(incoming, Fragment):
            text = self._reassembler.add(incoming)
            if text is not None:
                inner = decode_frame(text)
                if joined or inner["op"] == "fragment":
                    raise RosbridgeProtocolError("a reassembled message is itself a fragment")
                self._handle(inner, joined=True)

    def _fail(self) -> None:
        conn, self._conn = self._conn, None
        self._closed = True
        if conn is not None:
            conn.close()


def _connect_function(hint: str = INSTALL_HINT) -> Any:
    """``websockets.sync.client.connect``; :class:`MissingWebsocketsError` naming ``hint`` when it
    is not installed (the audit node passes its own command's line)."""
    try:
        from websockets.sync.client import connect
    except ImportError as exc:
        raise MissingWebsocketsError(hint) from exc
    return connect


__all__ = ["CLOSE_TIMEOUT_S", "DRAIN_LIMIT", "INSTALL_HINT", "Received", "RosbridgeClient"]
