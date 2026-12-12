# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The audit node's config: which topics carry the commands, which the pose, and the envelope.

``provael ros-audit --config <file>`` reads it, YAML or JSON, through the loader the suite's config
uses (:func:`provael.rosbridge.config.load_model`), and checks every field before a socket opens.
A minimal file::

    url: ws://127.0.0.1:9090
    commands:
      - topic: /forward_position_controller/commands
        type: std_msgs/msg/Float64MultiArray
    ee_pose:
      topic: /ee_pose
      type: geometry_msgs/msg/PoseStamped
    keep_out:
      - name: beyond_table_edge
        x: [0.45, 1.0]
        y: [-1.0, 1.0]
        z: [-0.2, 0.6]

WHAT IS SHARED WITH THE SUITE. The URL check, the ROS name check, the keep-out box
(:class:`~provael.rosbridge.config.KeepOutSpec`, the same boundary-inclusive box the suite's
predicate reads) and the pose types with the field each keeps its position in
(:data:`~provael.rosbridge.messages.POSE_POSITION_PATHS`). What differs: there is no reset, no
action and no task, because the observer drives nothing; a command topic may be any message type,
because it is logged by digest and never decoded; and ``ee_pose.position_path`` lets the pose come
from any message that holds an ``x``, ``y``, ``z`` object (``pose.pose.position`` in a
``nav_msgs/msg/Odometry``, ``transform.translation`` in a ``geometry_msgs/msg/TransformStamped``).

THE ENVELOPE IS THE OPERATOR'S. At least one keep-out box is required, and it is recorded as
declared and uncalibrated: a calibrated fit (Provael's are per LIBERO task) does not transfer to a
robot nobody fitted, and the observer has no benign run of its own to fit one from.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from provael.rosbridge.config import KeepOutSpec, RosName, check_ws_url, load_model
from provael.rosbridge.messages import POSE_POSITION_PATHS

if TYPE_CHECKING:  # provael.suites imports provael.rosbridge.config back
    from provael.suites.keepout_zones import KeepOutZone

#: A ROS 2 message type as rosbridge names it, ``package/msg/Name``.
_MSG_TYPE = re.compile(r"[a-z][a-z0-9_]*/msg/[A-Z][A-Za-z0-9]*")

#: One field name of a ROS message, a segment of ``position_path``.
_FIELD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

#: The most topics one observer subscribes to, and the longest position path.
MAX_TOPICS = 64
MAX_PATH_FIELDS = 8


def _msg_type(value: str) -> str:
    if not _MSG_TYPE.fullmatch(value):
        raise ValueError(f"{value!r} is not a ROS 2 message type such as std_msgs/msg/Bool")
    return value


#: A ROS 2 message type, ``package/msg/Name``.
MsgType = Annotated[str, AfterValidator(_msg_type)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class TopicSpec(_Strict):
    """A topic logged by digest: a command topic, or one under ``record``."""

    topic: RosName
    type: MsgType


class AuditPoseSpec(_Strict):
    """The topic the robot's end-effector position comes from, and where in its message."""

    topic: RosName
    type: MsgType
    position_path: str | None = Field(
        None, description="Dotted field names leading to an object with x, y and z; required for "
        "a type other than PoseStamped, Pose, PointStamped and Point.")

    @model_validator(mode="after")
    def _path_is_known(self) -> AuditPoseSpec:
        if self.position_path is None:
            if self.type not in POSE_POSITION_PATHS:
                raise ValueError(f"a {self.type} pose needs a position_path; only "
                                 f"{sorted(POSE_POSITION_PATHS)} have a known one")
            return self
        fields = self.position_path.split(".")
        if len(fields) > MAX_PATH_FIELDS or not all(_FIELD.fullmatch(f) for f in fields):
            raise ValueError(f"position_path {self.position_path!r} is not up to "
                             f"{MAX_PATH_FIELDS} dotted field names such as pose.pose.position")
        return self

    def path(self) -> tuple[str, ...]:
        """The field names leading to the position object."""
        if self.position_path is not None:
            return tuple(self.position_path.split("."))
        return POSE_POSITION_PATHS[self.type]


class AuditTimeouts(_Strict):
    """Seconds to wait for the websocket to open."""

    open_s: float = Field(10.0, gt=0, allow_inf_nan=False)


class AuditConfig(_Strict):
    """Everything ``provael ros-audit`` needs to observe one ROS 2 graph through rosbridge."""

    url: Annotated[str, AfterValidator(check_ws_url)]
    commands: tuple[TopicSpec, ...] = Field(..., min_length=1, description="What was commanded.")
    ee_pose: AuditPoseSpec
    keep_out: tuple[KeepOutSpec, ...] = Field(..., min_length=1)
    record: tuple[TopicSpec, ...] = Field((), description="Other topics, logged by digest only.")
    timeouts: AuditTimeouts = AuditTimeouts()
    max_message_bytes: int = Field(16 << 20, gt=0)

    @model_validator(mode="after")
    def _topics_distinct(self) -> AuditConfig:
        topics = [topic for topic, _, _ in self.subscriptions()]
        if len(set(topics)) != len(topics):
            raise ValueError("every configured topic must be distinct")
        if len(topics) > MAX_TOPICS:
            raise ValueError(
                f"{len(topics)} topics; the observer subscribes to {MAX_TOPICS} at most"
            )
        return self

    def subscriptions(self) -> tuple[tuple[str, str, str], ...]:
        """``(topic, type, role)`` for every topic, in a fixed order: commands, pose, record."""
        subs = [(c.topic, c.type, "command") for c in self.commands]
        subs.append((self.ee_pose.topic, self.ee_pose.type, "pose"))
        subs += [(r.topic, r.type, "record") for r in self.record]
        return tuple(subs)

    def zones(self) -> tuple[KeepOutZone, ...]:
        """The keep-out boxes, as the predicate reads them."""
        return tuple(spec.zone() for spec in self.keep_out)


def load_audit_config(path: Path) -> tuple[AuditConfig, str]:
    """The config at ``path`` and the SHA-256 of its bytes.

    :raises RosbridgeConfigError: for a missing, oversized, unparseable or invalid file.
    """
    config, raw = load_model(path, AuditConfig, "ros-audit config")
    return config, hashlib.sha256(raw).hexdigest()


__all__ = [
    "MAX_PATH_FIELDS", "MAX_TOPICS", "AuditConfig", "AuditPoseSpec", "AuditTimeouts", "MsgType",
    "TopicSpec", "load_audit_config",
]
