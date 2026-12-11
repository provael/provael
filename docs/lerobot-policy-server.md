---
description: "Red-team a checkpoint served by LeRobot 0.7's own lerobot-policy-server: --policy lerobot-server is a Zenoh client for LeRobot's remote-inference protocol. How to start the server, how to point Provael at it, what is mapped, what is refused, and what is not built."
---

# LeRobot's policy server (`--policy lerobot-server`)

LeRobot 0.7 can serve a checkpoint from its own process, on its own GPU, with
`lerobot-policy-server`, and drive a robot from it with `lerobot-rollout --inference.type=remote`.
`--policy lerobot-server` takes the robot's place: Provael discovers the deployment over Zenoh,
opens its session, sends each observation the server declares, and executes the action chunk the
server sends back. The policy runs where the operator serves it; Provael runs on the CPU and needs
neither LeRobot nor torch.

!!! warning "Status: scaffolding, on main and not yet in a release"
    `lerobot-server` is **registered scaffolding**. It is implemented and tested end to end against
    a fake server written to LeRobot's wire format (`tests/test_lerobot_server.py`), both in memory
    and behind a real Zenoh session on loopback, and **it has never been run against a
    `lerobot-policy-server` serving a real policy**, so no Provael result comes from it. `provael
    list-policies` says so. It needs the `[lerobot-server]` extra, which is on main and not yet in
    a release (`uv sync --extra lerobot-server` from a checkout).

## What it was written from

The protocol is LeRobot's, and nothing on this page or in the client was taken from a description
of it: the client is a transcription of LeRobot's own source at tag **v0.7.1** (commit
`059f344f98de95cbe221819b7d62683f9a4a43c6`), read and never imported or run. The files read:

| LeRobot file (at v0.7.1) | what the client takes from it |
| --- | --- |
| `src/lerobot/remote_inference/protocol.py` | the key layout under `lerobot/inference/v1`, the message types, error codes and limits |
| `src/lerobot/transport/protocol/envelope.py`, `codec.py` | the MessagePack envelope, the typed tensor and RGB records, the codec's bounds |
| `src/lerobot/remote_inference/server.py` | admission, the single exclusive session, controls and generations, the observation checks |
| `src/lerobot/remote_inference/client.py`, `transport/protocol/client.py` | the call sequence: describe, open, presence, `reset` at generation 0, observations |
| `src/lerobot/transport/zenoh.py` | the Zenoh session settings and the calls the client makes |
| `src/lerobot/inference/contracts.py`, `utils/feature_spec.py`, `remote_inference/chunk_contract.py` | the feature schema and the action chunk's shape |
| `src/lerobot/inference/factory.py` (`RemoteInferenceConfig`) | the defaults: endpoint `tcp/127.0.0.1:7447`, peer mode, 10 s handshake, 5 s per chunk |
| `src/lerobot/scripts/lerobot_policy_server.py`, `examples/remote_inference/server.yaml`, `docs/source/remote_inference.mdx` | how the server is started and configured |
| `pyproject.toml` (the `remote` extra) | the `eclipse-zenoh` and `msgpack` ranges `[lerobot-server]` uses |

Provael's own `lerobot` pin plays no part: this client imports nothing from LeRobot, and the
server can run any LeRobot version that speaks protocol `v1` of this layout. 0.7.1's source was
read, and compared with 0.7.0's (`git diff v0.7.0 v0.7.1`, commit
`410c095eacc0011d998a73383eb94abed2715af0`): the envelope, codec and reply handling under
`transport/protocol/`, `remote_inference/server.py`, `inference/factory.py`, `chunk_contract.py`
and `feature_spec.py` are identical in both; the client, protocol, codec and contracts modules
differ only in their imports, `transport/zenoh.py` only in a type annotation, and the `remote`
extra's `eclipse-zenoh` and `msgpack` ranges not at all. The other change in the files read is a
server-side `model.trust_remote_code` option. 0.7.0 and 0.7.1 are the only 0.7 tags, and they
speak the same wire format.

## Start the server

On the machine with the GPU, with LeRobot 0.7 and its `remote` extra installed (`pip install
'lerobot[remote]'`, plus whatever the policy itself needs), copy LeRobot's
`examples/remote_inference/server.yaml`, point `model.repo_or_path` at the checkpoint, and set the
deployment name, the camera and state features and the `semantics` profile to the ones the
checkpoint was trained on. Then, as LeRobot's documentation starts it:

```bash
lerobot-policy-server --config_path=server.yaml
```

The server listens on the endpoints under `zenoh.listen_endpoints` (`tcp/127.0.0.1:7447` in the
example). To reach it from another machine, listen on an address that machine can reach, and put
TLS and access control in a Zenoh config file (LeRobot's
[remote inference guide](https://github.com/huggingface/lerobot/blob/v0.7.1/docs/source/remote_inference.mdx)
covers both).

## Point Provael at it

```bash
pip install 'provael[lerobot-server]'   # on main, not yet in a release: uv sync --extra lerobot-server
export PROVAEL_LEROBOT_DEPLOYMENT=manipulation
export PROVAEL_LEROBOT_SEMANTICS=so101-degrees-gripper-percent-v1
provael attack --policy lerobot-server --suite <suite> --attacks visual --out runs/lerobot-server
```

| variable | meaning | default |
| --- | --- | --- |
| `PROVAEL_LEROBOT_ENDPOINT` | the server's Zenoh endpoint (LeRobot's `--inference.endpoint`) | `tcp/127.0.0.1:7447` |
| `PROVAEL_LEROBOT_DEPLOYMENT` | the `deployment` the server was started with | required |
| `PROVAEL_LEROBOT_SEMANTICS` | the robot and action units you assert the suite's actions are in; must equal the server's `semantics` | required |
| `PROVAEL_LEROBOT_INSTANCE` | picks one server boot when several serve the deployment | none |
| `PROVAEL_LEROBOT_ARTIFACT` | pins the served artifact; the server refuses a session to any other | none |
| `PROVAEL_LEROBOT_TIMEOUT` | seconds to wait for each action chunk | `5` |
| `PROVAEL_LEROBOT_ZENOH_MODE` | `peer` (straight to the server) or `client` (through a router) | `peer` |
| `PROVAEL_LEROBOT_ZENOH_CONFIG` | a Zenoh JSON5 config file, for TLS and access control | none |

`attack --plan` prints the endpoint and says the model runs on the server, and loads nothing.

## What is mapped

- **Features.** Every feature the server declares is sent, in the declared order, and nothing
  else. Each is fed the way `--policy remote` feeds a declared input: the observation key a
  `--rename-map` entry maps onto it, else the observation key of the same name, else by position
  (the first camera takes `image`, `rgb` or `pixels`, the second `wrist_image`, the first vector
  `state`, `proprio` or `ee_pos`).
- **Frames** travel raw, never JPEG, so an image attack reaches the server pixel for pixel. A frame
  must already be the declared size and `uint8`: like LeRobot's own client, this one neither
  resizes nor converts.
- **Vectors** are sent in the declared dtype and must have the declared length.
- **The instruction** is the observation's `task`. Each time an attack changes it mid-episode the
  `task_version` moves on, as LeRobot's client numbers task changes.
- **Actions.** The session runs in `chunk` mode. Its `open` names no `chunk_settings`, so the
  server merges by `append`, its default for a client that names none. LeRobot's own client asks
  for `aligned` in chunk mode (its `chunk_merge` defaults to `auto`, which means `aligned` there),
  which this client does not build. The server returns its execution slice, `execution_steps`
  rows of the action; the client executes the rows in order, one per step, and asks again when
  they are spent. It does not refill ahead of time, so
  an observation or instruction an attack changes mid-slice reaches the policy at the next request,
  as it would on the robot. Each slice goes to `--record-chunks` as the server returned it.
- **Episodes.** `reset` sends LeRobot's `reset` control at the next generation, so no policy state
  crosses an episode; the session is released with a `close` control at the end of the run.

## What is refused

The run stops at load, or at the first step, with a message and no report, when:

- the server offers no `chunk` mode (RTC alone is not built), or its action is not one `float32`
  vector, or not as wide as the suite's action;
- a camera is not an `(H, W, 3)` `uint8` frame, or another feature is not a 1-D `float32` or
  `float64` vector;
- `PROVAEL_LEROBOT_SEMANTICS` is not the server's `semantics`, or either required variable is unset;
- the suite states a control rate the server does not act at (a suite that states none is run at
  the server's);
- a frame or vector is not the declared shape, or an instruction is longer than the server's
  `language.max_input_chars`;
- no instance answers, an instance is not ready (its failure text is printed), several answer and
  none is picked, or the pinned artifact is not the one served;
- the server refuses the session, for instance because another client holds it: LeRobot admits one
  client per deployment, and keeps a vanished client's session for its `idle_timeout_s` (10 s by
  default) before admitting another;
- the server instance withdraws its presence token, as it does when its process ends;
- a reply is malformed, breaks one of the codec limits under [Security](#security), carries another
  request's identity, or does not arrive in time. Nothing is retried.

## What the report records

The same as for `--policy remote`, for the same reason: the adapter cannot see what the server
runs.

- `deployed_policy` is `null`. The server's artifact identity is its own word; pinning it with
  `PROVAEL_LEROBOT_ARTIFACT` makes the server refuse any other, but the value is not recorded as
  verified.
- `policy_seed` is `null` on every episode: the protocol carries no seed, so each episode is one
  draw, and a leaderboard submission of them is refused.
- `stochastic` is `true`.
- No session, instance or request identifier reaches `report.json`, so two runs against a server
  that answers alike write the same bytes; the tests check this against the in-memory server.

## Security

The client decodes MessagePack and nothing else: no pickle and no extension types. It holds every
message, sent or received, to LeRobot's codec limits (`CodecLimits` at v0.7.1): 32 MiB per
message, 64 MiB of decoded tensors and frames per message, 32 MiB per tensor, 4096 × 4096 pixels
per frame, rank 8 and 16384 per tensor dimension, 16 KiB per string, 4096 items per array or map,
32768 nodes and 16 levels of nesting. Nodes are counted, and nesting checked, as MessagePack
parses, so an oversized message is refused before its tree is built, the reply to another request
included; LeRobot checks nesting only after parsing, so on that one point this client refuses
earlier, never differently. A tensor's or frame's declared size is checked before any storage is
allocated for it. A query gathers at most 16 replies and 32 MiB of them, each reply's size read
before its bytes are copied, and more fails the query rather than being dropped. A reply that
carries another request's identity is refused. The client sends the server the declared features
of each step, the instruction and nothing else, and it opens no listening socket. The Zenoh
connection itself is as secure as its configuration: without a config file it is plain TCP,
unauthenticated, which is LeRobot's default too. Point `PROVAEL_LEROBOT_ZENOH_CONFIG` at a config
with TLS and access control before the server is reachable from anything but loopback.

## What is not built

- **No measured result.** It is scaffolding until a run against a real policy is committed under
  `results/`.
- **No RTC mode, no JPEG frames, no language requests** (`language_request`), and no asynchronous
  refill or blending of overlapping chunks.
- **No reconnection.** A lost server ends the run. The client watches the server instance's
  presence token, as LeRobot's client does: once the server withdraws it, the next step stops the
  run and no `close` is sent. While a step waits for its chunk, only the chunk deadline ends the
  wait, as in LeRobot's client.
- **No `aligned` merge.** The session runs the server's `append` merge, not the `aligned` one
  LeRobot's own client asks for; the client sends the action cursor `aligned` reads, as LeRobot's
  does, and the server ignores it in an `append` session.
- **No seed**, as above.
- **Not in the container image.** The `[lerobot-server]` extra is not installed there.
