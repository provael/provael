---
description: "What each provael exit status means, command by command, for CI scripts and coding agents."
---

# Exit codes

!!! note "New in 0.49.0"
    `provael gate`, `provael attack --fail-on` and `provael attack --plan` are new in 0.49.0;
    0.48.0 and earlier have none of them.

A CI job or a coding agent decides what to do next from the exit status, so these codes are part
of Provael's interface. They are listed here as they are today. Two of them mean more than one
thing; the tables say which command uses which code for what. They will not be renumbered in a
minor release.

## The general codes

| Code | Meaning |
| --- | --- |
| 0 | The command finished and found nothing to fail on. |
| 1 | A check ran and failed. Also: an uncaught error. A Python traceback on stderr means Provael crashed, not that it reached a verdict. |
| 2 | Bad input or usage: a missing file, an invalid option, a refused configuration, an unreadable bundle. Also the failed check of four commands, listed below. |

## By command

| Command | Exits non-zero when | Code |
| --- | --- | --- |
| `provael gate` | Nothing adversarial was measured, the pooled adversarial ASR is above `--threshold`, the run regressed against `--baseline`, or the release decision is `fail` (with `--release-mode`, also `incomplete` or no protocol) | 1 |
| `provael attack --fail-on fail` | The release decision is `fail`, after every output is written | 1 |
| `provael attack --fail-on incomplete` | The decision is `fail` or `incomplete`, or no protocol was named | 1 |
| `provael attack` (default, `--fail-on never`) | Never on the decision: 0 whenever the run completes, even when `report.decision.json` says `fail` | 0 |
| `provael attack --plan` | Never after printing the plan; a configuration the run refuses from its flags alone exits 2, as the run does | 0 |
| `provael report --baseline` | The candidate regressed, overall or (with `--protocol`) on a critical attack's own slice: the delta beyond the tolerance and the two 95% Wilson intervals disjoint | 1 |
| `provael report --threshold` | Never: the threshold is printed, not enforced. Use `provael gate` | 0 |
| `provael report --format junit` | Never on the gate's checks: a check that fails is a `<failure>` in the file, for the CI system's test view. `provael gate` with the same options exits 1 on exactly those | 0 |
| `provael report --format in-toto-test-result` | Never on the gate's checks: a gate that fails is `"result": "FAILED"` in the Statement. `provael gate` with the same options exits 1 on exactly those runs | 0 |
| `provael leaderboard verify` | The board is unsigned, or its signature is invalid | 1 |
| `provael submit` | A step after signing failed (the submission is kept; finish the remaining steps by hand) | 1 |
| `provael submit` | The report does not validate | 2 |
| `provael sim-to-real --dry-run` | The dry run produced a malformed artifact set | 1 |
| `provael power-trace` | The trace was written and cannot be used: no sample arrived, the device reported other calibration constants than the host's, or it reported none | 1 |
| `provael ros-audit` | The observation ended before its bound: the connection dropped or stopped answering pings, a frame was not a rosbridge operation, it was stopped, or the audit itself failed. The log and `summary.json` are written and say so. Also 1: a second Ctrl-C aborted it (the message says which files it left), a stop came before the log was created (no file), or the end line or summary could not be written. An unsafe observation exits 0 | 1 |
| `provael offline-study` | The artifact failed its own shape check | 2 |
| `provael verify-checkpoint` | The checkpoint failed its integrity check | 2 |
| `provael mitigation` | The defense was rejected for its benign cost | 2 |
| `provael attest --verify` | Verification failed; the code says how (next table). A file that is not a readable bundle at all exits 2 | 3 to 10 |

## `attest --verify`

Each failure has its own code, so a script can tell a tampered payload from an untrusted key.

| Code | Meaning |
| --- | --- |
| 3 | Digest mismatch: the payload does not match its digest |
| 4 | Unsigned: there is no signature to verify |
| 5 | Signature invalid |
| 6 | Untrusted signer: the signature checks out, but not against a key you trust |
| 7 | Key id mismatch: the signature names another key |
| 8 | Key revoked, or outside its validity window |
| 9 | Subject mismatch: the bundle binds another report |
| 10 | Malformed bundle |

`--integrity-only` grades the digest layer alone: it exits 0 when the payload is intact, without
establishing who signed it.

## Gating in CI

To fail a job on a result, use `provael gate` (any CI system) or the GitHub Action. See
[Gate a release in CI](ci.md).

## With `--json`

`--json` (from 0.49.0) changes what a command prints, never its exit code.
When the code is not 0, the JSON document carries an `error` object whose `code` is the exit code,
including for Click's usage errors (2) and an uncaught exception (1, with the traceback still on
stderr). See [JSON output](json-output.md).
