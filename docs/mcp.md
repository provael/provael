---
description: "provael mcp: a read-only Model Context Protocol server over stdio that lets an MCP client read Provael's registry, coverage counts and existing run results without running anything."
---

# MCP server (read-only)

!!! note "On main, not yet in a release"
    `provael mcp` and the `[mcp]` extra are on main and not yet in a release. Until the next
    release, install from a checkout (below); `pip install 'provael[mcp]'` works once a release
    carries the extra.

`provael mcp` serves a small, **read-only** [Model Context Protocol](https://modelcontextprotocol.io)
server over stdio. An MCP client (Claude Code, an editor agent, any MCP-capable assistant) can ask
it what Provael already knows: the installed version, the registered policies, suites and attacks
with each one's evidence status, the coverage counts, and what an existing run's `report.json`
says. It never starts a run.

Every answer is built from the same objects the CLI prints (`list-policies`, `list-suites`,
`list-attacks`, `coverage --json`, `report`), so the server and the terminal cannot disagree.

## Install

The server is built on the official MCP Python SDK (`mcp`, MIT licence), which is kept out of the
default install because it brings an HTTP stack the stdio server never starts.

From a checkout:

```bash
uv sync --extra mcp          # or: pip install -e '.[mcp]'
uv run provael mcp --help
```

From a release that carries the extra:

```bash
pip install 'provael[mcp]'
```

Without the SDK, `provael mcp` exits with the install line instead of a traceback.

## Configure a client

The server speaks MCP over stdin and stdout. Point a client at the `provael` executable with the
arguments `mcp --root /absolute/path/to/your/runs`.

Pass `--root`. Without it the root is the server process's working directory when it starts, and
that is whatever directory the MCP client launches it from, which clients do not promise to keep
stable (Claude Code's documentation advises servers not to rely on it). `--root` is the only thing
that sets the root explicitly; it is fixed for the life of the server.

**Claude Code:**

```bash
claude mcp add provael -- provael mcp --root /absolute/path/to/your/runs
```

**Any client that reads an `mcpServers` JSON block** (a project `.mcp.json`, a desktop client's
config file):

```json
{
  "mcpServers": {
    "provael": {
      "command": "provael",
      "args": ["mcp", "--root", "/absolute/path/to/your/runs"]
    }
  }
}
```

If `provael` is installed in a virtual environment, give `command` the absolute path to that
environment's `bin/provael`. Stdout carries the protocol, so the server writes its one start-up
note to stderr.

## Tools

| Tool | Arguments | Returns |
|---|---|---|
| `version` | none | the installed provael version, as `provael version` prints it |
| `list_policies` | none | each built-in policy with its status (measured, CPU fixture, scaffolding, no run committed here), whether it can run here, the extra it needs and its committed evidence; then installed third-party [plugins](plugins.md), listed from metadata without importing them |
| `list_suites` | none | each built-in suite with its kind (CPU fixture or real simulator), status and notes; then installed plugins, listed the same way |
| `list_attacks` | none | each registered attack with its family and EAI id, and each family's status (measured, fixture-only, control) |
| `coverage` | none | the JSON `provael coverage --json` prints. In an installed wheel the evidence counts are unscanned rather than zero (`evidenceScanned` is false) |
| `run_summary` | `run_dir` | for an existing run directory (or a `report.json` path): the headline line, the adversarial rate with its counts and Wilson interval, the benign control with its counts and interval, the evidence state, `calibrated`, `preliminary`, the release decision when a `report.decision.json` sidecar exists (null otherwise), and the execution manifest's `deviations`, which is where a run that loaded a plugin names it |

`run_summary` reports what the run's own files say. It does not re-run, re-score or re-decide
anything: a run with no decision sidecar gets `"decision": null`, never a default gate's answer.

## The read-only guarantee

No tool runs an attack, loads a policy or a checkpoint, imports a third-party plugin, downloads
anything, writes a file, or opens a network connection. The server says so in the `instructions`
string it hands every client, and each tool carries the MCP read-only annotations
(`readOnlyHint: true`, `destructiveHint: false`, `openWorldHint: false`).

It is held by code and tests, not by the annotations, which are hints a client may ignore:

- The server registers exactly six tools, from one allow-list (`ALLOWED_TOOLS` in
  `provael/mcp_server.py`), and refuses to start with any other set.
- `tests/test_mcp_server.py` enumerates the tools the SDK actually registered and asserts they
  equal that list, with no resources or prompts beside them. It calls every tool with the runner,
  the policy and suite factories, the plugin loader and the socket constructor all set to fail,
  inside a directory whose contents must not change. It also imports the server and calls every
  tool in a fresh interpreter with importable stand-ins for torch, lerobot and transformers on the
  path, and fails if any of them was imported.
- The server runs over stdio only. `provael mcp` opens no listening port, and it is built with
  the SDK's `subscriptions=False`: no tool emits change notifications, so `subscriptions/listen`
  is left unserved rather than open with nothing behind it.

To measure something, a person runs `provael attack` from a terminal, where its cost and side
effects are visible.

### Path arguments and the files behind them

`run_dir` resolves against the server's root: the directory `--root` names, or else the working
directory the server started in. A path that resolves outside the root is refused, whether it gets
there through `..`, an absolute path, `~` or a symlink. The root is fixed when the server starts; no
tool can move it.

The same rule applies to every file a tool opens, not only to the argument. A run directory inside
the root whose `report.json`, `report.decision.json` or `execution-manifest.json` is a symlink to a
file outside the root is refused; a symlink that stays inside the root is read. Each file must also
be a regular file, so a FIFO or a device under that name is refused without blocking, and at most
64 MiB (`MAX_READ_BYTES`), checked before anything is read. The largest committed `report.json` is
about 3.6 MB, so the cap leaves room for a whole unsharded suite in one report.

### Limits

Read-only describes what the server does. It does not describe what happens to what it reads:

- A tool reads any file under the root that the user running the server can read. `run_summary`
  opens `report.json`, `report.decision.json` and `execution-manifest.json` by name; given a file
  that is not a report, it names the path and does not echo the file's content.
- Whatever a tool returns goes to the MCP client, and the client may pass it to a model provider.
  Point the root at runs you are content to share with that client.
- A report's free-text fields come back word for word: the policy and suite names, the headline,
  the decision's reasons and the manifest's deviations. A run directory someone else produced can
  carry text written to steer the client's model (prompt injection) in any of them. Treat run
  directories you did not produce as untrusted input, the same as any other file a model reads.
- `coverage` reads the committed `results/` directory of the installed package (a checkout has
  one; a wheel does not). That is the package's own data, not a path argument, and it is read the
  same way `provael coverage` reads it.
- The server runs with your privileges and on top of the MCP SDK and its dependencies. The
  guarantee covers Provael's code; it does not audit the SDK.
- The answers are as current as the files they read. A status of `measured` is the registry's
  claim about a committed run, not a new measurement.
