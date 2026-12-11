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
* :mod:`~provael.rosbridge.errors`, one class per way a run is refused or lost.

**Registered scaffolding, never run against a ROS 2 robot or simulator**: the only server it has
spoken to is the in-process fake in the tests. The route's other two halves, a policy served from
inside ROS and an audit node in the ROS graph, are not built. ``docs/rosbridge.md`` is the page.

Nothing is imported here, so importing the suite registry stays free of the client.
"""

from __future__ import annotations
