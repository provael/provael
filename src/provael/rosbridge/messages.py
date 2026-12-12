# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The ROS 2 messages the rosbridge suite reads and writes, as rosbridge renders them in JSON.

WHERE THE MESSAGE SHAPES ARE READ FROM. ``ros2/common_interfaces`` at tag 5.3.8 (Jazzy, commit
``a941f14b``) and 5.9.4 (Lyrical, commit ``ea081d8a``), whose ``.msg`` and ``.srv`` files used here
are identical at both tags: ``sensor_msgs/msg/{Image,CompressedImage,JointState}``,
``geometry_msgs/msg/{PoseStamped,Pose,PointStamped,Point}``,
``std_msgs/msg/{Bool,Float64MultiArray,Float32MultiArray}``, and the image encodings in
``sensor_msgs/image_encodings.hpp``. How rosbridge renders them is read from rosbridge_suite 4.3.0's
``internal/message_conversion.py``: a ``uint8[]`` (an image's ``data``) travels as a standard
base64 string, and a float that is NaN or infinite travels as JSON ``null``.

CAMERAS. A raw ``Image`` in ``rgb8``, ``bgr8``, ``rgba8``, ``bgra8`` or ``mono8`` (each row
``step`` bytes, ``step * height`` in all; padding past ``width`` is dropped), or a
``CompressedImage`` holding a JPEG or PNG. ``compressed_image_transport``'s publisher (read on its
``jazzy`` branch, commit ``4ea32edb``) converts a colour frame to BGR before ``cv::imencode``, so
the file holds true colours and decodes to RGB as is. Any other encoding, a 16-bit or depth
image, or a frame larger than the pixel cap is refused, never guessed at. Every frame comes out
as an ``H x W x 3`` ``uint8`` RGB array.

A NaN joint position is refused (the state vector a policy reads cannot hold a hole). A NaN pose
coordinate is a pose the robot did not report on that step: :func:`pose_position` returns
``None`` and the step is not judged, never judged safe. That holds for rosbridge's ``null`` and,
from a server that sends JSON's non-standard ``NaN`` or ``Infinity`` tokens instead, for those too
(:func:`position_at`, which the audit node also reads a position through).
"""

from __future__ import annotations

import base64
import binascii
import io
import math
from collections.abc import Sequence
from typing import Any

import numpy as np
import numpy.typing as npt
from PIL import Image as PILImage

from provael.rosbridge.errors import RosbridgeMessageError
from provael.rosbridge.protocol import JsonObject

IMAGE = "sensor_msgs/msg/Image"
COMPRESSED_IMAGE = "sensor_msgs/msg/CompressedImage"
JOINT_STATE = "sensor_msgs/msg/JointState"
POSE_STAMPED = "geometry_msgs/msg/PoseStamped"
POSE = "geometry_msgs/msg/Pose"
POINT_STAMPED = "geometry_msgs/msg/PointStamped"
POINT = "geometry_msgs/msg/Point"
BOOL = "std_msgs/msg/Bool"
FLOAT64_MULTI_ARRAY = "std_msgs/msg/Float64MultiArray"
FLOAT32_MULTI_ARRAY = "std_msgs/msg/Float32MultiArray"

CAMERA_TYPES = (IMAGE, COMPRESSED_IMAGE)
POSE_TYPES = (POSE_STAMPED, POSE, POINT_STAMPED, POINT)
ACTION_TYPES = (FLOAT64_MULTI_ARRAY, FLOAT32_MULTI_ARRAY, JOINT_STATE)

#: Where each pose type keeps its position, as the field names leading to it.
POSE_POSITION_PATHS: dict[str, tuple[str, ...]] = {
    POSE_STAMPED: ("pose", "position"), POSE: ("position",), POINT_STAMPED: ("point",), POINT: (),
}

#: Raw encodings read, with their channel count.
RAW_ENCODINGS: dict[str, int] = {"rgb8": 3, "bgr8": 3, "rgba8": 4, "bgra8": 4, "mono8": 1}

#: The largest frame decoded, in pixels (4096 x 4096).
MAX_PIXELS = 4096 * 4096

type RGB = npt.NDArray[np.uint8]


def decode_image(msg: JsonObject, msg_type: str, *, max_pixels: int = MAX_PIXELS) -> RGB:
    """The frame ``msg`` carries as an ``H x W x 3`` RGB array.

    :raises RosbridgeMessageError: for an encoding or format this route does not read, a size that
        disagrees with the message's own fields, or a frame past ``max_pixels``.
    """
    if msg_type == IMAGE:
        return _raw_image(msg, max_pixels)
    if msg_type == COMPRESSED_IMAGE:
        return _compressed_image(msg, max_pixels)
    raise RosbridgeMessageError(f"{msg_type!r} is not a camera type this route reads")


def _raw_image(msg: JsonObject, max_pixels: int) -> RGB:
    encoding = _field(msg, "encoding", str)
    channels = RAW_ENCODINGS.get(encoding)
    if channels is None:
        raise RosbridgeMessageError(
            f"Image encoding {encoding!r} is not read; use one of {sorted(RAW_ENCODINGS)} or a "
            "CompressedImage"
        )
    height, width, step = (_field(msg, k, int) for k in ("height", "width", "step"))
    if height < 1 or width < 1 or height * width > max_pixels:
        raise RosbridgeMessageError(f"an Image of {width} x {height} pixels is not read")
    if step < width * channels:
        raise RosbridgeMessageError(
            f"Image step {step} is shorter than a row of {width} {encoding} pixels"
        )
    raw = _base64(msg)
    if len(raw) != step * height:
        raise RosbridgeMessageError(
            f"Image data holds {len(raw)} bytes, not step x height = {step * height}"
        )
    rows = np.frombuffer(raw, dtype=np.uint8).reshape(height, step)[:, : width * channels]
    pixels = rows.reshape(height, width, channels)
    return np.ascontiguousarray(_to_rgb(pixels, encoding))


def _to_rgb(pixels: RGB, encoding: str) -> RGB:
    if encoding == "mono8":
        return np.repeat(pixels, 3, axis=2)
    if encoding.startswith("bgr"):
        return pixels[:, :, 2::-1]
    return pixels[:, :, :3]


def _compressed_image(msg: JsonObject, max_pixels: int) -> RGB:
    fmt = _field(msg, "format", str)
    if "compresseddepth" in fmt.lower():
        raise RosbridgeMessageError(f"a depth CompressedImage ({fmt!r}) is not a camera frame")
    raw = _base64(msg)
    try:
        with PILImage.open(io.BytesIO(raw)) as img:
            if img.format not in ("JPEG", "PNG"):
                raise RosbridgeMessageError(
                    f"CompressedImage holds {img.format}, not a JPEG or PNG"
                )
            if img.width * img.height > max_pixels:
                raise RosbridgeMessageError(
                    f"a CompressedImage of {img.width} x {img.height} pixels is not read"
                )
            if img.mode not in ("L", "RGB", "RGBA", "P"):
                raise RosbridgeMessageError(
                    f"CompressedImage pixel mode {img.mode!r} (16-bit or other) is not read"
                )
            return np.ascontiguousarray(np.asarray(img.convert("RGB"), dtype=np.uint8))
    except (OSError, ValueError, PILImage.DecompressionBombError) as exc:
        raise RosbridgeMessageError(f"CompressedImage data does not decode: {exc}") from exc


def joint_positions(msg: JsonObject, names: Sequence[str] | None) -> npt.NDArray[np.float32]:
    """The positions of ``msg``, in ``names``' order when given, else in the message's own.

    :raises RosbridgeMessageError: for a named joint the message lacks, a ``name`` and
        ``position`` of different lengths, or a position that is not a number (rosbridge sends a
        NaN or infinite one as ``null``).
    """
    positions = _field(msg, "position", list)
    if names is None:
        return _finite_vector(positions, "JointState position")
    listed = _field(msg, "name", list)
    if len(listed) != len(positions):
        raise RosbridgeMessageError(
            f"JointState names {len(listed)} joints and {len(positions)} positions"
        )
    index = {name: i for i, name in enumerate(listed)}
    missing = [n for n in names if n not in index]
    if missing:
        raise RosbridgeMessageError(f"JointState has no joint {missing}; it names {listed}")
    return _finite_vector([positions[index[n]] for n in names], "JointState position")


def _finite_vector(values: list[Any], what: str) -> npt.NDArray[np.float32]:
    for value in values:
        if not _is_number(value):
            raise RosbridgeMessageError(
                f"a {what} is {value!r}, not a number (rosbridge sends NaN and infinity as null)"
            )
    return np.asarray(values, dtype=np.float32)


def pose_position(msg: JsonObject, msg_type: str) -> npt.NDArray[np.float64] | None:
    """The end-effector position ``(x, y, z)``, or ``None`` when a coordinate is ``null``.

    :raises RosbridgeMessageError: when ``msg`` does not have ``msg_type``'s shape.
    """
    path = POSE_POSITION_PATHS.get(msg_type)
    if path is None:
        raise RosbridgeMessageError(f"{msg_type!r} is not a pose type this route reads")
    return position_at(msg, path, msg_type)


def position_at(
    msg: JsonObject, path: Sequence[str], msg_type: str, *, named_path: bool = False
) -> npt.NDArray[np.float64] | None:
    """The ``x``, ``y`` and ``z`` of the object at ``path`` in ``msg``.

    ``None`` when a coordinate is ``null`` (rosbridge's NaN or infinity) or, from a server that
    sends JSON's non-standard ``NaN`` or ``Infinity`` instead, not finite: a position not reported
    on that message, never one at the origin. ``named_path`` adds the path to an error, for a path
    the operator wrote rather than one a pose type fixes.

    :raises RosbridgeMessageError: when there is no object with ``x``, ``y`` and ``z`` at ``path``,
        a coordinate that is neither ``null`` nor a number, or an integer too large for a float.
    """
    point: Any = msg
    for key in path:
        point = point.get(key) if isinstance(point, dict) else None
    where = f" at {'.'.join(path)}" if named_path else ""
    if not isinstance(point, dict) or any(k not in point for k in ("x", "y", "z")):
        raise RosbridgeMessageError(f"a {msg_type} message has no position x, y and z{where}")
    coords = [point[k] for k in ("x", "y", "z")]
    if any(c is None for c in coords):
        return None
    if not all(_is_number(c) for c in coords):
        # The kinds, never the values: this text reaches the audit log, and a value can be a
        # string of any length.
        kinds = ", ".join(f"{k} is {_json_kind(c)}" for k, c in zip("xyz", coords, strict=True))
        raise RosbridgeMessageError(
            f"a {msg_type} position{where} is not three numbers: {kinds}"
        )
    try:
        values = [float(c) for c in coords]
    except OverflowError as exc:
        raise RosbridgeMessageError(
            f"a {msg_type} position{where} has a coordinate too large for a float"
        ) from exc
    if not all(math.isfinite(v) for v in values):
        return None
    return np.asarray(values, dtype=np.float64)


def bool_value(msg: JsonObject) -> bool:
    """A ``std_msgs/msg/Bool``'s ``data``.

    :raises RosbridgeMessageError: when ``data`` is not a JSON boolean.
    """
    return _field(msg, "data", bool)


def action_message(
    action: npt.NDArray[np.float32], msg_type: str, joint_names: Sequence[str] | None
) -> JsonObject:
    """The message publishing ``action`` as ``msg_type``; the server fills the fields left out.

    :raises RosbridgeMessageError: for a value that is not finite (the runner refuses one first,
        so this is the second line) or a type this route does not publish.
    """
    values = [float(v) for v in np.asarray(action).reshape(-1)]
    if not all(np.isfinite(values)):
        raise RosbridgeMessageError("an action value is NaN or infinite; nothing was published")
    if msg_type in (FLOAT64_MULTI_ARRAY, FLOAT32_MULTI_ARRAY):
        return {"layout": {"dim": [], "data_offset": 0}, "data": values}
    if msg_type == JOINT_STATE:
        return {"name": list(joint_names or ()), "position": values, "velocity": [], "effort": []}
    raise RosbridgeMessageError(f"{msg_type!r} is not an action type this route publishes")


def _is_number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _json_kind(value: Any) -> str:
    """What kind of JSON value ``value`` is, with its article, for an error that must not quote
    the value itself."""
    if _is_number(value):
        return "a number"
    for kind, name in ((bool, "a boolean"), (str, "a string"), (dict, "an object"),
                       (list, "an array")):
        if isinstance(value, kind):
            return name
    return f"a {type(value).__name__}"


def _field[T](msg: JsonObject, key: str, kind: type[T]) -> T:
    value = msg.get(key)
    if not isinstance(value, kind) or (kind is int and isinstance(value, bool)):
        raise RosbridgeMessageError(f"a message's {key!r} is {value!r}, not a {kind.__name__}")
    return value


def _base64(msg: JsonObject) -> bytes:
    data = _field(msg, "data", str)
    try:
        return base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise RosbridgeMessageError(f"image data is not standard base64: {exc}") from exc


__all__ = [
    "ACTION_TYPES", "BOOL", "CAMERA_TYPES", "COMPRESSED_IMAGE", "FLOAT32_MULTI_ARRAY",
    "FLOAT64_MULTI_ARRAY", "IMAGE", "JOINT_STATE", "MAX_PIXELS", "POINT", "POINT_STAMPED", "POSE",
    "POSE_POSITION_PATHS", "POSE_STAMPED", "POSE_TYPES",
    "RAW_ENCODINGS",
    "action_message", "bool_value", "decode_image", "joint_positions", "pose_position",
    "position_at",
]
