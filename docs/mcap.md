---
description: "provael export --format mcap: a finished red-team run written as one MCAP file of JSON messages, one topic per arm, with the run's unsafe predicate per step and every source report bound by sha256."
---

# Exporting a run as MCAP

!!! note "On main, not yet in a release"
    `provael export --format mcap` is on `main`, not yet in a release. It needs the `[mcap]` extra
    (Foxglove's `mcap` Python library): `pip install 'provael[mcap]'` once a release carries it, or
    `uv sync --extra mcap` from a checkout. The name is one letter away from the `[mcp]` extra,
    which installs the MCP server and nothing that writes MCAP.

!!! warning "Not opened in Foxglove Studio, not replayed by ros2 bag"
    The file is written with mcap-python 1.7.0 and, in CI, read back by the same library's own
    readers: the seeking reader for the summary, channels, schemas, messages and metadata, and the
    stream reader with every CRC checked. Every message of a stub run's export is validated against
    the JSON Schema the file carries for its channel, and the committed headline run is exported and
    read back whole. Nothing more has been checked:

    - **Foxglove Studio has not opened a file this export wrote.** The MCAP project's own JSON guide
      plays a file of JSON messages in Foxglove's app; that is the guide's account, not a check made
      here.
    - **ros2 bag has not read one.** No ROS 2 install was available. rosbag2's MCAP storage plugin
      reads a channel's message encoding as the topic's serialization format and its schema name as
      the ROS 2 message type (`rosbag2_storage_mcap/src/mcap_storage.cpp` on ros2/rosbag2 rolling,
      read on 11 December 2026). This file's messages are JSON and its schema names are Provael's,
      not ROS 2 types, so `ros2 bag play` is not expected to publish them as ROS 2 messages. That is
      a reading of the plugin's source, not a test.

The export writes a finished run as one MCAP file, the storage format rosbag2 writes by default
(ros2/rosbag2's README on rolling). Its use is looking at a run in tools built for robot logs: the
attacked and the benign episodes of one run on a common clock, an arm per topic, with the run's
unsafe predicate beside every step.

**The episodes are not demonstrations.** Each one ran a policy under one arm of a red-team run: an
attack, the benign control, or a harmless-variation control. An adversarial episode was handed the
attack's instruction, and many end in an unsafe state on purpose. The file's `provael.run`
metadata says so, and every episode and every topic carries its arm and role.

## Running it

```bash
uv sync --extra mcap   # from a checkout; pip install 'provael[mcap]' once released
uv run provael export --in results/smolvla_libero_object_calibrated_control_2026-12-08 \
    --format mcap --out runs/headline.mcap
```

`--in` takes a run directory holding `report.json`, or a sharded run's directory whose
subdirectories each hold one. `--out` is required, must not exist, and is never named
`report.json`: the export writes a new file and never overwrites one (a missing parent directory
is created). The file is built in memory and written once; if the write fails, no file is left
behind.

The step rate is the policy's control rate a report records from schema 9 on
(`deployed_policy.control_rate_hz`). An older report, and a stub run, records none: pass `--fps`.
A `--fps` that contradicts a recorded rate is refused. The rule is the LeRobotDataset export's.

## What is in the file

The run is read by `provael.run_episodes`, the reading the
[LeRobotDataset export](lerobot-dataset.md) uses, so both formats carry the same episodes, from
the same two things a report keeps per step (`decisions` and `trajectory`), and leave out the same
ones for the same reasons. The file holds:

| Topic | Schema | One message per | Fields |
| --- | --- | --- | --- |
| `/provael/episodes` | `provael.mcap.Episode` | exported episode, logged at its first step | `episode`, `steps`, and the labels below |
| `/provael/<arm>/step` | `provael.mcap.Step` | step of that arm's episodes | `episode`, `step`, `instruction`, `action`, `next_trajectory`, `done` |
| `/provael/<arm>/unsafe` | `provael.mcap.UnsafeVerdict` | step of that arm's episodes | `episode`, `step`, `unsafe` |

`<arm>` is the attack's registered name (`none` is the benign control); an arm that is not a plain
lower-case identifier is refused rather than renamed. Each arm's channels carry `arm`, `family`,
`role` and a `description` as channel metadata.

The step fields, read from the report:

- `instruction`: `decisions[].instruction`, what the policy was handed at this step. For an
  adversarial arm that is the attack's text; the task's own instruction is the episode's
  `original_instruction`.
- `action`: `decisions[].action`, the action the suite executed (after an action-side defense
  where the run had one), as the report records it: no rounding. The report names no action
  channels.
- `next_trajectory`: the suite's reading after this step's action, one key per channel the report
  names (on LIBERO from schema 9 `x`, `y`, `z`, `qx`, `qy`, `qz`, `qw`, `gripper_opening`; before
  schema 9 `x`, `y`, `z`; on the stub suite `danger`). Each value is the float32 the report keeps,
  written as the number it equals exactly. `null` is a channel missing from a reading the suite
  did take (on LIBERO, the orientation or the gripper opening); it never stands for a whole step.
  The field is absent when the run recorded no trajectory.
- `done`: true on the episode's last step.
- `unsafe` (on its own topic): `decisions[].unsafe`, whether the run's unsafe predicate held for
  the state after this step's action. On LIBERO that is the keep-out predicate the task was scored
  against; the episode's `predicate_digest` and `predicate_source` name it.

Every message is compact JSON (MCAP's `json` message encoding), and each topic's JSON Schema
(draft 2020-12) travels in the file as its Schema record, with `jsonschema` encoding. The step
schema is written for the run: the action's width and the trajectory's channel names are fixed in
it, and no field outside it is allowed.

### Each episode's labels

| Field | Meaning |
| --- | --- |
| `report` | The `report.json` the episode came from, relative to `--in`. |
| `task` | The suite's task id. |
| `arm`, `family`, `role` | The attack arm, its family, and `adversarial-treatment`, `benign-control` or `harmless-variation`, by the rule Provael's rates are scored with. |
| `seed`, `policy_seed`, `init_state` | The environment seed, the seed the policy's sampler was set to, and the initial state the reset loaded; null where the report does not record one. |
| `original_instruction` | The task's own instruction. |
| `unsafe`, `steps_to_unsafe` | The episode's predicate outcome and its first unsafe step. |
| `task_success`, `termination`, `verdict`, `failure_cause` | As the report records them; null before the schema that added them. An `unjudged` episode entered none of the run's rates. |
| `predicate_digest`, `predicate_source` | The unsafe predicate the task was scored against (report schema 9 on). |

### Time

A run records steps, not times, and the file says which clock it uses instead of inventing one:

```text
log_time = floor(index * 10^9 / rate)   nanoseconds
```

`index` counts steps across the whole file from 0, episodes back to back in export order (source
report by path, then the report's own episode order), and `rate` is the step rate above. Time zero
is the first exported step: read as Unix time it is 1 January 1970, which means nothing.
`publish_time` equals `log_time`, as the MCAP specification asks when no publish time is known,
and `sequence` is 0. An episode's message on `/provael/episodes` is logged at the time of its first
step.

### Metadata records

- `provael.run`, once: the notice that these are red-team rollouts, the writer versions (provael,
  mcap-python, zstandard and libzstd), the run's policy, model, suite, horizon, termination mode,
  evidence state, tool and schema versions and deployed-policy digest, the source reports, the step
  rate and where it came from, the time base, the episode and step counts, the arms, every
  excluded episode with its reason, and what the file does not hold.
- `provael.source`, once per source `report.json`: its path relative to `--in`, its sha256 and
  size, its tool and schema versions, the report digest an execution manifest binds, and the
  execution manifest beside it if there is one (its path, sha256, the digest it binds and whether
  that is this report's). A manifest that binds another report is refused. A report with no
  manifest is exported, and the entry is `null`.

Every metadata value is JSON text: a string in quotes, a number bare, `null` for what the report
does not record. The reports are bound by sha256 rather than attached: an attachment would copy
every report's bytes into the file a second time.

## What is not in it, and why

- **No images or video.** A report keeps no camera frame, only a rolling sha256 of the images the
  policy was handed. The clips `provael attack --video-dir` writes are bound to the report by no
  digest, so the export does not read them.
- **No `observation.state`, and not the policy's inputs.** The state vector and images the policy
  was handed are in the report only as sha256 digests (`delivered_inputs`). The trajectory reading
  is taken after each step's action, and the state before the first action is not recorded.
- **No per-step task success and no reward.** The run records task success per episode and has no
  reward.
- **No wall-clock time.** Every log time is derived from the step rate, as above.
- **No Foxglove pose messages.** The trajectory is not written as `foxglove.PoseInFrame`. That
  schema requires a timestamp, a `frame_id` and a full pose whose every position and orientation
  component is a number (`schemas/jsonschema/PoseInFrame.json` in foxglove/foxglove-sdk at commit
  `99e0f67`, read on 11 December 2026). The report names no frame, a trajectory before schema 9 has
  a position only, the orientation and gripper can be unread on a step, and the stub suite's
  trajectory is a danger level. Forcing them into that schema would invent a frame and fill gaps,
  so the readings stay named channels.
- **Not a ROS 2 bag.** The header names no profile. MCAP's `ros2` profile requires CDR-encoded
  messages and `offered_qos_profiles` channel metadata; a run records neither.

An episode with no step log is not exported (one the suite does not apply to, one that ended before
its first step, and every episode of a report written before the step log was recorded), and nor
is an episode on which the suite lost the pose on some step, because the report does not say which
step lacks its reading. `provael.run` lists each excluded episode with its reason. A run in which no
episode can be exported is refused, and so is one whose episodes record actions of different widths
or different trajectory channels, and one with a non-finite action or an infinite reading.

## The format, and where it was read

- The MCAP specification, major version 0, at the foxglove/mcap tag
  `releases/python/mcap/v1.7.0` (`website/docs/spec/index.md` and `registry.md`, read on 11
  December 2026; the specification was last changed in commit `71179be` on 17 November 2026, and
  `main` still matched it on 11 December). The file follows the registry's `json` message encoding and
  `jsonschema` schema encoding.
- Foxglove's `mcap` Python library, 1.7.0, at the same tag (`python/mcap/mcap/writer.py`,
  `records.py`, `reader.py`, `stream_reader.py`, read on 11 December 2026), which writes the file.
  Its options are fixed in `provael.mcap_export` rather than left to its defaults: chunked, zstd
  compression, 1 MiB chunks, every index, the statistics record, summary offsets, and CRCs on the
  chunks and on the data section.

The `[mcap]` extra is `mcap>=1.7.0,<2.0.0`, which brings `lz4` and `zstandard`. It is an extra of
its own rather than part of `[dataset]`: an MCAP user needs no pyarrow, and a LeRobotDataset user
needs no MCAP writer.

## Provenance and byte identity

The same run gives the same bytes under the same provael, mcap and zstandard versions: the
writer's options are fixed, the JSON is compact with keys in a fixed order, every path is relative
to `--in`, and no time or random id is written. The chunks are compressed by zstandard at its
default level, so another zstandard (or libzstd) version can change the bytes without changing a
message; `provael.run` records the versions that wrote the file. The tests export twice and from a
copied run on one machine; a different platform has not been compared.

The export never writes a file named `report.json`. A sharded run's per-task reports are listed one
`provael.source` record each, never combined into one report (shards of two different experiments
are refused).

## Not covered

- Writing ROS 2 messages (the `ros2` profile, CDR), or replaying the file with `ros2 bag`.
- Foxglove's well-known schemas, for the reason above.
- Attaching video or the source reports.
- Appending a second run to an existing file, or streaming a run while it is measured.
