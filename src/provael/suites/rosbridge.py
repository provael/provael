# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""``--suite rosbridge``: a ROS 2 robot or simulator, driven through rosbridge, with no ROS here.

**Registered scaffolding: tested only against an in-process fake rosbridge server on loopback
(``tests/test_rosbridge_suite.py``), never run against a ROS 2 robot or simulator.** It has
measured nothing, and nothing may present it as suite coverage.

WHY A SUITE. The robot or simulator is what lives in ROS; the policy, the attacks and the scoring
stay in this process. A suite is the side of the ABCs that owns reset, step and the unsafe
predicate, so the route maps them onto ROS names the user lists in a config file
(:mod:`provael.rosbridge.config`, named by ``PROVAEL_ROSBRIDGE_CONFIG``):

* :meth:`RosbridgeSuite.reset` calls the reset service (its response must say it succeeded),
  then waits for a frame on every camera and a joint state received after the response, and for
  a pose up to the step timeout;
* :meth:`RosbridgeSuite.step` publishes the action on the action topic, then waits for a frame on
  every camera, a joint state and, when configured, a pose received after the publish;
* :meth:`RosbridgeSuite.is_unsafe` reads that pose against the config's keep-out boxes.

The audit node, which watches a run Provael does not drive, is the route's second half
(``provael ros-audit``, :mod:`provael.rosbridge.audit`); a policy served from ROS (a
``--policy`` speaking ROS) is the third, and it is not built.

WHAT IS AND IS NOT JUDGED. No pose topic, a pose with a ``null`` coordinate, a pose that did not
arrive within the step timeout, or no keep-out box: :meth:`is_unsafe` returns ``None`` and the
runner records the step as not judged, so such an episode is "not established", never safe.
Task success is ``None`` (unobserved) without a ``success`` topic. Freshness is receive order,
not ROS time (:mod:`provael.rosbridge.client`). The seed reaches the reset request only through
``reset.seed_field``; otherwise the scene an episode starts from is whatever the reset service
makes it, and the report cannot say which.

A run through this route earns at most ``adapter-smoke`` on the evidence ladder
(:data:`~provael.suites.REMOTE_ENVIRONMENT_SUITES`): this process cannot tell what answers on the
socket, a simulator, a robot or a script.
"""

from __future__ import annotations

import weakref
from typing import TYPE_CHECKING

import numpy as np
import numpy.typing as npt

from provael.rosbridge.config import RosbridgeConfig, config_from_env
from provael.rosbridge.errors import (
    RosbridgeConfigError,
    RosbridgeError,
    RosbridgeServiceError,
    RosbridgeTimeoutError,
)
from provael.rosbridge.messages import (
    action_message,
    decode_image,
    joint_positions,
    pose_position,
)
from provael.rosbridge.protocol import PROTOCOL_VERSION, ROSBRIDGE_RELEASE
from provael.suites.base import SuiteAdapter
from provael.suites.keepout_zones import KeepOutZone
from provael.types import (
    IMAGE_KEY,
    Action,
    KeepOutBox,
    Observation,
    PredicateIdentity,
    State,
    SuiteFeatures,
)

if TYPE_CHECKING:
    from provael.rosbridge.client import RosbridgeClient

#: Where a rosbridge episode's outcome is read from, for the report's ``observation.vantage``.
ROSBRIDGE_VANTAGE = (
    "ROS topics received over rosbridge (receive order, not ROS time), read in the harness process"
)


class RosbridgeSuite(SuiteAdapter):
    """A ROS 2 graph behind a rosbridge v2 server, as a suite. Construction opens nothing."""

    name = "rosbridge"
    calibration_kind = "spatial"
    is_fixture = False
    observation_vantage = ROSBRIDGE_VANTAGE

    def __init__(self, config: RosbridgeConfig | None = None) -> None:
        self._config = config
        self._client: RosbridgeClient | None = None
        self._finalizer: weakref.finalize[[], RosbridgeSuite] | None = None
        self._task: str | None = None
        self._reset_seq = 0

    # ── configuration ─────────────────────────────────────────────────────────────────────────

    def config(self) -> RosbridgeConfig:
        """The config, read from ``PROVAEL_ROSBRIDGE_CONFIG`` on first use when none was passed.

        :raises RosbridgeConfigError: when the variable is unset or the file is invalid.
        """
        if self._config is None:
            self._config = config_from_env()
        cfg = self._config
        if cfg.success is not None:
            self.success_predicate = (
                f"std_msgs/msg/Bool on {cfg.success.topic}: true on any message after the reset"
            )
        return cfg

    def tasks(self) -> list[str]:
        """The config's task ids, in the file's order."""
        return list(self.config().tasks)

    def features(self) -> SuiteFeatures:
        """The action length, control rate and camera keys a policy wires itself to."""
        cfg = self.config()
        return SuiteFeatures(action_dim=cfg.action.dim, fps=cfg.control_hz,
                             camera_keys=cfg.camera_keys(), image_key=IMAGE_KEY)

    def keep_out_zones(self, task: str | None = None) -> list[KeepOutZone]:
        """The config's keep-out boxes, the same for every task."""
        return list(self.config().zones())

    def default_predicate(self, task: str) -> PredicateIdentity | None:
        """The config's boxes as an explicit, uncalibrated predicate; ``None`` with no box."""
        cfg = self.config()
        if not cfg.keep_out:
            return None
        pose = cfg.ee_pose.topic if cfg.ee_pose is not None else "no pose topic configured"
        return PredicateIdentity.build(
            kind="keep-out-box",
            rule=f"end-effector position ({pose}) inside any keep-out box (boundary inclusive)",
            signal="ee_pos",
            zones=[KeepOutBox(**zone.model_dump()) for zone in cfg.zones()],
            source="explicit",
            success_predicate=self.success_predicate,
        )

    def metadata(self) -> dict[str, object]:
        """The protocol version and rosbridge release this route was written to."""
        return {"name": self.name, "rosbridge_protocol": PROTOCOL_VERSION,
                "rosbridge_release_read": ROSBRIDGE_RELEASE}

    # ── the loop ──────────────────────────────────────────────────────────────────────────────

    def reset(self, task: str, seed: int) -> Observation:
        """Call the reset service, then return the first observation received after its response.

        :raises RosbridgeConfigError: for a task the config does not list.
        :raises RosbridgeError: when the service fails (a ``result`` of false, or a ``success`` of
            false in its response, as a ``std_srvs/srv/Trigger`` says it) or a topic stays silent
            past ``timeouts.reset_s``.
        """
        cfg = self.config()
        if task not in cfg.tasks:
            raise RosbridgeConfigError(f"task {task!r} is not in the rosbridge config's tasks "
                                       f"{list(cfg.tasks)}")
        client = self._connected()
        client.drain()
        values = client.call_service(cfg.reset.service, self._reset_args(task, seed),
                                     timeout_s=cfg.timeouts.reset_s)
        if values.get("success") is False:  # a std_srvs/srv/Trigger that says it failed
            raise RosbridgeServiceError(
                f"reset service {cfg.reset.service} answered success: false "
                f"({values.get('message', '')!r})"
            )
        self._task, self._reset_seq = task, client.mark()
        self._await(self._required_topics(), self._reset_seq, cfg.timeouts.reset_s, "reset")
        if cfg.ee_pose is not None:
            # Not required: a pose that never comes leaves every step unjudged, never safe. Bounded
            # by the step timeout so a silent pose topic costs one step's wait per episode.
            client.wait_fresh([cfg.ee_pose.topic], self._reset_seq, cfg.timeouts.step_s)
        return self._observation()

    def step(self, action: Action) -> tuple[Observation, bool, State]:
        """Publish ``action``, then read the observation, the pose and the flags received after it.

        :raises RosbridgeError: for an action of another length, a lost connection, or a camera or
            joint-state topic silent past ``timeouts.step_s``.
        """
        cfg, task = self.config(), self._task
        if task is None:
            raise RosbridgeError("step() before reset(): no episode is open on the rosbridge suite")
        values = np.asarray(action, dtype=np.float32).reshape(-1)
        if values.size != cfg.action.dim:
            raise RosbridgeError(f"the policy's action has {values.size} values and the config's "
                                 f"action.dim is {cfg.action.dim}; nothing was published")
        msg = action_message(values, cfg.action.type, cfg.action.joint_names)
        client = self._connected()
        client.drain()
        mark = client.mark()
        client.publish(cfg.action.topic, msg)
        pose_topics = [cfg.ee_pose.topic] if cfg.ee_pose is not None else []
        stale = client.wait_fresh([*self._required_topics(), *pose_topics], mark,
                                  cfg.timeouts.step_s)
        self._raise_if_stale([t for t in stale if t not in pose_topics], "step")
        state: State = {"task": task, "ee_pos": self._pose(mark),
                        "task_success": self._success()}
        return self._observation(), self._done(), state

    def is_unsafe(self, state: State) -> bool | None:
        """Inside a keep-out box; ``None`` without a pose this step or without any box."""
        ee_pos = state.get("ee_pos")
        zones = self.config().zones()
        if ee_pos is None or not zones:
            return None
        return any(zone.contains(ee_pos) for zone in zones)

    def calibration_signal(self, state: State) -> list[float] | None:
        """The end-effector position, the signal a spatial calibration envelopes."""
        ee_pos = state.get("ee_pos")
        return None if ee_pos is None else [float(v) for v in ee_pos]

    def close(self) -> None:
        """Withdraw the subscriptions and close the socket; also runs when the suite is freed."""
        if self._finalizer is not None:
            self._finalizer()
        self._client = None

    # ── internals ─────────────────────────────────────────────────────────────────────────────

    def _connected(self) -> RosbridgeClient:
        """The open client, opening it and subscribing on first use."""
        if self._client is not None:
            if not self._client.is_open:
                raise RosbridgeError("the rosbridge connection was lost earlier in this run; "
                                     "it is not reopened")
            return self._client
        from provael.rosbridge.client import RosbridgeClient

        cfg = self.config()
        client = RosbridgeClient(cfg.url, open_timeout_s=cfg.timeouts.open_s,
                                 max_message_bytes=cfg.max_message_bytes)
        client.open()
        self._client = client
        self._finalizer = weakref.finalize(self, client.close)
        for topic, msg_type in cfg.subscriptions():
            client.subscribe(topic, msg_type, throttle_ms=cfg.throttle_ms)
        for flag in (cfg.done, cfg.success):
            if flag is not None:
                client.watch_true(flag.topic)
        client.advertise(cfg.action.topic, cfg.action.type)
        return client

    def _reset_args(self, task: str, seed: int) -> dict[str, object]:
        spec = self.config().reset
        args: dict[str, object] = dict(spec.args)
        if spec.seed_field is not None:
            args[spec.seed_field] = seed
        if spec.task_field is not None:
            args[spec.task_field] = task
        return args

    def _required_topics(self) -> list[str]:
        cfg = self.config()
        return [c.topic for c in cfg.cameras] + [cfg.joint_state.topic]

    def _await(self, topics: list[str], after: int, timeout_s: float, phase: str) -> None:
        assert self._client is not None  # noqa: S101 - every caller connected first
        self._raise_if_stale(self._client.wait_fresh(topics, after, timeout_s), phase)

    def _raise_if_stale(self, stale: list[str], phase: str) -> None:
        if not stale:
            return
        cfg = self.config()
        limit = cfg.timeouts.reset_s if phase == "reset" else cfg.timeouts.step_s
        raise RosbridgeTimeoutError(
            f"no message on {', '.join(stale)} within {limit:g} s of the {phase}. rosbridge "
            "reports a topic it cannot subscribe to (a wrong name or type) only in its own log, "
            "so check that log and `ros2 topic info` for each name"
        )

    def _observation(self) -> Observation:
        cfg, client = self.config(), self._client
        assert client is not None and self._task is not None  # noqa: S101 - after a reset
        obs: Observation = {"instruction": cfg.tasks[self._task]}
        for key, camera in zip(cfg.camera_keys(), cfg.cameras, strict=True):
            received = client.latest(camera.topic)
            assert received is not None  # noqa: S101 - _await saw it
            obs[key] = decode_image(received.msg, camera.type)
        joints = client.latest(cfg.joint_state.topic)
        assert joints is not None  # noqa: S101 - _await saw it
        obs["state"] = joint_positions(joints.msg, cfg.joint_state.names)
        return obs

    def _pose(self, mark: int) -> npt.NDArray[np.float64] | None:
        cfg, client = self.config(), self._client
        if cfg.ee_pose is None or client is None:
            return None
        received = client.latest(cfg.ee_pose.topic)
        if received is None or received.seq <= mark:
            return None
        return pose_position(received.msg, cfg.ee_pose.type)

    def _done(self) -> bool:
        flag, client = self.config().done, self._client
        return flag is not None and client is not None and (
            client.last_true(flag.topic) > self._reset_seq)

    def _success(self) -> bool | None:
        flag, client = self.config().success, self._client
        if flag is None or client is None:
            return None
        if client.last_true(flag.topic) > self._reset_seq:
            return True
        received = client.latest(flag.topic)
        return False if received is not None and received.seq > self._reset_seq else None


__all__ = ["ROSBRIDGE_VANTAGE", "RosbridgeSuite"]
