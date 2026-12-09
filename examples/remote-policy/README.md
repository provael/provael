# Remote policy: the policy server protocol, end to end

A policy that runs in another process, on another machine or in another language is served over
the [policy server protocol](../../docs/policy-server-protocol.md) and red-teamed with
`--policy remote`. This directory holds the reference server, `stub_server.py`, the server side of
version 1 in one file, serving Provael's CPU stub policy, and the same server ported to Go
(`go/`) and to Rust (`rust/`).

The stub policy is a deterministic test fixture, not a model, so nothing here measures a real
policy. `remote` is registered **scaffolding**: tested against this server, never against a server
serving a real policy.

## Run it

`[remote]` (msgpack and websockets, CPU-only) is new in 0.49.0. The server is a file in this
repository, so run it from a checkout:

```bash
uv sync --extra remote
uv run python examples/remote-policy/stub_server.py --port 8000       # leave it running

# in a second shell
uv run provael check-server --url ws://127.0.0.1:8000                 # exit 0: conformant
PROVAEL_REMOTE_URL=ws://127.0.0.1:8000 uv run provael attack --policy remote --suite stub \
    --attacks instruction --out runs/remote-stub
```

`check-server` lists each check as PASS or FAIL and prints round-trip times, which are measured on
your machine at that moment and are not a claim about the server.

## The Go and Rust servers

Each serves what `stub_server.py` serves, from one source file. You need Go 1.26 or later, or
Rust 1.88 or later; the first build fetches the pinned dependencies.

```bash
cd examples/remote-policy/go && go run . --port 8000                          # leave it running
cd examples/remote-policy/rust && cargo run --locked --release -- --port 8000  # or this one

# in a second shell, from the repository root
uv run provael check-server --url ws://127.0.0.1:8000
PROVAEL_EXAMPLE_SERVER_URL=ws://127.0.0.1:8000 uv run pytest -q tests/test_policy_server_ports.py
```

`tests/test_policy_server_ports.py` starts `stub_server.py` itself and sends both servers the same
requests: well-formed ones, whose response bytes must match, and malformed ones, whose error code
and close code must match. It also runs the same instruction attacks with `--policy remote` against
the port and with `--policy stub`, and every episode's actions and outcome must match. CI runs it
against both ports in the `policy-server-go` and `policy-server-rust` jobs, after `govulncheck` or
`cargo audit`. Without `PROVAEL_EXAMPLE_SERVER_URL` those tests skip and say so.

To serve your own policy from a port, replace `act` (in `go/main.go` or `rust/src/main.rs`). It gets
the decoded frame, state and prompt and returns one row of `float32` actions, and an error it
returns reaches the client as an `internal` error frame.

## Porting the server

`stub_server.py` writes its msgpack-numpy codec out instead of importing Provael's, so it reads as
the whole server side of the protocol: send the metadata, answer each binary request with a
binary response, answer a request you cannot serve with a text error frame and close with 1011. A
server in any other language does the same with a msgpack library and a WebSocket library, as the
Go and Rust servers here do; the one detail that trips ports is that an array map's four keys are
msgpack **bin**, not str. Check the port with `provael check-server` before pointing a run at it.
There is no C++ server here, and the
[protocol page](../../docs/policy-server-protocol.md#no-c-server) says why and what a C++ policy
can do instead.

For attacks that act through the instruction, `--policy remote` against this server scores the
same as `--policy stub`, episode for episode; `tests/test_remote_policy.py` holds that.
