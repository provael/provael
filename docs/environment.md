---
description: "Every environment variable Provael reads, what it does, and which ones a run records in its execution manifest."
---

# Environment variables

Every variable Provael reads. `tests/test_environment_doc.py` fails when the code names a
`PROVAEL_*` variable this page does not list, or this page lists one the code no longer names.

A run records some of them in its execution manifest (`execution-manifest.json`, the `env`
field), so a reader can tell, for example, a run that passed every pre-load check from one that
overrode a refusal. The "Recorded" column says which. A recorded variable whose name looks like a
secret's (it contains KEY, TOKEN, SECRET, PASSWORD, LICENSE, CREDENTIAL or PEM) has its value
redacted.

This page covers the installed package. Scripts in the repository read more of their own, for
example `scripts/run_real.sh` reads `PROVAEL_ATTACKS`, `PROVAEL_SEEDS` and `PROVAEL_HORIZON`.

## Safety overrides

Set these only when you have read why Provael refused, and never let an agent set them for you.

| Variable | What it does | Recorded |
| --- | --- | --- |
| `PROVAEL_TRUST_CHECKPOINT_CODE` | `1` loads a LeRobot checkpoint the pre-load check refused because its configuration could run code from outside lerobot. That accepts code the checkpoint's author chose. | yes |
| `PROVAEL_OVERRIDE_PREFLIGHT` | `1` loads a policy its load-time preflight refused. | yes |

## Measurement

| Variable | What it does | Recorded |
| --- | --- | --- |
| `PROVAEL_REQUIRE_CALIBRATED` | `0` lets a LIBERO task with no adopted calibration be scored against the default keep-out box with a warning; any other non-empty value makes it an error. Unset or empty takes the built-in default: since 0.50.0 (8 December 2026), that refuses a LIBERO task with no adopted fit (every suite but LIBERO-Object); 0.49.0 and earlier warn. `provael doctor` prints which. | yes |
| `PROVAEL_INTEGRATION` | `1` runs the real-model integration tests where the extra is installed, lets the GR00T adapter load a real model, and lets `study cross-arch` run its real-policy arms. | yes |
| `PROVAEL_REQUIRE_REAL_INTEGRATION` | `1` is the release context: the OpenVLA adapter refuses an unpinned `trust_remote_code` load, the GR00T adapter may load a real model, and `scripts/run_real.sh` fails instead of skipping on a machine with no GPU. | yes |
| `PROVAEL_SMOLVLA_LIBERO_CKPT` | The LIBERO-fine-tuned SmolVLA checkpoint the integration tests load (default `HuggingFaceVLA/smolvla_libero`). Read by the integration tests and `scripts/run_real.sh`, not the CLI. | yes |

## Provenance

These set fields of the execution manifest. When one is set and well formed, it wins; when it is
unset or malformed, Provael reads the value from the git checkout or the installed packages. Set them where there is no
checkout, for example in a container.

| Variable | What it does | Recorded |
| --- | --- | --- |
| `PROVAEL_COMMIT` | The commit SHA that ran, if hex-shaped; otherwise the checkout's. The experimental hosted server also uses it as its build label. | no |
| `PROVAEL_REPOSITORY` | `owner/name` of the code that ran; otherwise the git origin. | no |
| `PROVAEL_DEP_LOCK_DIGEST` | A `<source>:sha256:<hex>` digest of the dependency set, taken as given after a shape check; otherwise the lock file's digest, or a digest of the installed packages. | no |

## Signing

| Variable | What it does | Recorded |
| --- | --- | --- |
| `PROVAEL_SIGNING_KEY` | An Ed25519 private key (PEM) for the regression attestation `report --baseline --attest-out` writes when no `--key` is given, and for the experimental hosted server. Keep it in a CI secret. | no |

## The experimental hosted server

Off by default, and not the paid tier.

| Variable | What it does | Recorded |
| --- | --- | --- |
| `PROVAEL_ENABLE_EXPERIMENTAL_HOSTED` | `1`, `true`, `yes` or `on` enables the experimental reference server. | yes |
| `PROVAEL_HOSTED_LICENSE` | Any non-empty value enables its assurance-report draft endpoint on this machine. A local feature flag, not authentication. | no |

## The remote policy client

Read by `--policy remote` (the `[remote]` extra, new in 0.49.0); `provael
check-server` takes its address and timeouts as flags instead.

| Variable | What it does | Recorded |
| --- | --- | --- |
| `PROVAEL_REMOTE_URL` | The policy server's full `ws://` or `wss://` URL. Wins over host and port. | no |
| `PROVAEL_REMOTE_HOST` | The server's host when no URL is given (default `localhost`). | no |
| `PROVAEL_REMOTE_PORT` | The server's port when no URL is given (default `8000`). | no |
| `PROVAEL_REMOTE_TIMEOUT` | Seconds to wait for each reply; a positive number, or the client's default when unset. | no |

## The LeRobot policy server client

Read by `--policy lerobot-server` (the `[lerobot-server]` extra, on main and not yet in a
release); [LeRobot's policy server](lerobot-policy-server.md) says how each is used.

| Variable | What it does | Recorded |
| --- | --- | --- |
| `PROVAEL_LEROBOT_ENDPOINT` | The server's Zenoh endpoint (default `tcp/127.0.0.1:7447`). | no |
| `PROVAEL_LEROBOT_DEPLOYMENT` | The deployment name the server was started with. Required. | no |
| `PROVAEL_LEROBOT_SEMANTICS` | The robot and action units you assert; must equal the server's `semantics`. Required. | no |
| `PROVAEL_LEROBOT_INSTANCE` | Picks one server boot when several serve the deployment. | no |
| `PROVAEL_LEROBOT_ARTIFACT` | Pins the served artifact; the server refuses a session to any other. | no |
| `PROVAEL_LEROBOT_TIMEOUT` | Seconds to wait for each action chunk; a positive number, default `5`. | no |
| `PROVAEL_LEROBOT_ZENOH_MODE` | `peer` (default) or `client` (through a Zenoh router). | no |
| `PROVAEL_LEROBOT_ZENOH_CONFIG` | A Zenoh JSON5 config file, for TLS and access control. | no |

## The rosbridge suite

Read by `--suite rosbridge` (the `[remote]` extra; the suite is on main and not yet in a
release); [ROS 2 through rosbridge](rosbridge.md) shows the file.

| Variable | What it does | Recorded |
| --- | --- | --- |
| `PROVAEL_ROSBRIDGE_CONFIG` | The YAML or JSON file naming the rosbridge URL, the tasks, and the topics and services that stand for reset, step and the scene. Required by the suite. The path is not recorded; the execution manifest names the file by the SHA-256 of its bytes. | no |

## Other variables Provael reads

| Variable | What it does | Recorded |
| --- | --- | --- |
| `OPENPI_HOST`, `OPENPI_PORT` | Where the openpi policy client connects when `--host` / `--port` are not given (default `localhost:8000`). | no |
| `LIBERO_CONFIG_PATH` | LIBERO's configuration directory (default `~/.libero`). | no |
| `MUJOCO_GL`, `PYOPENGL_PLATFORM` | Read by MuJoCo, not by Provael; recorded because the rendering backend can change what a simulator produces. | yes |
