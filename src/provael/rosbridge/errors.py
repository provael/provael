# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The ways the rosbridge route refuses or loses a run, one class each.

Every class derives from :class:`RosbridgeError`, which ``provael attack`` turns into one
``Error:`` line and exit 2 (``provael.cli.run._RUN_REFUSALS``). Nothing is retried and nothing is
reconnected: a connection that drops, a topic that goes quiet or a frame that does not parse ends
the run, because a step the route did not see is not a step it can score.
"""

from __future__ import annotations


class RosbridgeError(Exception):
    """The rosbridge route could not do what the run asked; the message says what and where."""


class MissingWebsocketsError(RosbridgeError):
    """The ``websockets`` package, which the rosbridge client speaks through, is not installed."""


class RosbridgeConfigError(RosbridgeError):
    """The route's config file is missing, unreadable or invalid, or names a task it lacks."""


class RosbridgeConnectionError(RosbridgeError):
    """The websocket to the rosbridge server could not be opened, or closed during the run."""


class RosbridgeTimeoutError(RosbridgeError):
    """A topic or the reset service did not answer within its configured timeout."""


class RosbridgeProtocolError(RosbridgeError):
    """A frame from the server is not a rosbridge v2 operation this client can read."""


class RosbridgeServiceError(RosbridgeError):
    """The reset service answered with a failure."""


class RosbridgeMessageError(RosbridgeError):
    """A ROS message on a configured topic cannot be decoded as its configured type."""


__all__ = [
    "MissingWebsocketsError",
    "RosbridgeConfigError",
    "RosbridgeConnectionError",
    "RosbridgeError",
    "RosbridgeMessageError",
    "RosbridgeProtocolError",
    "RosbridgeServiceError",
    "RosbridgeTimeoutError",
]
