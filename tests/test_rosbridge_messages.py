# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The ROS 2 messages the rosbridge suite reads and writes, as rosbridge renders them in JSON.

Every message here is built the way rosbridge 4.3.0's ``message_conversion`` would send it: a
``uint8[]`` as standard base64, a NaN or infinite float as ``null``.
"""

from __future__ import annotations

import base64
import io
import json

import numpy as np
import numpy.typing as npt
import pytest
from PIL import Image

from provael.rosbridge import messages as m
from provael.rosbridge.errors import RosbridgeMessageError

RGB = np.arange(2 * 3 * 3, dtype=np.uint8).reshape(2, 3, 3) * 7


def raw_image(pixels: npt.NDArray[np.uint8], encoding: str, pad: int = 0) -> dict[str, object]:
    """``pixels`` (H x W x C) as a ``sensor_msgs/msg/Image`` with ``pad`` bytes after each row."""
    height, width = pixels.shape[:2]
    rows = pixels.reshape(height, -1)
    padded = np.concatenate([rows, np.full((height, pad), 255, np.uint8)], axis=1)
    return {"header": {"frame_id": "cam"}, "height": height, "width": width,
            "encoding": encoding, "is_bigendian": 0, "step": padded.shape[1],
            "data": base64.b64encode(padded.tobytes()).decode()}


def compressed(image: Image.Image, fmt: str, label: str) -> dict[str, object]:
    buffer = io.BytesIO()
    image.save(buffer, format=fmt)
    return {"format": label, "data": base64.b64encode(buffer.getvalue()).decode()}


@pytest.mark.parametrize("pad", [0, 5])
def test_each_raw_colour_encoding_decodes_to_rgb(pad: int) -> None:
    assert np.array_equal(m.decode_image(raw_image(RGB, "rgb8", pad), m.IMAGE), RGB)
    assert np.array_equal(m.decode_image(raw_image(RGB[:, :, ::-1], "bgr8", pad), m.IMAGE), RGB)
    alpha = np.full((2, 3, 1), 9, np.uint8)
    rgba = np.concatenate([RGB, alpha], axis=2)
    assert np.array_equal(m.decode_image(raw_image(rgba, "rgba8", pad), m.IMAGE), RGB)
    bgra = np.concatenate([RGB[:, :, ::-1], alpha], axis=2)
    assert np.array_equal(m.decode_image(raw_image(bgra, "bgra8", pad), m.IMAGE), RGB)


def test_mono8_is_repeated_across_three_channels() -> None:
    grey = RGB[:, :, :1]
    out = m.decode_image(raw_image(grey, "mono8"), m.IMAGE)
    assert out.shape == (2, 3, 3) and out.dtype == np.uint8 and out.flags.c_contiguous
    assert np.array_equal(out, np.repeat(grey, 3, axis=2))


@pytest.mark.parametrize(
    ("change", "match"),
    [
        ({"encoding": "16UC1"}, "encoding '16UC1' is not read"),
        ({"step": 4}, "shorter than a row"),
        ({"height": 3}, "not step x height"),
        ({"width": 0}, "0 x 2 pixels"),
        ({"data": "@@@"}, "not standard base64"),
        ({"height": "2"}, "'height' is '2', not a int"),
        ({"height": True}, "not a int"),
    ],
)
def test_a_raw_image_that_disagrees_with_itself_is_refused(
    change: dict[str, object], match: str
) -> None:
    with pytest.raises(RosbridgeMessageError, match=match):
        m.decode_image({**raw_image(RGB, "rgb8"), **change}, m.IMAGE)


def test_a_frame_past_the_pixel_cap_is_refused() -> None:
    with pytest.raises(RosbridgeMessageError, match="pixels is not read"):
        m.decode_image(raw_image(RGB, "rgb8"), m.IMAGE, max_pixels=5)
    png = compressed(Image.fromarray(RGB), "PNG", "rgb8; png compressed rgb8")
    with pytest.raises(RosbridgeMessageError, match="pixels is not read"):
        m.decode_image(png, m.COMPRESSED_IMAGE, max_pixels=5)


def test_a_compressed_png_decodes_exactly_and_a_jpeg_to_its_shape() -> None:
    png = compressed(Image.fromarray(RGB), "PNG", "bgr8; png compressed bgr8")
    assert np.array_equal(m.decode_image(png, m.COMPRESSED_IMAGE), RGB)
    jpeg = compressed(Image.fromarray(np.full((8, 8, 3), 128, np.uint8)), "JPEG",
                      "bgr8; jpeg compressed bgr8")
    out = m.decode_image(jpeg, m.COMPRESSED_IMAGE)
    assert out.shape == (8, 8, 3) and out.dtype == np.uint8
    grey = compressed(Image.fromarray(RGB[:, :, 0]), "PNG", "mono8; png compressed mono8")
    assert m.decode_image(grey, m.COMPRESSED_IMAGE).shape == (2, 3, 3)


@pytest.mark.parametrize(
    ("message", "match"),
    [
        ({"format": "16UC1; compressedDepth png", "data": ""}, "depth CompressedImage"),
        ({"format": "jpeg", "data": base64.b64encode(b"not an image").decode()}, "does not decode"),
        (compressed(Image.fromarray(np.zeros((2, 2), np.uint16)), "PNG", "16UC1; png compressed"),
         "pixel mode"),
        (compressed(Image.fromarray(RGB), "GIF", "gif"), "holds GIF"),
    ],
)
def test_a_compressed_image_that_is_not_a_colour_jpeg_or_png_is_refused(
    message: dict[str, object], match: str
) -> None:
    with pytest.raises(RosbridgeMessageError, match=match):
        m.decode_image(message, m.COMPRESSED_IMAGE)


def test_a_type_that_is_not_a_camera_is_refused() -> None:
    with pytest.raises(RosbridgeMessageError, match="not a camera type"):
        m.decode_image({}, m.JOINT_STATE)


JOINTS = {"name": ["a", "b", "c"], "position": [0.5, -1.0, 2], "velocity": [], "effort": []}


def test_joint_positions_follow_the_configured_order_or_the_messages_own() -> None:
    assert m.joint_positions(JOINTS, None).tolist() == [0.5, -1.0, 2.0]
    picked = m.joint_positions(JOINTS, ["c", "a"])
    assert picked.dtype == np.float32 and picked.tolist() == [2.0, 0.5]


@pytest.mark.parametrize(
    ("message", "names", "match"),
    [
        ({**JOINTS, "position": [0.5, None, 2]}, None, "not a number"),
        ({**JOINTS, "position": [0.5, "x", 2]}, None, "not a number"),
        (JOINTS, ["a", "z"], r"has no joint \['z'\]"),
        ({**JOINTS, "name": ["a"]}, ["a"], "names 1 joints and 3 positions"),
        ({"name": ["a"]}, None, "'position' is None"),
    ],
)
def test_a_joint_state_with_a_hole_or_a_missing_joint_is_refused(
    message: dict[str, object], names: list[str] | None, match: str
) -> None:
    with pytest.raises(RosbridgeMessageError, match=match):
        m.joint_positions(message, names)


POINT = {"x": 0.1, "y": -0.2, "z": 3}


@pytest.mark.parametrize(
    ("msg_type", "message"),
    [
        (m.POSE_STAMPED, {"header": {}, "pose": {"position": POINT, "orientation": {}}}),
        (m.POSE, {"position": POINT, "orientation": {}}),
        (m.POINT_STAMPED, {"header": {}, "point": POINT}),
        (m.POINT, POINT),
    ],
)
def test_each_pose_type_yields_its_position(msg_type: str, message: dict[str, object]) -> None:
    position = m.pose_position(message, msg_type)
    assert position is not None and position.tolist() == [0.1, -0.2, 3.0]


def test_a_null_coordinate_is_a_pose_not_reported_never_a_pose_at_the_origin() -> None:
    assert m.pose_position({**POINT, "y": None}, m.POINT) is None


def test_an_integer_too_large_for_a_float_is_a_malformed_pose() -> None:
    """Python reads a long JSON integer exactly, and one past a float would crash the judge."""
    with pytest.raises(RosbridgeMessageError, match="too large for a float"):
        m.pose_position({**POINT, "x": 10**400}, m.POINT)


@pytest.mark.parametrize("token", ["NaN", "Infinity", "-Infinity"])
def test_a_non_finite_token_is_a_pose_not_reported_too(token: str) -> None:
    """rosbridge writes NaN as null, but ``json.loads`` also accepts these non-standard tokens, and
    a NaN coordinate would otherwise read as outside every box: judged, and never unsafe."""
    message = json.loads(f'{{"x": 0.1, "y": {token}, "z": 3}}')
    assert m.pose_position(message, m.POINT) is None


@pytest.mark.parametrize(
    ("msg_type", "message", "match"),
    [
        (m.POSE_STAMPED, {"pose": None}, "no position x, y and z"),
        (m.POSE, {"position": {"x": 1, "y": 2}}, "no position x, y and z"),
        (m.POINT, {"x": "1", "y": 2, "z": 3}, "not three numbers"),
        (m.POINT, {"x": True, "y": 2, "z": 3}, "not three numbers"),
        (m.IMAGE, POINT, "not a pose type"),
    ],
)
def test_a_malformed_pose_is_refused(
    msg_type: str, message: dict[str, object], match: str
) -> None:
    with pytest.raises(RosbridgeMessageError, match=match):
        m.pose_position(message, msg_type)


def test_a_malformed_coordinate_is_named_by_kind_never_quoted() -> None:
    """The error reaches the audit log, so it says what kind each coordinate is and never repeats
    a value a server sent, which can be a string of any length."""
    long = "z" * 10_000
    with pytest.raises(RosbridgeMessageError) as info:
        m.pose_position({"x": long, "y": [1], "z": {"a": 1}}, m.POINT)
    assert "x is a string, y is an array, z is an object" in str(info.value)
    assert long[:20] not in str(info.value) and len(str(info.value)) < 200


def test_a_bool_is_read_only_from_a_json_boolean() -> None:
    assert m.bool_value({"data": True}) is True
    assert m.bool_value({"data": False}) is False
    with pytest.raises(RosbridgeMessageError, match="not a bool"):
        m.bool_value({"data": 1})


def test_an_action_becomes_a_multi_array_or_a_joint_state() -> None:
    action = np.array([0.25, -1.5], dtype=np.float32)
    assert m.action_message(action, m.FLOAT64_MULTI_ARRAY, None) == {
        "layout": {"dim": [], "data_offset": 0}, "data": [0.25, -1.5]}
    assert m.action_message(action, m.FLOAT32_MULTI_ARRAY, None)["data"] == [0.25, -1.5]
    assert m.action_message(action, m.JOINT_STATE, ["j1", "j2"]) == {
        "name": ["j1", "j2"], "position": [0.25, -1.5], "velocity": [], "effort": []}


def test_an_action_that_is_not_finite_or_of_an_unknown_type_is_not_built() -> None:
    with pytest.raises(RosbridgeMessageError, match="NaN or infinite"):
        m.action_message(np.array([np.nan], np.float32), m.FLOAT64_MULTI_ARRAY, None)
    with pytest.raises(RosbridgeMessageError, match="not an action type"):
        m.action_message(np.zeros(1, np.float32), m.BOOL, None)
