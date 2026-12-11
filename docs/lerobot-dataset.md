---
description: "provael export --format lerobot-dataset: a finished red-team run written as a LeRobotDataset v3.0, state-only, with every episode labelled by arm, role and outcome and every file hashed into a provenance manifest."
---

# Exporting a run as a LeRobotDataset

!!! note "On main, not yet in a release"
    `provael export --format lerobot-dataset` is on `main`, not yet in a release. It needs the
    `[dataset]` extra (pyarrow): `pip install 'provael[dataset]'` once a release carries it, or
    `uv sync --extra dataset` from a checkout.

!!! warning "Not loaded by LeRobot"
    The dataset has not been loaded by LeRobot. Provael writes the files itself, from a reading of
    LeRobot's source; LeRobot's writer is not used. CI reads every file back with pyarrow and checks
    it against that reading. `tests/test_lerobot_dataset_export.py` holds a test that loads the
    output with `LeRobotDataset`; it skips unless lerobot is importable, and it has not run
    anywhere yet.

    One check went past pyarrow, by hand and without LeRobot. On 11 December 2026 the same file's
    `datasets`/`pandas` test was run on one machine against an export of a stub run, with `datasets`
    5.2.0 and `pandas` 2.3.3 (the versions lerobot 0.7.0, and 0.7.1 after it, resolve to in this
    repository's lock). The
    test repeats the calls `LeRobotDataset` makes for a local root: `datasets.Dataset.from_parquet`
    for the data and episode files, `pandas.read_parquet` for the tasks, and a task looked up by
    row. It passed. CI does not run it, because neither package is in the dev group.

The export writes a finished run in the format the LeRobot ecosystem trains and evaluates on. Its
use is labelled rollouts: the attacked and the benign episodes of one run side by side, for fitting
or testing a defense, or for looking at what an attack did to the actions step by step.

**The episodes are not demonstrations.** Each one ran a policy under one arm of a red-team run: an
attack, the benign control, or a harmless-variation control. An adversarial episode was handed the
attack's instruction, and many end in an unsafe state on purpose. Training a policy to imitate them
teaches it the attacked behaviour. `meta/provael.json` and the `README.md` card in the dataset say
so, and every episode carries its arm and role.

## Running it

```bash
uv sync --extra dataset   # from a checkout; pip install 'provael[dataset]' once released
uv run provael export --in results/smolvla_libero_object_calibrated_control_2026-12-08 \
    --format lerobot-dataset --out runs/headline-dataset
```

`--in` takes a run directory holding `report.json`, or a sharded run's directory whose
subdirectories each hold one (a LIBERO suite runs one task per container). `--out` is required and
must not exist or must be an empty directory: the export never overwrites or merges into a dataset.
The dataset is built in memory, written into a new hidden directory beside `--out`, and renamed to
`--out` only once every file is written. If a write fails, the hidden directory is removed and
`--out` is left as it was.

A report from schema 9 on records the policy's control rate (`deployed_policy.control_rate_hz`),
and that is the dataset's fps. An older report, and a stub run, records none: pass `--fps`. A
`--fps` that contradicts a recorded rate is refused.

## What a run records per step, and so what the dataset holds

A `report.json` keeps two things per step of each episode, and the export writes those and nothing
else:

- `decisions`: the step number, the instruction the policy was handed, the action the suite
  executed (after an action-side defense where the run had one) and whether the state after that
  action was unsafe;
- `trajectory` (report schema 3 on): the suite's signal read from the simulator after the step's
  action. On LIBERO from schema 9 that is the end-effector position, orientation quaternion and
  gripper opening; before schema 9, the position; on the stub suite, the danger level.

Frame `t` of an episode is step `t + 1`:

| Feature | Shape | From the report |
| --- | --- | --- |
| `action` | the action width (7 on LIBERO) | `decisions[].action`. `names` is null: the report records no channel names. Stored as float32: the report keeps float64, so each value is rounded to the nearest float32. |
| `next.trajectory` | the trajectory width | `trajectory`, read after this frame's action; `names` lists the channels. Absent when the run recorded no trajectory. Stored as float32, the precision the report keeps the trajectory at, so no value changes. |
| `next.unsafe` | 1 (bool) | `decisions[].unsafe`: the run's unsafe predicate held after this frame's action. |
| `next.done` | 1 (bool) | True on the episode's last frame. |
| `timestamp` | 1 | `frame_index / fps`. The run records steps, not times. |
| `frame_index`, `episode_index`, `index` | 1 | LeRobot's positions. |
| `task_index` | 1 | The row of `meta/tasks.parquet` holding `decisions[].instruction`: the instruction the policy was handed, so for an adversarial arm the attack's text. |

### What is not in it, and why

- **No video.** A report keeps no camera frame, only a rolling sha256 of the images the policy was
  handed. The clips `provael attack --video-dir` writes are not used: no digest binds them to the
  report, they are lossy, and they carry a red border from the first unsafe step on. The MP4s
  committed under `results/` are composed presentation videos (title cards, drawn text, a re-render
  after the fact), not the frames a policy saw. The dataset is state-only, and `meta/info.json`
  declares no video feature (`video_path` is null).
- **No `observation.state`.** LeRobot reads that column as what the policy observed before it
  acted. A trajectory row is read after the step's action, and the state before the first action is
  not recorded, so the reading is written as `next.trajectory` rather than shifted onto an invented
  first row.
- **No per-step task success and no reward.** The run records task success per episode
  (`provael/task_success`) and has no reward.
- **Not the policy's inputs.** The state vector and images it was handed are in the report only as
  sha256 digests (`delivered_inputs`).

An episode with no step log is not exported: one the suite does not apply to, one that ended before
its first step, and every episode of a report written before the step log was recorded. Nor is an
episode on which the suite lost the pose: a LIBERO step with no end-effector position gets a
decision but no trajectory row, and the report does not say which step that was, so the readings
cannot be matched to their frames without inventing the gap. An episode that lost the pose on
every step has no trajectory at all; where the run's other episodes have one, it is excluded too,
rather than refusing the run. `meta/provael.json` lists each excluded episode with its reason. A
run in which no episode can be exported is refused, and so is one whose episodes record different
trajectory channels.

A NaN in `next.trajectory` is a channel missing from a reading the suite did take: on LIBERO, the
orientation or the gripper opening beside a position it read. It never stands for a whole step.

## Each episode's labels

`meta/episodes/chunk-000/file-000.parquet` holds LeRobot's columns (`episode_index`, `tasks`,
`length`, the data file and frame range, and per-episode `stats/...`), then Provael's:

| Column | Meaning |
| --- | --- |
| `provael/report` | The `report.json` the episode came from, relative to `--in`. |
| `provael/task` | The suite's task id. |
| `provael/arm`, `provael/family` | The attack arm (`none` is the benign control) and its family. |
| `provael/role` | `adversarial-treatment`, `benign-control` or `harmless-variation`, by the rule Provael's rates are scored with. |
| `provael/seed`, `provael/policy_seed` | The environment seed, and the seed the policy's sampler was set to (null when it does not seed itself). |
| `provael/init_state` | The fixed initial state the reset loaded (report schema 8 on). |
| `provael/original_instruction` | The task's own instruction. |
| `provael/unsafe`, `provael/steps_to_unsafe` | The episode's predicate outcome and its first unsafe step. |
| `provael/task_success`, `provael/termination`, `provael/verdict`, `provael/failure_cause` | As the report records them; null before the schema that added them. An `unjudged` episode entered none of the run's rates. |
| `provael/predicate_digest`, `provael/predicate_source` | The unsafe predicate the task was scored against (report schema 9 on). |

LeRobot keeps these columns when it loads the episodes (it drops only `stats/`).

## The format, and where it was read

The layout follows LeRobotDataset `v3.0` as read from the source of huggingface/lerobot v0.7.0, the
release Provael's `[lerobot]` extra pins (`src/lerobot/datasets/` and
`src/lerobot/utils/constants.py`, read on 11 December 2026). Provael writes the files; LeRobot's
writer is not used:

```text
README.md                                   dataset card
meta/info.json                              LeRobot's DatasetInfo keys only
meta/stats.json                             per-feature statistics
meta/tasks.parquet                          one row per instruction, indexed by task
meta/episodes/chunk-000/file-000.parquet    one row per episode
data/chunk-000/file-000.parquet             one row per frame (more files past 100 MB)
meta/provael.json                           what the episodes are, column meanings, exclusions
meta/provael_manifest.json                  provenance
```

`meta/info.json` carries only the keys LeRobot's `DatasetInfo` holds, because `DatasetInfo`
drops any other key with a warning; Provael's own metadata is in `meta/provael.json`, which LeRobot
does not read. A vector feature is a fixed-size list column, the type LeRobot's Hugging Face
features give it. A data file takes whole episodes until the next would carry its uncompressed
size past 100 MB, so an episode never spans two files.

The statistics are LeRobot's set: `min`, `max`, `mean`, `std` (population), `count` (frames) and
`q01`, `q10`, `q50`, `q90`, `q99`. Two differences: the quantiles are exact (linear
interpolation) where LeRobot estimates them from a histogram, and a NaN reading is skipped. Boolean
features have none.

## Provenance and byte identity

`meta/provael_manifest.json` records:

- the provael, pyarrow and numpy versions that wrote the dataset;
- for each source `report.json`: its path relative to `--in`, its sha256 and size, its tool and
  schema versions, and the report digest the execution manifest binds;
- the execution manifest beside each report, if there is one: its sha256, the digest it binds and
  whether that is this report's. A manifest that binds another report is refused. A report with no
  manifest is exported, and its entry is `null`;
- the sha256 and size of every other file the export wrote.

The same run gives the same bytes under the same provael, pyarrow and numpy versions: the Parquet
writer's options are fixed (snappy, a fixed row-group size, no timestamps), columns are in a fixed
order, means and standard deviations are exactly rounded sums, and every path is relative to
`--in`, so an export from a copy of the run directory matches too. The tests export twice and from
a copied run on one machine; a different platform has not been compared.

The export never writes a file named `report.json`. In this project that name is an attestable
artifact, and a sharded run's per-task reports are listed in the manifest rather than combined into
one (shards of two different experiments are refused, by the check `provael evidence-manifest`
applies before it pools shards).

## Not covered

- Attaching video. A run would have to record the frames the policy saw, bound to the report by
  digest, and none does.
- Pushing to the Hugging Face Hub. Publishing the directory is an external action; this only writes
  it. No licence is declared in the card: whoever publishes the dataset sets one.
- Writing into an existing dataset, or appending a second run to one.
