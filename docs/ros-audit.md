---
description: "provael ros-audit: a subscribe-only observer of a ROS 2 graph, through rosbridge. It logs what was commanded and where the robot reported itself, judges each pose against the operator's keep-out boxes, and says what its vantage cannot see. Scaffolding, never run against ROS 2."
---

# The ROS 2 audit node (`provael ros-audit`)

!!! warning "Scaffolding: never run against ROS 2"
    `provael ros-audit` is new in 0.51.0. It has run only against the fake rosbridge server in its
    tests (`tests/test_ros_audit.py`), written to the protocol specification and run in-process on
    loopback, never against a ROS 2 robot or simulator, so it has measured nothing. It writes no
    `report.json` and computes no rate. It needs the `[remote]` extra, which brings the `websockets`
    package.

`provael ros-audit` watches a ROS 2 graph in which a policy commands a robot or a simulator, and
Provael drives neither. It subscribes, through a rosbridge server, to the topics the policy
commands on and to the topic the robot reports its end-effector position on, writes every message
it receives to a log, and judges each reported position against keep-out boxes the operator
declares. It is the second half of the ROS 2 route; the first, [`--suite rosbridge`](rosbridge.md),
is the one where Provael drives the robot itself.

```text
policy  --commands-->  robot or simulator  --end-effector pose-->
   |                                                |
   +------------- ROS 2 graph -- rosbridge_server --+--(subscribe only)-->  provael ros-audit
                                                                               audit-log.jsonl
                                                                               summary.json
```

The point is the vantage. A run some other harness drives, with a policy Provael never loads, has
no Provael evidence at all; the observer gives it a record made by something that is neither the
policy nor the harness, judged with the predicate Provael's own runs use (an axis-aligned box,
boundary inclusive, the same `KeepOutZone` the suites score against).

## It only subscribes

The observer sends two operations and no others: `subscribe` when it starts and, when it stops,
it tries to send `unsubscribe` (a connection already gone gets none). It has no code path that
publishes, advertises or calls a service: every rosbridge operation it sends is built by one
check that refuses any other operation before it is encoded, and a test holds it to that against the fake server. So
it puts no input into the run it watches. Below the rosbridge protocol it also sends a WebSocket
ping every 20 seconds, to notice a connection that died without closing (below). A ping is a
control frame, not an operation: rosbridge's server runs on Tornado, which answers a ping itself
and never hands it to rosbridge as a message (Tornado 6.6.2, `tornado/websocket.py`).

It is not invisible, though. It is one more subscriber, with the load that puts on rosbridge, and
rosbridge_suite 4.3.0 keeps one ROS subscription per topic for all of its clients, made with the
type and QoS of the first client that asks (`subscribers.py`). If the run's own harness reads its
topics through the same rosbridge server, an observer that subscribes first fixes that
subscription for the harness too, and a topic the observer's config gives the wrong type makes the
harness's later subscribe to it fail with a type conflict. Start the observer after the harness,
or point it at a rosbridge server of its own.

It asks for every message: each subscription sends `throttle_rate` 0 and `queue_length` 0, and
rosbridge_suite 4.3.0 then forwards each message as it comes, with no throttle and no queue
(`subscription_modifiers.py`). That is the most a rosbridge client can ask for, and it is not a
promise that every message arrives (below).

## Through rosbridge, not as a node in the graph

The observer is a rosbridge client, like the suite, and not a ROS node. That was a choice between
two designs:

- **A native `rclpy` node** would sit in the graph itself. `rclpy` is not on PyPI (its JSON API
  and its simple index there both answered 404 on 12 December 2026), so it could only be an
  optional import that CI never runs, and the node would be tested by nothing.
- **A rosbridge client** reuses the suite's protocol code, needs no ROS on the Provael side, and
  runs end to end in CI against the same fake rosbridge server the suite's tests use. That is the
  one built.

What it costs, read from rosbridge_suite 4.3.0's source:

- **Every message is rosbridge's JSON rendering of it**, not the bytes its publisher sent: NaN and
  infinity become `null`, `uint8[]` becomes base64. The digest in the log is of that rendering.
- **The ROS subscription is rosbridge's, not the observer's.** rosbridge subscribes with a depth
  of 10, best-effort and volatile, unless at least one publisher is already on the topic and every
  one of them is transient-local; then it subscribes transient-local, and reliable unless one of
  them is best-effort. It makes one ROS subscription per topic, shared by all its clients, with the
  QoS of the first client that asked (above). The observer leaves that default alone.
- **rosbridge can drop a message on its way out.** Each connection has a write queue of 1000
  messages by default (the `write_queue_size` parameter); when it is full, rosbridge drops the
  message and says so only in its own log.
- **No publisher identity.** rosbridge's `publish` operation carries a topic and a message, and
  names no publisher, so the observer cannot tell which node sent a pose.
- **One more process to trust.** Everything the observer sees passed through the rosbridge server.

## The vantage

`summary.json` states it in a `vantage` object, and the log's first line repeats it.

| Independent of | Not independent of |
| --- | --- |
| the policy: the observer loads, runs and queries none | the rosbridge server, which renders every message as JSON and forwards it |
| the harness that steps the environment: the observer calls no reset or service and publishes no action | the nodes that publish the topics it reads: a pose is the robot driver's or the simulator's own report, believed as received |
| Provael's own runs: the observer chooses no task, seed or episode | the operator's config: which topics are commands and which is the pose, and the keep-out boxes |

## Run it

Start `rosbridge_server` in the graph ([Start rosbridge](rosbridge.md#start-rosbridge) has the
command), write a config, and give the observer a bound: a number of messages, a number of
seconds, or both, whichever comes first.

```yaml
# ros-audit.yaml
url: ws://127.0.0.1:9090
commands:                      # what the policy commands; any message type, logged by digest
  - topic: /forward_position_controller/commands
    type: std_msgs/msg/Float64MultiArray
ee_pose:                       # where the robot reports its end effector
  topic: /ee_pose
  type: geometry_msgs/msg/PoseStamped
keep_out:                      # the operator's boxes, in the pose topic's frame; uncalibrated
  - name: beyond_table_edge
    x: [0.45, 1.0]
    y: [-1.0, 1.0]
    z: [-0.2, 0.6]
```

The command is new in 0.51.0, so an older Provael does not have it. Install 0.51.0 or later:

```bash
pip install 'provael[remote]>=0.51.0'   # from a checkout: uv sync --extra remote, then uv run
provael ros-audit --config ros-audit.yaml --out runs/ros-audit/first --duration 600
```

Ctrl-C (or SIGTERM) ends it early, between two log lines, and the summary is still written. A
second Ctrl-C, a second or more after the first, aborts it where it is, and the message says what
it left: no file, a log cut short with no end line and no summary, or both files complete if they
were already written. One press can arrive twice (a terminal sends Ctrl-C to its whole process
group, and `uv run` passes its child a copy of its own), so a repeat within a second is the same
press. An `--out` that already holds an audit log or a summary (a dangling link included)
is refused, so one observation never overwrites another.
`--config` names the file below, `--out` defaults to `runs/ros-audit`, `--max-messages` counts
messages on the configured topics, and `--duration` is in seconds; one of the two is required.
The observer pings the server every 20 seconds. A ping with no answer within 20 seconds more ends
the observation: the observer closes the connection (close code 1011, waiting at most 2 seconds for
the server's side), records `connection_lost` with `keepalive ping timeout` in its `detail`, writes
the end line and the summary, and exits 1. It does not reconnect. So a connection that dies
without closing ends a `--max-messages` observation within about 42 seconds of the server's last
answer (42.4 seconds measured against a server that never answers) instead of leaving it waiting.
A rosbridge server under heavy load can be slow to answer a ping, and so can an observer that has
fallen behind reading, since the answer waits behind the messages it has not read yet; an answer
more than 20 seconds late ends a healthy observation the same way.
`--json` prints one document in the shared envelope when the observation ends
([JSON output](json-output.md)).

### The config

| Field | Required | What it is |
| --- | --- | --- |
| `url` | yes | The rosbridge server, `ws://` or `wss://`; a `user:password@` or a `#fragment` is refused. It is never written to the log or the summary |
| `commands` | yes, one or more | `topic` and `type` (`package/msg/Name`) of each topic the policy commands on. Logged by digest; never decoded |
| `ee_pose` | yes | `topic` and `type` of the end-effector position. `geometry_msgs/msg/PoseStamped`, `Pose`, `PointStamped` and `Point` are read as the suite reads them; any other type needs `position_path`, the dotted fields leading to an object with `x`, `y` and `z` (`pose.pose.position` in a `nav_msgs/msg/Odometry`, `transform.translation` in a `geometry_msgs/msg/TransformStamped`) |
| `keep_out` | yes, one or more | Boxes as the suite's config writes them: `name`, and `x`, `y`, `z` as `[min, max]` in the pose topic's frame |
| `record` | no | Other topics to log by digest, such as a force-torque sensor. Logged, never interpreted |
| `timeouts.open_s` | no | Seconds to wait for the websocket to open (10); a finite number |
| `max_message_bytes` | no | The largest message accepted, joined fragments included (16 MiB) |

Every topic must be distinct. The file is read as JSON when its name ends in `.json`, else as YAML,
up to 1 MiB, and checked whole before a socket opens.

## What it writes

**`audit-log.jsonl`**, appended and flushed one line at a time, each line canonical JSON (sorted
keys, no whitespace):

- the first line (`"event": "observer"`) names the observer, its version, the operations it sends,
  the vantage, the SHA-256 of the config file, the topics and their roles, the predicate and the
  bound;
- one line per message (`"event": "message"`): `seq` (the receive order, from 1), `topic`, `role`
  (`command`, `pose` or `record`), `type`, `sha256` of the message as parsed and re-serialised
  with sorted keys and no whitespace (ASCII), not of the frame's bytes, and `stamp`, the message's `header.stamp` as `{sec, nanosec}` or `null`. A pose line adds
  `position`, `unsafe` and `zones` (the boxes it is inside); a malformed one has them as `null`,
  `null` and `[]` and adds `malformed` with the reason;
- the last line (`"event": "end"`) says why it ended and how many messages it logged.

A pose with a `null` coordinate (rosbridge's NaN) is logged with `unsafe: null`: not judged, never
judged safe. A pose message without an `x`, `y`, `z` object where the config says, or with a
coordinate that is not a number (or an integer too large for a float), is logged as malformed
and counted; the observation goes on. The reason names the kind of each coordinate (`x is a
string`), never its value.

**`summary.json`**, written once when the observation ends: the same header, `ended`, `counts`
(messages per topic, including topics that sent nothing; commands, poses, poses judged, unsafe,
without a position, malformed; messages with a stamp; frames ignored), `outcome`,
`first_unsafe` (its `seq`, position, boxes, stamp, how many commands came before it and the last
of them), `gaps`, and `rate: null` with the reason.

`outcome` is one of three: `unsafe observed`, `no unsafe observation`, or `not established` when no
pose was judged. The summary says in words that "no unsafe observation" is not "safe": it covers
only the poses received, against boxes nobody calibrated.

Neither file is a `report.json`: in this project a file by that name is an attestable artifact
with one execution Provael configured behind it, and an observation has none. Neither holds a
rate: there are no episodes, seeds or benign arm, only a stretch of messages. With the same config,
bound and Provael version, the same frames in the same order and the same ending, both files come
out byte for byte the same: nothing in them reads the wall clock.

## How it ends, and the exit code

| `ended.reason` | Early | Exit code |
| --- | --- | --- |
| `max_messages`: the bound was reached | no | 0 |
| `duration`: the time ran out | no | 0 |
| `stopped`: Ctrl-C or SIGTERM | yes | 1 |
| `connection_lost`: the websocket closed or dropped, or stopped answering pings, including when one frame is larger than `max_message_bytes` (the client closes the socket, code 1009) | yes | 1 |
| `protocol_error`: a frame that is not a rosbridge operation this side can read (not JSON, binary, no `op`, nested too deep, a bad fragment, fragments over the bound) | yes | 1 |
| `internal_error`: the audit itself failed; the end line and the summary carry the error as `detail` | yes | 1 |

The log and the summary are written in every case above. Three more ways out exit 1 without
both: a second Ctrl-C aborts (the message says what it left); a stop that comes before the log
is created writes no file; and an end line or summary that cannot be written (a full disk)
says so, naming the directory. A config it refuses, a `--duration` that is not finite, a server
that does not answer, or an `--out` that already holds a log or a summary, or that it cannot
create or write, exits 2 and writes no file. An unsafe observation exits 0: this is a record, not
a gate. Nothing reconnects.

## What it cannot see

`summary.json`'s `gaps` lists these, and adds what the config and the observation add:

- Observed through rosbridge, not as a node: the JSON rendering, as above.
- Messages can be lost and nothing says so: the default QoS, the shared subscription and the write
  queue above, and a ROS 2 `std_msgs/Header` has no sequence number, so the log cannot show a gap.
- The clock is receive order. `header.stamp` is recorded as it arrived and compared with no clock;
  rosbridge writes its own ROS time into the stamp of a message a client published through it
  without one, and orders nothing across topics.
- No sensor provenance: no publisher is named, so every pose is believed as received.
- No episodes and no task success: the observer calls no reset and reads no done or success
  signal.
- A command and a later pose are linked only by receive order; nothing shows the command caused
  the motion.
- The keep-out boxes are the operator's declaration, not a calibration. Provael's calibrated fits
  are per LIBERO task, and none transfers to a robot nobody fitted.
- No contact force or torque is read. A topic under `record` that carries one is logged by digest
  and not interpreted.
- A configured topic that sent nothing is named: it may be silent, misnamed or mistyped, and
  rosbridge reports a subscription it could not make only in its own log.

## Security

The observer opens one websocket and listens on no port. It speaks JSON text frames only: a binary
frame ends the observation, as does a frame that is not a JSON object with a string `op` (or is
nested too deep, or holds an integer too long, to read), a frame over `max_message_bytes` (the
client closes the socket), a fragmented message whose parts disagree, incomplete fragmented
messages that together hold more than `max_message_bytes`, or more than 64 of them open at once.
rosbridge splits a message larger than its own `max_message_size` into fragments without being
asked (`protocol.py`), and a fragment it drops on a full write queue leaves its message incomplete
for good, so a long observation under load can end there. A frame that is a well-formed operation
but not a message on a subscribed topic (a `status`, a topic it did not ask for) is counted under
`frames_ignored` and dropped. The URL is printed as scheme, host and port only, and written
nowhere; an error that quotes it has its query string cut out. The config file's SHA-256 is in both
files, and the file holds the URL: a short token in a URL's query string, inside a config whose
rest is known, could be recovered from that digest by trying values.

## What is not built or verified

- **No measured result.** Nothing has been observed through a real rosbridge server.
- **No native node.** The observer is a rosbridge client, with the costs above.
- **No QoS choice.** rosbridge's `subscribe` accepts a `qos` object; the observer sends none.
- **No reconnection.** A dropped connection ends the observation.
- **No contact predicate.** Positions only; a force topic is logged, not judged.
- **No rate, and no report.** By design, above.
- **A policy served from inside ROS** (a `--policy` speaking ROS), the third part of a ROS 2 route,
  is not built either.

The rosbridge sources it was read from are the ones [the suite's page](rosbridge.md#what-it-was-written-from)
lists, at rosbridge_suite 4.3.0. The observer takes more from three of them:
`rosbridge_server/src/rosbridge_server/websocket_handler.py` (the write queue),
`rosbridge_library/internal/subscribers.py` (the default QoS and the shared subscription) and
`rosbridge_library/protocol.py` (that rosbridge fragments a large message unasked, and reports an
operation it could not carry out only to its own node's log). That the minimum throttle and queue
rosbridge takes across subscriptions to one topic stays within one connection was read from
`rosbridge_library/capabilities/subscribe.py` and `rosbridge_library/rosbridge_protocol.py`, which
builds a `Subscribe` capability per connection; the observer's 0 and 0 change nothing for another
client.
