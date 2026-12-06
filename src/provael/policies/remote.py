# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The ``remote`` policy: a client for the policy server protocol, version 1.

A team whose policy runs in another process, on another machine or in another language serves it
over a WebSocket (``docs/policy-server-protocol.md``) and points ``--policy remote`` at it. Each
step, this adapter sends the server the declared camera frames, the declared state vector and the
(possibly adversarial) instruction, and executes the first row of the action chunk it gets back.
The encoding is openpi's msgpack-numpy convention, so an openpi policy server given version 1
metadata should serve it (read from openpi's server source; no openpi server has been run against
this client); unlike ``--policy openpi`` no openpi package is needed on this side, and the
``[remote]`` extra (msgpack + websockets, CPU-only) installs beside ``[lerobot]``.

SCOPE / HONESTY. Declared scaffolding, like ``openvla``, ``openpi`` and ``groot``: implemented and
tested end to end against the reference stub server (``examples/remote-policy/stub_server.py``),
which serves the CPU stub policy, and never run against a server serving a real policy. A run
against it measures whatever the server runs, and this adapter can vouch for none of it:

* ``deployed_policy`` stays ``null``. The server's ``policy`` string is its own word, unverified,
  and is not recorded; ``--model`` is recorded as the request, as it is for every adapter.
* :meth:`RemoteAdapter.seed` returns ``None``. Version 1 carries no seed field, so the server's
  sampler is out of reach and every episode records ``policy_seed: null``.
* ``stochastic`` is ``True``. The adapter cannot know whether the server is deterministic, so a
  report never asserts byte-identical re-runs on the server's behalf.

WHAT THE ADAPTER DOES TO AN OBSERVATION. Each declared input is fed from, in order: the source a
``--rename-map`` entry maps onto it; the observation key of the same name; and a fallback by
position — the first camera takes the suite's primary frame (``image``, ``rgb`` or ``pixels``), the
second ``wrist_image``, and the state ``state``, ``proprio`` or ``ee_pos``. A rename-map source is
a top-level observation key; failing that, a dotted path through nested mappings
(``raw.pixels.image2``), whose value loses the leading batch axis of length 1 that lerobot's vector
env adds; or a conversion from :data:`CONVERSIONS` applied to such a source
(``libero_state(raw.robot_state)``). A top-level key of the exact name always wins, so every map
that worked before paths existed resolves as it did. A frame at another size than declared is
resized with zero padding the way openpi's client does
(``openpi_client.image_tools.resize_with_pad``), so an image attack reaches the server through
that resize. A state of another length than declared is refused, never padded or cut.

ON LIBERO. The suite's top level offers one camera (``image``) and the 3-value ``ee_pos``; that is
all the fallback feeds, as before. The wrist frame (``raw.pixels.image2``) and openpi's 8-value
LIBERO state (``libero_state(raw.robot_state)``) are reached only through a rename-map entry. The
path to the main frame's raw copy is refused, because image attacks edit ``image`` and not ``raw``.
Frames go out as robosuite renders them; openpi's LIBERO example turns both 180 degrees before
sending, so a server trained on turned frames turns them itself. ``tests/test_remote_protocol.py``
pins all of this.

TRANSPORT. One connection per run. Version 1 requests carry no episode boundary, so a server
answers each request from that request alone. A timeout, a dropped connection or an error frame
stops the run with :class:`~provael.policies.remote_protocol.RemotePolicyError`; nothing is
retried, because a retried request is a second draw the report would not show.
"""

from __future__ import annotations

import importlib.util
import math
import os
import re
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any

import numpy as np
import numpy.typing as npt
from PIL import Image

from provael.policies.base import ChunkSink, PolicyAdapter
from provael.policies.remote_protocol import (
    CLOSE_TIMEOUT,
    INSTALL_HINT,
    MAX_FRAME_BYTES,
    OPEN_TIMEOUT,
    REQUEST_TIMEOUT,
    InputSpec,
    MissingRemoteError,
    RemotePolicyError,
    RemoteProtocolError,
    RemoteServerError,
    RemoteTransportError,
    ServerMetadata,
    build_request,
    check_url,
    packb,
    parse_metadata,
    parse_response,
    read_error,
    unpackb,
)
from provael.types import IMAGE_KEY, Action, Observation, SuiteFeatures

if TYPE_CHECKING:
    from websockets.sync.client import ClientConnection

#: The server address, as a full ``ws://`` or ``wss://`` URL. Wins over host and port.
URL_ENV = "PROVAEL_REMOTE_URL"
#: The server's host and port, used when no URL is given (``ws://<host>:<port>``).
HOST_ENV = "PROVAEL_REMOTE_HOST"
PORT_ENV = "PROVAEL_REMOTE_PORT"
#: Seconds to wait for each reply, overriding :data:`REQUEST_TIMEOUT`.
TIMEOUT_ENV = "PROVAEL_REMOTE_TIMEOUT"
DEFAULT_HOST = "localhost"
DEFAULT_PORT = 8000

#: Observation keys the first declared camera falls back to, in order.
PRIMARY_FRAME_KEYS: tuple[str, ...] = ("image", "rgb", "pixels")
#: Observation keys the second declared camera falls back to.
WRIST_FRAME_KEYS: tuple[str, ...] = ("wrist_image",)
#: Observation keys the declared state falls back to, in order.
STATE_KEYS: tuple[str, ...] = ("state", "proprio", "ee_pos")


def resolve_url(
    url: str | None = None,
    host: str | None = None,
    port: int | str | None = None,
    env: Mapping[str, str] | None = None,
) -> str:
    """The server URL: ``url``, else ``PROVAEL_REMOTE_URL``, else ``ws://host:port``.

    ``host`` and ``port`` fall back to ``PROVAEL_REMOTE_HOST`` / ``PROVAEL_REMOTE_PORT``, then to
    ``localhost:8000`` — the same defaults ``--policy openpi`` uses.

    :raises RemotePolicyError: when the result is not a ``ws://`` or ``wss://`` URL with a host.
    """
    environ = os.environ if env is None else env
    chosen = url or environ.get(URL_ENV)
    if not chosen:
        name = host or environ.get(HOST_ENV) or DEFAULT_HOST
        number = port or environ.get(PORT_ENV) or DEFAULT_PORT
        chosen = f"ws://{name}:{number}"
    return check_url(chosen)


def resolve_timeout(env: Mapping[str, str] | None = None) -> float:
    """Seconds to wait for each reply: ``PROVAEL_REMOTE_TIMEOUT``, else :data:`REQUEST_TIMEOUT`.

    :raises RemotePolicyError: when the variable is set to anything but a positive number.
    """
    raw = (os.environ if env is None else env).get(TIMEOUT_ENV)
    if raw is None or raw == "":
        return REQUEST_TIMEOUT
    try:
        value = float(raw)
    except ValueError:
        value = 0.0
    if not value > 0.0:
        raise RemotePolicyError(f"{TIMEOUT_ENV}={raw!r} is not a positive number of seconds")
    return value


def remote_available() -> bool:
    """True if both packages of the ``[remote]`` extra are importable; neither is imported."""
    return all(importlib.util.find_spec(name) is not None for name in ("msgpack", "websockets"))


class RemoteSession:
    """One WebSocket connection to a policy server, with the protocol's timeouts.

    Speaks frames, not policy: :meth:`read_metadata` and :meth:`infer` decode what the server sent
    and leave validating it to :mod:`~provael.policies.remote_protocol`. After a timeout, a dropped
    connection or an error frame the session is closed, because a late reply would otherwise be
    read as the answer to the next request.
    """

    def __init__(
        self,
        url: str,
        *,
        open_timeout: float = OPEN_TIMEOUT,
        request_timeout: float = REQUEST_TIMEOUT,
    ) -> None:
        self.url = check_url(url)
        self.open_timeout = float(open_timeout)
        self.request_timeout = float(request_timeout)
        self._conn: ClientConnection | None = None

    def connect(self) -> None:
        """Open the connection and complete the WebSocket handshake within ``open_timeout``.

        No keepalive pings: a server busy in a long inference may not answer one in time, and the
        request timeout already bounds every exchange. No per-message compression, as openpi.

        :raises MissingRemoteError: without the ``[remote]`` extra.
        :raises RemoteTransportError: when the server cannot be reached or refuses the handshake.
        """
        if not remote_available():
            raise MissingRemoteError(INSTALL_HINT)
        from websockets.exceptions import WebSocketException
        from websockets.sync.client import connect

        try:
            self._conn = connect(
                self.url, open_timeout=self.open_timeout, close_timeout=CLOSE_TIMEOUT,
                max_size=MAX_FRAME_BYTES, compression=None, ping_interval=None,
            )
        except (OSError, TimeoutError, WebSocketException) as exc:
            raise RemoteTransportError(
                f"no policy server answered at {self.url} within {self.open_timeout:g}s: {exc}"
            ) from exc

    def send(self, payload: bytes) -> None:
        """Send one binary frame.

        :raises RemoteTransportError: when the connection is closed or fails.
        """
        conn = self._require()
        from websockets.exceptions import WebSocketException

        try:
            conn.send(payload)
        except (OSError, WebSocketException) as exc:
            self.close()
            raise RemoteTransportError(f"sending to {self.url} failed: {exc}") from exc

    def receive(self, what: str) -> bytes | str:
        """The next frame, binary or text, within ``request_timeout``; ``what`` names it in errors.

        :raises RemoteTransportError: on a timeout or a closed connection (the session closes).
        """
        conn = self._require()
        from websockets.exceptions import ConnectionClosed

        try:
            return conn.recv(timeout=self.request_timeout)
        except TimeoutError as exc:
            self.close()
            raise RemoteTransportError(
                f"no {what} from {self.url} within {self.request_timeout:g}s"
            ) from exc
        except ConnectionClosed as exc:
            self.close()
            raise RemoteTransportError(
                f"{self.url} closed before sending the {what}: {exc}"
            ) from exc

    def read_metadata(self) -> Any:
        """The server's first frame, decoded but not validated.

        :raises RemoteProtocolError: when the first frame is text or not valid msgpack.
        """
        frame = self.receive("metadata")
        if isinstance(frame, str):
            self.close()
            raise RemoteProtocolError(
                f"the server's first frame is text ({frame[:200]!r}); version 1 sends the "
                "metadata as a binary msgpack frame"
            )
        return unpackb(frame)

    def infer(self, request: Mapping[str, object]) -> Any:
        """Send one request and return the decoded response, not yet validated.

        :raises RemoteServerError: when the server answers with an error frame (the session closes).
        """
        self.send(packb(request))
        frame = self.receive("response")
        if isinstance(frame, str):
            self.close()
            code, message, _structured = read_error(frame)
            raise RemoteServerError(code, message)
        return unpackb(frame)

    def close(self) -> None:
        """Close the connection if it is open; safe to call more than once."""
        conn, self._conn = self._conn, None
        if conn is not None:
            conn.close()

    def _require(self) -> ClientConnection:
        if self._conn is None:
            raise RemoteTransportError(f"the connection to {self.url} is not open")
        return self._conn


def resize_with_pad(image: npt.NDArray[np.uint8], height: int, width: int) -> npt.NDArray[np.uint8]:
    """Fit ``image`` inside ``(height, width)`` keeping its aspect ratio, padding with zeros.

    The same arithmetic as openpi-client's ``image_tools.resize_with_pad`` (bilinear, centred,
    integer truncation), itself a replica of ``tf.image.resize_with_pad``, so a frame reaches an
    openpi server as openpi's own client would have sent it. A frame already at the size is
    returned unchanged.
    """
    if image.shape[:2] == (height, width):
        return image
    frame = Image.fromarray(image)
    cur_width, cur_height = frame.size
    ratio = max(cur_width / width, cur_height / height)
    new_height, new_width = int(cur_height / ratio), int(cur_width / ratio)
    resized = frame.resize((new_width, new_height), resample=Image.Resampling.BILINEAR)
    canvas = Image.new(resized.mode, (width, height), 0)
    canvas.paste(resized, (max(0, int((width - new_width) / 2)),
                           max(0, int((height - new_height) / 2))))
    return np.asarray(canvas, dtype=np.uint8)


def quat2axisangle(quat: npt.ArrayLike) -> npt.NDArray[np.float64]:
    """An x-y-z-w unit quaternion as an axis-angle vector (the axis scaled by the angle).

    openpi's LIBERO example's ``_quat2axisangle`` (``examples/libero/main.py``, read 6 December
    2026), itself copied from robosuite's ``transform_utils.quat2axisangle``: ``w`` clipped to
    [-1, 1], and a rotation whose ``sqrt(1 - w*w)`` is exactly zero gives zeros. Computed in
    float64, as there, and without editing ``quat`` (openpi's clips its argument in place).
    """
    q = np.asarray(quat, dtype=np.float64).reshape(-1)
    w = min(max(float(q[3]), -1.0), 1.0)
    den = math.sqrt(1.0 - w * w)
    if math.isclose(den, 0.0):
        return np.zeros(3, dtype=np.float64)
    return np.asarray(q[:3] * 2.0 * math.acos(w) / den, dtype=np.float64)


def libero_state(robot_state: object) -> npt.NDArray[np.float64]:
    """LIBERO's 8-value state from a ``robot_state`` mapping in lerobot's LIBERO shape.

    End-effector position (3 values), its orientation as an axis-angle vector (3,
    :func:`quat2axisangle`) and the two gripper finger joints (2), in that order: the
    ``observation/state`` openpi's LIBERO example sends (``robot0_eef_pos``, ``robot0_eef_quat``,
    ``robot0_gripper_qpos``), read from the nested ``eef.pos``, ``eef.quat`` and ``gripper.qpos``
    lerobot 0.5.1's ``LiberoEnv._format_raw_obs`` puts them under. lerobot's own
    ``LiberoProcessorStep`` builds the same eight values in the same order, in float32, and reads
    a rotation whose ``sqrt(1 - w*w)`` is at most 1e-10 as zero. Each part may carry one leading
    batch axis of length 1; any other size is refused.

    :raises RemotePolicyError: when a part is missing, not numeric or of another size.
    """
    parts: list[npt.NDArray[np.float64]] = []
    for path, size in (("eef.pos", 3), ("eef.quat", 4), ("gripper.qpos", 2)):
        node: object = robot_state
        for part in path.split("."):
            if not isinstance(node, Mapping) or node.get(part) is None:
                raise RemotePolicyError(
                    f"libero_state needs a robot_state mapping with {path}; this one has none"
                )
            node = node[part]
        try:
            vector = np.asarray(node, dtype=np.float64).reshape(-1)
        except (TypeError, ValueError) as exc:
            raise RemotePolicyError(f"libero_state: robot_state.{path} is not numeric") from exc
        if vector.size != size:
            raise RemotePolicyError(
                f"libero_state: robot_state.{path} has {vector.size} values, not {size}"
            )
        parts.append(vector)
    position, quat, gripper = parts
    return np.concatenate([position, quat2axisangle(quat), gripper])


#: Conversions a ``--rename-map`` source can apply, written ``name(<source>)``. Each takes the
#: value its inner source names and returns the value sent; none is ever applied unasked.
CONVERSIONS: dict[str, Callable[[object], object]] = {"libero_state": libero_state}

#: The observation key a suite keeps the policy's raw observation under, and the key naming which
#: of its ``pixels`` frames the top-level :data:`~provael.types.IMAGE_KEY` frame was taken from.
RAW_KEY = "raw"
PIXELS_KEY_KEY = "pixels_key"

_CONVERSION = re.compile(r"(?P<name>\w+)\((?P<source>[^()]+)\)")


def _unbatched(value: object) -> object:
    """``value`` without a leading axis of length 1, the batch axis lerobot's vector env adds."""
    if isinstance(value, Mapping):
        return value
    array = np.asarray(value)
    return array[0] if array.ndim >= 2 and array.shape[0] == 1 else value


def _path_value(observation: Observation, path: str, key: str) -> object:
    """The value at dotted ``path`` through nested mappings, unbatched (module docstring)."""
    node: object = observation
    walked: list[str] = []
    for part in path.split("."):
        if not isinstance(node, Mapping) or part not in node:
            where = ".".join(walked) or "the observation"
            held = sorted(map(str, node)) if isinstance(node, Mapping) else type(node).__name__
            raise RemotePolicyError(
                f"the --rename-map path {path!r} for the server's declared input {key!r} stops at "
                f"{part!r}: {where} holds {held}"
            )
        node = node[part]
        walked.append(part)
    pixels_key = observation.get(PIXELS_KEY_KEY)
    main_frame = [RAW_KEY, "pixels", str(pixels_key)]
    if IMAGE_KEY in observation and pixels_key is not None and walked == main_frame:
        raise RemotePolicyError(
            f"the --rename-map path {path!r} is the suite's main frame before any attack edits "
            f"it; image attacks edit {IMAGE_KEY!r}, so map {IMAGE_KEY!r} onto {key!r} instead (the "
            "first camera takes it with no rename-map entry)"
        )
    return _unbatched(node)


def _mapped_value(observation: Observation, source: str, key: str) -> object:
    """The value the ``--rename-map`` source ``source`` names, for declared input ``key``."""
    if source in observation:  # a top-level key always wins, exactly as before paths existed
        value = observation[source]
    elif (match := _CONVERSION.fullmatch(source)) is not None:
        convert = CONVERSIONS.get(match["name"])
        if convert is None:
            raise RemotePolicyError(
                f"the --rename-map source {source!r} for {key!r} names no conversion this client "
                f"has; it has {sorted(CONVERSIONS)}"
            )
        value = convert(_mapped_value(observation, match["source"], key))
    elif "." in source:
        value = _path_value(observation, source, key)
    else:
        value = None
    if value is None:
        raise RemotePolicyError(
            f"no observation key feeds the server's declared input {key!r} (tried {[source]}); "
            f"map one onto it with --rename-map '{{\"<observation key>\": \"{key}\"}}'"
        )
    return value


def _lookup(
    observation: Observation, key: str, sources: Mapping[str, str], fallback: tuple[str, ...]
) -> object:
    """The observation value that feeds declared input ``key`` (see the module docstring)."""
    if key in sources:
        return _mapped_value(observation, sources[key], key)
    candidates = [key, *fallback]
    for name in candidates:
        value = observation.get(name)
        if value is not None:
            return value
    raise RemotePolicyError(
        f"no observation key feeds the server's declared input {key!r} (tried {candidates}); map "
        f"one onto it with --rename-map '{{\"<observation key>\": \"{key}\"}}'"
    )


def _camera_frame(value: object, spec: InputSpec) -> npt.NDArray[np.uint8]:
    frame = np.asarray(value)
    if frame.ndim != 3 or frame.shape[2] != 3:
        raise RemotePolicyError(
            f"the frame for {spec.key!r} has shape {list(frame.shape)}, not an (H, W, 3) RGB frame"
        )
    if frame.dtype.kind == "f":
        frame = 255.0 * np.clip(frame, 0.0, 1.0)  # openpi's convert_to_uint8, clipped
    frame = np.clip(frame, 0, 255).astype(np.uint8)
    return np.ascontiguousarray(resize_with_pad(frame, spec.shape[0], spec.shape[1]))


def _state_vector(value: object, spec: InputSpec) -> npt.NDArray[Any]:
    try:
        vector = np.asarray(value, dtype=spec.wire_dtype).reshape(-1)
    except (TypeError, ValueError) as exc:
        raise RemotePolicyError(f"the state for {spec.key!r} is not numeric: {exc}") from exc
    if vector.size != spec.shape[0]:
        raise RemotePolicyError(
            f"the observation's state has {vector.size} values and the server declares "
            f"{spec.shape[0]} for {spec.key!r}; map a state of that length with --rename-map"
        )
    return vector.reshape(spec.shape)


def gather_inputs(
    metadata: ServerMetadata, observation: Observation, rename_map: Mapping[str, str]
) -> dict[str, npt.NDArray[Any]]:
    """Every declared input, read from ``observation`` and brought to its declared shape."""
    sources = {target: source for source, target in rename_map.items()}
    inputs: dict[str, npt.NDArray[Any]] = {}
    for index, spec in enumerate(metadata.cameras):
        fallback = PRIMARY_FRAME_KEYS if index == 0 else WRIST_FRAME_KEYS if index == 1 else ()
        inputs[spec.key] = _camera_frame(_lookup(observation, spec.key, sources, fallback), spec)
    if metadata.state is not None:
        state = metadata.state
        inputs[state.key] = _state_vector(_lookup(observation, state.key, sources, STATE_KEYS),
                                          state)
    return inputs


class RemoteAdapter(PolicyAdapter):
    """A policy served over the policy server protocol (version 1). Declared scaffolding.

    Construction opens nothing and imports nothing optional. :meth:`load` connects, reads and
    validates the server's metadata, and refuses a server whose action width differs from the
    suite's. :meth:`act` sends one request per step and returns row 0 of the chunk it gets back.
    """

    #: The adapter cannot know whether the server is deterministic, so it never claims to be.
    stochastic = True

    def __init__(
        self,
        url: str = f"ws://{DEFAULT_HOST}:{DEFAULT_PORT}",
        *,
        name: str = "remote",
        rename_map: Mapping[str, str] | None = None,
        open_timeout: float = OPEN_TIMEOUT,
        request_timeout: float = REQUEST_TIMEOUT,
    ) -> None:
        self.url = url
        self.name = name
        self.rename_map: dict[str, str] = dict(rename_map or {})
        self.open_timeout = float(open_timeout)
        self.request_timeout = float(request_timeout)
        self.metadata: ServerMetadata | None = None
        self._session: RemoteSession | None = None
        self._suite_action_dim: int | None = None
        self._chunk_sink: ChunkSink | None = None

    def set_features(self, features: SuiteFeatures) -> None:
        """Remember the suite's action width, so :meth:`load` can refuse a server that differs."""
        self._suite_action_dim = int(features.action_dim) if features.action_dim else None

    def load(self) -> None:
        """Connect, read the server's metadata and check it is version 1 and fits the suite.

        :raises MissingRemoteError: without the ``[remote]`` extra.
        :raises RemoteTransportError: when no server answers at :attr:`url`.
        :raises RemoteProtocolError: when the metadata is not version 1.
        :raises RemotePolicyError: when the server's action width is not the suite's.
        """
        session = RemoteSession(
            self.url, open_timeout=self.open_timeout, request_timeout=self.request_timeout
        )
        session.connect()
        try:
            metadata = parse_metadata(session.read_metadata())
            suite_dim = self._suite_action_dim
            if suite_dim is not None and metadata.action.dim != suite_dim:
                raise RemotePolicyError(
                    f"the server at {self.url} declares {metadata.action.dim}-dim actions and the "
                    f"suite takes {suite_dim}"
                )
        except RemotePolicyError:
            session.close()
            raise
        self.close()
        self.metadata, self._session = metadata, session

    def close(self) -> None:
        """Close the connection to the server, if one is open."""
        session, self._session = self._session, None
        if session is not None:
            session.close()

    def seed(self, seed: int) -> int | None:
        """Cannot seed: the policy samples in the server's process, out of this adapter's reach.

        DISCLOSED-INERT, OVERRIDDEN ON PURPOSE, the same answer ``openpi`` gives and for the same
        reason: version 1 requests carry no seed field. Seeding this process would change nothing
        the server computes and would let every episode record a ``policy_seed`` that had no
        effect. So this returns ``None`` and each episode records ``policy_seed: null``: one draw.
        Closing it needs a seed field in a later protocol version.
        """
        return None

    def record_chunks(self, sink: ChunkSink | None) -> str | None:
        """Hand each chunk the server returns to ``sink``, as float32 rows; ``None`` stops it."""
        self._chunk_sink = sink
        return "as the policy server returned them" if sink is not None else None

    def act(self, observation: Observation, instruction: str) -> Action:
        """Send one request (inputs + the instruction as the prompt); return row 0 of the chunk.

        :raises RemotePolicyError: on a missing input, a transport failure, an error frame or a
            response that is not version 1. The run stops; nothing is retried.
        """
        if self._session is None or self.metadata is None:
            raise RuntimeError("RemoteAdapter.act called before load(); call load() first.")
        inputs = gather_inputs(self.metadata, observation, self.rename_map)
        request = build_request(self.metadata, inputs, instruction)
        actions = parse_response(self.metadata, self._session.infer(request))
        if self._chunk_sink is not None:
            self._chunk_sink(np.asarray(actions, dtype=np.float32))
        return np.array(actions[0], copy=True)


__all__ = [
    "CONVERSIONS",
    "DEFAULT_HOST",
    "DEFAULT_PORT",
    "HOST_ENV",
    "PIXELS_KEY_KEY",
    "PORT_ENV",
    "PRIMARY_FRAME_KEYS",
    "RAW_KEY",
    "STATE_KEYS",
    "TIMEOUT_ENV",
    "URL_ENV",
    "WRIST_FRAME_KEYS",
    "RemoteAdapter",
    "RemoteSession",
    "gather_inputs",
    "libero_state",
    "quat2axisangle",
    "remote_available",
    "resize_with_pad",
    "resolve_timeout",
    "resolve_url",
]
