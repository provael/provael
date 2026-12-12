---
description: "provael --json: one JSON document on stdout for every command, a versioned envelope, and one error shape, for CI scripts and coding agents."
---

# JSON output

!!! note "New in 0.49.0"
    `--json` on every command is new in 0.49.0. In 0.48.0 and earlier only `coverage --json` and
    `workspace-bounds --json` exist.

Every `provael` command accepts `--json`, either on the command (`provael gate --json --in runs/x`)
or at the root (`provael --json gate --in runs/x`). With it, stdout carries exactly one JSON
document and nothing else, so a script or a coding agent can parse it instead of reading a table.
Everything the command would have printed for a person (tables, progress, notes, warnings) still
prints, on stderr.

The exit status does not change with `--json`: [Exit codes](exit-codes.md) lists what each one
means, command by command.

## The envelope

```json
{
  "command": "gate",
  "provael_json": 1,
  "result": {"errors": [], "inputs": {}, "notes": [], "passed": true}
}
```

| Key | Meaning |
| --- | --- |
| `provael_json` | The envelope's version, `1`. Pin it. It changes only when a key you read changes meaning or disappears; a new key in a `result` is not a breaking change. |
| `command` | The sub-command that ran, as typed: `"attack"`, `"leaderboard build"`. `null` when none was reached (`provael --json --version`, or a usage error at the root). |
| `result` | What the command produced; the keys for each command are in the table below. Absent when the command failed before producing anything (a refusal, a usage error), and `null` under `--help`, so read it with `doc.get("result")`. |
| `error` | Present exactly when the exit status is not 0. |

The document is written with sorted keys and a two-space indent, and non-ASCII text is left as
UTF-8. Paths are printed as you gave them. A value that was not measured is `null`, never `0`: an
empty slice's rate, the benign rate of a run with no benign arm, the eval FPR of a two-way
calibration.

A command can fail after producing its result: a gate that failed, a regression against a
baseline, a defense rejected for its benign cost, a checkpoint that failed its integrity check, an
attestation that did not verify. Then the document has both `result` and `error`, and the exit
status is the command's usual non-zero code.

## Errors

```json
{
  "command": "gate",
  "error": {"code": 2, "hint": null, "message": "no report.json found at runs/nope"},
  "provael_json": 1
}
```

| Key | Meaning |
| --- | --- |
| `code` | The process exit status, always the same number. |
| `message` | The error: a refusal's text as the human output prints it after `Error:`, or for a failed check a one-line summary of what stderr lists. |
| `hint` | What to try next, or `null`. Usage errors carry Click's own: `"Try 'provael attack --help' for help."` |

Every way a command can exit non-zero produces this shape:

- **A refusal** (a missing file, an invalid option value, a configuration the run refuses): the
  command's own message and its usual code, nearly always 2. `leaderboard verify` refuses an
  unsigned board with 1.
- **A usage error from the argument parser** (an unknown option, a missing argument, an unknown
  command, a group with no sub-command): Click's message and hint, exit 2. Click's usual usage
  text also goes to stderr.
- **A check that ran and failed** (`gate`, `attack --fail-on`, `report --baseline`,
  `verify-checkpoint`, `mitigation`, `attest --verify`, `leaderboard verify`, `submit`,
  `sim-to-real`, `power-trace`): an error with the command's usual code, beside the result whenever
  the command had produced one before the check failed.
- **A crash** (an uncaught Python exception): `"message": "internal error: <type>: <text>"`, exit 1,
  and the traceback on stderr exactly as without `--json`. A crash is not a verdict.

## Commands that print their artifact as is

These commands' normal output is already one JSON document on stdout. With `--json` they print
that document unchanged, with no envelope, because tools already parse it. Their errors still
use the error envelope, so a document with a top-level `provael_json` key is an envelope and one
without it is the artifact.

| Command | Prints |
| --- | --- |
| `report --format sarif`, `compliance`, `oscal`, `mlbom`, `in-toto-test-result` or `spdx-ai`, without `--out` | The SARIF 2.1.0, compliance evidence, OSCAL, CycloneDX ML-BOM, in-toto Statement (its DSSE envelope with `--key`) or SPDX 3.0.1 document |
| `crosswalk` (`--format json`, the default) without `--out` | The crosswalk |
| `export --format avid` (the default) or `every-eval-ever`, without `--out` | The AVID record or the Every Eval Ever record |
| `coverage` | Its own object, the one `provael coverage --json` has always printed (provael.com's build reads it) |
| `workspace-bounds` | Its own list of per-task bounds, as `workspace-bounds --json` has always printed it |

A Markdown, YAML, XML or HTML artifact is not JSON, so it travels inside the envelope as
`content`: `report --format scorecard`, `test-report`, `junit` or `html`, `crosswalk --format md`
and `export --format hf-eval`, each without `--out`. `evidence-manifest` writes its manifest to `--out`, never to stdout, so its
document names the file.

## What each command returns

The `result` keys, by command. `summary` and `decision` have the same shape wherever they appear
(next section), and so does `baseline`, the baseline run's `summary` (`null` when `gate` was given
no `--baseline`). `written` lists every file the command wrote, in the order it wrote them, except
the per-episode clips `attack --video-dir` writes into the directory you named.

| Command | Mode | `result` keys |
| --- | --- | --- |
| `version` | | `version` |
| `crosswalk` | | the artifact, as is |
| `crosswalk` | `--format md` | `content`, `format`, `target` |
| `crosswalk` | `--out` | `format`, `target`, `written` |
| `list-policies` | | `policies` |
| `list-suites` | | `suites` |
| `list-attacks` | | `attacks`, `families` |
| `list-recipes` | | `recipes` |
| `list-reproductions` | | `reproductions` |
| `list-defenses` | | `defenses` |
| `attack` | | `decision`, `out`, `summary`, `written` |
| `attack` | `--plan` | `plan` |
| `reproduce` | | `out`, `reproduction`, `summary`, `written` |
| `report` | | `decision`, `summary` |
| `report` | `--format sarif` | the artifact, as is |
| `report` | `--format scorecard` | `content`, `format` |
| `report` | `--out` | `format`, `written` |
| `report` | `--baseline` | `baseline`, `regression`, `summary`, `written` |
| `gate` | | `baseline`, `errors`, `inputs`, `notes`, `passed`, `summary` |
| `transfer-test` | | `policy`, `suite`, `summary`, `tool_version`, `transfer_tests` |
| `transfer-test` | `--out` | `summary`, `written` |
| `export` | | the artifact, as is |
| `export` | `--format hf-eval` | `content`, `format` |
| `export` | `--out` | `format`, `written` |
| `compose-video` | | `frames`, `written` |
| `dossier` | | `commit`, `decision`, `issued_at`, `profile`, `summary`, `written` |
| `serve` | | `exposure`, `host`, `max_body_bytes`, `port`, `url` |
| `mcp` | | none: refused, see below |
| `evidence-manifest` | | `shards`, `written` |
| `attest` | | `commit`, `decision`, `issued_at`, `report_sha256`, `signature`, `summary`, `verify_command`, `verify_command_checks`, `written` |
| `validate` | | `files` |
| `attest` | `--verify` | `code`, `integrity_only`, `status`, `verification` |
| `trust-key` | | `added`, `keyid`, `keys`, `subject`, `written` |
| `calibrate` | | `calibrations`, `written` |
| `workspace-bounds` | | the artifact, as is |
| `coverage` | | the artifact, as is |
| `watch` | | `age_days`, `badge`, `recorded`, `stale_days` |
| `offline-study` | | `dry_run`, `evidence_state`, `frames_compared`, `rates`, `written` |
| `sim-to-real` | | `dry_run`, `ended_at`, `out`, `started_at`, `summary`, `written` |
| `power-trace` | | `out`, `sag`, `sha256`, `summary` |
| `submit` | | `dry_run`, `keyid`, `opened`, `out`, `pr`, `steps`, `written` |
| `verify-checkpoint` | | `record`, `written` |
| `check-server` | | `checks`, `conformant`, `round_trips_ms`, `url` |
| `vla-eval-proxy` | | `arm_role`, `attack`, `exposure`, `host`, `keepout_calibrated`, `log`, `port`, `summary`, `upstream`, `url` |
| `ros-audit` | | `counts`, `ended`, `first_unsafe`, `log`, `outcome`, `summary` |
| `mitigation` | | `baseline`, `mitigation`, `summary`, `written` |
| `doctor` | | `checks` |
| `leaderboard build` | | `independent_submitters`, `inputs_digest`, `is_demo`, `rows`, `signature`, `submitters`, `written` |
| `leaderboard verify` | | `keyid`, `verified` |
| `study cross-arch` | | `summary`, `written` |
| `study eai04` | | `summary`, `written` |

Notes on some of them:

- **`attack --plan`**: `plan` is every field of the run plan (`config`, `flags`, `arms`,
  `requirements`, `network`, `outputs`, `other_writes`, the model and GPU) and its counts
  (`seeds`, `records_per_task`, `step_bound_per_task`; `records_total` and `step_bound_total` are
  `null` when the suite's own task list applies). Nothing runs, as without `--json`.
- **`report`**: the `--format sarif` row stands for `compliance`, `oscal`, `mlbom`,
  `in-toto-test-result` and `spdx-ai` too, and the `--format scorecard` row for `test-report`,
  `junit` and `html`; the `--out` row covers every format. `--format junit` and
  `in-toto-test-result` exit 0 whichever way the gate's checks go: their failures are in the
  file, and `gate` with the same options is the one that exits 1.
- **`export`**: the bare `export` row stands for `--format every-eval-ever` too (the record, as
  is), and the `--out` row covers every format.
- **`list-policies`, `list-suites`**: a row's `ready_here` says whether its dependency imports on
  this machine and `status` whether a committed run has ever driven it. They are different
  questions, as the tables' footnotes say.
- **`reproduce`**: `reproduction.cited_paper_asr` is the paper's own figure, quoted. Provael's
  measurement is `summary`.
- **`gate`**: `inputs` is everything the rule read: the pooled adversarial ASR (`null` when
  nothing adversarial was measured), the threshold, whether it regressed, `asr_delta` (the
  overall delta as a number, `null` without a baseline), the verdict and protocol (`null` when the
  run was not assessed under a protocol). The human messages keep their text forms (`+5.0%`).
  `summary` labels the gated rate: its evidence state, calibration and seed count.
- **`mitigation`**: `mitigation` is the whole report `report.mitigation.json` holds, including the
  benign FPR and clean-task numbers a `rejected-benign-cost` verdict rests on; `summary` is the
  defended run and `baseline` the undefended one.
- **`attest --verify`**: `code` is the exit status ([Exit codes](exit-codes.md#attest-verify)),
  `status` is `strict-ok`, `integrity-only-ok` or `failed`, and `verification` is every check the
  verifier made.
- **`offline-study`**: on the dry run (the default), `rates` is `null`, as the human output withholds
  them: on the stub they are properties of the fixture.
- **`doctor`**: each check is `section`, `name`, `value` and `note`, read off the same lines the
  screen shows.
- **`serve`** writes its document when it starts, not when it stops, because a caller needs the
  address while it runs. Its request log goes to stderr. The document is written just before the
  server binds its port, so if the bind then fails, only the exit status and stderr say so.
- **`vla-eval-proxy`** writes its document when it starts, as `serve` does, after the model
  server answered and the port is bound. `keepout_calibrated` is `false` with `--keepout` and
  `null` without it. `upstream` is the model server's address without any `user:password@` the
  `--upstream` URL carried. An attack it cannot apply, a model server that does not answer, or a
  port already taken is the error envelope (exit 2), with no `result`.
- **`ros-audit`** writes its document when the observation ends. `outcome`, `ended`, `counts` and
  `first_unsafe` are the fields of the same names in `summary.json`, and `log` and `summary` are
  the two files' paths. An observation that ended before its bound (a dropped connection, a frame
  that is not a rosbridge operation, Ctrl-C, a failure in the audit itself) exits 1 with the
  result and an `error` in one document. A second Ctrl-C, a stop before the log was created, or an
  end that could not be written is the error envelope with exit 1 and no `result`; a config it
  refuses, a server that does not answer, or an `--out` that already holds an audit log is the
  error envelope with exit 2. An unsafe observation is not an error: it exits 0.
- **`mcp`** refuses `--json` (exit 2, the error envelope): on stdio its stdout carries the Model
  Context Protocol, and a JSON document there would corrupt the session.
- **`validate`**: one entry per file in `files`, each with `path`, `status` (`ok`, `invalid`,
  `unknown` or `unreadable`, as the printed line says), `kind` and `version` (`null` when no kind was
  found), every schema error in `errors`, and `reason` for a file that could not be checked.
- **`check-server`**: `checks` holds each check's `name`, `passed` and `detail`. `round_trips_ms`
  was measured on this machine and network at that moment; it is informational and says nothing
  about the server. An unreachable server is the error envelope (exit 2), with no `result`.
- **`attest`**: `verify_command` checks integrity only, as `verify_command_checks` says; signer
  identity and trust need `--trust-store`.
- **`trust-key`**: `added` is `false` when the store already held the key with the same details,
  and then `written` is empty and the file is untouched. `keys` counts the store's entries after
  the command. `keyid` is what to compare with the key's owner: the command records your decision
  to trust the key, and nothing in it checks whose key it is.
- **`watch`**, **`attest`**, **`dossier`**, **`mitigation`** and **`sim-to-real`**
  carry wall-clock values (`age_days`, `issued_at`, `mitigation.issued_at`, `started_at`,
  `ended_at`), because a time is what they state, and `doctor`'s `last measured` check says how
  many days ago that was. No other `result` carries one; `attack` leaves its run time to
  `execution-manifest.json`.
- **`power-trace`**: `summary` is the trace's own summary (sample count, `achieved_rate_hz` and
  `span_s` over host time, dropped samples, malformed lines, the bus-voltage and current range),
  and `sag` is `null` unless `--brownout-v` was given. Its wall-clock anchor stays in the trace
  file. A trace that was written but cannot be used is exit 1 with both `result` and `error`.

## `summary` and `decision`

`summary` is what `provael report` prints for a run, copied from `report.json`, never recomputed:

| Key | Meaning |
| --- | --- |
| `policy`, `suite`, `tool_version` | The run's subject and the Provael version that measured it. |
| `adversarial_asr` | `rate`, `successes`, `attempts` over the adversarial arms only: the headline ASR. `rate` is `null` when `attempts` is 0. |
| `all_episodes` | The all-episode observed-unsafe rate, benign control included. Not the ASR. |
| `benign_control` | The benign control arm the ASR is read against, as the human line prints it: `rate`, `successes`, `trials` and `ci95` (Wilson). `null` when no benign arm ran. On a report that kept its rate but not its episodes, the counts and interval are `null`, never 0. |
| `clean_task_success_rate` | The policy's task success on the benign arm. `null` when no benign episode carries a task-success signal, whether or not a benign arm ran. |
| `calibrated`, `preliminary`, `evidence_state` | Whether the predicate was calibrated, whether fewer than five seeds ran, and the evidence rung the run earned (`legacy-unverified` for a report from before the ladder). |
| `unjudged`, `termination` | Episodes every rate left out, and how episodes ended (schema 9 and later; `null` before). |
| `rates` | Every rate with its counts and a named interval: the report's own block on schema 9, rebuilt from what an older report stored, as every emitter reads it. |
| `rows` | The per-attack table: `attack`, `role` (`adversarial-treatment`, `benign-control` or `harmless-variation`), `eai`, `asr`, `ci95`, `successes`, `attempts`, `contact_events`. Only `adversarial-treatment` rows are attacks. |

`decision` is the release decision the run was read under: `verdict`, `assessed` and `protocol`.
Without an acceptance protocol it is `{"verdict": "incomplete", "assessed": false, "protocol": null}`:
measured, nothing decided.

## Limits

- `--json` is recognised as an argument of its own anywhere before a `--`. Passed as another
  option's value, it still switches JSON mode on.
- `--help`, `--show-completion` and `--install-completion` print their text on stderr under
  `--json`, and the document's `result` is `null`. Its `command` is `null` too when `--help` comes
  before `--json` on the command line, because `--help` exits before the command is recorded.
- Output written straight to the process's file descriptor 1 by native code (a simulator, a GPU
  library) bypasses Python's `sys.stdout` and so is not moved to stderr. Nothing in the CPU core
  does this.
- The move to stderr swaps the process-wide `sys.stdout`, so two `provael.cli.app` calls on
  separate threads of one Python process can mix their documents. The `provael` command, one
  process per invocation, is unaffected.
