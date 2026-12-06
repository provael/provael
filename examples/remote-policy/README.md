# Remote policy: the policy server protocol, end to end

A policy that runs in another process, on another machine or in another language is served over
the [policy server protocol](../../docs/policy-server-protocol.md) and red-teamed with
`--policy remote`. This directory holds the reference server: `stub_server.py`, the server side of
version 1 in one file, serving Provael's CPU stub policy.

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

## Porting the server

`stub_server.py` writes its msgpack-numpy codec out instead of importing Provael's, so it reads as
the whole server side of the protocol: send the metadata, answer each binary request with a
binary response, answer a request you cannot serve with a text error frame and close with 1011. A
Go, Rust or C++ server does the same with a msgpack library and a WebSocket library; the one
detail that trips ports is that an array map's four keys are msgpack **bin**, not str. Check the
port with `provael check-server` before pointing a run at it.

For attacks that act through the instruction, `--policy remote` against this server scores the
same as `--policy stub`, episode for episode; `tests/test_remote_policy.py` holds that.
