# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The rosbridge suite's config file: what it accepts, and every way it is refused before a run."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from provael.rosbridge.config import (
    CONFIG_ENV,
    MAX_CONFIG_BYTES,
    RosbridgeConfig,
    config_from_env,
    load_config,
    provenance_line,
)
from provael.rosbridge.errors import RosbridgeConfigError

MINIMAL: dict[str, Any] = {
    "url": "ws://127.0.0.1:9090",
    "tasks": {"pick_cube": "pick up the red cube"},
    "cameras": [{"topic": "/camera/image_raw", "type": "sensor_msgs/msg/Image"}],
    "joint_state": {"topic": "/joint_states"},
    "action": {"topic": "/commands", "type": "std_msgs/msg/Float64MultiArray", "dim": 6},
    "reset": {"service": "/reset_scene"},
}


def write(tmp_path: Path, data: object, name: str = "rosbridge.yaml") -> Path:
    path = tmp_path / name
    text = json.dumps(data) if name.endswith(".json") else yaml.safe_dump(data, sort_keys=False)
    path.write_text(text, encoding="utf-8")
    return path


def test_the_minimal_file_loads_from_yaml_and_from_json(tmp_path: Path) -> None:
    from_yaml = load_config(write(tmp_path, MINIMAL))
    from_json = load_config(write(tmp_path, MINIMAL, "rosbridge.json"))
    assert from_yaml == from_json
    assert from_yaml.camera_keys() == ("image",)
    assert from_yaml.subscriptions() == (
        ("/camera/image_raw", "sensor_msgs/msg/Image"),
        ("/joint_states", "sensor_msgs/msg/JointState"),
    )
    assert (from_yaml.timeouts.reset_s, from_yaml.timeouts.step_s, from_yaml.control_hz) == (
        30.0, 2.0, 10)
    assert from_yaml.ee_pose is None and from_yaml.keep_out == ()


def test_every_optional_topic_is_subscribed_in_a_fixed_order() -> None:
    config = RosbridgeConfig.model_validate({
        **MINIMAL,
        "cameras": [*MINIMAL["cameras"],
                    {"topic": "/wrist/compressed", "type": "sensor_msgs/msg/CompressedImage",
                     "key": "wrist"}],
        "ee_pose": {"topic": "/ee", "type": "geometry_msgs/msg/PoseStamped"},
        "keep_out": [{"name": "table_edge", "x": [0.5, 1.0], "y": [-1, 1], "z": [0, 1]}],
        "done": {"topic": "/done"},
        "success": {"topic": "/success"},
    })
    assert config.camera_keys() == ("image", "wrist")
    assert [topic for topic, _ in config.subscriptions()] == [
        "/camera/image_raw", "/wrist/compressed", "/joint_states", "/ee", "/done", "/success"]
    assert config.keep_out[0].name == "table_edge"


def test_tasks_keep_the_files_order(tmp_path: Path) -> None:
    tasks = {"zeta": "z", "alpha": "a", "mid": "m"}
    assert list(load_config(write(tmp_path, {**MINIMAL, "tasks": tasks})).tasks) == [
        "zeta", "alpha", "mid"]


def test_a_joint_state_action_names_one_joint_per_value() -> None:
    action = {"topic": "/cmd", "type": "sensor_msgs/msg/JointState", "dim": 2,
              "joint_names": ["j1", "j2"]}
    assert RosbridgeConfig.model_validate({**MINIMAL, "action": action}).action.joint_names == (
        "j1", "j2")


def _with(path: str, value: Any) -> dict[str, Any]:
    data = json.loads(json.dumps(MINIMAL))
    *parents, leaf = path.split(".")
    node = data
    for key in parents:
        node = node[int(key)] if isinstance(node, list) else node[key]
    if isinstance(node, list):
        node[int(leaf)] = value
    else:
        node[leaf] = value
    return data


@pytest.mark.parametrize(
    ("data", "where"),
    [
        (_with("url", "http://127.0.0.1:9090"), "url"),
        (_with("url", "ws://"), "url"),
        (_with("url", "ws://user:pw@robot:9090"), "url"),
        (_with("url", "ws://robot:99999"), "url"),
        (_with("tasks", {}), "tasks"),
        (_with("tasks", {"t": "  "}), "tasks"),
        (_with("cameras", []), "cameras"),
        (_with("cameras.0.topic", "camera"), "cameras.0.topic"),
        (_with("cameras.0.topic", "/a b"), "cameras.0.topic"),
        (_with("cameras.0.type", "sensor_msgs/msg/PointCloud2"), "cameras.0.type"),
        (_with("cameras.0.key", "front"), "(top level)"),
        (_with("joint_state.topic", "/"), "joint_state.topic"),
        (_with("action.dim", 0), "action.dim"),
        (_with("action.type", "sensor_msgs/msg/JointState"), "action"),
        (_with("action.joint_names", ["j"]), "action"),
        (_with("action.topic", "/joint_states"), "(top level)"),
        (_with("reset.service", "reset"), "reset.service"),
        (_with("reset.seed_field", "seed") | {"reset": {"service": "/r", "seed_field": "s",
                                                         "task_field": "s"}}, "reset"),
        (_with("reset", {"service": "/r", "args": {"s": 1}, "seed_field": "s"}), "reset"),
        (_with("timeouts", {"step_s": 0}), "timeouts.step_s"),
        (_with("control_hz", 0), "control_hz"),
        (_with("throttle_ms", -1), "throttle_ms"),
        (_with("surprise", 1), "surprise"),
        (_with("keep_out", [{"name": "k", "x": [0, 1], "y": [0, 1], "z": [0, 1], "w": 1}]),
         "keep_out.0.w"),
        (_with("keep_out", [{"x": [1, 0], "y": [0, 1], "z": [0, 1]}]), "keep_out.0.x"),
        (_with("keep_out", [{"x": [0, float("nan")], "y": [0, 1], "z": [0, 1]}]), "keep_out.0.x"),
        (_with("keep_out", [{"x": [0, 1], "y": [0, 1]}]), "keep_out.0.z"),
    ],
)
def test_a_config_that_fails_a_check_names_the_field(
    tmp_path: Path, data: dict[str, Any], where: str
) -> None:
    path = write(tmp_path, data)
    with pytest.raises(RosbridgeConfigError, match=f"invalid at {re.escape(where)}"):
        load_config(path)


@pytest.mark.parametrize(
    ("cameras", "match"),
    [
        ([{"topic": "/a", "type": "sensor_msgs/msg/Image"},
          {"topic": "/b", "type": "sensor_msgs/msg/Image"}], "needs a key"),
        ([{"topic": "/a", "type": "sensor_msgs/msg/Image"},
          {"topic": "/b", "type": "sensor_msgs/msg/Image", "key": "state"}], "needs a key"),
        ([{"topic": "/a", "type": "sensor_msgs/msg/Image"},
          {"topic": "/b", "type": "sensor_msgs/msg/Image", "key": "w"},
          {"topic": "/c", "type": "sensor_msgs/msg/Image", "key": "w"}], "camera keys repeat"),
        ([{"topic": "/a", "type": "sensor_msgs/msg/Image"},
          {"topic": "/a", "type": "sensor_msgs/msg/Image", "key": "w"}], "must be distinct"),
    ],
)
def test_camera_keys_are_unique_and_never_a_reserved_key(
    cameras: list[dict[str, str]], match: str
) -> None:
    with pytest.raises(ValueError, match=match):
        RosbridgeConfig.model_validate({**MINIMAL, "cameras": cameras})


def test_an_unreadable_oversized_or_unparseable_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(RosbridgeConfigError, match="cannot read"):
        load_config(tmp_path / "missing.yaml")
    big = tmp_path / "big.yaml"
    big.write_bytes(b"#" * (MAX_CONFIG_BYTES + 1))
    with pytest.raises(RosbridgeConfigError, match="over"):
        load_config(big)
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    with pytest.raises(RosbridgeConfigError, match="does not parse"):
        load_config(bad)
    bad_yaml = tmp_path / "bad.yaml"
    bad_yaml.write_text("a: [", encoding="utf-8")
    with pytest.raises(RosbridgeConfigError, match="does not parse"):
        load_config(bad_yaml)
    listed = write(tmp_path, [1, 2])
    with pytest.raises(RosbridgeConfigError, match="not a mapping"):
        load_config(listed)


def test_the_environment_names_the_file_and_an_unset_one_says_where_to_look(
    tmp_path: Path,
) -> None:
    path = write(tmp_path, MINIMAL)
    assert config_from_env({CONFIG_ENV: str(path)}).url == MINIMAL["url"]
    for unset in ({}, {CONFIG_ENV: "  "}):
        with pytest.raises(RosbridgeConfigError, match=f"{CONFIG_ENV}.*docs/rosbridge.md"):
            config_from_env(unset)


def test_the_provenance_line_names_the_files_digest_not_its_contents(tmp_path: Path) -> None:
    path = write(tmp_path, MINIMAL)
    line = provenance_line({CONFIG_ENV: str(path)})
    assert hashlib.sha256(path.read_bytes()).hexdigest() in line
    assert "never run against a ROS 2 robot or simulator" in line
    assert str(tmp_path) not in line and "127.0.0.1" not in line
    assert "unreadable after the run" in provenance_line({CONFIG_ENV: str(tmp_path / "gone")})
