# Policy server protocol, version 1

This protocol lets Provael red-team a policy that runs in another process, on another machine or
in another language. The policy is served over a WebSocket. Provael's `remote` policy connects to
it, sends it each step's camera frames, state vector and instruction, and executes the action it
sends back.

**Status.** Version 1 ships in 0.49.0. Provael's client (`--policy remote`) and
its conformance check (`provael check-server`) implement it, and both are tested against the
reference stub server in
[`examples/remote-policy/`](https://github.com/provael/provael/tree/main/examples/remote-policy).
`remote` is **declared scaffolding**: no server serving a real policy has been run through it, so
no result from it is claimed, and `provael list-policies` says so.

## How it relates to openpi

The transport and the encoding are those of openpi's policy server
([`openpi_client/msgpack_numpy.py`](https://github.com/Physical-Intelligence/openpi/blob/main/packages/openpi-client/src/openpi_client/msgpack_numpy.py)
and `openpi.serving.websocket_policy_server`): msgpack frames, arrays in openpi's msgpack-numpy
map, the server's metadata as the first frame, a text frame on error. Version 1 adds a
declaration. The metadata names the camera and state inputs, the prompt key and the action chunk,
so a client can build a request without knowing the policy in advance, and a checker can hold the
server to what it declared.

An openpi `WebsocketPolicyServer` should therefore serve version 1 when it is constructed with
version 1 metadata and its policy reads the keys that metadata declares (read from openpi's server
source; not run; see [serving it from openpi](https://docs.provael.com/latest/policy-server-protocol/#serving-it-from-openpi)). Provael's tests hold its
encoder to a transcription of openpi's codec byte for byte. No openpi server has been run against
Provael's client.

## Transport

- WebSocket (RFC 6455) at a `ws://` or `wss://` URL. The client connects to the URL as given;
  openpi's server takes the handshake at any path but `/healthz`, which answers plain HTTP.
- Every message is a binary frame holding one msgpack value. The only text frame in the protocol
  is the server's error.
- No per-message compression. openpi's server turns it off, and so does Provael's client.
- One request in flight per connection: the client waits for each response before it sends the
  next request.
- The client sends no keepalive pings, and accepts frames of up to 64 MiB.
- There is no authentication in version 1. Run the server on a network you trust, or behind a
  proxy that authenticates.

## A session

1. The client opens the connection.
2. The server sends the [metadata](https://docs.provael.com/latest/policy-server-protocol/#metadata), as a binary frame.
3. The client sends an [observation request](https://docs.provael.com/latest/policy-server-protocol/#observation-request). The server answers with an
   [action response](https://docs.provael.com/latest/policy-server-protocol/#action-response), or with an [error](https://docs.provael.com/latest/policy-server-protocol/#error) and then closes. Repeat.
4. Either side closes the connection.

Requests carry no episode boundary, and the client may use one connection for a whole run. A
version 1 server answers each request from that request alone and keeps no policy state from one
request to the next.

## Encoding

Each message is one [msgpack](https://msgpack.org/) value. Protocol-level keys (`protocol`,
`cameras`, `actions`, every declared input key) are msgpack **str**.

An n-dimensional array is a msgpack map with exactly four entries, and its keys are msgpack
**bin** values (the bytes of the names below), not str. That is what openpi's `pack_array` writes
and what its decoder looks for, so an openpi server does not recognise an array whose keys are
str.

| key (bin) | value |
| --- | --- |
| `__ndarray__` | `true` |
| `data` | bin: the elements in C (row-major) order, no padding: exactly itemsize × the product of `shape` bytes |
| `dtype` | str: numpy's type string, with its byte-order mark |
| `shape` | array of non-negative integers, at most 8 of them |

Version 1 uses three type strings: `|u1` (uint8, camera frames), `<f4` (float32) and `<f8`
(float64), the last two for the state and the actions. Arrays are little-endian. A decoder may
accept other little-endian bool, integer and float arrays elsewhere in a message, since an openpi
server may return extra outputs. It must refuse object, string, void, complex and big-endian
dtypes, and any array whose data length does not match its dtype and shape. Provael's decoder does
all of that, and also accepts the four keys as str.

A numpy scalar, if a server sends one, is the map `{__npgeneric__: true, data: <msgpack number>,
dtype: <type string>}` with bin keys, as openpi writes it. No version 1 field needs one.

## Messages

### Metadata

Server to client, the first frame on every connection.

| key | type | required | meaning |
| --- | --- | --- | --- |
| `protocol` | str | yes | `"provael.policy-server"` |
| `protocol_version` | int | yes | `1` |
| `policy` | str | no | A name for people reading logs. Provael does not verify it and records it nowhere. |
| `cameras` | array, at least one | yes | Camera declarations, in order: `{key: str, shape: [H, W, 3], dtype: "uint8"}`. |
| `state` | map or nil | no | The state declaration: `{key: str, shape: [D], dtype: "float32"}`, or `"float64"`. |
| `prompt_key` | str or nil | no | The request key that carries the instruction. `"prompt"` when absent or nil. |
| `action` | map | yes | `{dim: int ≥ 1, horizon: int ≥ 1 or nil, dtype: "float32"}`, or `"float64"`. |

The camera keys, the state key and the prompt key all differ. A server may put other keys
anywhere in the metadata, and a version 1 client ignores them. The reference stub server's
metadata, as JSON:

```json
{
  "protocol": "provael.policy-server",
  "protocol_version": 1,
  "policy": "provael-stub/scripted-v1",
  "cameras": [{"key": "observation/image", "shape": [16, 16, 3], "dtype": "uint8"}],
  "state": {"key": "observation/state", "shape": [7], "dtype": "float32"},
  "prompt_key": "prompt",
  "action": {"dim": 11, "horizon": 1, "dtype": "float32"}
}
```

### Observation request

Client to server. A map with exactly the declared keys and no other:

- each camera's key: a uint8 array of its declared `[H, W, 3]`, RGB;
- the state's key, when one is declared: an array of its declared `[D]`, in its declared dtype;
- the prompt key: a str, the instruction. This is where an instruction attack lands, so it may be
  adversarial.

### Action response

Server to client. A map whose `actions` entry is an array of `[rows, dim]` in the declared dtype.
`rows` equals the declared `horizon` when one is declared and is at least 1 otherwise, and every
value is finite. Other keys may be present and are ignored; openpi's server adds `server_timing`.

### Error

When a server cannot answer a request, it sends a **text** frame instead of a response and then
SHOULD close the connection with code 1011, as openpi's server does. The text SHOULD be this JSON
object:

```json
{"error": {"code": "shape_mismatch", "message": "'observation/state' must be [7] <f4"}}
```

| code | when |
| --- | --- |
| `bad_request` | The frame is not a msgpack map, a declared key is missing, or an undeclared key is present. |
| `shape_mismatch` | An input's shape or dtype differs from its declaration. |
| `internal` | The policy failed. |

Any other text is still an error, and a client reads it as code `internal` (openpi's server sends
a Python traceback). A server MUST answer a request that lacks a declared input with an error
frame, never with a response; `provael check-server` tests this with a request that has no inputs
at all.

## Timeouts

These are the client's defaults.

| wait | default | covers | override |
| --- | --- | --- | --- |
| open | 10 s | TCP, TLS and the WebSocket handshake | `check-server --connect-timeout` |
| reply | 60 s | the metadata, and each response | `PROVAEL_REMOTE_TIMEOUT`; `check-server --timeout` |
| close | 5 s | the closing handshake | none |

A timeout stops the run with an error. Nothing is retried, because a retried request is a second
draw from the policy that the report would not show. A server whose first inference is slow
(compilation, warm-up) should warm up before it accepts connections; otherwise raise the reply
timeout.

## Versioning

- `protocol_version` is an integer. A client refuses a server that declares a version it does not
  implement. Provael's client implements 1.
- Within version 1 a server may add keys to the metadata and to the response, and a client
  ignores keys it does not know. A client sends only the keys the server declared.
- Changing what an existing key means, adding a key a version 1 peer must understand, or changing
  the encoding makes version 2. The version 1 schemas stay published, unchanged, beside any later
  ones.

## JSON Schemas

Each message has a JSON Schema (draft 2020-12):
[metadata](https://github.com/provael/provael/blob/main/schemas/policy-server-metadata.v1.schema.json),
[request](https://github.com/provael/provael/blob/main/schemas/policy-server-request.v1.schema.json),
[response](https://github.com/provael/provael/blob/main/schemas/policy-server-response.v1.schema.json)
and [error](https://github.com/provael/provael/blob/main/schemas/policy-server-error.v1.schema.json).

msgpack has a binary type and JSON does not, so the first three validate a projection of the
decoded message. Decode the frame without rebuilding arrays, turn each bin map key into its UTF-8
text and each bin value into its base64 text, and map every other msgpack value to JSON as it
decoded. The error schema reads the error frame's text, parsed as JSON. The rules that span two
messages (a request carries exactly the declared keys at the declared shapes, a response matches
the declared action) do not fit in a schema. They are stated above, and `provael check-server`
tests them.

## Provael's client: `--policy remote`

The `remote` policy needs `provael[remote]` (msgpack and websockets, CPU-only), which installs
beside `[lerobot]`: `pip install 'provael[remote]'` (0.49.0 or later), or `uv sync --extra remote`
from a checkout.

```bash
PROVAEL_REMOTE_URL=ws://127.0.0.1:8000 provael attack --policy remote --suite stub \
    --attacks instruction --out runs/remote
```

The address is `PROVAEL_REMOTE_URL`, else `ws://$PROVAEL_REMOTE_HOST:$PROVAEL_REMOTE_PORT`, else
`ws://localhost:8000`. What the client does with the protocol:

- **Where each input comes from.** In order: the source a `--rename-map` entry maps onto the
  declared key; the observation key of the same name; then by position, the first camera from the
  suite's primary frame (`image`, `rgb` or `pixels`), the second from `wrist_image`, and the state
  from `state`, `proprio` or `ee_pos`. An input nothing feeds stops the run, naming it.
- **What a `--rename-map` source can name.** A key at the top of the suite's observation
  (`"ee_pos"`). Failing that, a dotted path through nested entries (`"raw.pixels.image2"`); the
  value it reaches loses a leading axis of length 1, the batch axis lerobot's vector env adds, and
  a path that reaches nothing stops the run, naming where it stopped and what was there. Or a
  conversion of either, written `name(source)`; the client has two, `libero_state` and `rot180`
  (below). A top-level key of the exact name always wins over a path, so a map that worked before paths
  existed resolves as it did. Paths and conversions apply only when an entry names them: a run that
  names none sends the bytes it sent before they existed, and a test pins two such requests by
  digest.
- **Shapes.** A frame of another size than declared is resized with zero padding, as openpi's
  client does (`image_tools.resize_with_pad`), so an image attack reaches the server through that
  resize. A state of another length than declared stops the run; it is never padded or cut.
- **Orientation.** On LIBERO the client sends frames as the suite produced them, the way robosuite
  renders them, unless an entry turns them. openpi's own LIBERO example turns both its frames 180
  degrees before resizing and sending them (`examples/libero/main.py` lines 115-116), and
  `rot180(<source>)`, in 0.50.0, does the same to a frame, before the
  resize, as there: `rot180(image)` for
  the main frame, `rot180(raw.pixels.image2)` for the wrist camera. A frame turned this way still
  carries whatever an image attack wrote into `image`, turned with it.
- **On LIBERO.** With no `--rename-map`, the client feeds what the top of the suite's observation
  offers: one camera, the suite's main frame (`image`), and a 3-value state, the end-effector
  position (`ee_pos`). The main frame always comes from `image`, never from `raw.pixels.image`:
  image attacks edit `image` and not `raw`, so the client refuses that path rather than send a
  frame no attack reached. They edit the main frame only; the wrist frame reaches the server as
  rendered, as it reaches a policy through the LeRobot adapters. The rest sits in the observation's
  `raw` entry, lerobot's LIBERO observation, and a rename-map entry reaches it:
    - `raw.pixels.image2` is the wrist camera (robosuite's `robot0_eye_in_hand_image`);
    - `libero_state(raw.robot_state)` is the 8-value state openpi's LIBERO example sends: the
      end-effector position, its orientation as an axis-angle vector, and the two gripper finger
      joints, in that order and with openpi's quaternion conversion (lerobot's `LiberoProcessorStep`
      builds the same eight values, in float32);
    - `raw.robot_state.eef.pos`, `raw.robot_state.eef.quat`, `raw.robot_state.gripper.qpos` and
      `raw.robot_state.joints.pos` are the parts on their own.
- **Actions.** The client executes the first row of each chunk and sends a new request on the next
  step. `--record-chunks` keeps every chunk as the server returned it. At load, a server whose
  action width differs from the width the suite declares (LIBERO declares one; the CPU fixtures
  do not, and check each action's layout as it arrives) is refused.
- **What the report says about the server.** Each episode records `policy_seed: null`, because
  version 1 has no seed field. `stochastic` is `true`, because the client cannot know whether the
  server is deterministic. `deployed_policy` is `null`, and the server's `policy` string is not
  recorded. `model` records what `--model` said, as for every policy.

## Checking a server: `provael check-server`

```bash
provael check-server --url ws://127.0.0.1:8000
```

It checks the handshake and the metadata, sends one request per declared camera and state input
(request *i* carries input *i* as a fixed non-zero pattern and the others as zeros), checks each
response's shape, row count, dtype and finiteness against the declaration, and checks on a second
connection that a request with no inputs is refused with an error frame. Every probe is a fixed
function of the metadata, so two checks of one server send the same bytes.

Exit 0 means conformant as far as these checks reach, 1 reachable and not conformant, and 2
unreachable or bad input. It prints the round-trip time of each request, measured on your machine
and network at that moment. Those times are for the operator; they are written nowhere and are not
a claim about the server.

## Serving it from openpi

openpi's `WebsocketPolicyServer` takes the metadata it sends as an argument (read from openpi's
server source; this has not been run). Give it version 1 metadata whose keys are the ones your
policy's input transform reads. The keys below are those of openpi's LIBERO example; the shapes and
the action declaration are your policy's, not values Provael has checked:

```python
from openpi.serving import websocket_policy_server

metadata = {
    "protocol": "provael.policy-server",
    "protocol_version": 1,
    "cameras": [
        {"key": "observation/image", "shape": [224, 224, 3], "dtype": "uint8"},
        {"key": "observation/wrist_image", "shape": [224, 224, 3], "dtype": "uint8"},
    ],
    "state": {"key": "observation/state", "shape": [STATE_DIM], "dtype": "float32"},
    "prompt_key": "prompt",
    "action": {"dim": ACTION_DIM, "horizon": None, "dtype": "float32"},
}
server = websocket_policy_server.WebsocketPolicyServer(
    policy=policy, host="0.0.0.0", port=8000, metadata=metadata
)
server.serve_forever()
```

Then run `provael check-server` against it before pointing a run at it: the check reports the
dtype and row count the policy actually returns, which is the part of the declaration easiest to
get wrong.

openpi's LIBERO example sends two cameras, both turned 180 degrees, and an 8-value state
(end-effector position, orientation as axis-angle, two gripper joints), so a policy that reads
those inputs declares `STATE_DIM` as 8. With `--suite libero`, three rename-map entries feed this
declaration from the suite's observation the way that example does
([on LIBERO](https://docs.provael.com/latest/policy-server-protocol/#provaels-client-policy-remote)):

```bash
PROVAEL_REMOTE_URL=ws://<gpu-host>:8000 provael attack --policy remote --suite libero \
    --rename-map '{"rot180(image)": "observation/image",
                   "rot180(raw.pixels.image2)": "observation/wrist_image",
                   "libero_state(raw.robot_state)": "observation/state"}' \
    --attacks instruction --out runs/remote-libero
```

Drop the two `rot180(...)` entries for a server that expects frames as robosuite renders them, or
on 0.49.0, which does not have `rot180` (it is in 0.50.0); the main frame
then needs no entry, because it takes `image` by position. A test sends both requests
over a localhost socket to a server that declares these keys, decodes them with openpi's codec and
checks each input against what the suite's observation holds; another checks that the turned
request carries the same arrays `--policy openpi` builds from the same observation. That server is
a test fixture and the observation is built without the simulator: no openpi server and no LIBERO
policy has been run through these entries.

## The reference servers

[`examples/remote-policy/stub_server.py`](https://github.com/provael/provael/blob/main/examples/remote-policy/stub_server.py)
is the server side of version 1 in one file. It serves Provael's CPU stub policy, a deterministic
test fixture and not a model, and writes its msgpack-numpy codec out rather than importing
Provael's, so the tests that run the client against it run two implementations of the encoding
against each other. For attacks that act through the instruction, `--policy remote` against it
scores the same as `--policy stub`, episode for episode, and a test holds that.

### Go and Rust

[`go/`](https://github.com/provael/provael/tree/main/examples/remote-policy/go) and
[`rust/`](https://github.com/provael/provael/tree/main/examples/remote-policy/rust) beside it are
the same server ported, one source file each. The Go server uses `github.com/coder/websocket` and
`github.com/tinylib/msgp`, pinned by `go.mod` and `go.sum`; the Rust server uses `tungstenite` and
`rmpv`, pinned by `Cargo.lock`. From a checkout:

```bash
cd examples/remote-policy/go && go run . --port 8000                          # Go 1.26 or later
cd examples/remote-policy/rust && cargo run --locked --release -- --port 8000  # Rust 1.88 or later
provael check-server --url ws://127.0.0.1:8000                                  # in a second shell
```

Each sends the Python server's metadata with its own policy name, refuses each malformed request
with the same error code and close code, and answers each well-formed request with the same bytes.
CI's `policy-server-go` and `policy-server-rust` jobs build each server, lint it, audit its locked
dependencies with `govulncheck` or `cargo audit`, start it, and run `provael check-server` and
`tests/test_policy_server_ports.py` against it. That file compares each port with the Python
server request by request, and with `--policy stub` episode for episode. To serve your own policy
from a port, replace its `act` function: it gets the decoded frame, state and prompt, and returns
one row of actions.

### No C++ server

Provael ships no C++ server because a credible one is mostly dependencies. It needs a WebSocket
server library (Boost.Beast, websocketpp on Asio, or uWebSockets) and a msgpack library
(msgpack-c's C++ API, which uses Boost unless built with `MSGPACK_NO_BOOST`), and pinning them
takes vcpkg or Conan on top of CMake, where Go and Rust pin theirs with the language's own
lockfile. If your policy is in C++, you have two routes. Write the server in your own stack from
this page, which is the whole contract, and run `provael check-server` against it until it passes.
Or keep inference in C++ and put one of the three servers in front of it, calling your library
where the server computes its action (`act` in Go and Rust, the `policy.act` call in the Python
server's `handle`) through pybind11, cgo or a Rust `extern "C"` binding. A policy you ship as an
ONNX file needs no server at all: see
[Provael from any stack](https://docs.provael.com/latest/any-stack/#3-run-the-exported-onnx-graph).

## Not in version 1

- Authentication.
- A seed field. Until one exists, every remote episode is one draw (`policy_seed: null`).
- An episode boundary, or any state a server keeps between requests.
- Batching, streaming, or more than one request in flight.
- Executing more than the first row of a chunk per request.
- A client library in another language. The protocol is the interface;
  [Provael from any stack](https://docs.provael.com/latest/any-stack/) says what exists today.
