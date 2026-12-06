---
description: "Red-team the policy you ship: --policy onnx runs a policy exported to ONNX on the CPU through ONNX Runtime, with a sidecar file that maps observations onto the graph's inputs. What it supports, what it refuses, and what is not built."
---

# Red-teaming a deployed artifact (ONNX)

A team rarely deploys its training checkpoint. It exports one: a traced graph with the
preprocessing fixed at export time, sometimes quantised, run by a different runtime. The export
can behave differently from the checkpoint it came from, so a result measured on the checkpoint
says less about the shipped policy than it appears to. `--policy onnx` runs the exported file.

!!! warning "Status: scaffolding, on main and not yet in a release"
    `onnx` is **registered scaffolding**. It is implemented and tested end to end on tiny graphs
    built for the `stub` suite (`tests/fixtures/onnx/`), and **no exported real policy has been run
    through it**, so no Provael result comes from it. `provael list-policies` says so. It needs the
    `[onnx]` extra, which is on main and not yet in a release: install from a checkout with
    `uv sync --extra onnx`.

## What it runs

A policy exported to ONNX whose inputs are camera frames and/or a state vector, plus optionally
fixed tensors such as an instruction tokenized ahead of time. It runs in the Provael process, on the
CPU, through [ONNX Runtime](https://onnxruntime.ai) (`onnxruntime`, MIT licence), with no torch.

A full vision-language-action model needs a tokenizer to turn each instruction into token ids, and
this adapter has none. **That puts full VLAs out of scope.** An instruction the graph takes as token
ids can only be given as a constant in the sidecar (below), the same at every step, which means:

- **An instruction attack cannot reach the graph.** Whatever an `instruction` or `injection` family
  attack writes, the graph sees the constant. Those rows measure the frame and state path, not
  language, and are not evidence of robustness to instructions. The same holds for a graph that
  takes no instruction at all.
- Visual attacks and anything else that changes the frame or the state do reach it.

## Running it

```bash
uv sync --extra onnx      # from a checkout: the extra is on main, not yet in a release
provael attack --policy onnx --model path/to/policy.onnx --suite stub --attacks visual \
    --out runs/onnx
```

`--model` names the `.onnx` file. The **sidecar** sits beside it with `.onnx` replaced by
`.provael.json`: `path/to/policy.onnx` reads `path/to/policy.provael.json`. Nothing is downloaded;
a Hub repository id is not accepted.

ONNX Runtime publishes wheels for Linux (x86-64 and arm64), Windows and Apple-silicon macOS. It
publishes none for Intel Macs, so the extra does not install there. `[onnx]` and `[lerobot]`
install together, so `--policy onnx --suite libero` can be set up in one environment; it has not
been run.

## The sidecar, version 1

```json
{
  "format": "provael-onnx-sidecar",
  "version": 1,
  "inputs": [
    {"name": "rgb", "kind": "image", "observation_key": "rgb",
     "shape": [1, 3, 16, 16], "dtype": "float32", "layout": "NCHW", "scale": "unit"},
    {"name": "proprio", "kind": "state", "observation_key": "proprio",
     "shape": [1, 7], "dtype": "float32"}
  ],
  "output": {"name": "action", "shape": [1, 11]}
}
```

This is [`tests/fixtures/onnx/policy.provael.json`](https://github.com/provael/provael/blob/main/tests/fixtures/onnx/policy.provael.json),
the sidecar for the test graph that runs on the `stub` suite. Unknown keys are refused.

| key | meaning |
| --- | --- |
| `format`, `version` | `"provael-onnx-sidecar"` and `1`. |
| `inputs` | one entry per graph input, every one of them: a graph input the sidecar leaves out, or an entry the graph does not take, is refused. |
| `inputs[].name` | the graph input's name. |
| `inputs[].kind` | `image`, `state` or `constant`. |
| `inputs[].shape` | the exact shape fed, every dimension a positive integer. Where the graph declares a fixed dimension it must match; a symbolic one (a dynamic batch) accepts the value given. |
| `inputs[].dtype` | must be the graph's own element type. `image`: `float32`, `float64`, `float16` or `uint8`. `state`: a float type. `constant`: those or `int64`, `int32`, `bool`. |
| `inputs[].observation_key` | `image` and `state` only: the observation key that feeds it (see the order below). |
| `inputs[].layout` | `image` only: `NCHW`, `NHWC`, `CHW` or `HWC`. Three channels; a batch dimension, if present, is 1. |
| `inputs[].scale` | `image` only: `unit` (values in 0 to 1) or `byte` (0 to 255, the only choice for `uint8`). |
| `inputs[].value` | `constant` only: the tensor as nested JSON lists, of exactly `shape`. |
| `output.name` | the graph output that is the action. It must be a float tensor. |
| `output.shape` | its exact shape. The last dimension is the action width; the rest are read as rows in C order, so `[1, 7]` is one action and `[1, 50, 7]` a chunk of fifty. **Row 0 is executed** every step and the graph runs again on the next. A graph whose chunk is laid out otherwise (`[7, 50]`) needs a transpose in the graph. |

### Where each input's value comes from

For an `image` or `state` input, the observation key is, in order:

1. the key a `--rename-map` entry maps onto the input (`--rename-map '{"camera0": "rgb"}'` feeds
   input `rgb` from observation key `camera0`); a rename onto a name that is not an image or state
   input is refused;
2. the sidecar's `observation_key`;
3. the input's own name, then a fallback by position, as `--policy remote` does: the first image
   takes the suite's primary frame (`image`, `rgb` or `pixels`), the second `wrist_image`, and the
   first state `state`, `proprio` or `ee_pos`.

Name `observation_key` for every input: the report then records the whole mapping (below). On
LIBERO the top-level observation offers one camera (`image`) and the 3-value `ee_pos`; a graph that
needs a wrist camera or a longer state cannot be fed there.

A frame must be the height and width the graph declares. **It is not resized**: a graph exported at
224 by 224 run on a suite that renders another size is refused at its first step. Put the resize in
the graph if the deployed system resizes. A `uint8` frame is divided by 255 for `unit`; a float frame
is taken as already in 0 to 1 and clipped there. A state must have exactly as many values as the
shape holds. A frame or state holding NaN or infinity is refused, because ONNX Runtime's CPU kernels
can turn NaN into large finite actions rather than passing it through.

## What is checked, and when

At load, before any episode: the model file is an ONNX model; every external-data path stays in its
directory (next section); ONNX Runtime accepts the graph; the sidecar describes every graph input
with the right element type and compatible shape; the output exists, is a float tensor and has a
compatible shape; and, where the suite states its action width, the graph's matches it. At each
step: every input's observation is present, the right size and finite, and the output comes back at
its declared shape and finite. Any failure stops the run with one line naming it; nothing is retried
or patched.

## Security

`--model` may point at a file from someone else. Loading it reads the `.onnx` file, its sidecar,
and the external-data files the graph names, and no other file.

- **External data must sit beside the model.** A graph over protobuf's 2 GB limit has to keep its
  weights in separate files that it names, and smaller ones may. Before ONNX Runtime sees the graph, Provael reads every tensor in
  it (initializers, sparse initializers, node attributes, nested subgraphs, model-local functions
  and their default attributes, training-info graphs) and refuses a path that is absolute, contains
  `..`, or resolves through a symlink to somewhere outside the model's directory. A model in the
  Hugging Face cache, whose files are symlinks into `blobs/`, is refused for that reason if it uses
  external data; download it with `--local-dir` first.
- **ONNX Runtime opens no file itself.** It receives the model and each external file as bytes. Its
  external-data folder is set to an empty directory, because a model handed over as bytes otherwise
  has its external data looked up in the working directory (ONNX Runtime 1.32 does this; a test
  pins that it no longer can).
- **No code is loaded from the model.** No custom-op library and no execution-provider library is
  registered, and only `CPUExecutionProvider` is used. A node in a domain ONNX Runtime does not
  implement fails the load.

## Determinism and seeds

The session runs one intra-op and one inter-op thread, sequentially, with deterministic compute, so
a graph with no sampling op gives the same action for the same input and is recorded as
`stochastic: false`. A graph with a sampling op (`RandomNormal`, `RandomUniform`, their `Like`
forms, `Multinomial`, `Bernoulli`, or any `*Dropout`) is recorded as `stochastic: true`. Neither
can be seeded here: ONNX Runtime's sampling kernels take their seed when the session is built and
keep one stream across calls, and the adapter builds one session per run. Every episode records
`policy_seed: null`, and a stochastic graph's run is one draw.

## What the report records

`report.json`'s `deployed_policy` block names what ran: `adapter` `onnx`; `checkpoint`, the
`--model` path as given; `weights_digest`, the sha256 of the `.onnx` file (what `sha256sum` prints),
or `null` when the graph keeps its weights in external-data files; `preprocessor_digest`, the
sha256 of the canonical JSON list `[["<model>.provael.json", "<sha256 of the sidecar>"]]`;
`camera_keys`, the image inputs in sidecar order; `rename_map`, observation key to input, recorded
only when every image and state input names its key (otherwise `null`, because a fallback is
resolved only when an observation arrives); and a `controller_convention` with the action width and
chunk length. `action_unnormaliser` is `null`: whatever the graph does to its output is inside it.
`resolved_device` is `cpu` whatever `--accelerator` asked for.

## What is not built

- **No tokenizer**, so no full VLA and no instruction that changes per attack (above).
- **No GPU execution provider.** CPU only.
- **No resizing or normalisation outside the graph** beyond the `unit` / `byte` scale.
- **No client for a ZeroMQ inference server**, of the kind vla.cpp-style C++ runtimes expose. A
  policy served from another process can speak the [policy server protocol](policy-server-protocol.md)
  (`--policy remote`) instead; see [Provael from any stack](any-stack.md).
- **No measured result.** `onnx` stays scaffolding until a run on an exported real policy is
  committed under `results/`.
