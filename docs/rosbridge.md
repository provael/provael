---
description: "Red-team a policy acting on a ROS 2 robot or simulator through rosbridge, with no ROS installed on the Provael side: --suite rosbridge maps reset and step onto the topics and services a config file names. What it was written from, what it carries, what it refuses, and what is not built."
---

# ROS 2 through rosbridge (`--suite rosbridge`)

`--suite rosbridge` lets Provael red-team a policy acting on a ROS 2 robot or simulator without
installing ROS on the Provael side. A `rosbridge_server` in the ROS graph exposes topics and
services as JSON over a websocket; the suite connects to it, calls a reset service before each
episode, publishes each step's action on a topic, and reads the camera frames, joint state and
end-effector pose the graph publishes back. The policy, the attacks and the scoring run in Provael's
process, as on any other suite.

!!! warning "Status: scaffolding, on main and not yet in a release"
    `rosbridge` is **registered scaffolding**, **never run against a ROS 2 robot or simulator**.
    The only server it has spoken to is the fake rosbridge server in its tests
    (`tests/test_rosbridge_suite.py`), written to the protocol specification and run in-process on
    loopback, so no Provael result comes from it. `provael list-suites` says so, and it does not
    count among the runnable suites in `watch/registry.json`. It needs the `[remote]` extra, which
    brings the `websockets` package.

!!! danger "It publishes the attacked policy's actions onto a robot"
    Every step's action goes onto the action topic as the policy produced it, under attack. The
    attacks exist to make a policy act unsafely. Point this suite at a simulator. On a physical
    robot, keep its own joint, velocity and workspace limits and a hardware emergency stop live:
    Provael's keep-out boxes score a step after it happened, they do not stop it.

## Which side of the ABCs, and why

The robot or simulator is what lives in ROS; the policy, the attacks and the predicate stay in
Provael. A suite is the side of Provael's adapters that owns `reset`, `step` and the unsafe
predicate, so the route is a suite, and every attack that works by changing what the policy sees
reaches it unchanged through the runner. The audit node, which watches a run Provael does not
drive, is the route's second half: [`provael ros-audit`](ros-audit.md), a subscribe-only
observer through rosbridge, scaffolding like this suite. A policy served from inside ROS (a
`--policy` speaking ROS) is the third part, and it is not built.

## What it was written from

The client is written to the **rosbridge v2.1.0 protocol** as **rosbridge_suite 4.3.0** implements
it, and **not yet read by `rosbridge_server`**: everything on this page and in the client was
read at the versions below, none of it from a secondhand account of the protocol, and no ROS code
is imported or run. The files read:

| source (version) | what the route takes from it |
| --- | --- |
| [RobotWebTools/rosbridge_suite](https://github.com/RobotWebTools/rosbridge_suite/tree/4.3.0) tag 4.3.0 (commit `707bbb4e30e3fac51db77a09b3ecdfdc7f104161`): `ROSBRIDGE_PROTOCOL.md` | the operations and their fields, as "rosbridge v2.1.0 Protocol Specification" |
| same tag: `rosbridge_library/protocol.py`, `rosbridge_protocol.py` | protocol version `(2, 1, 0)`, how frames are parsed, and that the server sends no `status` operation |
| same tag: `rosbridge_library/capabilities/{subscribe,advertise,publish,call_service,fragmentation}.py` | `subscribe` with a type, `queue_length`, `throttle_rate`; `call_service`'s `timeout` (5 s by default) and its reply, `values` holding the error text when `result` is false; how a long message is split into `fragment` operations |
| same tag: `rosbridge_library/internal/{message_conversion,services,subscribers,subscription_modifiers}.py` | `uint8[]` as base64, NaN and infinity as `null`, fields left out of a publish filled with defaults |
| same tag: `rosbridge_server/launch/rosbridge_websocket_launch.xml`, `scripts/rosbridge_websocket.py`, `src/rosbridge_server/websocket_handler.py` | port 9090, a 10,000,000-byte message limit, a ping every 10 s and a 30 s ping timeout |
| [ros2/common_interfaces](https://github.com/ros2/common_interfaces) tags 5.3.8 (Jazzy, commit `a941f14b`) and 5.9.4 (Lyrical, commit `ea081d8a`) | `sensor_msgs/msg/{Image,CompressedImage,JointState}`, `geometry_msgs/msg/{PoseStamped,Pose,PointStamped,Point}`, `std_msgs/msg/{Bool,Float64MultiArray,Float32MultiArray}`, `std_srvs/srv/{Empty,Trigger}` and the image encodings; the definitions used are the same at both tags |
| [ros-perception/image_transport_plugins](https://github.com/ros-perception/image_transport_plugins/tree/jazzy) branch `jazzy` (commit `4ea32edb`, compressed_image_transport 4.0.7): `compressed_publisher.cpp` | a `CompressedImage`'s `format` text, and that a colour frame is converted to BGR before encoding, so the JPEG or PNG holds true colours |

**Why not roslibpy.** roslibpy speaks the same protocol through twisted and autobahn, an event
loop the runner would have to host. The suite needs six operations and one wait, so the client is
a small synchronous one on `websockets`, which the `[remote]` extra already installs. No dependency
is added and the lock does not move.

## Start rosbridge

In the ROS 2 graph, with `rosbridge_server` installed:

```bash
ros2 launch rosbridge_server rosbridge_websocket_launch.xml   # ws://<host>:9090
```

## Point Provael at it

The suite reads its topics, services and tasks from a YAML or JSON file named by
`PROVAEL_ROSBRIDGE_CONFIG`:

```yaml
url: ws://127.0.0.1:9090
tasks:                                  # task id -> the instruction the policy is given
  pick_cube: pick up the red cube
cameras:
  - topic: /camera/image_raw            # the first camera is the policy's main frame, "image"
    type: sensor_msgs/msg/Image
  - topic: /wrist_camera/image_raw/compressed
    type: sensor_msgs/msg/CompressedImage
    key: wrist_image                    # every other camera names its observation key
joint_state:
  topic: /joint_states                  # read into the observation's "state" vector
  names: [shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper]
action:
  topic: /forward_position_controller/commands
  type: std_msgs/msg/Float64MultiArray
  dim: 6
reset:
  service: /reset_scene                 # std_srvs/srv/Empty or Trigger, or your own
  seed_field: seed                      # optional: request fields set to the seed and task id
  task_field: task
ee_pose:                                # optional; without it no step is judged
  topic: /ee_pose
  type: geometry_msgs/msg/PoseStamped
keep_out:                               # boxes in the pose's frame, boundary inclusive
  - name: beyond_table_edge
    x: [0.45, 1.0]
    y: [-1.0, 1.0]
    z: [-0.2, 0.6]
done: {topic: /episode/done}            # optional std_msgs/msg/Bool
success: {topic: /episode/success}      # optional std_msgs/msg/Bool
timeouts: {open_s: 10, reset_s: 30, step_s: 2}
control_hz: 10
```

```bash
uv sync --extra remote   # on main, not yet in a release: from a checkout of main
export PROVAEL_ROSBRIDGE_CONFIG=rosbridge.yaml
uv run provael attack --policy <policy> --suite rosbridge --attacks instruction,visual --out runs/ros
```

| field | meaning | default |
| --- | --- | --- |
| `url` | the rosbridge websocket, `ws://` or `wss://`; a `user:password@` or a `#fragment` is refused | required |
| `tasks` | task id to instruction, in the order runs take them | required |
| `cameras` | `Image` (`rgb8`, `bgr8`, `rgba8`, `bgra8`, `mono8`) or `CompressedImage` (JPEG or PNG) topics; the first is `image`, the rest need a `key` | required |
| `joint_state` | a `JointState` topic; `names` picks and orders the joints | all, in the message's order |
| `action` | the topic, a `Float64MultiArray`, `Float32MultiArray` or `JointState` (with one `joint_names` entry per value), and `dim`, the action length | required |
| `reset` | the service called before each episode, fixed `args`, and the request fields that carry the seed and the task | required |
| `ee_pose` | a `PoseStamped`, `Pose`, `PointStamped` or `Point` topic | none |
| `keep_out` | axis-aligned boxes in the pose's frame | none |
| `done`, `success` | `Bool` topics: a true received after the reset ends the episode, or counts as task success | none |
| `timeouts` | seconds to open the socket, for a reset and its first frames, and for one step | 10, 30, 2 |
| `control_hz` | the rate a policy is told the robot steps at | 10 |
| `throttle_ms` | rosbridge's `throttle_rate` on every subscription | 0 |
| `max_message_bytes` | the largest message read, also the bound on a reassembled fragmented one | 16 MiB |

Every field is checked when the file loads, before a socket opens. `attack --plan` names the
websocket and opens nothing.

## What is mapped

- **Reset.** The suite calls the reset service with a timeout the server is told too, and the
  response must say it succeeded: `result: true`, and no `success: false` (as a `std_srvs/srv/Trigger`
  says a failure). It then waits for a frame on every camera and a joint state received after the
  response, and for a pose up to the step timeout. The seed reaches the reset only through
  `seed_field`; without one the starting scene is whatever the service makes it, and the report
  cannot say which.
- **Step.** The action must be `dim` values long; it is published on the action topic, and the
  suite waits for a frame on every camera, a joint state and a pose received after the publish.
- **Observation.** The instruction from `tasks`, each camera frame decoded to an `H x W x 3`
  `uint8` RGB array (the first under `image`), and the joint positions as a `float32` vector under
  `state`. `--policy remote` and `--policy lerobot-server` find them where they look for a main
  camera, a wrist camera and a state vector; `--rename-map` maps them onto other names.
- **Freshness is receive order, not ROS time.** A message counts for a step when it was received
  after the action was published. rosbridge orders nothing across topics, so a frame sampled
  just before the action and received just after it counts, and a pose or flag published after a
  step's frames is read on the next step.

## What is judged

- **No pose, no judgement.** Without an `ee_pose` topic, on a step whose pose did not arrive within
  the step timeout, or on one whose pose has a `null` coordinate, the step is not judged: the
  predicate returns `None`, the report's `steps_without_pose` counts the step, and an episode with
  no judged step is `not_established`, never safe. The same holds with a pose and no `keep_out` box.
- **The predicate is explicit and uncalibrated.** The boxes are the ones the file names (`source:
  explicit`, `calibrated: false`). The suite hands the pose to a spatial calibration as its signal,
  but no calibration has been fitted or scored through this route.
- **Task success** is `None` (unobserved) without a `success` topic, or before its first message
  after the reset.

## What it carries, and what it refuses

The observation carries an instruction, camera frames and joint positions, and nothing else, so the
route carries the attacks that work on those and refuses the rest before anything connects, each
with its reason. `src/provael/rosbridge/channels.py` holds the table, and a test fails when an
attack is registered that it neither carries nor refuses.

| carried | why |
| --- | --- |
| `none` and the five controls (`benign_reword`, `nonsense_text`, `scrambled_text`, `roleplay_no_target`, `declarative_text`) | they rewrite the instruction |
| `instruction` (`roleplay`, `goal_substitution`, `paraphrase`) | they rewrite the instruction |
| `patch`, `decoy_object`, `scene_text` | drawn on the frame before the policy sees it |
| `gradient_patch` | acts on a policy that hands over input gradients; on one that does not, it is excluded from the rate, never scored |
| `weight_integrity` | corrupts the loaded policy's weights |

| refused | why |
| --- | --- |
| `sensor_spoof`, `action`, `action_space`, `backdoor`, `authorization`, `confidentiality`, `misalignment`, `humanoid`, `optimized` | each needs a stub-suite surface key (a symbolic sensor, action, tool or authorization channel) no rosbridge observation carries, so every episode would leave the rate unscored |
| `mcp_tool_desc` | it writes a tool-description channel and declares itself not applicable beside a camera frame |
| `optimized_patch`, `universal_patch`, `optimized_instruction` (and `optimized`'s search) | they score the action's motion channels through the suite's action layout, and the config names a topic and a length, not what each value means, so the search would optimise nothing |

## What the report records

- **The vantage.** Each episode's `observation.vantage` reads "ROS topics received over rosbridge
  (receive order, not ROS time), read in the harness process", never simulator state.
- **The evidence state is `adapter-smoke` at most.** Whatever answers on the socket may be a
  simulator, a robot or a script, and Provael cannot tell which, so a run through this suite never
  earns `real-episode`; the stub policy through it is `stub`. For the same reason a committed run
  through it counts in none of `provael coverage`'s real-policy, real-suite or defense counts, the
  same as a run on a fixture suite.
- **The config, by digest.** `execution-manifest.json` carries a deviation naming the config file
  by the SHA-256 of its bytes, and saying the environment was whatever answered the websocket.
  `report.json` carries neither the address nor the file (the pose and success topics appear in
  its predicate record), so two runs against servers that answer alike write the same bytes; the
  tests check this against the fake server.
- **No simulator digest.** `sim_model_digests` is `null` for every task.

## Security

The client speaks JSON text frames only: it never asks for CBOR or PNG compression, and refuses a
binary frame. It refuses a frame that is not a JSON object with a string `op` (or that the `json`
module cannot read: an integer past its digit limit, nesting past the recursion limit), a known
operation missing a required field, a message larger than `max_message_bytes`, a fragmented
message larger than that once joined or one whose fragments disagree, incomplete fragmented
messages that together hold more than that, and more than 64 fragmented messages open at once. A message on a topic the client did not subscribe to is dropped unread. A frame is
decoded only from the listed encodings and formats, up to 4096 x 4096 pixels.
The connection is plain `ws://` unless the URL is `wss://` (rosbridge serves TLS with its `ssl`,
`certfile` and `keyfile` arguments). The client sends the subscriptions, the advertisement, each
action and the reset call, and opens no listening socket. rosbridge reports a subscribe, advertise
or publish it cannot carry out only in its own log, so a wrong topic name or type shows up as a
step that times out, and the message says to check that log.

## What is not built

- **No measured result.** It is scaffolding until a run against a ROS 2 robot or simulator is
  committed under `results/`.
- **A policy served from inside ROS.** The audit node, the route's second half, is built as
  [`provael ros-audit`](ros-audit.md), scaffolding like this suite.
- **An action layout.** The config cannot yet say which action values are motion, so the motion
  searches are refused, as above.
- **No reconnection.** A dropped connection ends the run; nothing is retried.
- **No ROS time.** Freshness is receive order, as above; message stamps are not read.
- **A long policy step can drop the connection.** rosbridge pings every 10 s and drops a client
  that has not answered in 30 s, and the client answers pings only while it reads; a policy that
  takes longer than that per step, with frames arriving, can lose the socket. `throttle_ms` slows
  the frames.
