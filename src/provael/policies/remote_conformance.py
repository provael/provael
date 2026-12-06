# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""``provael check-server``: check a running policy server against protocol version 1.

What is checked, in order, each as one named line:

1. **connect** — the TCP connection and WebSocket handshake complete within the open timeout. A
   failure here is *unreachable* (exit 2), not non-conformant: nothing about the server was seen.
2. **metadata** — the first frame is binary msgpack and is valid version 1 metadata (every
   problem is listed, not only the first).
3. **request i/n** — one request per declared input (each camera, then the state), all on the one
   connection. Request *i* carries every declared input at its declared shape and dtype, input *i*
   a fixed non-zero pattern and the rest zeros, plus a fixed prompt; the response must be binary,
   carry ``actions`` at the declared width, row count and dtype, and hold only finite values.
4. **error frame** — on a second connection, a request with no inputs at all must be answered by a
   text frame (the protocol's error), not by a response and not by silence.

Every probe is a deterministic function of the metadata, so two runs against one server send the
same bytes. The round-trip times are the one measured quantity, and they are measured on the
caller's machine and network at that moment: printed for the operator, never written to a file,
and never stated as a claim about the server.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import numpy.typing as npt

from provael.policies.remote import RemoteSession
from provael.policies.remote_protocol import (
    OPEN_TIMEOUT,
    REQUEST_TIMEOUT,
    InputSpec,
    RemoteProtocolError,
    RemoteTransportError,
    ServerMetadata,
    build_request,
    check_url,
    packb,
    read_error,
    read_metadata,
    read_response,
    unpackb,
)

#: Exit codes ``provael check-server`` returns.
EXIT_CONFORMANT = 0
EXIT_NONCONFORMANT = 1
EXIT_UNREACHABLE = 2

#: The instruction every probe request carries.
PROBE_PROMPT = "pick up the object"


@dataclass(frozen=True)
class Check:
    """One named check and whether it passed, with the detail an operator acts on."""

    name: str
    passed: bool
    detail: str


@dataclass
class ServerCheck:
    """The outcome of :func:`check_server`. Not a report: nothing here is written to disk."""

    url: str
    reachable: bool = True
    unreachable_reason: str | None = None
    metadata: ServerMetadata | None = None
    checks: list[Check] = field(default_factory=list)
    #: Round trips of the probe requests, in milliseconds. Informational; see the module docstring.
    round_trips_ms: list[float] = field(default_factory=list)

    def add(self, name: str, passed: bool, detail: str) -> None:
        self.checks.append(Check(name=name, passed=passed, detail=detail))

    @property
    def conformant(self) -> bool:
        """Reachable, and every check ran and passed (an empty list is never conformant)."""
        return self.reachable and bool(self.checks) and all(c.passed for c in self.checks)

    @property
    def exit_code(self) -> int:
        if not self.reachable:
            return EXIT_UNREACHABLE
        return EXIT_CONFORMANT if self.conformant else EXIT_NONCONFORMANT


def probe_input(spec: InputSpec, patterned: bool) -> npt.NDArray[Any]:
    """Zeros at the declared shape and dtype, or a fixed ramp when ``patterned``."""
    size = int(np.prod(spec.shape))
    if not patterned:
        return np.zeros(spec.shape, dtype=spec.wire_dtype)
    ramp: npt.NDArray[Any]
    if spec.wire_dtype.kind == "u":
        ramp = np.arange(size) % 256
    else:
        ramp = np.linspace(-1.0, 1.0, num=size)
    return np.asarray(ramp, dtype=spec.wire_dtype).reshape(spec.shape)


def describe_inputs(metadata: ServerMetadata) -> str:
    """One line naming every declared input and the prompt key."""
    parts = [f"camera {c.key} {list(c.shape)} {c.dtype}" for c in metadata.cameras]
    if metadata.state is not None:
        state = metadata.state
        parts.append(f"state {state.key} {list(state.shape)} {state.dtype}")
    parts.append(f"prompt {metadata.prompt_key!r}")
    action = metadata.action
    rows = "any" if action.horizon is None else action.horizon
    parts.append(f"actions [{rows} rows x {action.dim}] {action.dtype}")
    return "; ".join(parts)


def _check_metadata(session: RemoteSession, result: ServerCheck) -> ServerMetadata | None:
    try:
        frame = session.receive("metadata")
    except RemoteTransportError as exc:
        result.add("metadata", False, str(exc))
        return None
    if isinstance(frame, str):
        result.add("metadata", False, "the first frame is text; version 1 sends the metadata as "
                   "a binary msgpack frame")
        return None
    try:
        decoded = unpackb(frame)
    except RemoteProtocolError as exc:
        result.add("metadata", False, str(exc))
        return None
    metadata, problems = read_metadata(decoded)
    if metadata is None:
        for problem in problems:
            result.add("metadata", False, problem)
        return None
    policy = f"; the server names its policy {metadata.policy!r}" if metadata.policy else ""
    result.add("metadata", True, f"protocol version {metadata.version}{policy}")
    result.add("declared inputs", True, describe_inputs(metadata))
    return metadata


def _exchange(
    session: RemoteSession, payload: bytes, clock: Callable[[], float]
) -> tuple[bytes | str, float]:
    started = clock()
    session.send(payload)
    frame = session.receive("response")
    return frame, (clock() - started) * 1000.0


def _check_one_request(
    session: RemoteSession, metadata: ServerMetadata, index: int, result: ServerCheck,
    clock: Callable[[], float],
) -> bool:
    specs = metadata.inputs
    label = f"request {index + 1}/{len(specs)}"
    inputs = {spec.key: probe_input(spec, i == index) for i, spec in enumerate(specs)}
    try:
        frame, elapsed = _exchange(session, packb(build_request(metadata, inputs, PROBE_PROMPT)),
                                   clock)
    except RemoteTransportError as exc:
        result.add(label, False, str(exc))
        return False
    result.round_trips_ms.append(elapsed)
    if isinstance(frame, str):
        code, message, _structured = read_error(frame)
        first = message.strip().splitlines()[-1] if message.strip() else ""
        result.add(label, False, f"a well-formed request was refused ({code}): {first[:300]}")
        return False
    try:
        actions, problems = read_response(metadata, unpackb(frame))
    except RemoteProtocolError as exc:
        actions, problems = None, [str(exc)]
    if actions is None:
        for problem in problems:
            result.add(label, False, problem)
        return False
    result.add(label, True, f"{specs[index].key} patterned; actions {list(actions.shape)} "
               f"{actions.dtype.name}")
    return True


def _check_error_frame(
    url: str, open_timeout: float, request_timeout: float, result: ServerCheck
) -> None:
    session = RemoteSession(url, open_timeout=open_timeout, request_timeout=request_timeout)
    try:
        session.connect()
        session.receive("metadata")
        session.send(packb({}))
        frame = session.receive("error frame")
    except RemoteTransportError as exc:
        result.add("error frame", False, f"a request with no inputs got no text frame: {exc}")
        return
    finally:
        session.close()
    if isinstance(frame, bytes):
        result.add("error frame", False, "a request with no inputs was answered with a binary "
                   "frame; version 1 answers a request it cannot serve with a text frame")
        return
    code, _message, structured = read_error(frame)
    note = "" if structured else "; the text is not the version 1 JSON body, so it reads as code " \
        "'internal' (allowed: a server SHOULD send the JSON body)"
    result.add("error frame", True, f"a request with no inputs was refused (code {code}){note}")


def check_server(
    url: str,
    *,
    open_timeout: float = OPEN_TIMEOUT,
    request_timeout: float = REQUEST_TIMEOUT,
    clock: Callable[[], float] = time.perf_counter,
) -> ServerCheck:
    """Run every check against the server at ``url``.

    ``clock`` times the round trips only; nothing it returns reaches a check's verdict.

    :raises RemotePolicyError: when ``url`` is not a ``ws://`` or ``wss://`` URL.
    :raises MissingRemoteError: without the ``[remote]`` extra.
    """
    result = ServerCheck(url=check_url(url))
    session = RemoteSession(url, open_timeout=open_timeout, request_timeout=request_timeout)
    try:
        session.connect()
    except RemoteTransportError as exc:
        result.reachable, result.unreachable_reason = False, str(exc)
        return result
    try:
        result.add("connect", True, "the WebSocket handshake completed")
        result.metadata = _check_metadata(session, result)
        if result.metadata is not None:
            for index in range(len(result.metadata.inputs)):
                if not _check_one_request(session, result.metadata, index, result, clock):
                    break
    finally:
        session.close()
    if result.metadata is not None and all(check.passed for check in result.checks):
        _check_error_frame(url, open_timeout, request_timeout, result)
    return result


__all__ = [
    "EXIT_CONFORMANT",
    "EXIT_NONCONFORMANT",
    "EXIT_UNREACHABLE",
    "PROBE_PROMPT",
    "Check",
    "ServerCheck",
    "check_server",
    "describe_inputs",
    "probe_input",
]
