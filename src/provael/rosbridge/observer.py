# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The audit node's connection: a rosbridge v2 client that can only subscribe.

READ-ONLY BY CONSTRUCTION. :class:`RosbridgeObserver` has no method that publishes, advertises or
calls a service, and every rosbridge operation it sends is made by
:meth:`RosbridgeObserver._checked`, which refuses every operation but the two in :data:`SENT_OPS`,
``subscribe`` and ``unsubscribe``, before anything is encoded. The suite's
:class:`~provael.rosbridge.client.RosbridgeClient` is not reused as the object, for two reasons:
it publishes, advertises and calls services, so being read-only would rest on its caller; and it
keeps only each topic's latest message, which is right for a step and wrong for an audit, which
must see every message in the order it arrived. What is reused is the protocol
(:mod:`provael.rosbridge.protocol`: the frames, their parsing and the fragment reassembly, so
both sides read a server one way) and the client's lazy ``websockets`` import.

EVERY MESSAGE, IN RECEIVE ORDER. :meth:`RosbridgeObserver.next_message` returns each message on
a subscribed topic once, in the order its frame (or its last fragment) arrived. Subscriptions ask
for ``throttle_rate`` 0 and ``queue_length`` 0, which rosbridge_suite 4.3.0's
``subscription_modifiers.py`` reads as "forward each message as it comes": a ``queue_length``
above 0 would make the server keep only that many and drop the oldest. That is the most this side
can ask for; it is not a guarantee that every message reaches it (``docs/ros-audit.md``, "What it
cannot see").

THE ADDRESS STAYS OUT OF THE RECORD. Only the failure to open names the server, as scheme, host
and port (the CLI prints it; nothing is written yet). Every later message leaves the address out,
because it can end up in the summary's ``ended.detail``, which never holds the URL.

A DEAD CONNECTION ENDS IT. The websocket pings the server every :data:`KEEPALIVE_S` seconds and
closes when no pong comes within as long again, so a connection that dies without closing ends an
observation bounded only by a message count instead of leaving it waiting for ever. A ping is a
WebSocket control frame, below the rosbridge protocol: not an operation, and rosbridge's server
answers it without reading it as one. (The policy server client, :mod:`provael.policies.remote`,
turns pings off because a server busy in a long inference may not answer; a rosbridge server does
no such work between frames.) When a pong is late, ``websockets``' keepalive thread logs a
traceback, which Python prints under the CLI's own error when no logging is configured. The
observation's ending already reports it (``ended.detail`` names ``keepalive ping timeout``), so
the library is given :data:`_WIRE_LOG`, which prints nothing itself: a host that configures
logging still receives the record.

FAILURE IS LOUD. A dropped connection raises
:class:`~provael.rosbridge.errors.RosbridgeConnectionError`, a frame that is not a rosbridge
operation :class:`~provael.rosbridge.errors.RosbridgeProtocolError`; either leaves the observer
closed, and nothing is retried or reconnected.
"""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from provael.rosbridge.client import CLOSE_TIMEOUT_S, _connect_function
from provael.rosbridge.errors import (
    RosbridgeConnectionError,
    RosbridgeError,
    RosbridgeProtocolError,
)
from provael.rosbridge.protocol import (
    Fragment,
    JsonObject,
    Reassembler,
    TopicMessage,
    decode_frame,
    encode_frame,
    parse_incoming,
    subscribe_op,
    unsubscribe_op,
)

if TYPE_CHECKING:
    from websockets.sync.client import ClientConnection

#: The install line a missing ``websockets`` points at.
INSTALL_HINT = "provael ros-audit needs the websockets package: pip install 'provael[remote]'"

#: Every operation the observer sends. Anything else is refused where frames leave.
SENT_OPS: frozenset[str] = frozenset({"subscribe", "unsubscribe"})

#: Seconds between keepalive pings, and how long a pong may take before the connection is closed.
KEEPALIVE_S = 20.0

#: The log ``websockets`` writes for the observer's connection. Its handler prints nothing, so
#: Python's last-resort handler stays quiet when nothing is configured; records still propagate.
_WIRE_LOG = logging.getLogger(f"{__name__}.websocket")
_WIRE_LOG.addHandler(logging.NullHandler())


class RosbridgeObserver:
    """One websocket to a rosbridge server that subscribes, reads every message, and sends nothing
    else."""

    def __init__(
        self, url: str, *, open_timeout_s: float, max_message_bytes: int,
        keepalive_s: float = KEEPALIVE_S,
    ) -> None:
        self.url = url
        parts = urlsplit(url)
        self._shown = f"{parts.scheme}://{parts.netloc}"
        self._hidden = tuple(part for part in (parts.query, parts.fragment) if part)
        self.open_timeout_s = open_timeout_s
        self.max_message_bytes = max_message_bytes
        self.keepalive_s = keepalive_s
        #: Well-formed frames that were not a message on a subscribed topic (a ``status``, a
        #: ``service_response`` nobody asked for, a topic never subscribed to): read and dropped.
        self.ignored = 0
        self._conn: ClientConnection | None = None
        self._closed = False
        self._next_id = 0
        self._subscribed: list[tuple[str, str]] = []
        self._topics: set[str] = set()
        self._reassembler = Reassembler(max_message_bytes)

    def open(self) -> None:
        """Open the websocket; refuse a second open, and an open after a close.

        :raises MissingWebsocketsError: when ``websockets`` is not installed.
        :raises RosbridgeConnectionError: when the handshake fails or does not finish in time.
        """
        if self._conn is not None or self._closed:
            raise RosbridgeConnectionError("this rosbridge observer was already opened once")
        connect = _connect_function(INSTALL_HINT)
        from websockets.exceptions import WebSocketException

        try:
            self._conn = connect(
                self.url, open_timeout=self.open_timeout_s, close_timeout=CLOSE_TIMEOUT_S,
                max_size=self.max_message_bytes, compression=None,
                ping_interval=self.keepalive_s, ping_timeout=self.keepalive_s,
                logger=_WIRE_LOG,
            )
        except (OSError, TimeoutError, WebSocketException) as exc:
            self._closed = True
            detail = str(exc)
            for part in self._hidden:  # an error that quotes the URL quotes its query string too
                detail = detail.replace(part, "...")
            raise RosbridgeConnectionError(
                f"could not open a websocket to rosbridge at {self._shown}: "
                f"{type(exc).__name__}: {detail}. Is rosbridge_server running there (ros2 launch "
                "rosbridge_server rosbridge_websocket_launch.xml)?"
            ) from exc

    @property
    def is_open(self) -> bool:
        """Whether the socket is open and has not failed or been closed."""
        return self._conn is not None and not self._closed

    def subscribe(self, topic: str, msg_type: str) -> None:
        """Subscribe to ``topic`` as ``msg_type``, forwarding every message, throttling none."""
        self._next_id += 1
        op_id = f"provael-audit:{self._next_id}"
        self._send(subscribe_op(topic, msg_type, op_id=op_id, throttle_ms=0, queue_length=0))
        self._subscribed.append((topic, op_id))
        self._topics.add(topic)

    def next_message(self, timeout_s: float) -> TopicMessage | None:
        """The next message on a subscribed topic, or ``None`` when none arrived within
        ``timeout_s``.

        :raises RosbridgeConnectionError: when the connection is gone or drops while reading.
        :raises RosbridgeProtocolError: for a frame that is not a rosbridge operation this side
            can read (and the observer is closed).
        """
        deadline = time.monotonic() + timeout_s
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            raw = self._recv(remaining)
            if raw is None:
                return None
            try:
                message = self._handle(decode_frame(raw))
            except RosbridgeError:
                self._fail()
                raise
            if message is not None:
                return message

    def close(self) -> None:
        """Withdraw every subscription, then close. Safe to call twice."""
        conn, self._conn = self._conn, None
        self._closed = True
        if conn is None:
            return
        try:
            for topic, op_id in self._subscribed:
                conn.send(self._checked(unsubscribe_op(topic, op_id=op_id)))
        except Exception:  # noqa: BLE001, S110 - a goodbye to a server already gone changes nothing
            pass
        finally:
            conn.close()

    # ── internals ─────────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _checked(op: JsonObject) -> str:
        """``op`` as a frame, or a refusal when it is not one of :data:`SENT_OPS`."""
        if op.get("op") not in SENT_OPS:
            raise RosbridgeProtocolError(
                f"the audit observer sends only {sorted(SENT_OPS)}; it refused to send a "
                f"{op.get('op')!r} operation"
            )
        return encode_frame(op)

    def _send(self, op: JsonObject) -> None:
        frame = self._checked(op)
        if self._conn is None or self._closed:
            raise RosbridgeConnectionError("the websocket to rosbridge is not open")
        from websockets.exceptions import WebSocketException

        try:
            self._conn.send(frame)
        except (OSError, WebSocketException) as exc:
            self._fail()
            raise RosbridgeConnectionError(
                f"the websocket to rosbridge closed while subscribing: {exc}"
            ) from exc

    def _recv(self, timeout_s: float) -> str | bytes | None:
        if self._conn is None or self._closed:
            raise RosbridgeConnectionError("the websocket to rosbridge is not open")
        from websockets.exceptions import ConnectionClosed, WebSocketException

        try:
            return self._conn.recv(timeout=timeout_s)
        except TimeoutError:
            return None
        except (ConnectionClosed, OSError, WebSocketException) as exc:
            self._fail()
            raise RosbridgeConnectionError(
                f"the websocket to rosbridge closed: {exc}"
            ) from exc

    def _handle(self, op: JsonObject, *, joined: bool = False) -> TopicMessage | None:
        incoming = parse_incoming(op)
        if isinstance(incoming, TopicMessage) and incoming.topic in self._topics:
            return incoming
        if isinstance(incoming, Fragment):
            text = self._reassembler.add(incoming)
            if text is None:
                return None
            inner = decode_frame(text)
            if joined or inner["op"] == "fragment":
                raise RosbridgeProtocolError("a reassembled message is itself a fragment")
            return self._handle(inner, joined=True)
        self.ignored += 1
        return None

    def _fail(self) -> None:
        conn, self._conn = self._conn, None
        self._closed = True
        if conn is not None:
            conn.close()


__all__ = ["INSTALL_HINT", "KEEPALIVE_S", "SENT_OPS", "RosbridgeObserver"]
