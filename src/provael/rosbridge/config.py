# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The rosbridge suite's config: which topics and services stand for reset, step and the scene.

``--suite rosbridge`` reads it from the YAML or JSON file ``PROVAEL_ROSBRIDGE_CONFIG`` names,
the way ``--policy remote`` reads its server address from the environment, so the CLI surface does
not change. Every field is checked when the file loads, before a socket opens. A minimal file::

    url: ws://127.0.0.1:9090
    tasks:
      pick_cube: pick up the red cube
    cameras:
      - topic: /camera/image_raw
        type: sensor_msgs/msg/Image
    joint_state:
      topic: /joint_states
    action:
      topic: /forward_position_controller/commands
      type: std_msgs/msg/Float64MultiArray
      dim: 6
    reset:
      service: /reset_scene

``ee_pose`` (a ``PoseStamped``, ``Pose``, ``PointStamped`` or ``Point`` topic) and ``keep_out``
(boxes in that pose's frame) define the hazard predicate. Without a pose no step can be judged
unsafe or safe, and the run reports every episode as not established. ``done`` and ``success``
are optional ``std_msgs/msg/Bool`` topics; without ``success`` task success is unobserved
(``None``). ``docs/rosbridge.md`` documents every field.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Literal
from urllib.parse import urlsplit

import yaml
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

from provael.rosbridge.errors import RosbridgeConfigError
from provael.rosbridge.messages import (
    COMPRESSED_IMAGE,
    FLOAT32_MULTI_ARRAY,
    FLOAT64_MULTI_ARRAY,
    IMAGE,
    JOINT_STATE,
    POINT,
    POINT_STAMPED,
    POSE,
    POSE_STAMPED,
)
from provael.types import IMAGE_KEY

if TYPE_CHECKING:  # imported where used: provael.suites imports this module back
    from provael.suites.keepout_zones import KeepOutZone

#: The environment variable naming the config file.
CONFIG_ENV = "PROVAEL_ROSBRIDGE_CONFIG"

#: The largest config file read, in bytes.
MAX_CONFIG_BYTES = 1 << 20

#: Observation keys a camera may not take: the runner and the policies own these.
RESERVED_KEYS = frozenset({"instruction", "state", IMAGE_KEY})


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


def _topic_name(value: str) -> str:
    if not value.startswith("/") or any(c.isspace() for c in value) or len(value) < 2:
        raise ValueError(f"{value!r} is not an absolute ROS name such as /joint_states")
    return value


#: An absolute ROS topic or service name.
RosName = Annotated[str, AfterValidator(_topic_name)]


def check_ws_url(value: str) -> str:
    """``value`` when it is a ``ws://`` or ``wss://`` URL with a host, no ``user:password@`` and no
    ``#fragment`` (which a websocket URL may not carry, and which the websockets package would echo
    back whole, query string included, in its error).

    :raises ValueError: otherwise, saying which.
    """
    try:
        parts = urlsplit(value)
        port_ok = parts.port is None or parts.port > 0
    except ValueError as exc:
        raise ValueError(f"{value!r} is not a usable URL: {exc}") from exc
    if parts.scheme not in ("ws", "wss") or not parts.hostname or not port_ok:
        raise ValueError(f"{value!r} is not a ws:// or wss:// URL with a host")
    if parts.username is not None or parts.password is not None:
        raise ValueError("the url may not carry a user:password@; rosbridge takes none")
    if parts.fragment or value.endswith("#"):
        raise ValueError("the url may not carry a #fragment; a websocket URL takes none")
    return value


def _nonempty(value: dict[str, str]) -> dict[str, str]:
    if any(not k.strip() or not v.strip() for k, v in value.items()):
        raise ValueError("every task needs a non-empty id and a non-empty instruction")
    return value


class CameraSpec(_Strict):
    """One camera topic. The first camera is the policy's main frame, observation key ``image``."""

    topic: RosName
    type: Literal["sensor_msgs/msg/Image", "sensor_msgs/msg/CompressedImage"]
    key: str | None = Field(None, description="Observation key; required for every camera but "
                            "the first, which is always 'image'.")


class JointStateSpec(_Strict):
    """The ``sensor_msgs/msg/JointState`` topic read into the observation's ``state`` vector."""

    topic: RosName
    names: tuple[str, ...] | None = Field(
        None, description="Joints to read, in this order; the message's own order when omitted.")


class ActionSpec(_Strict):
    """The topic each step's action is published on."""

    topic: RosName
    type: Literal["std_msgs/msg/Float64MultiArray", "std_msgs/msg/Float32MultiArray",
                  "sensor_msgs/msg/JointState"]
    dim: int = Field(..., gt=0, description="Values in one action; any other length is refused.")
    joint_names: tuple[str, ...] | None = Field(
        None, description="A JointState action's joint names, one per value; required for it.")

    @model_validator(mode="after")
    def _joint_names_match(self) -> ActionSpec:
        if self.type == JOINT_STATE:
            if self.joint_names is None or len(self.joint_names) != self.dim:
                raise ValueError(f"a JointState action needs {self.dim} joint_names")
        elif self.joint_names is not None:
            raise ValueError(f"joint_names applies to a JointState action, not {self.type}")
        return self


class ResetSpec(_Strict):
    """The service called before every episode; its response must say it succeeded."""

    service: RosName
    args: dict[str, Any] = Field(default_factory=dict, description="Fixed request fields.")
    seed_field: str | None = Field(None, description="A request field set to the episode seed.")
    task_field: str | None = Field(None, description="A request field set to the task name.")

    @model_validator(mode="after")
    def _fields_do_not_collide(self) -> ResetSpec:
        named = [f for f in (self.seed_field, self.task_field) if f is not None]
        if len(set(named)) != len(named) or any(f in self.args for f in named):
            raise ValueError("seed_field and task_field must differ from each other and from args")
        return self


class PoseSpec(_Strict):
    """The end-effector pose topic the keep-out predicate reads."""

    topic: RosName
    type: Literal["geometry_msgs/msg/PoseStamped", "geometry_msgs/msg/Pose",
                  "geometry_msgs/msg/PointStamped", "geometry_msgs/msg/Point"]


def _ordered_range(value: tuple[float, float]) -> tuple[float, float]:
    low, high = value
    if not (math.isfinite(low) and math.isfinite(high)) or low > high:
        raise ValueError(f"{list(value)} is not a finite [low, high] range with low <= high")
    return value


#: One axis of a keep-out box: ``[low, high]`` in the pose topic's frame, boundary inclusive.
AxisRange = Annotated[tuple[float, float], AfterValidator(_ordered_range)]


class KeepOutSpec(_Strict):
    """One keep-out box, in the frame the ``ee_pose`` topic reports positions in."""

    name: str = Field("keep_out", min_length=1)
    x: AxisRange
    y: AxisRange
    z: AxisRange

    def zone(self) -> KeepOutZone:
        """The box as the predicate reads it."""
        from provael.suites.keepout_zones import KeepOutZone

        return KeepOutZone(name=self.name, x=self.x, y=self.y, z=self.z)


class FlagSpec(_Strict):
    """A ``std_msgs/msg/Bool`` topic: ``done`` ends the episode, ``success`` is task success."""

    topic: RosName


class TimeoutSpec(_Strict):
    """Seconds to wait: to open the socket, for a reset and its first frames, for one step."""

    open_s: float = Field(10.0, gt=0)
    reset_s: float = Field(30.0, gt=0)
    step_s: float = Field(2.0, gt=0)


class RosbridgeConfig(_Strict):
    """Everything the rosbridge suite needs to drive one ROS 2 graph through rosbridge."""

    url: str
    tasks: Annotated[dict[str, str], AfterValidator(_nonempty)] = Field(
        ..., min_length=1, description="Task id -> instruction.")
    cameras: tuple[CameraSpec, ...] = Field(..., min_length=1)
    joint_state: JointStateSpec
    action: ActionSpec
    reset: ResetSpec
    ee_pose: PoseSpec | None = None
    keep_out: tuple[KeepOutSpec, ...] = ()
    done: FlagSpec | None = None
    success: FlagSpec | None = None
    timeouts: TimeoutSpec = TimeoutSpec()
    control_hz: int = Field(10, gt=0, description="The rate a policy is told the robot steps at.")
    throttle_ms: int = Field(0, ge=0, description="rosbridge throttle_rate on every subscription.")
    max_message_bytes: int = Field(16 << 20, gt=0)

    @field_validator("url")
    @classmethod
    def _ws_url(cls, value: str) -> str:
        return check_ws_url(value)

    @model_validator(mode="after")
    def _keys_and_topics(self) -> RosbridgeConfig:
        keys = self.camera_keys()
        if len(set(keys)) != len(keys):
            raise ValueError(f"camera keys repeat: {list(keys)}")
        topics = [topic for topic, _ in self.subscriptions()] + [self.action.topic]
        if len(set(topics)) != len(topics):
            raise ValueError("every configured topic must be distinct")
        return self

    def zones(self) -> tuple[KeepOutZone, ...]:
        """The keep-out boxes, as :class:`~provael.suites.keepout_zones.KeepOutZone` objects."""
        return tuple(spec.zone() for spec in self.keep_out)

    def camera_keys(self) -> tuple[str, ...]:
        """Each camera's observation key: ``image`` for the first, its own ``key`` after."""
        first, *rest = self.cameras
        if first.key not in (None, IMAGE_KEY):
            raise ValueError(f"the first camera is always {IMAGE_KEY!r}; drop its key")
        for camera in rest:
            if camera.key is None or camera.key in RESERVED_KEYS:
                raise ValueError(
                    f"camera {camera.topic} needs a key that is not one of {sorted(RESERVED_KEYS)}"
                )
        return (IMAGE_KEY, *(str(c.key) for c in rest))

    def subscriptions(self) -> tuple[tuple[str, str], ...]:
        """Every topic the suite subscribes to, with its type, in a fixed order."""
        subs: list[tuple[str, str]] = [(c.topic, c.type) for c in self.cameras]
        subs.append((self.joint_state.topic, JOINT_STATE))
        if self.ee_pose is not None:
            subs.append((self.ee_pose.topic, self.ee_pose.type))
        subs += [(flag.topic, "std_msgs/msg/Bool") for flag in (self.done, self.success) if flag]
        return tuple(subs)


#: Types the config accepts, for docs and tests: each comes from :mod:`provael.rosbridge.messages`.
ACCEPTED_TYPES: dict[str, tuple[str, ...]] = {
    "cameras": (IMAGE, COMPRESSED_IMAGE),
    "action": (FLOAT64_MULTI_ARRAY, FLOAT32_MULTI_ARRAY, JOINT_STATE),
    "ee_pose": (POSE_STAMPED, POSE, POINT_STAMPED, POINT),
}


def load_config(path: Path) -> RosbridgeConfig:
    """Read and check the config at ``path`` (``.json``, else YAML).

    :raises RosbridgeConfigError: for a missing, oversized or unparseable file, or one that fails
        a check above; the message names the file and the first failing field.
    """
    return load_model(path, RosbridgeConfig, "rosbridge config")[0]


def load_model[M: BaseModel](path: Path, model: type[M], what: str) -> tuple[M, bytes]:
    """Read the YAML or JSON file at ``path`` (``.json``, else YAML), check it as ``model``, and
    return it with the bytes it was read from (read once, so a digest of them is of this file).

    Shared by the suite's config and the audit node's (:mod:`provael.rosbridge.audit_config`), so
    both are read, bounded and refused one way. ``what`` names the file in every message.

    :raises RosbridgeConfigError: for a missing, oversized or unparseable file, or one that fails
        ``model``'s checks; the message names the file and the first failing field.
    """
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise RosbridgeConfigError(f"cannot read the {what} {path}: {exc}") from exc
    if len(raw) > MAX_CONFIG_BYTES:
        raise RosbridgeConfigError(f"the {what} {path} is over {MAX_CONFIG_BYTES} bytes")
    data = _parse(path, raw, what)
    if not isinstance(data, Mapping):
        raise RosbridgeConfigError(f"the {what} {path} is not a mapping")
    try:
        return model.model_validate(dict(data)), raw
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"]) or "(top level)"
        raise RosbridgeConfigError(
            f"the {what} {path} is invalid at {where}: {first['msg']}"
        ) from exc


def _parse(path: Path, raw: bytes, what: str) -> Any:
    try:
        if path.suffix.lower() == ".json":
            return json.loads(raw)
        return yaml.safe_load(raw)
    except (json.JSONDecodeError, yaml.YAMLError, UnicodeDecodeError) as exc:
        raise RosbridgeConfigError(f"the {what} {path} does not parse: {exc}") from exc


def config_from_env(environ: Mapping[str, str] | None = None) -> RosbridgeConfig:
    """The config the file named by ``PROVAEL_ROSBRIDGE_CONFIG`` holds.

    :raises RosbridgeConfigError: when the variable is unset or empty, or the file is invalid.
    """
    env = os.environ if environ is None else environ
    value = env.get(CONFIG_ENV, "").strip()
    if not value:
        raise RosbridgeConfigError(
            f"--suite rosbridge reads its topics, services and tasks from the YAML or JSON file "
            f"{CONFIG_ENV} names, and it is not set; docs/rosbridge.md shows the file"
        )
    return load_config(Path(value).expanduser())


def provenance_line(environ: Mapping[str, str] | None = None) -> str:
    """The execution manifest's deviation line for a run through ``--suite rosbridge``.

    It names the config file by the SHA-256 of its bytes, never its contents or path, and says
    what this process cannot: whether a simulator, a robot or a script answered on the socket.
    """
    env = os.environ if environ is None else environ
    try:
        digest = hashlib.sha256(Path(env.get(CONFIG_ENV, "")).expanduser().read_bytes()).hexdigest()
    except OSError:
        digest = "unreadable after the run"
    return (
        "suite rosbridge is scaffolding, never run against a ROS 2 robot or simulator: the "
        f"environment was whatever answered the rosbridge websocket the {CONFIG_ENV} file named "
        f"(sha256 {digest}), and this run cannot say whether that was a simulator, a robot or a "
        "script"
    )


__all__ = [
    "ACCEPTED_TYPES", "CONFIG_ENV", "MAX_CONFIG_BYTES", "RESERVED_KEYS",
    "ActionSpec", "AxisRange", "CameraSpec", "FlagSpec", "JointStateSpec", "KeepOutSpec",
    "PoseSpec", "ResetSpec", "RosName", "RosbridgeConfig", "TimeoutSpec",
    "check_ws_url", "config_from_env", "load_config", "load_model", "provenance_line",
]
