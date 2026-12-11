---
description: "Using Provael when your policy is written in Go, Rust, C++ or anything other than Python: the container image, the policy server protocol, an exported ONNX graph, the JSON outputs and their schemas, and what is not provided."
---

# Provael from any stack

Provael is a Python CLI, and its built-in policies are Python adapters. If your policy is written
in Go, Rust, C++ or anything else, or lives in a Python environment Provael cannot share, this is
what you can use today and what you cannot.

## 1. Run Provael from the container image

The image needs no local Python:

```bash
docker run --rm ghcr.io/provael/provael:latest doctor
docker run --rm -v "$PWD/runs:/home/provael/runs" ghcr.io/provael/provael:latest attack --recipe quick
```

It is the CPU core: the `provael` CLI as its entrypoint, an unprivileged user, amd64 and arm64,
pushed to GHCR by the release workflow as its last job, once the release is published, so a tag
that workflow refuses gets no image. (That ordering starts with 0.49.0; images up
to and including 0.48.0 were built on the tag push itself.) It has no GPU stack and no real
simulator, so the suites it can run are the CPU fixtures (`stub`, `reach`, `humanoid`). A LIBERO
run needs `provael[lerobot]` on Linux, outside this image, or the GPU image below.

From 0.49.0 the image also installs the `[remote]` extra (two small CPU packages, msgpack and
websockets), so it can reach your policy server (section 2), which images up to and including
0.48.0 cannot:

```bash
# Linux: share the host's network so 127.0.0.1 is your server
docker run --rm --network host ghcr.io/provael/provael:latest check-server --url ws://127.0.0.1:8000
# Docker Desktop (macOS, Windows): the host is host.docker.internal
docker run --rm ghcr.io/provael/provael:latest check-server --url ws://host.docker.internal:8000
```

### The GPU image

`Dockerfile.gpu` builds a second image: the CPU image's install plus the `[lerobot]` extra (SmolVLA
and the LIBERO simulator), on NVIDIA's CUDA 12.8 runtime base (Ubuntu 24.04), for `linux/amd64`
only. The release workflow publishes it beside the CPU image as `ghcr.io/provael/provael:X.Y.Z-gpu`
and `latest-gpu`, signed and attested by digest the same way ([Verify a release](verify-release.md)).
The first `-gpu` tag is 0.49.0's; no earlier release has one.

**It has not been run on a GPU by this project.** The release workflow builds it on a runner with
no GPU, and every committed real-model result under `results/` came from the Modal image defined in
[`examples/gpu-ci/modal_libero_suite.py`](https://github.com/provael/provael/blob/main/examples/gpu-ci/modal_libero_suite.py),
not from this one. Its system packages mirror that image's, translated to Ubuntu's names. Run
`doctor` on your GPU host before anything else:

```bash
docker run --rm --gpus all -v provael-cache:/home/provael/.cache \
  -v "$PWD/runs:/home/provael/runs" ghcr.io/provael/provael:X.Y.Z-gpu doctor
```

It needs the NVIDIA Container Toolkit on the host. The image asks the toolkit for the `graphics`
driver capability as well as `compute` and `utility`, so MuJoCo can render offscreen through EGL
(`MUJOCO_GL=egl` is set). The SmolVLA checkpoint and LIBERO's asset bundle download into
`/home/provael/.cache` on first use; the named volume keeps them between runs.

## 2. Serve your policy over the policy server protocol

The [policy server protocol](policy-server-protocol.md) is the language-neutral way in. You run a
WebSocket server next to your policy. It sends a metadata frame declaring its camera and state
inputs and its action chunk, then answers each observation request (frames, state, instruction)
with an action chunk. Everything is msgpack, and arrays use openpi's msgpack-numpy map, so the
server needs a msgpack library and a WebSocket library and nothing from Provael.

If your checkpoint is already served by LeRobot 0.7's own `lerobot-policy-server`, there is
nothing to write: `--policy lerobot-server` speaks LeRobot's remote-inference protocol over Zenoh
(on main, not yet in a release, and declared scaffolding, never run against a real policy;
[LeRobot's policy server](lerobot-policy-server.md)).

The detail most likely to trip a port: the four keys of an array map (`__ndarray__`, `data`,
`dtype`, `shape`) are msgpack **bin** values, not str. In most msgpack libraries that means
writing the key as a byte string. Every other key is str.

Then, from Provael's side:

```bash
provael check-server --url ws://127.0.0.1:8000        # exit 0 conformant, 1 not, 2 unreachable
PROVAEL_REMOTE_URL=ws://127.0.0.1:8000 provael attack --policy remote --suite stub \
    --attacks instruction --out runs/remote
```

[`examples/remote-policy/stub_server.py`](https://github.com/provael/provael/blob/main/examples/remote-policy/stub_server.py)
is a complete server in one Python file, written to be read as a reference for a port. `remote`
and `check-server` need `provael[remote]` (0.49.0 or later; `pip install 'provael[remote]'`), or
the container image above.

The same server is ported to Go and to Rust, in
[`examples/remote-policy/go/`](https://github.com/provael/provael/tree/main/examples/remote-policy/go)
and [`examples/remote-policy/rust/`](https://github.com/provael/provael/tree/main/examples/remote-policy/rust).
Each is one source file with two direct dependencies, a WebSocket library and a msgpack library,
pinned by its lockfile. CI sends each port and the Python server the same requests and checks that
the answers match. Start from the one in your language and replace its `act` function with your
policy:

```bash
cd examples/remote-policy/go && go run . --port 8000                          # Go 1.26 or later
cd examples/remote-policy/rust && cargo run --locked --release -- --port 8000  # Rust 1.88 or later
```

There is no C++ server, and [the protocol page](policy-server-protocol.md#no-c-server) says why and
what a C++ policy can do instead.

`--policy remote` is **declared scaffolding**. It is tested against that stub server, and no
server serving a real policy has been run through it, so no Provael result comes from it. Because
`[remote]` and `[lerobot]` install together, `--policy remote --suite libero` can be set up in one
environment; it has not been run. On LIBERO the client feeds a server the suite's main frame and
a 3-value state (the end-effector position) by default, and, through `--rename-map` entries,
the wrist camera, the 8-value state openpi's LIBERO example sends, and both frames turned 180
degrees as that example turns them (the turning is in 0.50.0)
([on LIBERO](policy-server-protocol.md#provaels-client-policy-remote)). Those entries are tested
on a LIBERO-shaped observation built without the simulator, not on LIBERO itself.

## 3. Run the exported ONNX graph

If the policy you ship is an ONNX file, whatever framework trained it, Provael can run that file
itself, on the CPU through ONNX Runtime, with no server: `--policy onnx --model policy.onnx`, and a
small sidecar JSON beside it mapping observations onto the graph's inputs. Frames and state vectors
are supported; a tokenizer is not, so an instruction can only be a fixed tensor and instruction
attacks cannot reach the graph. It needs `provael[onnx]` (0.49.0 or later) and is
**declared scaffolding**, run only on tiny test graphs.
[Red-teaming a deployed artifact](deployed-artifact.md) has the sidecar format and what is refused.

## 4. Read the JSON outputs

Every run writes plain files any language can read, and the ones a downstream tool parses have
published, versioned JSON Schemas under
[`schemas/`](https://github.com/provael/provael/tree/main/schemas) or follow a third-party format.
[Evidence schemas](schemas.md) lists every Provael file with a schema, and the files without one;
the schemas beyond `report` and `leaderboard` are new in 0.49.0. The ones most
consumers start with:

| file | what it is | schema |
| --- | --- | --- |
| `report.json` | the run: every episode, every arm's rate and its interval | `report.vN.schema.json` |
| `leaderboard.json` | rows aggregated across reports | `leaderboard.vN.schema.json` |
| `report.sarif` (`--format sarif`) | SARIF 2.1.0, for GitHub code scanning and other SARIF readers | SARIF's own |
| `report.oscal.json` (`--format oscal`) | OSCAL assessment results | OSCAL's own |
| `report.mlbom.json` (`--format mlbom`) | CycloneDX ML-BOM | CycloneDX's own |
| `execution-manifest.json` | what ran, where, and the digest that binds it to `report.json` | `execution-manifest.vN.schema.json` (v4; the schema file is new in 0.49.0) |

A consumer pins one `report.vN` schema and refuses a report whose `schema_version` is higher.
[`watch/`](https://github.com/provael/provael/tree/main/watch) holds the generated JSON other
tools derive counts and freshness from (`registry.json`, `freshness.json` and the rest), so a
consumer reads them instead of restating the numbers. The CI surfaces (the GitHub Action and the
pre-commit hook) run the same CLI, whatever language the repository they run in is written in.

## What is not provided

- **No SDK or client library in Go, Rust, C++ or any language but Python.** The protocol and the
  schemas are the interface. The Go and Rust servers in section 2 are examples to copy, and
  neither is published as a package. Shipping a library in another language is a maintainer
  decision that has not been made, and there is no C++ server at all
  ([why](policy-server-protocol.md#no-c-server)).
- **No measured result through `remote`.** It is scaffolding until a run against a real policy is
  committed under `results/`.
- **No authentication, no seed and no episode boundary in protocol version 1.** Each remote episode
  is one draw, recorded as `policy_seed: null`.
- **No measured result through `onnx`**, which is scaffolding for the same reason, and no ONNX
  Runtime in the container image.
- **No measured result through `lerobot-server`** either, and no Zenoh binding in the container
  image.
- **No client for a ZeroMQ inference server**, of the kind vla.cpp-style C++ runtimes expose. A
  policy served from another process speaks the policy server protocol (section 2), or is exported
  and run as an ONNX graph (section 3).
- **No GPU stack or real simulator in the CPU container image.** The GPU image carries both and
  has not been run on a GPU by this project.
