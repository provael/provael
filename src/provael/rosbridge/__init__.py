# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The rosbridge route: a ROS 2 robot or simulator as a Provael suite, with no ROS installed here.

``--suite rosbridge`` (:class:`~provael.suites.rosbridge.RosbridgeSuite`) drives a ROS 2 graph
through a ``rosbridge_server`` websocket. This package holds what it is made of:

* :mod:`~provael.rosbridge.protocol`, the rosbridge v2 operations, transcribed from the v2.1.0
  specification and the server code at rosbridge_suite 4.3.0;
* :mod:`~provael.rosbridge.messages`, the ROS 2 message shapes read and written, from
  ``ros2/common_interfaces`` 5.3.8 and 5.9.4;
* :mod:`~provael.rosbridge.client`, a synchronous client on ``websockets`` (the ``[remote]``
  extra's), imported lazily;
* :mod:`~provael.rosbridge.config`, the file that names the topics, services and tasks;
* :mod:`~provael.rosbridge.channels`, the attacks the route carries and the reasons it refuses
  the rest;
* :mod:`~provael.rosbridge.observer`, :mod:`~provael.rosbridge.audit_config` and
  :mod:`~provael.rosbridge.audit`, the audit node (``provael ros-audit``): a client that can
  only subscribe, its config, and the log and summary it writes of a run Provael does not drive;
* :mod:`~provael.rosbridge.errors`, one class per way a run is refused or lost.

**Registered scaffolding, never run against a ROS 2 robot or simulator**: the only server it has
spoken to is the in-process fake in the tests, and the same holds for the audit node. A policy
served from inside ROS, the route's third part, is not built. ``docs/rosbridge.md`` and
``docs/ros-audit.md`` are the pages.

Nothing is imported here, so importing the suite registry stays free of the client.
"""

from __future__ import annotations
