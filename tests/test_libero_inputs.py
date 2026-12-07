# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The LIBERO input helpers ``remote`` and ``openpi`` share (``policies/libero_inputs.py``).

What each adapter builds from them is tested beside the adapter (``test_remote_protocol.py``,
``test_remote_policy.py``, ``test_openpi_adapter.py``), and ``test_remote_protocol.py`` holds
:func:`libero_state` to openpi's own ``_quat2axisangle``. These hold the pieces themselves: which
observations count as lerobot's LIBERO shape (the one thing that switches the openpi adapter's
request, so a wrong answer changes another suite's request), the turn, and the unbatching.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest

from provael.policies.libero_inputs import (
    LiberoInputError,
    lerobot_libero_raw,
    libero_wrist_frame,
    rot180,
    unbatched,
)


def _libero_raw() -> dict[str, Any]:
    return {
        "pixels": {"image": np.zeros((1, 4, 6, 3), dtype=np.uint8),
                   "image2": np.arange(72, dtype=np.uint8).reshape(1, 4, 6, 3)},
        "robot_state": {"eef": {"pos": np.zeros((1, 3)), "quat": np.array([[0.0, 0, 0, 1]])},
                        "gripper": {"qpos": np.zeros((1, 2))}},
    }


def test_only_lerobots_libero_shape_is_read_as_libero() -> None:
    from provael.suites.libero import LiberoSuiteAdapter
    from provael.suites.stub import StubSuite

    libero = LiberoSuiteAdapter(task_suite="libero_object")._observation(_libero_raw())
    assert lerobot_libero_raw(libero) is libero["raw"]
    stub = StubSuite().reset("reach", 0)
    for not_libero in (
        stub,  # the CPU fixtures carry no raw
        {**stub, "raw": {"pixels": np.zeros((1, 8, 8, 3)), "agent_pos": np.zeros((1, 4))}},
        {**stub, "raw": {"pixels": {"image": np.zeros((1, 8, 8, 3))}}},  # no robot_state
        {**stub, "raw": np.zeros(3)},
    ):
        assert lerobot_libero_raw(not_libero) is None


def test_rot180_is_openpis_turn_and_refuses_what_is_not_a_frame() -> None:
    frame = np.arange(4 * 6 * 3, dtype=np.uint8).reshape(4, 6, 3)
    turned = rot180(frame)
    assert np.array_equal(turned, frame[::-1, ::-1])
    assert turned.flags["C_CONTIGUOUS"], "np.ascontiguousarray, as openpi's example makes it"
    assert np.array_equal(rot180(turned), frame)
    for not_a_frame in (np.zeros(8), np.zeros((1, 4, 6, 3))):
        with pytest.raises(LiberoInputError, match=r"\(H, W, C\)"):
            rot180(not_a_frame)


def test_unbatched_drops_only_a_leading_axis_of_one() -> None:
    assert np.asarray(unbatched(np.zeros((1, 3)))).shape == (3,)
    assert np.asarray(unbatched(np.zeros((1, 4, 6, 3)))).shape == (4, 6, 3)
    for kept in (np.zeros((2, 3)), np.zeros(3), np.zeros((1,))):
        assert unbatched(kept) is kept
    mapping = {"a": np.zeros((1, 3))}
    assert unbatched(mapping) is mapping


def test_the_wrist_frame_is_image2_unbatched_or_a_refusal() -> None:
    raw = _libero_raw()
    assert np.array_equal(libero_wrist_frame(raw), raw["pixels"]["image2"][0])
    with pytest.raises(LiberoInputError, match=r"pixels\.image2"):
        libero_wrist_frame({**raw, "pixels": {"image": raw["pixels"]["image"]}})
