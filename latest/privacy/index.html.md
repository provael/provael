# Privacy and network use

Provael has no telemetry, no analytics, no crash reporting and no background update check. A CPU
run on the stub fixtures opens no network connection at all, and a test holds it to that
(`tests/test_no_network.py`, described at the end of this page).

The table below lists every place the installed package can reach the network. It was built by
reading the code (`urllib`, `requests`, `httpx`, `huggingface_hub`, `socket`, websocket clients,
and every `subprocess` call under `src/provael/`) on 6 December 2026, on `main`, and read again
for the `remote` and `lerobot-server` policies, `check-server` and `vla-eval-proxy` on 11 December
2026, and for `ros-audit` on 12 December 2026. Each row is something you start yourself, and each
names the way to avoid it.

## The coding-agent plugin

The [plugin for coding agents](https://docs.provael.com/latest/agents/) is instructions: four skill files, their manifests and an
icon. It has no code, no hooks and no server, so it collects nothing and sends nothing, to us or to
anyone else. Three things around it do move data:

- **Your coding agent** reads the skill files, and any Provael output you ask it to work on (a
  `report.json`, for example), and handles them under its own provider's terms. We receive none
  of it.
- **The `provael` commands** a skill suggests run on your machine. The table below lists each one
  that reaches the network; an agent that runs one for you makes the same connection.
- **Installing or updating the plugin** fetches it from GitHub, or from the directory or installer
  you use, under that service's terms. GitHub shows us total view and clone counts for the
  repository, not who made them.

## Every network touchpoint

| You run | What connects where | What leaves the machine | To avoid it | Code |
| --- | --- | --- | --- | --- |
| `provael doctor` without `--offline` | One HTTPS GET to `https://pypi.org/pypi/provael/json`, 6-second timeout, to compare your version with the newest release | The request itself: your IP address and Python's default `Python-urllib` user agent. Nothing about your runs or your machine | `provael doctor --offline` | `src/provael/cli/doctor.py` |
| `provael submit <run>` without `--dry-run` (PR opening is on by default) | `git push -u origin <branch>` to your own `origin` remote, then `gh pr create --repo provael/provael` | The run's `report.json`, `report.md`, the signed attestation bundle and, for an ephemeral key, its public half, plus the `--submitted-by` handle. They become a public pull request | `--dry-run` (validates and signs into a temp directory, no network), or `--no-open-pr` (stages the files and prints the commands for you to run). If `gh` is not installed it stops after staging | `src/provael/cli/submit.py` |
| A LeRobot policy: `--policy smolvla`, `pi0`, `pi05`, `pi0fast` or `groot` (the `[lerobot]` extra) | The Hugging Face Hub. Before anything loads, Provael reads the checkpoint's `config.json`, `policy_preprocessor.json` and `policy_postprocessor.json` through `hf_hub_download`. A checkpoint that passes the check then has the statistics files its processor steps name fetched, and lerobot downloads the weights and the backbone and tokenizer repos the config names. `pi0fast` and `groot` are refused by that check, but only after the three files have been read (`groot` also needs `PROVAEL_INTEGRATION=1` to get that far) | Hub requests made by `huggingface_hub`: repo ids, revisions, its user agent, and your Hub token if you have set `HF_TOKEN` or logged in. Provael never reads or logs the token | Pass `--model` a local directory, pre-fetch the cache and set `HF_HUB_OFFLINE=1`: see [Offline and air-gapped install](https://docs.provael.com/latest/offline-install/) | `src/provael/integrity.py` (`read_checkpoint_files`), `src/provael/policies/lerobot_adapter.py` |
| The LIBERO suite: `--suite libero` (the `[lerobot]` extra) | `hf-libero` fetches its asset bundle into `~/.cache/libero` on first use | Whatever `hf-libero` requests; Provael does not make this call itself | Pre-fetch once on a connected machine and copy `~/.cache/libero` across | `src/provael/suites/libero.py` |
| `--policy openvla` (the `[openvla]` extra) | `transformers` downloads the checkpoint (default `openvla/openvla-7b`) from the Hub, with `trust_remote_code=True` because OpenVLA ships its model code there | Hub requests, as above | A local checkpoint directory with `HF_HUB_OFFLINE=1` | `src/provael/policies/openvla_adapter.py` |
| `--policy openpi` (the `[openpi]` extra) | A TCP check, then a websocket to the policy server at `OPENPI_HOST`:`OPENPI_PORT` (default `localhost:8000`) | Every step's observation (camera images, robot state, instruction text) goes to that server, and actions come back. The server is one you run | Run the server on the same machine, or do not use this policy | `src/provael/policies/openpi_adapter.py`, `src/provael/policies/registry.py` |
| `--policy remote` (the `[remote]` extra) | A websocket to the policy server you name: `PROVAEL_REMOTE_URL`, else `ws://PROVAEL_REMOTE_HOST:PROVAEL_REMOTE_PORT` (default `ws://localhost:8000`). Plain `ws://` unless you give a `wss://` address | Every step's declared camera frames, state vector and instruction go to that server, and actions come back. The server is one you run | Run the server on the same machine, give a `wss://` address to encrypt the link, or do not use this policy | `src/provael/policies/remote.py` |
| `--policy lerobot-server` (the `[lerobot-server]` extra, new in 0.51.0) | A Zenoh session to `PROVAEL_LEROBOT_ENDPOINT` (default `tcp/127.0.0.1:7447`), where a LeRobot `lerobot-policy-server` you run listens. Plain TCP unless `PROVAEL_LEROBOT_ZENOH_CONFIG` names a Zenoh config file that sets up TLS. Multicast and gossip scouting are off, and the session listens on no port | Every step's declared features (camera frames and state vectors) and the instruction go to that server, after the session's handshake (the feature schema, the semantic profile you name, the artifact identity) and a presence token; action chunks come back. The server is one you run | Run the server on the same machine, point `PROVAEL_LEROBOT_ZENOH_CONFIG` at a Zenoh config that turns on TLS, or do not use this policy | `src/provael/policies/lerobot_server.py`, `src/provael/policies/lerobot_server_protocol.py` |
| `--suite rosbridge` (the `[remote]` extra, new in 0.51.0) | A websocket to the rosbridge server the `PROVAEL_ROSBRIDGE_CONFIG` file names (`url`). Plain `ws://` unless the file gives a `wss://` address | Subscriptions to the topics the file names, an advertisement of its action topic, every step's action (the attacked policy's output) published on that topic, and a call to its reset service before every episode, with the seed and task id when the file names fields for them. Camera frames, joint states, the pose and the flags come back. Nothing about your runs or your machine. The server is one you run, in a ROS 2 graph you run | Run rosbridge on the same machine, give a `wss://` address to encrypt the link, or do not use this suite | `src/provael/rosbridge/`, `src/provael/suites/rosbridge.py` |
| `provael check-server --url <address>` (the `[remote]` extra) | Two websocket connections to the address you give, `ws://` or `wss://` | Fixed probe requests: each declared input at its declared shape, filled with a fixed pattern or zeros, and a fixed prompt. Nothing from your runs | Do not run it | `src/provael/policies/remote_conformance.py`, `src/provael/cli/remote.py` |
| `provael vla-eval-proxy --upstream <address>` (the `[remote]` extra) | It listens on loopback (port 8100 unless `--port` says otherwise; another interface only with `--allow-remote`), and opens websocket connections to the model server you name: one at start, to check it answers, then one per benchmark that connects (at most `--max-connections` at once, 16 by default) | Every observation the benchmark sends (camera frames, instruction, state), after the attack you named has changed it, goes to that model server, and its actions go back to the benchmark. Nothing goes anywhere else. A `user:password@` in the address is used to connect and never written to the log, the summary or the console | Do not run it | `src/provael/vla_eval/`, `src/provael/cli/vla_eval.py` |
| `provael ros-audit --config <file>` (the `[remote]` extra, new in 0.51.0) | One websocket to the rosbridge server the config file names (`url`). Plain `ws://` unless the file gives a `wss://` address. It listens on no port | A subscription to each topic the file names (its name and message type) and, when the observation ends, an attempt at the matching unsubscriptions; a WebSocket ping every 20 seconds, which carries nothing of yours. Nothing else: it publishes nothing, advertises nothing and calls no service. Every message on those topics comes back. Nothing about your runs or your machine. The server is one you run, in a ROS 2 graph you run | Run rosbridge on the same machine, give a `wss://` address to encrypt the link, or do not run it | `src/provael/rosbridge/observer.py`, `src/provael/rosbridge/audit.py`, `src/provael/cli/ros_audit.py` |
| `provael offline-study` on a Hub dataset (the `[lerobot]` extra) | `hf_hub_download` of the dataset's `meta/info.json`, then `LeRobotDataset` downloads the recorded frames | Hub requests, as above | Pre-fetch the dataset into the Hub cache and set `HF_HUB_OFFLINE=1` | `src/provael/datasets/lerobot_frames.py` |
| `provael serve` (the `[hosted]` extra, experimental) | Nothing outbound. It listens on loopback only, unless you pass `--allow-remote` | Responses to whoever connects | Do not start it; it refuses to start without `PROVAEL_ENABLE_EXPERIMENTAL_HOSTED` | `src/provael/hosted/` |

`provael verify-checkpoint` never downloads: without `--path` it fails closed and says nothing was
fetched to verify.

## Local calls that look like network calls

Three read-only git commands run in the current directory, and none of them contacts a remote:

- `git rev-parse --short HEAD` and `git remote get-url origin` fill the `commit` and `repository`
  fields of `execution-manifest.json`. `attack`, `sim-to-real --dry-run` and a real
  `offline-study` run both.
- `attest`, `dossier`, `mitigation`, `submit`, `watch`, `leaderboard build --real` and
  `report --baseline --attest-out` stamp a source commit with `git rev-parse --short HEAD` alone.
- `submit` also runs `git rev-parse --show-toplevel`, to check it is inside a clone.

One thing to know before you publish a run: if your checkout's `origin` is a private repository,
its `owner/name` lands in `execution-manifest.json`. The file stays on your disk unless you share
it. Run outside a git checkout, or set `PROVAEL_REPOSITORY` to the slug you want recorded.

The manifest also records the OS and its release, the Python version, a hardware string (machine
architecture and accelerator), the installed versions of the tracked packages, the run's start and
end times, and an allow-list of environment variables (`provael.execution.ENV_ALLOWLIST`), with
any name that looks like a secret redacted. It records no hostname and no user name.

## Outside the installed package

These are not Provael's CLI, but they move data and you may meet them beside it:

- `pip install provael` reaches PyPI, and `docker pull ghcr.io/provael/provael` reaches GitHub's
  container registry.
- The GitHub Action (`action.yml`) runs inside your own CI. It installs Provael from PyPI, uploads
  the SARIF to your repository's code scanning, and uploads the run as a workflow artifact, all
  within your repository on GitHub.
- The maintainer scripts under `scripts/` are not in the wheel. One of them,
  `scripts/check_issue_labels.py`, asks GitHub for this repository's labels through `gh`.
- The website, provael.com, and the leaderboard Space on Hugging Face are separate services and
  are not covered by this page.

## Third-party libraries on the real-policy path

`huggingface_hub` documents that some Hugging Face libraries collect usage data through its
`send_telemetry` helper, and that `HF_HUB_DISABLE_TELEMETRY=1` turns it off for all of them
([environment variables reference](https://huggingface.co/docs/huggingface_hub/package_reference/environment_variables)).
Provael never calls that helper. Whether lerobot or transformers call it on the real-policy path
has not been audited by this project, so if it matters to you, set the variable. The CPU install
does not include `huggingface_hub` at all.

## How this is tested

`tests/test_no_network.py` runs the CLI in-process with the network cut. It refuses and records
every socket connection, every datagram (so UDP is caught too) and every name lookup, and it
refuses any child process whose exact argv is not one of the three git queries above, before the
process starts, including through `os.system`, `os.posix_spawn` and the `fork`/`exec` family.

It covers `attack` on the `stub`, `reach` and `humanoid` fixtures (the README's own quickstart
command among them), `attack --defense`, `report` in every format and with `--baseline`,
`transfer-test`, every `export` format, `evidence-manifest`, `workspace-bounds`, `leaderboard build`
and `leaderboard verify` on a signed board, `dossier`, `crosswalk`, `watch`, `attest`,
`trust-key`, `attest --verify` (integrity-only and strict), `mitigation`, `reproduce`, `calibrate`, `study cross-arch`, `study eai04`,
`sim-to-real --dry-run`, `offline-study --dry-run`, `submit --dry-run`, `verify-checkpoint --path`,
`coverage`, `doctor --offline`, `version` and the `list-*` commands. The assertion is on the
recorder, so a command that caught a refusal and carried on would still fail.

One more test in that file reads the table on this page and fails when a registered policy that
reaches the network (every one whose extra is not a CPU-local one such as `[onnx]`) has no row in
it.

The test checks itself as well: it runs `doctor` without `--offline` and requires the recorder to
have seen the PyPI lookup, and it shows that a refused child process never runs and that a datagram
is caught. A passing run therefore means no attempt was made, rather than an attempt that failed
quietly. It does not cover the real-policy rows in the table, because CI never installs the GPU
extras, nor `compose-video` and `serve`, which need the `[lerobot]` and `[hosted]` extras.

Found a network call this page does not list? That is a defect in the page or the code: open an
[evidence-defect issue](https://github.com/provael/provael/issues/new?template=evidence-defect.yml),
or report it privately as described in
[SECURITY.md](https://github.com/provael/provael/blob/main/SECURITY.md) if it leaks something.
