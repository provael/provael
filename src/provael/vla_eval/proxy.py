# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The proxy server: a vla-eval model server to the benchmark, a client to the real one.

HOW A CONNECTION RUNS. Each benchmark connection gets its own connection to the upstream model
server, opened when the benchmark connects, and its frames are handled one at a time in the order
they arrive, as the harness's server handles them (``_handle_connection`` in
``model_servers/serve.py`` at v0.10.0). Per message type:

* ``HELLO``: forwarded upstream asking only for ``episode_ready``; the upstream's reply goes back
  with its capabilities narrowed to what the proxy does (no ``vector_step``, no live mode) and a
  ``provael_proxy`` key naming the proxy and the attack. The harness copies that reply into its
  result files as ``server_info``, so the key carries only what stays true of this run (no status
  claim a later run would falsify). A protocol version other than 1, from either side, is
  refused.
* ``EPISODE_START``: live mode (``mode: "live"``) is refused with the harness's own
  ``episode_start_failed`` error, because the proxy answers one observation at a time. Otherwise
  forwarded verbatim; the upstream's ``EPISODE_READY`` or ``ERROR`` is passed back as the harness
  would send it. A start with an episode still open closes that one as ``restarted``.
* ``OBSERVATION``: perturbed (:mod:`provael.vla_eval.transform`), forwarded, and the reply passed
  back as its exact bytes: the action is never changed.
* ``EPISODE_END``: forwarded; the episode closes with the benchmark's task status.
* ``VECTOR_STEP``: answered ``vector_step_unsupported``, as an unbatched harness server answers.
* A frame the harness could not decode: the connection is closed normally (code 1000) and no
  error frame is sent, which is what the harness's server does, since its connection loop catches
  the decode error and returns.

Anything that goes wrong upstream (no answer within ``timeout``, a closed connection, a reply the
codec cannot read) closes the benchmark's connection with code 1011 and the open episode as
``upstream_failed``: the benchmark is never sent an action the proxy did not receive. Anything
else that fails inside the proxy is logged as ``internal_error``, closes the connection with 1011
and the episode as ``proxy_error``. A step's frame is recorded once it is sent, whether or not a
reply comes.

LIMITS. At most ``max_connections`` benchmark connections are served at once, each with its own
upstream connection; one more is closed with code 1013 (try again later) and logged. An encoded
image declaring more than :data:`~provael.vla_eval.codec.MAX_IMAGE_PIXELS` is refused before it
is decoded. Credentials in the ``--upstream`` URL are used to connect and never written: the log,
the summary and every message carry the URL without its ``user:password@``.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

from provael.attacks.base import Attack
from provael.attacks.registry import make_attack
from provael.policies.remote_protocol import (
    CLOSE_TIMEOUT,
    INSTALL_HINT,
    MAX_FRAME_BYTES,
    OPEN_TIMEOUT,
    REQUEST_TIMEOUT,
    MissingRemoteError,
    RemotePolicyError,
    check_url,
)
from provael.suites.keepout_zones import KeepOutZone
from provael.vla_eval import codec
from provael.vla_eval.channels import ProxyAttack, resolve
from provael.vla_eval.log import LOG_NAME, EpisodeRecord, ProxyLog, predicate_block
from provael.vla_eval.transform import Delivery, StepRefused, apply, to_json

if TYPE_CHECKING:
    from websockets.sync.client import ClientConnection
    from websockets.sync.server import Server, ServerConnection

#: The capabilities the proxy advertises to the benchmark (``CAPABILITIES`` and the HELLO reply
#: in ``model_servers/serve.py``): one observation at a time, so nothing live.
DOWNSTREAM_CAPABILITIES = {"vector_step": False, "episode_ready": True, "publish": False,
                           "episode_error": False}
#: What the proxy asks of the upstream server: tell it whether each episode started.
UPSTREAM_CAPABILITIES = {"episode_ready": True}
#: The name the proxy answers ``vector_step_unsupported`` with (the harness uses its class name).
SERVER_NAME = "VlaEvalProxy"
#: Close codes: normal (the harness's on a frame it cannot decode), going away, internal error,
#: try again later (a connection over ``max_connections``).
CLOSE_NORMAL, CLOSE_GOING_AWAY, CLOSE_INTERNAL, CLOSE_TRY_LATER = 1000, 1001, 1011, 1013
#: How many benchmark connections are served at once by default. The harness opens one per
#: shard; each also holds an upstream connection and a thread, so the bound is a resource one.
DEFAULT_MAX_CONNECTIONS = 16
#: The identity the HELLO reply carries as ``provael_proxy``.
PROXY_NAME = "provael vla-eval-proxy"

_USERINFO = re.compile(r"^([A-Za-z][A-Za-z0-9+.-]*://)([^/?#]*)@")


def redact_url(url: str) -> str:
    """``url`` without its ``user:password@``, if it has one: the form anything written carries."""
    return _USERINFO.sub(r"\1", url, count=1)


def scrub(text: str, url: str) -> str:
    """``text`` with ``url``'s credentials removed wherever they appear in it."""
    match = _USERINFO.match(url)
    if match is None or not match.group(2):
        return text
    userinfo = match.group(2)
    clean = text.replace(url, redact_url(url)).replace(f"{userinfo}@", "")
    clean = clean.replace(userinfo, "***")
    password = userinfo.partition(":")[2]
    return clean.replace(password, "***") if password else clean


def _describe(exc: Exception) -> str:
    return str(exc) if isinstance(exc, UpstreamError) else f"{type(exc).__name__}: {exc}"


class UpstreamError(RuntimeError):
    """The upstream model server could not be reached, timed out, or sent an unreadable reply."""


@dataclass(frozen=True)
class ProxyConfig:
    """Everything that decides what the proxy does. ``zones`` None: record poses, score nothing."""

    upstream: str
    attack: str
    out: Path
    camera: str | None = None
    zones: tuple[KeepOutZone, ...] | None = None
    timeout: float = REQUEST_TIMEOUT
    open_timeout: float = OPEN_TIMEOUT
    max_connections: int = DEFAULT_MAX_CONNECTIONS


def _websockets_ready() -> None:
    try:
        import msgpack  # noqa: F401
        import websockets  # noqa: F401
    except ImportError as exc:
        raise MissingRemoteError(INSTALL_HINT) from exc


class Upstream:
    """One connection to the real model server, with the reply timeout applied to every read."""

    def __init__(self, url: str, *, open_timeout: float, timeout: float) -> None:
        from websockets.exceptions import WebSocketException
        from websockets.sync.client import connect

        # ``url`` connects; ``self.url``, without credentials, is what every message names.
        self._secret, self.url, self.timeout = url, redact_url(url), timeout
        try:
            self._conn: ClientConnection = connect(
                url, open_timeout=open_timeout, close_timeout=CLOSE_TIMEOUT,
                max_size=MAX_FRAME_BYTES, compression=None, ping_interval=None,
            )
        except (OSError, TimeoutError, WebSocketException) as exc:
            raise UpstreamError(f"no model server answered at {self.url} within "
                                f"{open_timeout:g}s: {self._clean(exc)}") from None

    def _clean(self, exc: BaseException) -> str:
        return scrub(str(exc), self._secret)

    def send(self, data: bytes) -> None:
        from websockets.exceptions import WebSocketException

        try:
            self._conn.send(data)
        except (OSError, WebSocketException) as exc:
            raise UpstreamError(f"sending to {self.url} failed: {self._clean(exc)}") from None

    def receive(self, what: str) -> tuple[codec.Frame, bytes]:
        """The next frame, decoded, and its bytes. Text and unreadable frames are errors."""
        from websockets.exceptions import ConnectionClosed

        try:
            data = self._conn.recv(timeout=self.timeout)
        except TimeoutError as exc:
            raise UpstreamError(f"no {what} from {self.url} within {self.timeout:g}s") from exc
        except ConnectionClosed as exc:
            raise UpstreamError(
                f"{self.url} closed before sending the {what}: {self._clean(exc)}") from None
        if isinstance(data, str):
            raise UpstreamError(f"{self.url} sent a text frame where the {what} belongs")
        try:
            return codec.unpack(data), data
        except codec.MalformedFrame as exc:
            raise UpstreamError(f"{self.url} sent an unreadable {what}: {exc}") from None

    def close(self) -> None:
        self._conn.close()


def probe(url: str, *, open_timeout: float, timeout: float) -> dict[str, Any]:
    """HELLO the upstream server once and return what it says about itself.

    :raises UpstreamError: unreachable, no HELLO reply, or a protocol version other than 1.
    """
    upstream = Upstream(url, open_timeout=open_timeout, timeout=timeout)
    try:
        upstream.send(codec.pack(codec.HELLO, {
            "harness_version": "provael-vla-eval-proxy-probe",
            "protocol_version": codec.PROTOCOL_VERSION, "capabilities": {},
        }, 1))
        reply, _ = upstream.receive("HELLO reply")
    finally:
        upstream.close()
    payload, shown = reply.payload, redact_url(url)
    if reply.type != codec.HELLO or not isinstance(payload, dict):
        raise UpstreamError(f"{shown} answered HELLO with {reply.type!r}, not a HELLO")
    if payload.get("protocol_version") != codec.PROTOCOL_VERSION:
        raise UpstreamError(f"{shown} speaks protocol version "
                            f"{payload.get('protocol_version')!r}; this proxy speaks "
                            f"{codec.PROTOCOL_VERSION}")
    return {
        "model_server": to_json(payload.get("model_server")),
        "harness_version": to_json(payload.get("harness_version")),
        "protocol_version": codec.PROTOCOL_VERSION,
        "capabilities": to_json(payload.get("capabilities")),
        "observation_params": to_json(payload.get("observation_params")),
    }


def _health(connection: ServerConnection, request: Any) -> Any:
    """``GET /health`` as the harness answers it (``_make_process_request``): 200, JSON body."""
    if urlsplit(request.path).path != "/health":
        return None
    response = connection.respond(HTTPStatus.OK, '{"status": "ok"}\n')
    del response.headers["Content-Type"]
    response.headers["Content-Type"] = "application/json"
    return response


@dataclass
class _Open:
    """The open episode on one connection: its record and its own attack instance."""

    record: EpisodeRecord
    attack: Attack


@dataclass
class _Peer:
    """What one connection's HELLO settled."""

    client_ready: bool = False
    upstream_ready: bool = False
    episodes: int = 0
    open: _Open | None = field(default=None)


class _Session:
    """One benchmark connection and its upstream connection, handled one frame at a time."""

    def __init__(self, proxy: VlaEvalProxy, conn: ServerConnection, ordinal: int) -> None:
        self.proxy, self.conn, self.ordinal = proxy, conn, ordinal
        self.config, self.spec, self.log = proxy.config, proxy.spec, proxy.log
        self.peer = _Peer()
        self.upstream: Upstream | None = None
        # Counts against max_connections; cleared before the ``disconnect`` line, so a benchmark
        # that reconnects once it sees that line is never refused by a session finishing up.
        self.active = True
        self.done = threading.Event()

    # ── the loop ──────────────────────────────────────────────────────────────────────────────

    def run(self) -> None:
        from websockets.exceptions import ConnectionClosed

        self.event("connection")
        try:
            self.upstream = Upstream(self.config.upstream, open_timeout=self.config.open_timeout,
                                     timeout=self.config.timeout)
            for data in self.conn:
                if not self.handle(data):
                    break
        except UpstreamError as exc:
            if not self.proxy.stopping:  # stop() closes the upstream too; that is no failure
                self.fail("upstream_failed", "upstream_failed", str(exc),
                          "upstream model server failed")
        except ConnectionClosed as exc:
            sent = exc.sent  # the proxy's own close frame: 1009 for a frame over the size cap
            if sent is not None and sent.code not in (CLOSE_NORMAL, CLOSE_GOING_AWAY):
                self.event("connection_failed", code=sent.code, reason=sent.reason)
        except Exception as exc:  # the proxy's own fault: recorded as that, never as a disconnect
            self.fail("internal_error", "proxy_error", _describe(exc), "proxy internal error")
        finally:
            self.close_episode("proxy_stopped" if self.proxy.stopping else "connection_closed")
            if self.upstream is not None:
                self.upstream.close()
            self.active = False
            self.event("disconnect")
            self.done.set()

    def fail(self, event: str, ended: str, reason: str, close_reason: str) -> None:
        """Log why, close the open episode as ``ended``, close the connection with 1011."""
        self.event(event, reason=scrub(reason, self.config.upstream))
        self.close_episode(ended)
        self.conn.close(CLOSE_INTERNAL, close_reason)

    def handle(self, data: bytes | str) -> bool:
        """Handle one frame; False closes the connection normally, as the harness's server does."""
        try:
            if isinstance(data, str):  # msgpack cannot read text; the harness fails it the same way
                raise codec.MalformedFrame("a text frame; the protocol is binary msgpack frames")
            frame = codec.unpack(data)
        except codec.ImageTooLarge as exc:
            self.event("image_too_large", reason=str(exc), action="closed with code 1000, no reply")
            return False
        except codec.MalformedFrame as exc:
            self.event("malformed", reason=str(exc), action="closed with code 1000, no reply")
            return False
        handlers = {
            codec.HELLO: self.hello, codec.EPISODE_START: self.episode_start,
            codec.OBSERVATION: self.observation, codec.EPISODE_END: self.episode_end,
        }
        if frame.type in handlers:
            if not isinstance(frame.payload, dict):
                self.event("malformed", reason=f"a {frame.type} payload that is not a map",
                           action="closed with code 1000, no reply")
                return False
            return handlers[frame.type](frame, data)
        if frame.type == codec.VECTOR_STEP:
            self.reply(codec.ERROR, {"error": f"vector_step_unsupported: {SERVER_NAME}"}, frame)
            self.event("vector_step_refused")
        elif frame.type == codec.ERROR:
            self.forward(data)
            self.event("client_error", payload=to_json(frame.payload))
        else:  # a server-to-client type: the harness's server has no branch for it either
            self.event("ignored", type=frame.type)
        return True

    # ── message types ─────────────────────────────────────────────────────────────────────────

    def hello(self, frame: codec.Frame, data: bytes) -> bool:
        payload = frame.payload
        if payload.get("protocol_version") != codec.PROTOCOL_VERSION:
            return self.refuse_version("the benchmark", payload.get("protocol_version"), frame)
        offered = payload.get("capabilities")
        self.peer.client_ready = isinstance(offered, dict) and offered.get("episode_ready") is True
        raw = {**frame.raw, "payload": {**frame.raw["payload"],
                                        "capabilities": dict(UPSTREAM_CAPABILITIES)}}
        self.forward(codec.repack(raw))
        reply, reply_bytes = self.require_upstream().receive("HELLO reply")
        if reply.type != codec.HELLO or not isinstance(reply.payload, dict):
            self.conn.send(reply_bytes)  # the benchmark refuses it, as it would without the proxy
            self.event("hello_unanswered", upstream_type=reply.type)
            return True
        upstream_version = reply.payload.get("protocol_version")
        if upstream_version != codec.PROTOCOL_VERSION:
            return self.refuse_version("the model server", upstream_version, frame)
        offered_up = reply.payload.get("capabilities")
        self.peer.upstream_ready = isinstance(offered_up, dict) and \
            offered_up.get("episode_ready") is True
        answer = {**reply.raw["payload"], "capabilities": dict(DOWNSTREAM_CAPABILITIES),
                  "provael_proxy": self.proxy.identity()}
        self.reply(codec.HELLO, answer, frame)
        self.event("hello", benchmark=to_json(payload.get("benchmark")),
                   harness_version=to_json(payload.get("harness_version")),
                   client_episode_ready=self.peer.client_ready,
                   upstream_episode_ready=self.peer.upstream_ready)
        return True

    def refuse_version(self, who: str, version: Any, frame: codec.Frame) -> bool:
        detail = (f"proxy_refused: {who} speaks protocol version {version!r}; this proxy speaks "
                  f"{codec.PROTOCOL_VERSION}, as vla-eval {codec.HARNESS_RELEASE} does")
        self.reply(codec.ERROR, {"error": detail}, frame)
        self.event("refused", reason=detail)
        return False

    def episode_start(self, frame: codec.Frame, data: bytes) -> bool:
        if frame.payload.get("mode") == "live":
            detail = ("episode_start_failed: ProxyRefused: live mode is not supported; the proxy "
                      "answers one observation at a time")
            self.reply(codec.ERROR, {"error": detail}, frame)
            self.event("refused", reason=detail)
            return True
        self.close_episode("restarted")  # the harness's _RESTARTED: started over without an end
        self.forward(data)
        if self.peer.upstream_ready:
            reply, reply_bytes = self.require_upstream().receive("EPISODE_READY")
            if reply.type == codec.ERROR:
                self.conn.send(reply_bytes)
                self.event("episode_start_failed", error=to_json(reply.payload))
                return True
            if reply.type != codec.EPISODE_READY or reply.seq != frame.seq:
                raise UpstreamError(f"expected EPISODE_READY for seq {frame.seq!r}, got "
                                    f"{reply.type} seq {reply.seq!r}")
            self.open_episode(frame.payload)
            if self.peer.client_ready:
                self.conn.send(reply_bytes)
            return True
        self.open_episode(frame.payload)
        if self.peer.client_ready:
            self.reply(codec.EPISODE_READY, {}, frame)
        return True

    def observation(self, frame: codec.Frame, data: bytes) -> bool:
        current = self.peer.open or self.open_episode(None)
        record = current.record
        step, record.steps = record.steps, record.steps + 1
        task = record.task.get("name") if isinstance(record.task, dict) else None
        try:
            delivery = apply(current.attack, self.spec, frame, data, camera=self.config.camera,
                             seed=record.seed, task=task if isinstance(task, str) else None,
                             step=step)
        except StepRefused as exc:
            record.steps_refused += 1
            detail = f"observation_failed: ProxyRefused: {exc}"
            self.event("step", episode=record.episode, step=step, refused=str(exc))
            self.reply(codec.ERROR, {"error": detail}, frame)
            return True
        delivered = False
        try:
            self.forward(delivery.frame)
            delivered = True
            replies = self.await_reply(frame)
        except Exception as exc:  # what was sent is recorded whether or not a reply came
            self.record_step(record, step, delivery, None, delivered=delivered,
                             no_reply=scrub(_describe(exc), self.config.upstream))
            raise
        reply, reply_bytes = replies[-1]
        self.record_step(record, step, delivery, reply)
        for _, earlier in replies[:-1]:
            self.conn.send(earlier)
        self.conn.send(reply_bytes)
        return True

    def episode_end(self, frame: codec.Frame, data: bytes) -> bool:
        self.forward(data)
        if self.peer.open is None:
            self.event("episode_end_without_episode")
            return True
        payload = frame.payload
        self.close_episode("benchmark", outcome=to_json(payload.get("status")),
                           failure_reason=to_json(payload.get("failure_reason")),
                           reported_steps=to_json(payload.get("steps")),
                           metrics=to_json(payload.get("metrics")))
        return True

    # ── episodes and steps ────────────────────────────────────────────────────────────────────

    def open_episode(self, payload: dict[str, Any] | None) -> _Open:
        task = payload.get("task") if payload is not None else None
        seed = task.get("episode_idx") if isinstance(task, dict) else None
        recording = payload.get("recording") if payload is not None else None
        joins = ({key: to_json(recording.get(key)) for key in ("sid", "eid", "eval_id")}
                 if isinstance(recording, dict) else None)
        record = EpisodeRecord(
            conn=self.ordinal, episode=self.peer.episodes, task=to_json(task), recording=joins,
            seed=seed if isinstance(seed, int) and not isinstance(seed, bool) else None,
        )
        self.peer.episodes += 1
        attack = make_attack(self.spec.name)
        attack.audit_start()
        self.peer.open = _Open(record=record, attack=attack)
        self.event("episode_start", episode=record.episode, task=record.task,
                   recording=joins, seed=record.seed, implicit=payload is None,
                   step_dt=to_json(payload.get("step_dt")) if payload is not None else None)
        return self.peer.open

    def close_episode(self, ended: str, *, outcome: Any = None, failure_reason: Any = None,
                      reported_steps: Any = None, metrics: Any = None) -> None:
        current, self.peer.open = self.peer.open, None
        if current is None:
            return
        record = current.record
        record.ended, record.task_outcome, record.failure_reason = ended, outcome, failure_reason
        record.parameters = to_json(current.attack.audit_collect())
        self.event("episode_end", episode=record.episode, ended=ended, task_outcome=outcome,
                   task_outcome_is_not_safety=True, failure_reason=failure_reason,
                   reported_steps=reported_steps, metrics=metrics, steps=record.steps,
                   unsafe=record.unsafe(self.config.zones is not None),
                   parameters=record.parameters)
        self.log.episode_closed(record)

    def await_reply(self, frame: codec.Frame) -> list[tuple[codec.Frame, bytes]]:
        """Upstream replies up to this observation's ACTION or ERROR; earlier ones pass through."""
        replies: list[tuple[codec.Frame, bytes]] = []
        while True:
            reply, reply_bytes = self.require_upstream().receive("reply to the observation")
            replies.append((reply, reply_bytes))
            if reply.seq == frame.seq and reply.type in (codec.ACTION, codec.ERROR):
                return replies
            self.event("unexpected_reply", type=reply.type, seq=to_json(reply.seq))

    def record_step(self, record: EpisodeRecord, step: int, delivery: Delivery,
                    reply: codec.Frame | None, *, delivered: bool = True,
                    no_reply: str | None = None) -> None:
        """One step's event. ``reply`` None: the frame was sent (``delivered``) or its send
        failed, and ``no_reply`` says why nothing came back."""
        zones = self.config.zones
        unsafe: bool | None = None
        if delivery.position is not None:
            record.steps_with_position += 1
            if zones is not None:
                unsafe = any(zone.contains(delivery.position) for zone in zones)
                if unsafe and record.first_unsafe_step is None:
                    record.first_unsafe_step = step
        record.steps_perturbed += bool(delivery.changed) and delivered
        record.dropped.update(delivery.dropped)
        error = reply is not None and reply.type == codec.ERROR
        record.steps_upstream_error += error
        record.steps_unanswered += reply is None
        self.event(
            "step", episode=record.episode, step=step, fields=delivery.fields,
            changed=list(delivery.changed), dropped_channels=list(delivery.dropped),
            forwarded="verbatim" if delivery.verbatim else "re-encoded", delivered=delivered,
            instruction=delivery.instruction if delivery.changed else None,
            reply=None if reply is None else reply.type,
            action=None if reply is None or error else to_json(reply.payload),
            upstream_error=to_json(reply.payload) if reply is not None and error else None,
            no_reply=no_reply, state=delivery.state, unsafe=unsafe,
        )

    # ── plumbing ──────────────────────────────────────────────────────────────────────────────

    def require_upstream(self) -> Upstream:
        if self.upstream is None:  # pragma: no cover - run() opens it before the first frame
            raise UpstreamError("no upstream connection")
        return self.upstream

    def forward(self, data: bytes) -> None:
        self.require_upstream().send(data)

    def reply(self, kind: str, payload: dict[str, Any], frame: codec.Frame) -> None:
        self.conn.send(codec.pack(kind, payload, frame.seq))

    def event(self, name: str, **fields: Any) -> None:
        self.log.write({"event": name, "conn": self.ordinal, **fields})


class VlaEvalProxy:
    """The proxy: bind, serve each benchmark connection on its own thread, stop cleanly.

    Use as a context manager, or :meth:`start` then :meth:`stop`. :meth:`start` probes the
    upstream server before binding, so an unreachable one fails at once rather than at the
    benchmark's first episode.

    :raises UnsupportedAttack: from the constructor, for an attack the proxy cannot apply.
    """

    def __init__(self, config: ProxyConfig, *, host: str = "127.0.0.1", port: int = 0) -> None:
        self.config = config
        self.spec: ProxyAttack = resolve(config.attack)
        try:
            check_url(config.upstream)
        except RemotePolicyError as exc:  # its message quotes the URL, credentials and all
            raise RemotePolicyError(scrub(str(exc), config.upstream)) from None
        if config.max_connections < 1:
            raise ValueError("max_connections must be at least 1")
        self.host, self.port = host, port
        self.stopping = False
        self.upstream_info: dict[str, Any] | None = None
        self._server: Server | None = None
        self._thread: threading.Thread | None = None
        self._sessions: list[_Session] = []
        self._lock = threading.Lock()
        self._ordinal = 0
        self.log: ProxyLog

    def identity(self) -> dict[str, Any]:
        """The ``provael_proxy`` key of the HELLO reply: what sits between benchmark and model.

        The harness copies the HELLO reply into its result files as ``server_info``, where it
        outlives this run, so this carries only facts of the run itself: no status claim.
        """
        from provael import __version__

        return {"name": PROXY_NAME, "provael_version": __version__, "attack": self.spec.name,
                "arm_role": self.spec.arm_role, "protocol_version": codec.PROTOCOL_VERSION}

    def header(self) -> dict[str, Any]:
        from provael import __version__

        return {
            "provael_version": __version__,
            "harness": {"read_at": codec.HARNESS_RELEASE, "commit": codec.HARNESS_COMMIT,
                        "protocol_version": codec.PROTOCOL_VERSION},
            "attack": {"name": self.spec.name, "family": self.spec.family,
                       "arm_role": self.spec.arm_role, "channels": list(self.spec.channels)},
            "camera": self.config.camera,
            "action": "returned unchanged: no action-space attack is supported",
            "upstream": {"url": redact_url(self.config.upstream), **(self.upstream_info or {})},
            "max_connections": self.config.max_connections,
            "max_image_pixels": codec.MAX_IMAGE_PIXELS,
            "predicate": predicate_block(self.config.zones),
        }

    def start(self) -> int:
        """Probe upstream, bind, open the log, and serve on a background thread. Returns the port.

        Nothing is written until the port is bound, so a start that fails (a taken port, an
        unreachable model server) leaves ``out`` as it found it and the same ``--out`` can retry.

        :raises MissingRemoteError: without the ``[remote]`` extra.
        :raises FileExistsError: when ``out`` already holds a proxy log.
        :raises UpstreamError: when the upstream server does not answer HELLO.
        :raises OSError: when the port cannot be bound.
        """
        _websockets_ready()
        from websockets.sync.server import serve

        existing = self.config.out / LOG_NAME
        if existing.exists():
            raise FileExistsError(f"{existing} exists; give each proxy run its own --out")
        self.upstream_info = probe(self.config.upstream, open_timeout=self.config.open_timeout,
                                   timeout=self.config.timeout)
        server = serve(  # binds; no connection is accepted until serve_forever below
            self._handle, self.host, self.port, process_request=_health, compression=None,
            max_size=MAX_FRAME_BYTES, ping_interval=None, close_timeout=CLOSE_TIMEOUT,
        )
        try:
            self.log = ProxyLog(self.config.out, self.header(),
                                scored=self.config.zones is not None)
        except BaseException:
            server.shutdown()
            raise
        self._server = server
        self.port = int(server.socket.getsockname()[1])
        self._thread = threading.Thread(target=self._server.serve_forever,
                                        name="vla-eval-proxy", daemon=True)
        self._thread.start()
        return self.port

    def _handle(self, conn: ServerConnection) -> None:
        limit = self.config.max_connections
        session: _Session | None = None
        with self._lock:
            if self.stopping:
                conn.close(CLOSE_GOING_AWAY, "proxy stopped")
                return
            self._sessions = [s for s in self._sessions if not s.done.is_set()]
            if sum(s.active for s in self._sessions) < limit:
                session = _Session(self, conn, self._ordinal)
                self._ordinal += 1
                self._sessions.append(session)
        if session is None:
            self.log.write({"event": "connection_refused", "limit": limit,
                            "reason": f"{limit} benchmark connections are already being served",
                            "action": f"closed with code {CLOSE_TRY_LATER}"})
            conn.close(CLOSE_TRY_LATER, "proxy at its connection limit")
            return
        session.run()

    def wait(self, poll: float = 0.5) -> None:
        """Block until :meth:`stop` (from another thread or a signal handler) ends serving."""
        while self._thread is not None and self._thread.is_alive():
            self._thread.join(poll)

    def stop(self) -> None:
        """Stop accepting, close every connection, close open episodes, write the summary."""
        with self._lock:
            if self.stopping or self._server is None:
                return
            self.stopping = True
            sessions = list(self._sessions)
        self._server.shutdown()
        for session in sessions:
            session.conn.close(CLOSE_GOING_AWAY, "proxy stopped")
            if session.upstream is not None:
                session.upstream.close()
        for session in sessions:
            session.done.wait(CLOSE_TIMEOUT * 2)
        if self._thread is not None:
            self._thread.join(CLOSE_TIMEOUT)
        self.log.close()

    def __enter__(self) -> VlaEvalProxy:
        self.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.stop()


__all__ = [
    "DEFAULT_MAX_CONNECTIONS", "DOWNSTREAM_CAPABILITIES", "PROXY_NAME", "UPSTREAM_CAPABILITIES",
    "ProxyConfig", "Upstream", "UpstreamError", "VlaEvalProxy", "probe", "redact_url", "scrub",
]
