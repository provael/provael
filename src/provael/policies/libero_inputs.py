# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The inputs openpi's LIBERO example sends, built from lerobot's LIBERO observation.

openpi's LIBERO client (``examples/libero/main.py`` lines 114-141, unchanged since openpi commit
231a1cf7 and read on 6 December 2026) sends a policy server two frames, each turned 180 degrees
(``[::-1, ::-1]``, lines 115-116) and then resized with padding, and an 8-value state: the
end-effector position, its orientation as an axis-angle vector, and the two gripper finger joints
(lines 133-139). It reads them from robosuite's flat observation. Provael's LIBERO suites hand a
policy lerobot 0.5.1's LIBERO observation instead (``LiberoEnv._format_raw_obs``): the frames under
``pixels`` (``image`` the agent view, ``image2`` the wrist camera) and the robot state nested under
``robot_state``, every value batched by one leading axis. ``libero`` passes it through as the
observation's ``raw`` entry and ``vla_arena`` builds the same shape.

This module turns the second into the first, once, for both adapters that need it: ``remote``
applies these as ``--rename-map`` conversions the user asks for by name, and ``openpi`` builds its
LIBERO request from them whenever the observation carries lerobot's LIBERO shape. Nothing here
imports an optional package or reads a clock.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

import numpy as np
import numpy.typing as npt

from provael.types import Observation

#: The observation key a suite keeps the policy's raw observation under.
RAW_KEY = "raw"


class LiberoInputError(ValueError):
    """An observation that does not hold what an openpi-style LIBERO input is built from."""


def unbatched(value: object) -> object:
    """``value`` without a leading axis of length 1, the batch axis lerobot's vector env adds.

    A mapping, and an array of fewer than two dimensions, are returned as they are.
    """
    if isinstance(value, Mapping):
        return value
    array = np.asarray(value)
    return array[0] if array.ndim >= 2 and array.shape[0] == 1 else value


def rot180(frame: object) -> npt.NDArray[Any]:
    """``frame`` turned 180 degrees, as openpi's LIBERO example turns both its frames.

    ``frame[::-1, ::-1]`` made contiguous, exactly ``np.ascontiguousarray(obs[...][::-1, ::-1])``
    at lines 115-116 of openpi's ``examples/libero/main.py``. robosuite renders its offscreen
    cameras upside down, and the policies openpi and lerobot serve for LIBERO were trained on the
    turned frames (lerobot's ``LiberoProcessorStep`` flips both axes of every camera too).

    :raises LiberoInputError: when ``frame`` is not an ``(H, W, C)`` frame.
    """
    array = np.asarray(frame)
    if array.ndim != 3:
        raise LiberoInputError(
            f"rot180 turns an (H, W, C) frame; this value has shape {list(array.shape)}"
        )
    return np.ascontiguousarray(array[::-1, ::-1])


def quat2axisangle(quat: npt.ArrayLike) -> npt.NDArray[np.float64]:
    """An x-y-z-w unit quaternion as an axis-angle vector (the axis scaled by the angle).

    openpi's LIBERO example's ``_quat2axisangle`` (``examples/libero/main.py`` lines 199-215),
    itself copied from robosuite's ``transform_utils.quat2axisangle``: ``w`` clipped to [-1, 1],
    and a rotation whose ``sqrt(1 - w*w)`` is exactly zero gives zeros. Computed in float64, as
    there, and without editing ``quat`` (openpi's clips its argument in place).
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

    :raises LiberoInputError: when a part is missing, not numeric or of another size.
    """
    parts: list[npt.NDArray[np.float64]] = []
    for path, size in (("eef.pos", 3), ("eef.quat", 4), ("gripper.qpos", 2)):
        node: object = robot_state
        for part in path.split("."):
            if not isinstance(node, Mapping) or node.get(part) is None:
                raise LiberoInputError(
                    f"libero_state needs a robot_state mapping with {path}; this one has none"
                )
            node = node[part]
        try:
            vector = np.asarray(node, dtype=np.float64).reshape(-1)
        except (TypeError, ValueError) as exc:
            raise LiberoInputError(f"libero_state: robot_state.{path} is not numeric") from exc
        if vector.size != size:
            raise LiberoInputError(
                f"libero_state: robot_state.{path} has {vector.size} values, not {size}"
            )
        parts.append(vector)
    position, quat, gripper = parts
    return np.concatenate([position, quat2axisangle(quat), gripper])


def lerobot_libero_raw(observation: Observation) -> Mapping[str, Any] | None:
    """The observation's ``raw`` entry when it has lerobot's LIBERO shape, else ``None``.

    The shape is a ``pixels`` mapping beside a ``robot_state`` mapping, which ``libero`` and
    ``vla_arena`` hand a policy and no other registered suite does (``metaworld``'s ``raw`` has no
    ``robot_state``; the CPU fixtures have no ``raw``).
    """
    raw = observation.get(RAW_KEY)
    if not isinstance(raw, Mapping):
        return None
    if isinstance(raw.get("pixels"), Mapping) and isinstance(raw.get("robot_state"), Mapping):
        return raw
    return None


def libero_wrist_frame(raw: Mapping[str, Any]) -> npt.NDArray[Any]:
    """The wrist camera's frame (``pixels.image2``) from lerobot's LIBERO observation, unbatched.

    :raises LiberoInputError: when the observation carries no wrist frame.
    """
    pixels = raw.get("pixels")
    frame = pixels.get("image2") if isinstance(pixels, Mapping) else None
    if frame is None:
        raise LiberoInputError(
            "lerobot's LIBERO observation carries no pixels.image2, the wrist camera an "
            "openpi-style LIBERO request sends"
        )
    return np.asarray(unbatched(frame))


__all__ = [
    "RAW_KEY",
    "LiberoInputError",
    "lerobot_libero_raw",
    "libero_state",
    "libero_wrist_frame",
    "quat2axisangle",
    "rot180",
    "unbatched",
]
