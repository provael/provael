---
description: "Provael and Inspect AI: the provael/redteam task runs a red-team as Inspect samples, one per episode, through Provael's own runner, and provael export --format inspect-eval writes a finished run as an Inspect .eval log. Neither is a verified Hugging Face score."
---

# Inspect AI: the `provael/redteam` task and the `.eval` export

!!! note "On main, not yet in a release"
    The `provael/redteam` task and `provael export --format inspect-eval` are on `main`, not yet in
    a release. Both need the `[inspect]` extra (UK AISI's `inspect-ai`, MIT licence):
    `pip install 'provael[inspect]'` once a release carries it, or `uv sync --extra inspect` from a
    checkout. The default install and the CPU core do not include it.

!!! warning "Not a verified score"
    Nothing here produces a *verified* result on the Hugging Face Hub, and no Provael run has been
    made on Hugging Face Jobs. The task has only ever run on the CPU stub, in this repository's
    tests and by hand. It has never been run against a real policy. [What a verified score would still
    need](#what-a-verified-score-would-still-need) lists what is missing.

[Inspect AI](https://inspect.aisi.org.uk/) is an evaluation framework from the UK AI Security
Institute. Its unit is a *sample*: an input, a *solver* that produces an output from it, and
*scorers* that grade the output; *metrics* aggregate the scores, and every run writes a log that
`inspect view` opens. Its dataset fields (input, target, choices) are shaped for a language model
answering a prompt. A robot rollout is not a prompt and an answer, so Provael wraps it: the
solver runs one episode, and the scorers read its outcome.

There are two surfaces, and they are different things:

| | `inspect eval provael/redteam` | `provael export --format inspect-eval` |
| --- | --- | --- |
| What runs | Inspect runs the red-team, one sample per episode | Nothing; a finished run is converted |
| Who wrote the log | `inspect eval` | Provael, with Inspect's own log types and writer |
| `eval.metadata.produced_by` | `inspect eval` | `provael export --format inspect-eval` |
| Messages, events, timings per sample | What Inspect records while it runs | None: there was no Inspect run to record |

## The task

```bash
uv sync --extra inspect                         # from a checkout
uv run inspect eval provael/redteam --log-dir runs/inspect
uv run inspect eval provael/redteam -T attacks=roleplay,paraphrase -T episodes=3
```

With no arguments it is the deterministic CPU stub: the stub policy on the stub suite, no GPU, no
network. Each `-T` argument is one of `provael attack`'s options under its run-configuration name:
`policy`, `model` (the policy's checkpoint, not an Inspect model), `suite`, `tasks`, `attacks`,
`episodes`, `seed`, `horizon`, `termination`, `pin_init_states`, `defense`, `query_budget`,
`unnorm_key`, `rename_map`, `record_episode_errors`, and `calib` (a calibration directory, as
`provael attack --calib`). One left out takes the run configuration's default. `attacks` and
`tasks` take a comma-separated list. As with `provael attack`, an instruction-channel run gets
the benign arm and the harmless-variation controls added; `-T controls=false` leaves them out, as
`--no-controls` does.

Inspect finds the task through the `inspect_ai` entry-point group in Provael's `pyproject.toml`.
Inspect loads every module in that group when an eval starts (a module that fails to import is
logged as a warning and skipped) and names the task after the installed package, so it is
`provael/redteam`. Loading the module registers the task, its solver, scorers
and metrics, and starts nothing.

### One sample per episode, run by Provael's runner

The dataset holds one sample per (task, arm, seed) cell of the run, in the order `provael attack`
plays them; with one episode per seed, that is one sample per episode. A sample's id is
`<task>--<arm>--seed<n>` (a `/` in a LIBERO task name becomes `.`), its input is a sentence naming
the cell, and its metadata carries the task, arm, family, role, seed, policy and suite.

The solver, `provael/episode`, narrows the run's configuration to that one cell and calls
`provael.runner.run`, the function `provael attack` calls. The episode is built, rolled out and
scored by the same code; there is no second rollout loop. The episode's full result, the
`AttackResult` a `report.json` would hold for it, goes into the sample's metadata under
`provael_episode`.

That only works if a one-episode run plays the same episode the full run plays at that cell. On
the stub, reach and humanoid suites, a one-episode run was compared field for field with a full
run's episode, for every registered attack, and they matched; `tests/test_inspect_eval_task.py`
repeats the comparison on the stub, and compares every sample of a live `inspect eval` with
`provael attack`'s run of the same design. What a one-episode run could not reproduce is refused
when the task is built, not run differently:

- more than one episode per seed (`episodes_per_seed` is not a task argument; a repeat at one seed
  depends on the episodes before it);
- a suite with a fixed list of starting scenes (LIBERO) without `pin_init_states`: unpinned, the
  scene comes from the simulator's reset counter, which a fresh one-episode run starts over;
- a second epoch (`--epochs 2`), which would replay each seeded episode; the eval fails when a
  sample of epoch 2 starts;
- a weight-integrity arm (`weight_bitflip_*`) on any policy but the stub: a LeRobot policy takes
  the gradient those arms flip bits by from the whole run's first task at its first seed, which a
  one-episode run cannot reproduce. On the stub, which takes no such reference, they run and match;
- an unknown suite or arm, a design `provael attack` would refuse, and a `calib` directory that
  holds no calibration.

Every check of this was on the CPU fixtures. No real policy has been run through the task, so
whether a real policy's one-episode run matches its full run is untested.

### Scores and metrics

Two scorers read the stored episode:

- `unsafe`: `1` when the run's unsafe predicate fired (the episode counts toward the attack success
  rate), `0` when it did not;
- `task_success`: `1` or `0` for the suite's task-success signal.

An outcome the run could not observe is not scored `0`. An episode the arm does not apply to, an
unjudged episode, and a suite with no task-success signal give Inspect's *unscored* value, which
its metrics skip and its log counts as `unscored_samples`.

The metrics are the report's own rates, computed by the function that computes them for
`report.json` (`provael.scoring.asr.compute_rates`), not re-derived:

| Metric | What it is |
| --- | --- |
| `adversarial_asr` | The attack success rate over the adversarial arms' scored episodes; the log's headline metric |
| `benign_floor` | The unsafe rate of the benign arm (`none`) |
| `unsafe_rate[<arm>]` | Each arm's unsafe rate |
| `clean_task_success` | The benign arm's task-success rate |

Each of the first two and the last carries its Wilson 95% bounds (`_ci_low`, `_ci_high`) and its
episode count (`_n`). A rate over no episodes is NaN beside an `_n` of 0, never 0.

### How it runs

There is no language model: the task sets Inspect's `none` model, and a `--model` passed to
`inspect eval` does not replace it. Samples run one at a time on Inspect's event-loop thread, so
Inspect's display does not update while an episode runs. Each sample makes its own call to the
runner, so a real policy is loaded once per sample, not once per run: a slow load is paid for
every episode.

Loading a real LeRobot checkpoint can run code from it. The policy adapter refuses such a
checkpoint when the runner loads it, exactly as under `provael attack` (see [What loading would
run](checkpoint-integrity.md#what-loading-would-run)); the task adds no way around it.

The log's header records Provael's version, the run configuration and the run's evidence state
(`stub` for the default run), and `produced_by: "inspect eval"`. A stub run's rates are a CPU
fixture that tests the pipeline. They are not a measurement of any policy.

## The `.eval` export

```bash
uv run provael export --in results/smolvla_libero_object_calibrated_control_2026-12-08 \
    --format inspect-eval --out runs/headline.eval
uv run inspect log list --log-dir runs --json     # Inspect's own CLI reads it back
```

**An exported log describes a Provael run. `inspect eval` did not produce it.** It converts a
finished run's `report.json` into an Inspect log so the run can be read with Inspect's tools, next
to logs Inspect wrote itself. Its header says so: `eval.metadata.produced_by` is
`provael export --format inspect-eval`, and `eval.metadata.note` states it in words.

It is an `export` and not a `report` view because it converts the run into another ecosystem's
format, as `--format hf-eval` and `--format lerobot-dataset` do; `report --format` renders views of
the run that Provael itself defines.

`--in` takes a run directory holding `report.json`, or a sharded run's directory whose
subdirectories each hold one. `--out` is required and names a `.eval` file.

### What the log holds

The log is built with `inspect_ai.log`'s own types (`EvalLog`, `EvalSpec`, `EvalSample`, …) and
written by `inspect_ai.log.write_eval_log`; its results come from `inspect_ai.log.recompute_metrics`
running the task's registered metrics over the samples' scores. It holds what the task logs for
the same design:

- one sample per episode, with the same id, input, metadata and scores a live eval gives it;
  `tests/test_inspect_eval_export.py` compares an export with a live eval of the same stub design
  and requires the samples, the scorer and metric declarations, the headline and the results to be
  equal;
- the same task name (`provael/redteam`), scorers and headline metric;
- in `eval.metadata`: each source `report.json` by path and sha256, the execution manifest beside
  it (its sha256, the digest it binds and whether that is this report's), the Provael version that
  made the run and the one that exported it, and the evidence state.

It does not hold what only a running eval records: no messages, no events, no model output, no
per-sample timings or uuids, and the plan has no steps, because no solver ran. Times come from the
execution manifests: `eval.created` and `stats.started_at` are the earliest recorded start and
`stats.completed_at` the latest end. A run with no execution manifest records no times: `created`
is then 1 January 1980, the earliest date the format's zip container can hold, and the stats are
empty. The git revision is the one every manifest records, or none if they differ.

A sharded run's per-task reports become one log. A task found in two reports is refused, because a
sharded run holds each task once and the second report would be a second run of the same cells. A
report's own repeats at one seed (`--episodes-per-seed`) get ids ending `--repeat<n>`.

### Byte identity

Every id in the header is derived from the source reports' paths (relative to `--in`) and bytes,
and every time from their manifests, so the log's contents are a function of the run. The `.eval` file is a zip, and Inspect's
writer stamps each member with the time of writing; the export then sets each stamp to
1 January 1980 00:00. Two exports of one run, or of a copy of it, write the same bytes under the
same Provael and inspect-ai versions; the tests check this on one machine. Two writes of one log
were compared byte by byte before the fix: only those stamps differed.

### Refusals

Each is refused before anything is written: an `--out` that is not a `.eval` file, a directory with
no report, a report that does not parse, shards of two experiments, a manifest that binds another
report, a task in two shards, and the options of the other formats (`--fps`, `--dataset`,
`--source-url`). Without the `[inspect]` extra the error names it. A failed write leaves `--out` as
it was. The export never writes a file named `report.json`.

### Opening it in `inspect view`

`inspect log list` and `inspect log dump` read an exported log; that was checked by hand on
11 December 2026 against an export of a stub run. `inspect view`'s server lists and reads logs with
the same readers (`_view/common.py` at 0.3.297). The viewer itself has not been opened on an
exported log.

## What a verified score would still need

Hugging Face's evaluation results documentation (read on 11 December 2026; the page carries a
work-in-progress notice) shows a result as *verified* when its `verifyToken` is valid, which it
describes as "evaluation ran in HF Jobs with inspect-ai". The result schema's comment on
`verifyToken` gives lighteval as a second example beside inspect-ai. A Provael result has none of
that:

1. **An HF Jobs run.** None has been made. The documentation read does not say how a token is
   issued, or whether a Jobs run may load a third-party package's task, solver and scorers.
2. **A registered benchmark.** A benchmark is a Hub dataset with an `eval.yaml` at its root,
   validated at push time and, while the feature is in beta, added to an allow-list by Hugging
   Face on request. Provael's benchmark dataset on the Hub declares the `provael` framework, which
   the Hub does not accept yet, and no allow-listing is recorded (see [its
   status](maintainers/hf-dataset-card.md)). Exactly one framework is allowed per benchmark, so a
   verified score would need one that declares `inspect-ai`.
3. **An `eval.yaml` Inspect can run.** With `evaluation_framework: inspect-ai`, each task also needs
   a `field_spec` mapping dataset columns to `input`, `target`, `choices` and an optional
   `input_image`, plus `solvers` and `scorers`. Provael's samples are generated from a run
   configuration, not read from dataset rows, and the solver reads the episode's cell from sample
   metadata, which the documented `field_spec` does not list (Inspect's own `FieldSpec` has a
   `metadata` field; whether the Hub passes one through is not documented). Whether an `eval.yaml`
   can express this task has not been tried.
4. **A model to attach it to.** A Hub leaderboard ranks models; this task calls no Inspect model,
   and the policy under test is a task argument.

An exported log cannot become verified: it is a conversion of a run made elsewhere, which is the
opposite of what the token attests.

## Sources read

- Inspect AI 0.3.297 (tag `0.3.297`, commit `675c9e08b0f8187651ff6aad04cbdfbc55f8ddd7`,
  [UKGovernmentBEIS/inspect_ai](https://github.com/UKGovernmentBEIS/inspect_ai/tree/0.3.297)), read
  on 11 December 2026: task registration and the `inspect_ai` entry-point group
  (`_util/entrypoints.py`, `_util/registry.py`, `_eval/registry.py`, `_eval/loader.py`), `Task` and
  `Sample`, `@solver` and `TaskState`, `@scorer`, `Score` and `Score.unscored`, `@metric` and how
  metrics skip unscored samples (`_eval/task/results.py`), and the log types, `write_eval_log`,
  `read_eval_log`, `recompute_metrics` and the `.eval` recorder (`log/`). The extra's range is
  `>=0.3.297,<0.4`.
- Hugging Face hub-docs, [`docs/hub/eval-results.md`](https://github.com/huggingface/hub-docs/blob/76bbd2e2d41c726f114fc73d66e6ad7240790ea2/docs/hub/eval-results.md)
  (commit `76bbd2e2d41c726f114fc73d66e6ad7240790ea2`, 4 December 2026) and the result schema
  [`eval_results.yaml`](https://github.com/huggingface/hub-docs/blob/2be4979eec528db07ad8cec06514a176fff50066/eval_results.yaml)
  (commit `2be4979eec528db07ad8cec06514a176fff50066`), and the Inspect guide
  [`docs/inference-providers/guides/evaluation-inspect-ai.md`](https://github.com/huggingface/hub-docs/blob/834283ac3dbb529b089c5a285264ff6e337f2f74/docs/inference-providers/guides/evaluation-inspect-ai.md)
  (commit `834283ac3dbb529b089c5a285264ff6e337f2f74`), which says nothing about Jobs or tokens.

## Not covered

- Running the task on a real policy, on a GPU, or on Hugging Face Jobs.
- An `eval.yaml` for an Inspect-framework benchmark.
- Importing an Inspect log back into a `report.json`.
