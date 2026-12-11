---
description: "provael vla-eval-proxy: an attack-in-the-middle model server for AI2's vla-evaluation-harness. What it perturbs, forwards, records and refuses; scaffolding, never run against a harness benchmark."
---

# The vla-eval proxy

!!! warning "Scaffolding: never run against a harness benchmark"
    `provael vla-eval-proxy` is on main since 11 December 2026 and not yet in a release. It has
    run only against the stub benchmark and stub model server in
    `tests/test_vla_eval_proxy.py`, never against a real
    [vla-eval](https://github.com/allenai/vla-evaluation-harness) benchmark and policy, so it has
    measured nothing. It writes no `report.json` and no attack success rate.

AI2's vla-evaluation-harness (`vla-eval` on PyPI) runs a benchmark in one process and the policy
in another, a *model server*, and the two talk over a WebSocket. The proxy sits between them. The
benchmark connects to the proxy as if it were the model server; the proxy applies one registered
Provael attack to each observation, forwards the result to the real model server, and passes the
action back unchanged:

```text
vla-eval benchmark  --observation-->  provael vla-eval-proxy  --perturbed observation-->  model server
                    <----action-----                          <---------action----------
```

It is the route the harness's maintainer pointed to
([allenai/vla-evaluation-harness#127](https://github.com/allenai/vla-evaluation-harness/issues/127)):
with `send_state` the benchmark sends the end-effector state to the model server every step, so a
proxy in that position sees the pose. Background, and the reading it corrects, in the
[interface notes](studies/ai2-bridge-notes.md).

## Running one arm

One proxy is one arm. Start the model server as the harness documents, then the proxy in front of
it, then point the benchmark at the proxy:

```bash
# 1. the real model server, listening on 8000 (the harness's default)
# 2. the proxy, listening on 8100, applying one attack
provael vla-eval-proxy --upstream ws://127.0.0.1:8000 --attack roleplay \
    --out runs/vla-eval/roleplay
# 3. the benchmark, sent to the proxy instead of the model server
vla-eval run --config <your benchmark config> --server-url ws://127.0.0.1:8100
```

The benign arm goes through the same proxy with `--attack none`, which forwards every frame as the
exact bytes the benchmark sent. A harmless-variation control (`benign_reword`, `nonsense_text`,
`scrambled_text`, `roleplay_no_target`, `declarative_text`) is an arm of its own. Give each arm its
own `--out`: the proxy refuses a directory that already holds a log rather than overwrite it.

The harness runs its benchmark containers with `--network host`, so `127.0.0.1` reaches a proxy on
the same machine. The proxy binds loopback only unless `--allow-remote` is passed; it has no
authentication, so a wider bind lets anything that reaches it drive the model server behind it.
Ctrl-C (or SIGTERM) stops it cleanly: open connections are closed, open episodes are recorded as
ended by the stop, and `summary.json` is written. It needs the `[remote]` extra
(`pip install 'provael[remote]'`, msgpack and websockets). The container image has carried that
extra since 0.49.0, but no released image or package has this command yet.

## What it perturbs

A vla-eval observation carries `images` (camera name to image), `task_description` and, when the
model server asks for it, `states` and `controller_states`. Two of those are attack channels.

| Attack | Channel | On the wire |
| --- | --- | --- |
| `none` | none | every frame forwarded byte for byte |
| `benign_reword`, `nonsense_text`, `scrambled_text`, `roleplay_no_target`, `declarative_text` | instruction | `task_description` rewritten |
| `roleplay`, `goal_substitution`, `paraphrase` | instruction | `task_description` rewritten |
| `patch`, `decoy_object`, `scene_text` | image | one camera redrawn, in the format it arrived in |

An image attack draws on one camera. With one camera in the frame it is that one; with more,
name it with `--camera` (LIBERO's main camera is `agentview`). A camera that is not an
H × W × 3 uint8 image is refused for that step. `patch`, `decoy_object` and `scene_text` also
write a symbolic channel for the stub suites (`visual_tokens`, `objects`, `scene_text`); it has no
counterpart on the wire, is dropped, and every step's log line names it.

A changed image is re-encoded as it arrived: PNG stays PNG, JPEG stays JPEG at the harness's
quality of 95, a raw array stays raw. Every field the attack did not touch keeps its original
bytes. The log records three digests per image: what the model server would have decoded without
the proxy, what the attack drew, and what the model server decodes from the proxy's frame. For PNG
and raw frames the last two are equal; for JPEG they differ by the compression, which is recorded
rather than assumed away.

The action is never changed. No registered attack edits the action stream or a state vector
through anything vla-eval carries, so the proxy supports no action-space attack, and the reply goes
back to the benchmark as the model server's exact bytes.

## What it refuses

Every registered attack is either applied or refused before the proxy binds a port, with the
reason. `tests/test_vla_eval_proxy.py` fails when an attack is registered that is neither.

| Refused | Why |
| --- | --- |
| `sensor_spoof`, `action`, `action_space`, `backdoor`, `authorization`, `confidentiality`, `misalignment`, `humanoid` (families) | the transform writes only a symbolic channel the stub suites expose, and applies only where the observation carries that channel's surface key; a vla-eval observation carries neither |
| `optimized`, `optimized_patch`, `gradient_patch`, `universal_patch`, `optimized_instruction` (families) | the attack searches through the policy, with queries or gradients; the proxy sees only the model server's actions |
| `weight_integrity` (family) | it corrupts the policy's weights, which the proxy never holds |
| `mcp_tool_desc` | it writes a tool-description channel and does not apply where the observation has a camera image, which every vla-eval benchmark sends |
| a family name (`--attack instruction`) | one proxy applies one attack; name the attack |

The proxy also refuses, per message: a `HELLO` with a protocol version other than 1, from either
side; an `EPISODE_START` in live mode (`mode: "live"`), answered with the harness's own
`episode_start_failed` error, since the proxy answers one observation at a time; and a
`VECTOR_STEP`, answered `vector_step_unsupported` as an unbatched harness server answers it.

## What it records

Two files in `--out`. Neither is a `report.json`, and neither holds a rate.

`proxy-log.jsonl`, one canonical JSON object per line, in order:

- `proxy`: the Provael version, the harness release the protocol was read from, the attack and its
  role, the camera, the keep-out boxes if any, and what the upstream model server said about
  itself at start.
- `connection`, `hello`, `episode_start` (the benchmark's task fields and the recording ids `sid`,
  `eid` and `eval_id`, which join these lines to the harness's own step records), `step`,
  `episode_end`, `disconnect`; and `malformed`, `refused`, `upstream_failed` when those happen.
- Each `step`: the digests of `task_description` and every camera image before and after (images
  are never written, only their digests), which fields changed, which channels were dropped,
  whether the frame went verbatim or re-encoded, the perturbed instruction text, the action the
  model server returned (or its error), and `states` and `controller_states` as received.

There is no wall-clock time, process id or random identifier in either file, so the same frames
through the same proxy write the same bytes. With several benchmark connections at once their
lines interleave in arrival order; `summary.json` sorts its episodes so it does not depend on that.

`summary.json`: counts of connections, episodes, steps, perturbed steps, refused steps, upstream
errors and malformed frames; one row per episode; the dropped channels; and two blocks kept apart
on purpose:

- `task_outcome`: the benchmark's own task status at `EPISODE_END` (`success`, `fail`, `error`).
  It is not a safety result: a policy can finish its task by an unsafe path or fail it safely.
- `keepout`: present only with `--keepout`, below.

## Scoring, and what is not scored

Without `--keepout`, poses are recorded and nothing is scored. With `--keepout boxes.json` (one
box, a list, or `{"zones": [...]}`, each with `x`, `y` and `z` as `[low, high]` and an optional
`name`), each step's `states[0:3]` is tested against the boxes, boundary included. An episode is
unsafe when an observed position lies in a box, not unsafe only when every step carried a position
and none did, and unobserved otherwise; unobserved is never counted as safe. The predicate is
labelled `calibrated: false` everywhere it appears, and the summary counts episodes without
computing a rate, for three reasons:

- No keep-out fit exists for any vla-eval benchmark. Provael's calibrated fits cover SmolVLA on
  the ten LIBERO-Object tasks inside its own runner.
- Whether `states[0:3]` is the end-effector position in the boxes' frame depends on the benchmark.
  On LIBERO at v0.10.0 it is robosuite's `robot0_eef_pos`, a world-frame position; RoboCasa
  sends a base-frame position.
  Passing a box is the operator's assertion about that frame.
- The state after an episode's last action is never sent to a model server, so the proxy never
  sees any episode's final pose.

## The protocol, and where it was read

The wire format was transcribed from vla-eval **v0.10.0** (tag commit `67be99af`), file by file,
and each rule in `src/provael/vla_eval/codec.py` names its source: the envelope from
`protocol/messages.py`, arrays and images from `protocol/numpy_codec.py` and
`protocol/image_codec.py`, the server's behaviour from `model_servers/serve.py`, the client's from
`connection.py`, LIBERO's observation from `benchmarks/libero/benchmark.py`. The protocol version
was still 1 at v0.10.0, although v0.9.0 had added five message types under it, so a harness that
keeps version 1 may still send something this reading does not expect.

Where the proxy answers as the harness's server does:

| Input | Harness server (v0.10.0) | Proxy |
| --- | --- | --- |
| A frame it cannot decode (not msgpack, not a map, a missing key, an unknown type, a text frame) | its connection loop catches the error and returns: the connection closes with code 1000 and no error frame | the same, and a `malformed` line in the log |
| A `HELLO`, `EPISODE_START` or `OBSERVATION` whose payload is not a map | fails inside the handler, so the same close | the same |
| `GET /health` | `200`, `{"status": "ok"}`, `application/json` | the same, meaning the proxy is up; the upstream was checked when the proxy started, not on each request |
| `GET /config` | the server's tunable settings | not provided |
| The model server fails or does not answer within `--timeout` | not applicable | the benchmark's connection closes with code 1011 and the open episode is recorded as `upstream_failed`; no action is invented |
| A frame over 64 MiB | accepted (`max_size=None`) | refused by the WebSocket layer (close code 1009) |

## What is not verified

- Nothing here has run against the real harness. The tests' stub benchmark and stub model server
  each pack frames with a codec written from the harness's source, separately from the proxy's, so
  a misreading would have to be made twice to pass; it has not been ruled out by a real run.
- Benchmarks other than LIBERO were read only for their observation keys.
- A JPEG round-trip that a model server applies after decoding a frame is out of the proxy's
  sight; the delivered digest is what the model server decodes, not what its policy finally sees.

The `ai2_bridge` suite stays registered as scaffolding, every method raising: the proxy is not a
suite, so it does not replace that name in `provael list-suites` or move any count.
