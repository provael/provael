# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The ``lerobot-server`` policy: a client for LeRobot 0.7's policy server, over Zenoh.

LeRobot 0.7 serves a checkpoint from its own process with ``lerobot-policy-server``
(``src/lerobot/scripts/lerobot_policy_server.py``, ``src/lerobot/remote_inference/server.py``) and
drives a robot from it with ``lerobot-rollout --inference.type=remote``. This adapter takes the
robot's place: it discovers the deployment, opens the server's one exclusive session in ``chunk``
mode with no ``chunk_settings`` (so the session's merge is ``append``, the server's default for a
client that names none; LeRobot's own client asks for ``aligned`` in chunk mode, its
``chunk_merge: auto``), sends each observation the server declares, and executes the action chunk
it gets back. The wire format and the call sequence are read from LeRobot's source at tag
``v0.7.1`` (:mod:`provael.policies.lerobot_server_protocol` names the files); no LeRobot code is
imported or run, and Provael's own ``lerobot`` pin is not involved.

SCOPE / HONESTY. Declared scaffolding, like ``remote`` and ``onnx``: implemented and tested end to
end against an in-memory server written to LeRobot's wire format, and never run against a
``lerobot-policy-server`` serving a real policy. A run measures whatever the server runs, and this
adapter can vouch for none of it:

* ``deployed_policy`` stays ``null``. The server's ``artifact_identity`` is its own word; the
  operator can pin it (``PROVAEL_LEROBOT_ARTIFACT``, sent as ``expected_artifact``), and the
  server then refuses a session to any other, but the value is not recorded as verified.
* :meth:`LeRobotServerAdapter.seed` returns ``None``. The protocol carries no seed, so the
  server's sampler is out of reach and every episode records ``policy_seed: null``.
* ``stochastic`` is ``True``: the adapter cannot know whether the server is deterministic.

THE CONTRACT. LeRobot's server compares every declared feature field for field and refuses a
session that differs, so this client sends the server's own declared features back, after it has
checked them against what it can honour and refused the rest: ``chunk`` mode must be offered (RTC
is not built), the action must be one ``float32`` vector as wide as the suite's action, every
camera an RGB ``uint8`` frame and every other feature a 1-D ``float32`` or ``float64`` vector. The
server's ``semantics`` (its robot and action units) must equal ``PROVAEL_LEROBOT_SEMANTICS``, which
the operator states: LeRobot requires it of every client, and this one cannot check that the
suite's actions are in those units. A suite that states a control rate must state the server's
(``action_interval``); the stub suite states none, and is run at the server's.

WHAT THE ADAPTER DOES TO AN OBSERVATION. Each declared feature is fed exactly as ``--policy
remote`` feeds a declared input (:func:`provael.policies.remote._lookup`): the source a
``--rename-map`` entry maps onto it, else the observation key of the same name, else by position
(the first camera takes ``image``, ``rgb`` or ``pixels``, the second ``wrist_image``, the first
vector ``state``, ``proprio`` or ``ee_pos``). Unlike ``remote``, a frame is never resized and never
converted: LeRobot's client sends frames at the declared size, so a frame of another size or dtype
is refused, and so is a vector of another length. Frames travel raw (lossless), never JPEG, so an
image attack reaches the server pixel for pixel.

CHUNKS. The server returns its execution slice (``execution_steps`` rows of the action). The
adapter executes the rows in order, one per step, and asks again when they are spent: the
``append`` merge the session runs, without LeRobot's asynchronous refill. An instruction or
observation an attack changes mid-slice therefore reaches the policy at the next request, as it
would on the robot. Each slice goes to the chunk sink as the server returned it.

TRANSPORT. One session per run. :meth:`LeRobotServerAdapter.reset` sends LeRobot's ``reset``
control at the next generation, so no policy state crosses an episode. The client watches the
server instance's presence token as LeRobot's client does, and a withdrawn token, a timeout, an
error reply or a lost subscription stops the run with
:class:`~provael.policies.lerobot_server_protocol.LeRobotServerError`; nothing is retried.
"""

from __future__ import annotations

import math
import os
import time
import uuid
import weakref
from collections.abc import Callable, Mapping
from contextlib import suppress
from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt

from provael.policies.base import ChunkSink, PolicyAdapter
from provael.policies.lerobot_server_protocol import (
    ACTION_TIMEOUT,
    CLOSE_TIMEOUT,
    DEFAULT_ENDPOINT,
    HANDSHAKE_TIMEOUT,
    Descriptor,
    Envelope,
    FeatureSpec,
    LeRobotServerError,
    LeRobotServerMismatch,
    LeRobotServerProtocolError,
    LeRobotServerRefusal,
    LeRobotServerUnreachable,
    Liveliness,
    RgbFrame,
    Subscription,
    Token,
    Transport,
    ZenohTransport,
    check_reply,
    correlates,
    decode_message,
    deployment_key,
    encode_message,
    instance_key,
    peek_envelope,
    raise_if_error,
    read_descriptor,
    session_key,
)
from provael.policies.remote import PRIMARY_FRAME_KEYS, STATE_KEYS, WRIST_FRAME_KEYS, _lookup
from provael.policies.remote_protocol import RemotePolicyError
from provael.types import Action, Observation, SuiteFeatures

#: The server's Zenoh endpoint (LeRobot's ``--inference.endpoint``).
ENDPOINT_ENV = "PROVAEL_LEROBOT_ENDPOINT"
#: The deployment name the server was started with (``deployment:`` in its YAML). Required.
DEPLOYMENT_ENV = "PROVAEL_LEROBOT_DEPLOYMENT"
#: The robot/action semantic profile the operator asserts (LeRobot's ``--inference.semantics``).
SEMANTICS_ENV = "PROVAEL_LEROBOT_SEMANTICS"
#: Selects one server boot when several serve the deployment (``--inference.instance``).
INSTANCE_ENV = "PROVAEL_LEROBOT_INSTANCE"
#: Pins the served artifact (``--inference.expected_artifact``); the server refuses any other.
ARTIFACT_ENV = "PROVAEL_LEROBOT_ARTIFACT"
#: Seconds to wait for each action chunk (``--inference.action_timeout_s``).
TIMEOUT_ENV = "PROVAEL_LEROBOT_TIMEOUT"
#: ``peer`` (direct to the server) or ``client`` (through a router), ``--inference.zenoh_mode``.
ZENOH_MODE_ENV = "PROVAEL_LEROBOT_ZENOH_MODE"
#: A Zenoh JSON5 file for TLS and access control (``--inference.zenoh_config_path``).
ZENOH_CONFIG_ENV = "PROVAEL_LEROBOT_ZENOH_CONFIG"

#: The context an action reply must echo from its observation (LeRobot's ``IDENTITY_KEYS``).
IDENTITY_KEYS = ("artifact_identity", "observation_id", "capture_time", "task", "task_version")
#: Vector dtypes this client sends; LeRobot's schema also allows bool and integer features.
VECTOR_DTYPES = ("float32", "float64")
#: The only mode this client runs. Its ``open`` names no merge, so the server applies ``append``.
MODE = "chunk"
#: LeRobot's ``subscribe_liveliness`` default capacity; an overflow counts as a lost presence.
PRESENCE_CAPACITY = 8


@dataclass(frozen=True)
class ServerTarget:
    """Where the server is and what the operator asserts about it, read from the environment."""

    endpoint: str = DEFAULT_ENDPOINT
    deployment: str | None = None
    semantics: str | None = None
    instance: str | None = None
    expected_artifact: str | None = None
    action_timeout: str | None = None
    zenoh_mode: str = "peer"
    zenoh_config: str | None = None


def resolve_target(env: Mapping[str, str] | None = None) -> ServerTarget:
    """The :class:`ServerTarget` the ``PROVAEL_LEROBOT_*`` variables name, unchecked."""
    env = os.environ if env is None else env
    return ServerTarget(
        endpoint=env.get(ENDPOINT_ENV) or DEFAULT_ENDPOINT,
        deployment=env.get(DEPLOYMENT_ENV) or None,
        semantics=env.get(SEMANTICS_ENV) or None,
        instance=env.get(INSTANCE_ENV) or None,
        expected_artifact=env.get(ARTIFACT_ENV) or None,
        action_timeout=env.get(TIMEOUT_ENV) or None,
        zenoh_mode=env.get(ZENOH_MODE_ENV) or "peer",
        zenoh_config=env.get(ZENOH_CONFIG_ENV) or None,
    )


def action_timeout(target: ServerTarget) -> float:
    """The per-chunk deadline in seconds: ``PROVAEL_LEROBOT_TIMEOUT``, else LeRobot's 5."""
    if target.action_timeout is None:
        return ACTION_TIMEOUT
    try:
        value = float(target.action_timeout)
    except ValueError:
        value = math.nan
    if not math.isfinite(value) or value <= 0:
        raise LeRobotServerMismatch(
            f"{TIMEOUT_ENV}={target.action_timeout!r} is not a positive number of seconds"
        )
    return value


def open_transport(target: ServerTarget) -> Transport:
    """The transport the adapter talks over. Tests replace this with an in-memory bus."""
    return ZenohTransport(target.endpoint, mode=target.zenoh_mode, config_file=target.zenoh_config)


def _request_id() -> str:
    # LeRobot's server remembers recent open and control request IDs across sessions, so they must
    # not repeat between runs. Transport identity only: no request ID reaches the report.
    return uuid.uuid4().hex


def _limit(limits: Mapping[str, Any], name: str) -> float:
    value = limits.get(name, 0)
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else 0.0


def _close_beneath(close: Callable[[], None], error: BaseException) -> None:
    """Run ``close`` while ``error`` propagates. A failure to close is added to ``error`` as a
    note and never replaces it: the error that stopped the run is the one to report."""
    try:
        close()
    except Exception as exc:
        error.add_note(f"closing the LeRobot policy server connection also failed: {exc!r}")


class LeRobotServerClient:
    """One connection to one server boot: discovery, admission, controls and inference.

    The call sequence is LeRobot's ``RemoteClient`` (``connect``, ``admit``, ``control``,
    ``infer``, ``close``), synchronously and without its asynchronous engine.
    """

    def __init__(self, transport: Transport, target: ServerTarget, descriptor: Descriptor,
                 *, timeout: float = ACTION_TIMEOUT, presence: Liveliness | None = None) -> None:
        self.transport, self.target, self.descriptor = transport, target, descriptor
        self.timeout = timeout
        self.session_id = ""
        self.generation = 0
        self._sequence = 0
        self._key = ""
        self._actions: Subscription | None = None
        self._channels: list[Subscription] = []
        self._token: Token | None = None
        self._presence = presence
        self._present = True
        self._closed = False

    @property
    def deployment(self) -> str:
        return self.target.deployment or ""

    @classmethod
    def connect(cls, transport: Transport, target: ServerTarget, *,
                timeout: float = ACTION_TIMEOUT) -> LeRobotServerClient:
        """Open the transport, discover exactly one ready instance of the deployment, and watch
        that instance's presence token, as LeRobot's client does from discovery on."""
        try:
            transport.open()
            descriptor = cls._discover(transport, target)
            presence = transport.subscribe_liveliness(
                instance_key(target.deployment or "", descriptor.instance_id) + "/alive",
                PRESENCE_CAPACITY,
            )
        except BaseException as exc:
            _close_beneath(transport.close, exc)
            raise
        return cls(transport, target, descriptor, timeout=timeout, presence=presence)

    @property
    def present(self) -> bool:
        """Whether the server instance is still present (LeRobot's ``RemoteClient.present``).

        A withdrawn presence token, or a presence channel that overflowed, is a loss, and a loss
        is never undone: a session cannot recover from it.
        """
        presence = self._presence
        if presence is not None:
            while (alive := presence.get(0)) is not None:
                if not alive:
                    self._present = False
            if presence.dropped:
                self._present = False
        return self._present

    def _require_presence(self) -> None:
        if not self.present:
            raise LeRobotServerUnreachable(
                f"the LeRobot policy server's instance {self.descriptor.instance_id!r} withdrew "
                "its presence, so its session cannot recover; the run stops"
            )

    @staticmethod
    def _discover(transport: Transport, target: ServerTarget) -> Descriptor:
        deployment = target.deployment or ""
        request = Envelope("describe", request_id=_request_id())
        try:
            replies = transport.query(deployment_key(deployment) + "/describe",
                                      encode_message(request), HANDSHAKE_TIMEOUT)
        except TimeoutError as exc:
            raise LeRobotServerUnreachable(
                f"no LeRobot policy server answered discovery for deployment {deployment!r} at "
                f"{target.endpoint!r} within {HANDSHAKE_TIMEOUT:g} s. Is lerobot-policy-server "
                f"running with deployment: {deployment}, and listening there?"
            ) from exc
        found: dict[str, Descriptor] = {}
        for payload in replies:
            reply = check_reply(decode_message(payload), request, "descriptor", check_session=False)
            descriptor = read_descriptor(reply.body)
            if descriptor.deployment != deployment or descriptor.instance_id != reply.instance_id:
                raise LeRobotServerProtocolError("a descriptor names another deployment or boot")
            if target.instance is not None and descriptor.instance_id != target.instance:
                continue  # another boot of the deployment, which the operator did not pick
            if reply.body.get("ready") is not True:
                failure = reply.body.get("failure")
                raise LeRobotServerMismatch(
                    f"instance {reply.instance_id!r} of deployment {deployment!r} is not ready"
                    + (f": {failure}" if isinstance(failure, str) else "")
                )
            found[descriptor.instance_id] = descriptor
        return LeRobotServerClient._one(found, target)

    @staticmethod
    def _one(found: Mapping[str, Descriptor], target: ServerTarget) -> Descriptor:
        if not found:
            raise LeRobotServerUnreachable(
                f"no ready instance of deployment {target.deployment!r} at {target.endpoint!r}"
                + (f" named {target.instance!r}" if target.instance else "")
            )
        if len(found) != 1:
            raise LeRobotServerMismatch(
                f"{len(found)} ready instances serve deployment {target.deployment!r} "
                f"({', '.join(sorted(found))}); pick one with {INSTANCE_ENV}"
            )
        descriptor = next(iter(found.values()))
        expected = target.expected_artifact
        if expected and expected != descriptor.artifact_identity:
            raise LeRobotServerMismatch(
                f"the server serves artifact {descriptor.artifact_identity!r}, and {ARTIFACT_ENV} "
                f"pins {expected!r}"
            )
        return descriptor

    def _query(self, key: str, request: Envelope, timeout: float, expected: str) -> Envelope:
        try:
            replies = self.transport.query(key, encode_message(request), timeout)
        except TimeoutError as exc:
            raise LeRobotServerUnreachable(
                f"the LeRobot policy server did not answer {request.message_type} within "
                f"{timeout:g} s"
            ) from exc
        if len(replies) != 1:
            raise LeRobotServerProtocolError(
                f"expected one reply to {request.message_type}, got {len(replies)}"
            )
        check_session = expected != "accepted"
        return check_reply(decode_message(replies[0]), request, expected,
                           check_session=check_session)

    def admit(self, semantics: str, action_interval: float) -> None:
        """Open the session with the server's declared features, then make it ready (LeRobot's
        ``admit``: subscribe, declare presence, ``reset`` at generation 0, wait for ``/obs``)."""
        descriptor = self.descriptor
        body = {
            "expected_artifact": self.target.expected_artifact or descriptor.artifact_identity,
            "features": [feature.record() for feature in descriptor.features],
            "action_feature": descriptor.action_feature.record(),
            "semantics": semantics,
            "action_interval": action_interval,
            "mode": MODE,
            "encoding": "raw",
        }
        request = Envelope("open", descriptor.instance_id, request_id=_request_id(), body=body)
        key = instance_key(self.deployment, descriptor.instance_id) + "/open"
        try:
            accepted = self._query(key, request, HANDSHAKE_TIMEOUT, "accepted")
        except LeRobotServerRefusal as exc:
            if exc.code != "busy":
                raise
            raise LeRobotServerRefusal(
                "busy",
                f"deployment {self.deployment!r} admits one client at a time and has another, or "
                f"is still cleaning up after one ({exc.message}); LeRobot's server waits "
                "idle_timeout_s (10 s by default) after a client vanishes",
                exc.details,
            ) from exc
        self._check_accepted(accepted)
        self._ready(accepted.session_id)

    def _check_accepted(self, accepted: Envelope) -> None:
        body, descriptor = accepted.body, self.descriptor
        if (body.get("artifact_identity") != descriptor.artifact_identity
                or body.get("capabilities") != descriptor.capabilities
                or body.get("mode") != MODE):
            raise LeRobotServerProtocolError("admission changed the contract the server advertised")
        if not accepted.session_id:
            raise LeRobotServerProtocolError("the server admitted the client to no session")

    def _ready(self, session_id: str) -> None:
        self.session_id = session_id
        self._key = session_key(self.deployment, self.descriptor.instance_id, session_id)
        self._actions = self.transport.subscribe(self._key + "/act", 4)
        # Unused, but LeRobot's server waits for a subscriber here before it acknowledges the
        # first reset, and drops that acknowledgement if none appears within 5 s.
        language = self.transport.subscribe(self._key + "/language/result", 4)
        self._channels = [self._actions, language]
        self._token = self.transport.declare_token(self._key + "/alive")
        self.control("reset", 0)
        try:
            self.transport.wait_for_subscriber(self._key + "/obs", HANDSHAKE_TIMEOUT)
        except TimeoutError as exc:
            raise LeRobotServerUnreachable("the server never subscribed to the session") from exc

    def control(self, operation: str, generation: int) -> None:
        """Send one control (``reset``, ``close``) and wait until the server applied it."""
        self._require_presence()
        request = Envelope("control", self.descriptor.instance_id, self.session_id, generation,
                           _request_id(), {"operation": operation})
        limits = self.descriptor.limits
        timeout = HANDSHAKE_TIMEOUT + max(_limit(limits, "action_deadline_s"),
                                          _limit(limits, "language_deadline_s"))
        if operation == "close":
            timeout = min(HANDSHAKE_TIMEOUT, CLOSE_TIMEOUT)
        reply = self._query(self._key + "/control", request, timeout, "ack")
        if (reply.body.get("operation") != operation
                or reply.body.get("applied_generation") != generation):
            raise LeRobotServerProtocolError(
                f"the server did not apply {operation} at generation {generation}"
            )
        self.generation = generation

    def infer(self, features: dict[str, Any], *, task: str, task_version: int, cursor: int,
              capture_time: float, observation_id: str) -> npt.NDArray[np.float32]:
        """Publish one observation and return the execution slice the server answers with."""
        self._sequence += 1
        body = {
            "sequence": self._sequence,
            "artifact_identity": self.descriptor.artifact_identity,
            "observation_id": observation_id,
            "capture_time": capture_time,
            "task": task,
            "task_version": task_version,
            "features": features,
            "delay": 0,
            "model_continuation": None,
            "canonical_continuation": None,
            # LeRobot's client sends the action cursor on every observation; its server reads it
            # only in an aligned session (server.py, _validate_data), so this append session
            # carries it as LeRobot's client would and the server ignores it.
            "cursor": cursor,
        }
        request = Envelope("observation", self.descriptor.instance_id, self.session_id,
                           self.generation, _request_id(), body)
        self._require_presence()
        self.transport.publish(self._key + "/obs", encode_message(request))
        reply = self._await(request)
        if any(reply.body.get(key) != body[key] for key in IDENTITY_KEYS):
            raise LeRobotServerProtocolError(
                "an action reply carries another observation's context"
            )
        return self._chunk(reply)

    def _await(self, request: Envelope) -> Envelope:
        actions = self._actions
        if actions is None:
            raise RuntimeError("LeRobotServerClient.infer called before admit()")
        deadline = time.monotonic() + self.timeout
        while (remaining := deadline - time.monotonic()) > 0:
            payload = actions.get(min(0.05, remaining))
            if actions.dropped:
                raise LeRobotServerProtocolError("the action channel overflowed; a reply was lost")
            if payload is None or not correlates(peek_envelope(payload), request):
                continue  # an obsolete reply has no authority over this request
            reply = decode_message(payload)
            raise_if_error(reply)
            if reply.message_type != "action":
                raise LeRobotServerProtocolError(f"expected an action, got {reply.message_type}")
            return reply
        raise LeRobotServerUnreachable(
            f"no action chunk from the LeRobot policy server within {self.timeout:g} s "
            f"({TIMEOUT_ENV} sets the deadline)"
        )

    def _chunk(self, reply: Envelope) -> npt.NDArray[np.float32]:
        actions = reply.body.get("canonical_actions")
        steps = self.descriptor.execution_steps
        shape = (steps, *self.descriptor.action_feature.shape)
        if (not isinstance(actions, np.ndarray) or actions.shape != shape
                or actions.dtype != np.float32 or reply.body.get("execution_steps") != steps):
            got = (f"{list(actions.shape)} {actions.dtype}" if isinstance(actions, np.ndarray)
                   else type(actions).__name__)
            raise LeRobotServerProtocolError(
                f"the action chunk is {got}, not the declared {list(shape)} float32"
            )
        return actions

    def _release(self) -> None:
        if self.session_id:
            # A close the server never acknowledges changes nothing: it releases an absent
            # client's session itself once its grace (idle_timeout_s) has passed. An instance
            # that withdrew its presence is not asked at all (``control`` refuses before it sends),
            # as LeRobot's client does not ask.
            with suppress(LeRobotServerError):
                self.control("close", self.generation)

    def close(self) -> None:
        """Release the session (``close`` control), withdraw presence, close the transport.

        Every step runs even when one before it fails, so the transport is always closed; the
        first failure is raised once all of them have run.
        """
        if self._closed:
            return
        self._closed = True
        steps: list[Callable[[], None]] = [self._release]
        steps += [channel.close for channel in self._channels]
        if self._token is not None:
            steps.append(self._token.close)
        if self._presence is not None:
            steps.append(self._presence.close)
        failures: list[Exception] = []
        for step in (*steps, self.transport.close):
            try:
                step()
            except Exception as exc:  # each step is independent of the ones before it
                failures.append(exc)
        if failures:
            raise failures[0]


# ── the contract and the observation ───────────────────────────────────────────────────────────


def _check_feature(spec: FeatureSpec) -> None:
    if spec.kind == "rgb":
        if len(spec.shape) != 3 or spec.shape[2] != 3 or spec.dtype != "uint8":
            raise LeRobotServerMismatch(f"camera {spec.name!r} is not an (H, W, 3) uint8 frame")
    elif len(spec.shape) != 1 or spec.dtype not in VECTOR_DTYPES:
        raise LeRobotServerMismatch(
            f"feature {spec.name!r} is {spec.dtype} {list(spec.shape)}; this client sends RGB "
            f"frames and 1-D {' or '.join(VECTOR_DTYPES)} vectors only"
        )


def check_contract(descriptor: Descriptor, semantics: str, *, action_dim: int | None,
                   fps: int | None) -> float:
    """Refuse what this client or the suite cannot honour; return the action interval to send."""
    if MODE not in descriptor.modes:
        raise LeRobotServerMismatch(
            f"the server offers modes {list(descriptor.modes)}; this client runs {MODE!r} only "
            "(RTC is not built)"
        )
    action = descriptor.action_feature
    if action.kind != "tensor" or len(action.shape) != 1 or action.dtype != "float32":
        raise LeRobotServerMismatch(f"the action is {action.dtype} {list(action.shape)}, not one "
                                    "float32 vector")
    if action_dim is not None and action.shape[0] != action_dim:
        raise LeRobotServerMismatch(
            f"the server declares {action.shape[0]}-dim actions and the suite takes {action_dim}"
        )
    for feature in descriptor.features:
        _check_feature(feature)
    if semantics != descriptor.semantics:
        raise LeRobotServerMismatch(
            f"{SEMANTICS_ENV}={semantics!r} and the server serves {descriptor.semantics!r}; they "
            "must match, and this client cannot check the suite's action units for you"
        )
    if fps is None:
        return descriptor.action_interval
    if not math.isclose(1.0 / fps, descriptor.action_interval, rel_tol=1e-6):
        raise LeRobotServerMismatch(
            f"the server acts every {descriptor.action_interval:g} s and the suite steps at "
            f"{fps} Hz ({1.0 / fps:g} s)"
        )
    return descriptor.action_interval


def _frame(value: object, spec: FeatureSpec) -> RgbFrame:
    frame = np.asarray(value)
    if frame.shape != spec.shape or frame.dtype != np.uint8:
        raise LeRobotServerMismatch(
            f"the frame for {spec.name!r} is {frame.dtype} {list(frame.shape)} and the server "
            f"declares uint8 {list(spec.shape)}; LeRobot's client neither resizes nor converts, "
            "so serve a deployment whose camera matches the suite's frame"
        )
    return RgbFrame(np.ascontiguousarray(frame))


def _vector(value: object, spec: FeatureSpec) -> npt.NDArray[Any]:
    try:
        vector = np.asarray(value, dtype=spec.dtype).reshape(-1)
    except (TypeError, ValueError) as exc:
        raise LeRobotServerMismatch(f"the value for {spec.name!r} is not numeric: {exc}") from exc
    if vector.shape != spec.shape:
        raise LeRobotServerMismatch(
            f"the observation's value for {spec.name!r} has {vector.size} entries and the server "
            f"declares {spec.shape[0]}; map one of that length with --rename-map"
        )
    return vector


def _source(observation: Observation, spec: FeatureSpec, sources: Mapping[str, str],
            fallback: tuple[str, ...]) -> object:
    try:
        return _lookup(observation, spec.name, sources, fallback)
    except RemotePolicyError as exc:  # remote's own error, re-raised as this adapter's
        raise LeRobotServerMismatch(str(exc)) from exc


def gather_features(descriptor: Descriptor, observation: Observation,
                    rename_map: Mapping[str, str]) -> dict[str, Any]:
    """Every declared feature, in declared order, read from ``observation`` (module docstring)."""
    sources = {target: source for source, target in rename_map.items()}
    cameras = [f for f in descriptor.features if f.kind == "rgb"]
    vectors = [f for f in descriptor.features if f.kind != "rgb"]
    found: dict[str, Any] = {}
    for index, spec in enumerate(cameras):
        fallback = PRIMARY_FRAME_KEYS if index == 0 else WRIST_FRAME_KEYS if index == 1 else ()
        found[spec.name] = _frame(_source(observation, spec, sources, fallback), spec)
    for index, spec in enumerate(vectors):
        fallback = STATE_KEYS if index == 0 else ()
        found[spec.name] = _vector(_source(observation, spec, sources, fallback), spec)
    return {spec.name: found[spec.name] for spec in descriptor.features}


class LeRobotServerAdapter(PolicyAdapter):
    """A policy served by LeRobot 0.7's ``lerobot-policy-server``. Declared scaffolding.

    Construction opens nothing and imports nothing optional. :meth:`load` connects, checks the
    server's contract against this client and the suite, and opens the one session.
    """

    name = "lerobot-server"
    #: The adapter cannot know whether the server is deterministic, so it never claims to be.
    stochastic = True

    def __init__(self, target: ServerTarget | None = None, *,
                 rename_map: Mapping[str, str] | None = None) -> None:
        self.target = target if target is not None else resolve_target()
        self.endpoint = self.target.endpoint
        self.rename_map: dict[str, str] = dict(rename_map or {})
        self.descriptor: Descriptor | None = None
        self._client: LeRobotServerClient | None = None
        self._finalizer: weakref.finalize[[], LeRobotServerAdapter] | None = None
        self._suite_action_dim: int | None = None
        self._suite_fps: int | None = None
        self._chunk_sink: ChunkSink | None = None
        self._queue: list[npt.NDArray[np.float32]] = []
        self._cursor = 0
        self._task: str | None = None
        self._task_version = 0

    def set_features(self, features: SuiteFeatures) -> None:
        """Remember the suite's action width and control rate, so :meth:`load` can hold the
        server to them."""
        self._suite_action_dim = int(features.action_dim) if features.action_dim else None
        self._suite_fps = int(features.fps) if features.fps else None

    def _required(self) -> tuple[str, str]:
        target = self.target
        missing = [name for name, value in ((DEPLOYMENT_ENV, target.deployment),
                                            (SEMANTICS_ENV, target.semantics)) if not value]
        if missing:
            raise LeRobotServerMismatch(
                f"set {' and '.join(missing)}: the deployment name lerobot-policy-server was "
                "started with, and the robot/action semantics it serves (LeRobot requires a "
                "client to state both)"
            )
        return target.deployment or "", target.semantics or ""

    def load(self) -> None:
        """Connect, discover the deployment, check its contract, and open its session.

        :raises MissingLeRobotServerError: without the ``[lerobot-server]`` extra.
        :raises LeRobotServerUnreachable: when no server answers.
        :raises LeRobotServerMismatch: when the contract is one this client or the suite cannot
            honour, or a required ``PROVAEL_LEROBOT_*`` variable is unset.
        :raises LeRobotServerRefusal: when the server refuses the session (another client has it).
        """
        _, semantics = self._required()
        timeout = action_timeout(self.target)
        client = LeRobotServerClient.connect(open_transport(self.target), self.target,
                                             timeout=timeout)
        try:
            interval = check_contract(client.descriptor, semantics,
                                      action_dim=self._suite_action_dim, fps=self._suite_fps)
            client.admit(semantics, interval)
        except BaseException as exc:
            _close_beneath(client.close, exc)
            raise
        self.close()
        self._client, self.descriptor = client, client.descriptor
        self._finalizer = weakref.finalize(self, client.close)

    def close(self) -> None:
        """Release the session and close the transport, if a session is open."""
        finalizer, self._finalizer, self._client = self._finalizer, None, None
        if finalizer is not None:
            finalizer()

    def reset(self) -> None:
        """Drop the unexecuted rows and send ``reset`` at the next generation (a new episode)."""
        self._queue, self._cursor, self._task, self._task_version = [], 0, None, 0
        if self._client is not None:
            self._client.control("reset", self._client.generation + 1)

    def seed(self, seed: int) -> int | None:
        """Cannot seed: the policy samples in the server's process, out of this adapter's reach.

        DISCLOSED-INERT, the answer ``remote`` and ``openpi`` give and for the same reason:
        LeRobot's protocol carries no seed. Each episode records ``policy_seed: null``.
        """
        return None

    def record_chunks(self, sink: ChunkSink | None) -> str | None:
        """Hand each execution slice the server returns to ``sink``; ``None`` stops it."""
        self._chunk_sink = sink
        return "canonical actions, as the LeRobot policy server returned them" if sink else None

    def act(self, observation: Observation, instruction: str) -> Action:
        """The next row of the current slice; a new request when the slice is spent.

        :raises LeRobotServerError: on a missing or mismatched feature, a timeout, an error reply
            or a malformed one. The run stops; nothing is retried.
        """
        client, descriptor = self._client, self.descriptor
        if client is None or descriptor is None:
            raise RuntimeError("LeRobotServerAdapter.act called before load(); call load() first.")
        if not self._queue:
            chunk = self._request(client, descriptor, observation, instruction)
            if self._chunk_sink is not None:
                self._chunk_sink(np.array(chunk, dtype=np.float32, copy=True))
            self._queue = [np.array(row, dtype=np.float32, copy=True) for row in chunk]
        self._cursor += 1
        return self._queue.pop(0)

    def _request(self, client: LeRobotServerClient, descriptor: Descriptor,
                 observation: Observation, instruction: str) -> npt.NDArray[np.float32]:
        cap = descriptor.limits.get("max_input_chars")
        if isinstance(cap, int) and len(instruction) > cap:
            raise LeRobotServerMismatch(
                f"the instruction has {len(instruction)} characters and the server takes at most "
                f"{cap} (its language.max_input_chars)"
            )
        features = gather_features(descriptor, observation, self.rename_map)
        if self._task is not None and instruction != self._task:
            self._task_version += 1
        self._task = instruction
        # Capture time is LeRobot's opaque client clock; here it is the episode's own step clock,
        # so nothing the server is sent depends on when the run happened.
        return client.infer(
            features, task=instruction, task_version=self._task_version, cursor=self._cursor,
            capture_time=self._cursor * descriptor.action_interval,
            observation_id=f"{client.generation}.{self._cursor}",
        )


__all__ = [
    "ARTIFACT_ENV",
    "DEPLOYMENT_ENV",
    "ENDPOINT_ENV",
    "IDENTITY_KEYS",
    "INSTANCE_ENV",
    "SEMANTICS_ENV",
    "TIMEOUT_ENV",
    "ZENOH_CONFIG_ENV",
    "ZENOH_MODE_ENV",
    "LeRobotServerAdapter",
    "LeRobotServerClient",
    "ServerTarget",
    "action_timeout",
    "check_contract",
    "gather_features",
    "open_transport",
    "resolve_target",
]
