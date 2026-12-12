---
description: "When Provael refuses, warns or fails: the exact message it prints, what causes it, and the fix, for installs, checkpoints, runs, calibration, attestation and CI."
---

<!-- Machine-checked quotes. Every fenced block on this page whose info string is exactly `text`
     quotes a message Provael itself prints, and tests/test_troubleshooting_messages.py fails when
     a line of one no longer exists in src/provael. Inside those blocks, `<name>` stands for a
     value filled in at run time. Use `text` for nothing else: commands go in `bash` blocks, and
     text printed by other software (pytest, pip, MuJoCo, robosuite) goes in `output` blocks,
     which are not checked. -->

# Troubleshooting

Each entry quotes a message Provael prints, then says why it appears and what to do. The quotes come
from the source, so a value that changes from run to run (a path, a count) is written as
`<name>`. A terminal narrower than a message wraps it; the quotes here are unwrapped.

Start with `provael doctor` (below). Many entries here come down to a missing extra or a version
off the lock, and `doctor` shows both before you spend any GPU time.

## How Provael reports a problem

- A refusal prints `Error: <message>` on stderr and exits with status 2. The blocks below quote
  the `<message>` part. Three commands use other codes: `report --baseline` exits 1 on a
  regression, `leaderboard verify` exits 1 on an unsigned board or a bad signature, and
  `attest --verify` exits with a code that names what failed (see Attestation).
- A warning or a note prints `warning: <message>` or `note: <message>` on stderr, and the
  command carries on.
- A Python warning prints as `<file>:<line>: <WarningClass>: <message>`. Provael raises one for
  an uncalibrated keep-out zone and one for a checkpoint loaded under either override variable,
  among others.
- Some refusals happen inside a run, where nothing turns them into an `Error:` line. They end a
  Python traceback as `<ExceptionClass>: <message>` and exit with status 1. This page marks each one
  "(traceback)".

## Start with `provael doctor`

```bash
provael doctor            # looks up the newest release on PyPI
provael doctor --offline  # everything else is local anyway
```

It prints, on one screen: the Python and Provael versions; each package a LIBERO run depends on,
beside the version the `[lerobot]` extra locks; the same drift warnings `provael attack` prints
before a run; which policy backends and suites are ready and which are scaffolding, with the reason;
how many keep-out zones are calibrated; whether `PROVAEL_REQUIRE_CALIBRATED` is set; and how old the
published measurement is. A backend marked ready is registered and constructible; that says nothing
about whether a checkpoint is present.

If the PyPI lookup fails, its row ends:

```text
<error>; use --offline to skip
```

## Installing: extras and optional backends

### A policy needs the `[lerobot]` extra

`provael attack --policy smolvla` (likewise `pi0`, `pi05`, `pi0fast`) on an install without
LeRobot:

```text
The '<policy>' policy requires the optional LeRobot dependency, which is not installed.
  1. Install the extra:  pip install 'provael[lerobot]'
     (pulls lerobot[smolvla,libero]==0.7.1; LeRobot's LIBERO simulator, hf-libero,
     installs on Linux only. Needs Python >=3.12 and a GPU machine.)
  2. Enable the gated integration path:  PROVAEL_INTEGRATION=1
Run on CPU with '--policy stub' to exercise the full pipeline with no model.
```

Provael raises `MissingLeRobotError` (in `src/provael/policies/lerobot_adapter.py`) when `lerobot`
is not importable, because these policies load through LeRobot.

Install the extra with `pip install 'provael[lerobot]'`. It pins `lerobot[smolvla,libero]==0.7.1`,
so it also brings LeRobot's LIBERO extra (on Linux; see the next entry). To exercise the pipeline
with no model, pass `--policy stub`.

The `libero` suite says the same for the simulator:

```text
The 'libero' suite requires the optional LeRobot + LIBERO simulator, which is not installed.
  pip install 'provael[lerobot]'
  PROVAEL_INTEGRATION=1 provael attack --policy smolvla --suite libero ...
Run on CPU with '--suite stub' to exercise the full pipeline with no simulator.
```

### LeRobot is installed, the LIBERO simulator is not (macOS, Windows)

```text
The LIBERO simulator package ('libero', published on PyPI as hf-libero) is not importable, so no LIBERO environment can be built.
lerobot 0.7.1's [libero] extra declares it with a platform marker:
  hf-libero>=0.1.5,<0.2.0; sys_platform == 'linux'
so 'pip install provael[lerobot]' installs no simulator on macOS or Windows.
  - On Linux, install the extra:  pip install 'provael[lerobot]'  (lerobot[libero]==0.7.1)
  - Elsewhere, build hf-libero from its source (https://github.com/huggingface/LIBERO) and
    install it into this environment; that route is not tested by this project.
Run on CPU with '--suite stub' to exercise the full pipeline with no simulator.
```

Here the install succeeded and put no simulator in place: `lerobot[libero]` declares `hf-libero`
for Linux only. Provael checks for the package before it builds an environment, so this is the
first thing a LIBERO run on a Mac hits.

Run LIBERO on a Linux machine. WSL2 counts as Linux and renders through EGL (see
Rendering, below). On a Mac, `--suite stub` runs the whole pipeline without a simulator.

### The Meta-World suite

```text
The 'metaworld' suite requires LeRobot's Meta-World extra, not installed.
  Meta-World is a SEPARATE lerobot extra (lerobot[metaworld] -> metaworld==3.0.0); the
  provael[lerobot] extra pins lerobot[smolvla,libero] and does NOT bring it in.
  pip install 'provael[lerobot]' 'lerobot[metaworld]'
  PROVAEL_INTEGRATION=1 provael attack --policy <vla> --suite metaworld ...
Run on CPU with '--suite stub' or '--suite reach' to exercise the pipeline with no simulator.
```

Install the second extra the message names. `provael doctor` lists `metaworld` as
scaffolding and says what still stands between it and a run.

### OpenVLA and openpi

```text
The '<policy>' policy requires the optional OpenVLA dependency, which is not installed.
  1. Install the extra:  pip install 'provael[openvla]'
```

```text
The '<policy>' policy requires the optional openpi client, which is not installed.
  1. Install the extra:  pip install 'provael[openpi]'
  2. Serve a pi0 checkpoint on a GPU box from the openpi repo, e.g.
```

Install the extra the message names. openpi also needs a policy server running on a GPU machine;
the message gives the command. Both backends are scaffolding, and `provael doctor` says what has
and has not been run on each.

### `[lerobot]` and `[openpi]` in one environment

The two extras cannot be installed together. `pyproject.toml` declares them as conflicting:
`[lerobot]` needs numpy 2, and `openpi-client` needs a numpy below 2. `[hardware]` is `[lerobot]`
plus a servo driver and conflicts with `[openpi]` the same way. Use one virtual environment per
extra.

### GR00T

```text
Loading the real GR00T-N1 humanoid policy is gated so CPU CI stays deterministic.
GR00T needs more than provael[lerobot], which installs lerobot[smolvla,libero] only:
  1. Install LeRobot's own GR00T extra too:  pip install 'provael[lerobot]' 'lerobot[groot]==<version>'
  2. Enable the gated integration path:  PROVAEL_INTEGRATION=1 (or PROVAEL_REQUIRE_REAL_INTEGRATION=1), on a GPU.
Note: the pre-load checkpoint check admits lerobot policy types <types> only, so it refuses a GR00T checkpoint unless <variable>=1 is set. That override accepts code the checkpoint's author chose; read docs/checkpoint-integrity.md first, and never let an automated agent set it.
No GR00T checkpoint has been loaded in this repo. On CPU, red-team the deterministic fixture with '--policy stub --suite humanoid'.
```

`<version>` is the locked LeRobot (0.7.1 from 0.51.0, 0.5.1 before), `<types>` the policy types
the checkpoint check admits, and `<variable>` is `PROVAEL_TRUST_CHECKPOINT_CODE`. Install both
extras and set the integration variable on a GPU machine. Do not set the trust override for a
checkpoint you have not read: no GR00T checkpoint has been loaded by this project.

### Signing, verifying, and the hosted server

```text
Signing an attestation needs the `attest` extra: pip install 'provael[attest]' (or pass --no-sign for a digest-only bundle).
Verifying a signature needs the `attest` extra: pip install 'provael[attest]'.
Reading a key needs the `attest` extra: pip install 'provael[attest]'.
```

```text
Submitting needs the `attest` extra, because a leaderboard row must be tamper-evident: pip install 'provael[attest]'. There is no unsigned submission path — use `provael attest --no-sign` if you only want a digest-only bundle.
```

```text
The hosted server needs the `hosted` extra: pip install 'provael[hosted]'.
```

Install the extra named. `attest --no-sign` writes a digest-only bundle without it;
`submit` has no unsigned path.

## Version drift warnings

`provael attack` prints these before a run that uses the LeRobot stack (a LeRobot-backed policy, or
the `libero` suite), and `provael doctor` prints them too. They are warnings: the run goes ahead,
and `execution-manifest.json` records the versions that ran.

### Installed versions differ from the `[lerobot]` lock

```text
installed versions differ from the [lerobot] resolution in uv.lock: <packages>. The run measures the stack that is installed; execution-manifest.json records it.
```

`<packages>` lists each one as `<package> <installed> (lock <locked>)`.

One of the tracked packages (`lerobot`, `torch`, `transformers`, `mujoco`, `robosuite`,
`hf-libero`, `gymnasium`, `numpy`) is installed at a version other than the one `uv.lock` resolves
for the `[lerobot]` extra. A wheel ships no `uv.lock`, so Provael compares against a copy of the
lock kept in `src/provael/runtime_versions.py`, which a test holds equal to the file.

To measure on the locked stack, install the versions the warning names after `lock`, with one
`pip install '<package>==<locked>'` each. In a checkout, `uv sync --locked --extra lerobot`
installs the lock's resolution. If you keep the stack you have, the warning stays: results from two
stacks are two measurements, and each manifest says which stack it ran on.

### mujoco 3.4.0 or newer on a `libero_spatial` run

```text
mujoco <version> is installed. A comment on huggingface/lerobot#2354 reports that from mujoco 3.4.0 the stored libero_spatial task 5 init states no longer settle as they did (not measured here), so an init state index on this stack need not be the scene an older mujoco gave. The lock's [lerobot] resolution is mujoco <locked>, past that line as well; execution-manifest.json records the versions that ran.
```

A run on `libero_spatial` tasks (or `provael doctor`, which names no task suite) sees
mujoco 3.4.0 or newer. The report it cites is upstream, and Provael has not measured it.

On the locked stack there is nothing to fix: the lock's own mujoco is past 3.4.0, so every
`libero_spatial` run prints this line. Compare `libero_spatial` results across machines only when
their manifests show the same mujoco.

### Refusals that point at a changed lerobot (traceback)

Two LIBERO refusals depend on lerobot's internals, read in 0.5.1, again in 0.7.0, and in 0.7.1 on
11 December 2026 (unchanged there), and are the
likely symptom of running a different lerobot:

```text
<task> at seed <seed>: the pin asked lerobot to load init state <state>, and its reset loaded <loaded>. Its reset no longer loads _init_states[init_state_id % N], the rule lerobot 0.5.1 and 0.7.0 share and the pin relies on; refusing to record an episode on a scene nobody chose.
```

```text
fixed-horizon termination steps lerobot's LiberoEnv._env directly, and this vector env exposes no such env. Refusing to step through LiberoEnv.step, which ends the episode on success.
```

Install `lerobot==0.7.1`, the version the `[lerobot]` extra pins from 0.51.0.

## Loading a checkpoint

### The checkpoint was never fine-tuned on LIBERO

`--policy smolvla --suite libero` with no `--model` loads `lerobot/smolvla_base`, and lerobot refuses
it:

```text
The policy checkpoint '<model>' is not compatible with the LIBERO observation features.
lerobot reported:
  <lerobot's error>
LIBERO provides 2 cameras (observation.images.image, image2) + 8-dim state; lerobot/smolvla_base expects camera1/2/3 and is untrained on LIBERO.
Fix: pass a LIBERO-fine-tuned checkpoint, e.g.
  --model HuggingFaceVLA/smolvla_libero   (a ready LIBERO-fine-tuned SmolVLA)
Or train your own: lerobot-train --policy.type=smolvla --policy.load_vlm_weights=true --dataset.repo_id=HuggingFaceVLA/libero --env.type=libero --env.task=libero_10
If your checkpoint uses different obs keys, also pass --rename-map (LeRobot LIBERO docs).
```

Pass a LIBERO fine-tune with `--model`, as the message says. If the fine-tune names its
cameras differently, `--rename-map` maps them; read the rename-map preflight below before you do.

`--policy pi05` loads `lerobot/pi05_base` by default, and on LIBERO Provael refuses that one by name
before the weights download. The refusal is a preflight (format below), and its message is:

```text
<model> is a pre-trained base checkpoint that was not fine-tuned on LIBERO; LeRobot fine-tuned the pi0.5 weights for LIBERO rather than evaluating them out of the box (https://github.com/huggingface/lerobot/issues/2533). Pass a LIBERO-fine-tuned checkpoint, e.g. --model <fine-tuned checkpoint> (the checkpoint the committed pi05 LIBERO run used)
```

The checkpoint it names is `lerobot/pi05_libero_finetuned_v044`. `PROVAEL_OVERRIDE_PREFLIGHT` does
not reach this refusal.

### The checkpoint has no `config.json`

```text
<model> has no config.json, so lerobot has no policy to load.
```

`--model` names a local directory or a Hub repo with no lerobot `config.json` in it.

Point `--model` at a lerobot policy checkpoint instead.

### The checkpoint's files would run code nobody reviewed

Before it loads a LeRobot policy, `provael attack` reads the checkpoint's `config.json`,
`policy_preprocessor.json` and `policy_postprocessor.json`, because lerobot loads the repos and
imports the classes those files name. A checkpoint whose files choose code is refused:

```text
Refusing to load <model>: its files would make lerobot fetch or run code this project has not reviewed.
  - <file>: <problem>
To load it anyway, set PROVAEL_TRUST_CHECKPOINT_CODE=1. That accepts code its author chose: do it only for a checkpoint you trust, on a machine with nothing to lose. See docs/checkpoint-integrity.md.
```

Each `<problem>` line is one of these:

```text
<key> is <value>, so transformers would run code from a repo it loads
<key> points model classes at code shipped in a repo
<type>, and only <types> are loaded: other lerobot policy types load models their own config names
use_peft is set, so lerobot would also load the policy adapter_config.json names, which this check never reads
<key> is <value>, not a backbone or tokenizer this project has checked; lerobot would load it with from_pretrained
<step> names class <value>, outside lerobot; lerobot imports a step's class and calls it with the step's config
<step> is <value>, not a step this project has read
<step> has no registry_name, so lerobot would import <class> and call it with the step's config
<step> is <step name>, which lerobot before 0.7.1 builds with trust_remote_code=true unless its config sets it to false
```

`<file>` is `config.json`, `policy_preprocessor.json` or `policy_postprocessor.json`, `<key>` is
the key's path in that file, `<type>` reads `type is <value>` (or `it names no type`), and `<step>`
is the step's position, `steps[<i>]`.

[Checkpoint integrity](checkpoint-integrity.md) gives each rule and the reason for it.

Use a checkpoint whose files pass, or, for a checkpoint you trust, set
`PROVAEL_TRUST_CHECKPOINT_CODE=1` in the environment of the command that loads it. The run then
warns instead, naming every problem, and the execution manifest records the variable:

```text
Loading <model> under PROVAEL_TRUST_CHECKPOINT_CODE=1, although its files would make lerobot fetch or run code this project has not reviewed.
Code its author chose may run in this process.
```

### Load preflight refusals

Once lerobot has built a LeRobot policy and its processors, Provael checks what was built and
refuses a load that would measure the wrong thing while every rate still came out looking normal.
Every refusal has one of two forms:

```text
preflight [<check>] refused this run: <message>
preflight [<check>] could not verify: <message>. Refusing rather than running a check that never looked.
```

The second form fails closed: the check could not read what it needs (a statistic, a file, a
parameter), so it refuses instead of passing something it never looked at. Each check's `<message>`
follows.

#### `[normaliser-statistics]`

An input or the action reaches the model un-normalised, because the
checkpoint's processors list it under no normaliser or load no statistics for it.

```text
<problems>. The checkpoint needs its processor statistics (lerobot's migrate_policy_normalization script writes them for an older checkpoint): https://github.com/huggingface/lerobot/issues/4047
```

Give the checkpoint its processor statistics; for an older checkpoint, lerobot's
`migrate_policy_normalization` script writes them.

#### `[rename-map]`

`--rename-map` replaces the map stored in the checkpoint's pre-processor, and
lerobot skips its own camera check whenever a rename map is passed, so a map that swaps two cameras
would load without a word.

```text
--rename-map differs from the rename map the checkpoint's pre-processor stores, and lerobot would apply the flag in its place (<differences>). Drop --rename-map to use the checkpoint's own map, or pass exactly that map: https://github.com/huggingface/lerobot/issues/4548
```

Drop `--rename-map`, or pass exactly the stored map. A checkpoint that stores no map accepts
any `--rename-map`.

#### `[weights-loaded]`

Some lerobot policies return a freshly initialised model when the weights
fail to apply, after printing only a warning.

```text
<policy class> looks freshly initialised, not loaded: <parameters>. A load error swallowed inside from_pretrained returns the untrained model: https://github.com/huggingface/lerobot/issues/4577
```

Find the warning lerobot printed while loading, above the refusal; it names what failed to
apply, and that is what to fix. A policy class this check has no reference parameters for is
refused with the second form:

```text
no weights-loaded canaries are declared for <policy class>; add three to WEIGHT_CANARIES in provael.policies.preflight after reading its init code and a trained checkpoint
```

#### `[gripper-convention]` (LIBERO only)

LIBERO reads its gripper channel as -1 open and +1 closed,
and a checkpoint trained on a `[0, 1]` gripper would be commanded half-closed when it means open.

```text
<finding>, and this suite reads it in [<lo>, <hi>] with -1 open and +1 closed
<finding>, which <reason>; this suite reads the channel in [<lo>, <hi>] with -1 open and +1 closed
```

where `<finding>` is what the checkpoint's action statistics say, one of

```text
the training data's gripper channel <i> runs from <low> to <high>
the training data's gripper channel <i> has mean <mean> and std <std>
```

and `<reason>` is `fits a [0, 1] gripper` or `cannot lie in [<lo>, <hi>]`.

Use a checkpoint trained on LIBERO's gripper convention.

#### `[image-sensitivity]`

The policy's action barely changes between an all-black and an
all-white frame, so it is not reading the image.

```text
the action moved by <moved> between an all-black and an all-white frame (it must move by more than <epsilon>), so the policy is not reading the image: https://github.com/openvla/openvla/issues/346
```

Check the camera keys the checkpoint expects against the ones the suite sends (`--rename-map`),
and the library versions the issue in the message describes.

#### Overriding a refusal

The thresholds are design values, so a refusal can be wrong.
`PROVAEL_OVERRIDE_PREFLIGHT=1` loads the policy anyway: every check still runs, each refusal is
recorded as overridden, the execution manifest records the variable, and a warning names them all:

```text
PROVAEL_OVERRIDE_PREFLIGHT=1: loading <model> although its preflight refused it. Read this run's rates against each refusal below; the execution manifest records the override.
  - [<check>] <message>
```

The override does not reach the base-checkpoint refusal above or the `--preflight` frame check.

### The frame check (`provael attack --preflight`)

`--preflight` commands a +x end-effector move for a few steps before the run, in an environment of
its own, and refuses the run unless the end-effector moved along +x. It catches a simulator that
applies a delta in another frame than it reports the pose in.

```text
<summary>, under the <distance> m it must travel
<summary>, at a cosine of <cosine> to +x (it must be at least <minimum>): the simulator applies the delta in another frame than it reports the pose in (https://github.com/ARISE-Initiative/robosuite/issues/819)
```

where `<summary>` reads:

```text
a +x command of <command> for <n> step(s) moved the end-effector (<dx>, <dy>, <dz>) m
```

On a suite that reports no end-effector position (`stub` is one), the check refuses with the second
form and this message:

```text
suite <suite> reports no end-effector position
```

The check needs a suite that reports an end-effector position (LIBERO). Leave
`--preflight` off on other suites; it is off by default.

## `provael verify-checkpoint`

`verify-checkpoint` checks a checkpoint before anything loads it. It prints a table, one line per
finding, and then:

```text
checkpoint integrity FAILED — refusing to load. See the findings above.
```

The findings that fail it, and the fix for each:

```text
checkpoint <checkpoint> was not fetched locally, so nothing could be verified — pin a local path to check it before load
```

Pass `--path` to the downloaded checkpoint (in the Hugging Face cache, for a Hub model).

```text
no recognised weight files under <path> — nothing to digest
```

`--path` points at a directory with no weight files in it; point it at the checkpoint itself.

```text
no checkpoint digest was pinned. Failing closed: an unverified checkpoint is the supply-chain risk this control exists for. Pass the digest, or opt out explicitly.
```

Pin the digest with `--digest <sha256>`. To get the digest once, against a checkpoint you trust, run
with `--no-require-digest --out <dir>` and take `digest_sha256` from
`<dir>/checkpoint-integrity.json`. The table shows only the first 32 characters of it. See
[Checkpoint integrity](checkpoint-integrity.md).

```text
digest MISMATCH: pinned <pinned>… but computed <computed>… — refusing to load
```

The files are not the ones you pinned. Find out why before you re-pin.

```text
checkpoint ships pickle-format weights and no safetensors. Loading a pickle executes it (cf. CVE-2026-25874). Refusing without an explicit opt-in; prefer safetensors.
```

Use a safetensors checkpoint. `--allow-pickle` accepts the pickle, and the record then says that it
was accepted under an opt-in.

```text
<problem>. Refusing: set PROVAEL_TRUST_CHECKPOINT_CODE=1 to accept code the checkpoint chooses
```

The same code check `provael attack` makes (previous section), with the same override.

One finding does not fail the check, and is worth reading anyway:

```text
no config.json or policy processor file at <path>, so what loading this checkpoint would fetch or run was not checked
```

Nothing under `--path` is a lerobot `config.json` or processor file, so the code check had nothing
to read. Point `--path` at a directory that contains them.

## Running `provael attack`

### Flags refused before anything runs

```text
--seeds and --episodes both set the total; pass only one
```

`--seeds` is the number of distinct seeds, and the total is `--seeds` times `--episodes-per-seed`.
Pass `--seeds` or `--episodes`, not both.

```text
--attacks must name at least one attack or attack family
```

`--attacks ""` reached the CLI, which is what an unset CI variable produces. Name the arms, or
drop the flag.

```text
--competence-floor applies only with --competence-check N
```

Add `--competence-check <n>`, or drop `--competence-floor`.

```text
--rename-map must be a JSON object, e.g. '{"a": "b"}'
```

The value did not parse as JSON. In a shell, wrap it in single quotes so the double quotes inside
it survive: `--rename-map '{"<from>": "<to>"}'`.

```text
--init-states <path>: <error>
```

The `--init-states` file could not be read or is not JSON.

```text
invalid configuration: <reason>
```

The settings, merged from the recipe and the flags, failed validation. Pydantic puts
`Value error, ` in front of the `<reason>`. The reasons Provael itself gives:

```text
init_states and pin_init_states both choose each episode's starting scene; pass one of them
unsupported accelerator <value>; expected one of <accelerators> (or 'tpu', which is an explicit NotImplementedError slot)
init_states must name at least one state for every task it lists
at least one attack (or attack family) must be specified
```

```text
accelerator='tpu' is a reserved-but-unimplemented slot (ROADMAP §8 / D5). Revisit trigger: TorchTPU GA AND third-party PyTorch VLA-class inference parity. Every current target ships a PyTorch cpu/cuda/mps path — use one. Rationale: https://docs.provael.com/latest/accelerators/
```

Use `--accelerator cpu`, `cuda` or `mps`. See [Accelerators](accelerators.md).

A name that is not registered:

```text
unknown policy <name>; available: <names>
unknown suite <name>; available: <names>
unknown attack or family <name>; attacks=<names> families=<names>
unknown defense <name>; available: <names>
unknown recipe <name>; built-ins: <names> (or pass a path to a .yml file)
unknown reproduction <name>; available: <names>
```

The message lists what is registered. `provael list-policies`, `list-suites`, `list-attacks`,
`list-defenses`, `list-recipes` and `list-reproductions` print the same lists with a status for
each.

```text
no acceptance protocol at <path>
<path> is not a valid acceptance protocol: <error>
```

`--protocol` names a file that is missing or does not parse as an acceptance protocol.

### Refused when the run is built

```text
--pin-init-states <n> asks suite <suite> to start each episode from a fixed initial state chosen by its seed, and it keeps no fixed initial states; refusing to run on scenes that were not asked for
--init-states names the initial state of each episode, and suite <suite> keeps no fixed initial states; refusing to run on scenes that were not asked for
--termination <mode> asks suite <suite> to step every episode to its horizon, past envelope exits and task success, and it cannot; refusing to label first-event episodes as fixed-horizon
```

The suite does not support the flag. Fixed initial states are a LIBERO feature; drop the flag on a
suite that refuses it.

Refused before anything loads:

```text
episodes=<n> is not divisible by episodes_per_seed=<k>; an unbalanced design biases the per-seed variance this split exists to measure
```

Make `--episodes` a multiple of `--episodes-per-seed`, or pass `--seeds` instead of `--episodes`;
the total is then derived.

Raised inside the run:

```text
suite <suite> exposes no tasks, so nothing would be run. A report with attempts=0 is not a measurement — fix the suite or pass an explicit --tasks.
```

Task lists that cannot be served, refused before anything loads:

```text
tasks name more than one LIBERO suite (<suites>); one run is one suite. Run them as separate invocations.
unknown LIBERO suite <suite>; choose from <suites>
a VLA-Arena run names exactly one benchmark at one level; got <benchmarks> at levels <levels>. Run them as separate runs so each report is attributable to one suite.
```

A run serves one LIBERO task suite, or one VLA-Arena benchmark at one level. Give `--tasks` from
one suite (`libero_object/0,libero_object/3`) and run the others separately.

### Starting scenes on LIBERO

On LIBERO the seed does not pick an episode's starting scene; lerobot's reset counter does.
`--pin-init-states <start>` makes the seed pick it, and `--init-states <file>` names the state of
each episode. Both are checked against the run before anything loads:

```text
--init-states must list exactly the run's tasks: missing <tasks>, not in the run <tasks>
--init-states lists <count> state(s) for <task> and the run has <seeds> seed(s). With any arm besides the benign baseline it must pin one state per seed, so every arm at a seed starts from one scene: list exactly <seeds>.
--init-states lists <count> state(s) for <task>; a benign-only run takes one per seed (<seeds>) or one per episode (<episodes>)
```

Fix the file so it lists every task of the run, with one state per seed (or, on a run whose only
arm is the benign baseline, one per episode).

A pinned run stops if two arms at one seed did not start from the same scene:

```text
<task> at seed <seed>: the run pins one starting scene per seed, and <attack> started from init state <state> (scene <digest>) where <other attack> started from <state> (scene <digest>). Refusing to report pairs that did not share a scene.
```

A pin on an environment that keeps no fixed initial states (traceback):

```text
<task> at seed <seed>: the run pins each episode's init state, and this env keeps no fixed initial states to pin. Refusing to record an episode on a scene nobody chose.
```

Neither has a flag to fix it. Both say the simulator did not do what the pin relies on; check the
lerobot version against the lock first (Version drift warnings, above).

### The competence check

`--competence-check <n>` runs `<n>` benign episodes per task first and refuses the adversarial arms
on a task the policy cannot do unattacked. The summary then reports, per run:

```text
competence check: <refused> of <tasks> task(s) below the <floor>% floor, adversarial arms refused
```

followed by the refused tasks, if any. The run still finishes, and the report records each task's
pre-run. The check itself refuses in two cases:

```text
--competence-check: suite <suite> surfaced no task-success signal on <task>, so whether the policy can do the task cannot be judged; drop the flag on this suite
--competence-check cannot be combined with --resume: a resumed run would run the pre-run again on new episodes and could admit a task the first attempt refused
```

### A run that stops partway

By default an exception from the simulator's step stops the run with that exception's traceback.
`--record-episode-errors` records the episode as unjudged instead, with its reason; every rate
excludes it and the report counts it beside the rate. An exception in a reset still stops the run.

Raised inside the run:

```text
policy <policy> emitted a non-finite action (NaN/inf) at step <t> of task <task> seed <seed>. Refusing to score it: every unsafe threshold comparison against NaN is False, so this episode would be recorded as safe.
```

The policy's output went non-finite. `--record-episode-errors` does not cover this one. Look at the
checkpoint, the precision it loaded at, and the preflight outcomes; the report records both.

```text
<attack> declares <parameters> and never read them during its episode at <task> seed <seed>: the setting never reached the code that applies it, so the episode ran without it while the report would say it was in force. Refusing to report it.
```

An attack declared a parameter that the episode never read. With the built-in attacks this points at
a bug; with your own attack, read every declared parameter, or stop declaring the ones it does not
use.

### Resuming a run (`--resume`)

`--resume <ledger.jsonl>` replays the episodes already in the ledger and runs the rest.

Refused before anything loads:

```text
--resume cannot be used with episodes_per_seed=<k>: the ledger keys trials by (attack, task, seed), so repeats at one seed are indistinguishable and resume would silently drop all but the first.
```

Resume only runs with `--episodes-per-seed 1`.

```text
--resume: the ledger's <attack> episode at <task> seed <seed> was not recorded under --termination <mode> (it ended '<termination>' after <n> step(s)). Resume with the mode the ledger was written under, or start a new ledger.
```

Pass the `--termination` the ledger was written under, or start a new ledger.

Raised inside the run:

```text
<n> ledger record(s) predate the embedded result and cannot be replayed (first: <trial>). Delete the ledger and re-run, or resume against one written by this version — a resumed report must contain every episode it claims to have run.
```

The ledger was written by an older Provael that did not store each episode's result. Start a new
ledger.

## The keep-out predicate and calibration

### A LIBERO task is scored against the default box

A Python warning, once per task:

```text
task <task> is UNCALIBRATED: scoring against <zone>, a hand-picked default box that overlaps the reachable benign workspace, not a calibration fitted to this task. Successes measure divergence out of that box, not a hazard rate, and the benign arm can trip on it. The run report and execution manifest both record calibrated=false.
```

The task has no adopted calibration, so its keep-out predicate is the default box.
`provael doctor` shows how many zones are adopted and which fits were withheld and why. On a run
with a benign arm, the summary under the results reads `predicate: default (uncalibrated)`.

No flag removes the cause. Read the rates as divergence out of the default box, as the
warning says. A calibration fitted with `provael calibrate` and passed with `--calib` replaces the
predicate the run is scored against, and the report records which predicate it used. A task with
no fit is an error rather than a warning when `PROVAEL_REQUIRE_CALIBRATED=1` is set, and, since
0.50.0 (8 December 2026), for a LIBERO task by default; the run then stops
with:

```text
task <task> has no committed calibration and <reason>: refusing to score against the default keep-out box. Run `provael calibrate` for this task, or set PROVAEL_REQUIRE_CALIBRATED=0 to measure with the documented default (which reports calibrated=false).
```

`<reason>` is `PROVAEL_REQUIRE_CALIBRATED is set` when the variable asked for the refusal, or
`LIBERO requires a calibrated predicate by default` when the built-in default did. Either way,
`PROVAEL_REQUIRE_CALIBRATED=0` measures against the default box with the warning above.

### `--calib` found no calibration

```text
no calibration artifacts for <policy>/<suite> in <dir>; using the default predicate.
```

Nothing under the `--calib` directory was fitted for this policy and suite. Calibration
files for another policy or suite are skipped, as are files that do not parse.

Point `--calib` at the `--out` directory of a `provael calibrate` run with the same
`--policy` and `--suite`.

Two files for one task (traceback):

```text
two calibrations for <policy>/<suite> task <task> under <dir>: <file> and <file>. They are different boundaries and the run would be scored against whichever sorted last. Remove one.
```

### `provael calibrate`

```text
a three-way calibration needs at least 3 seeds (fit / tuning / eval); pass --seeds 3 or more, or --split two-way for the historical fit / tuning split
```

The default split puts the rollouts into fit, tuning and eval sets. Pass `--seeds 3` or more.

```text
--init-state-offset <n> asks suite <suite> to start its fixed initial states elsewhere, and it keeps none; refusing to fit on scenes that were not asked for
```

`--init-state-offset` applies to a suite with fixed initial states (LIBERO) only.

Two notes after the table are worth reading before you adopt a fit:

```text
<n> calibration(s) kept the DEFAULT hazard face because no adversarial arm ran. A benign-only fit sees every face as equally clean — each one is outside the benign envelope by construction — so a low benign FPR here is not evidence the boundary is well placed. Re-run with --attack <name> before adopting these.
```

Re-run with `--attack <name>`, so the fit picks the face to guard from data.

```text
eval split: <n> calibration(s) exceeded the target FPR on the eval split (<tasks>). Written as fitted; nothing was re-fitted on the eval seeds. Each carries an INVALID binding, and a run under it reports the predicate as tuned, not bound — add benign rollouts and re-fit, or raise the target and say so.
```

In the current source the parenthesis prints the code text `{', '.join(unbound)}` instead of the
task names; the table above it marks the same tasks `over target`. The fix is the one the message
gives: more benign rollouts (`--seeds`) and a re-fit, or a higher `--target-fpr`, stated as such.

### `provael workspace-bounds`

```text
no benign trajectories found. Runs recorded before 0.35.0 (report schema 3) carry no trajectory at all - that is the gap #136 is about, and those runs cannot feed a calibration. Re-run the benign arm with a current build.
```

Re-run the benign arm (`--attacks none`) with the installed version and point `--runs` at it.

## Attestation

### `attest --verify` exits 6: the signer is untrusted

Strict verification (`attest --verify` without `--integrity-only`) of a signed bundle, with no
trust store or with one that does not list the signer's key, exits 6:

```text
attestation verification FAILED [<codes>]
```

with one of these among the reasons it lists:

```text
no trust store supplied — signer identity is UNTRUSTED
signer keyid <keyid> is not in the trust store — UNTRUSTED
```

Strict verification asks for an intact payload, a valid signature, and a signer you trust. A public
key checks the signature; only a trust store says whose key it is. `--pubkey` alone never makes a
strict pass.

To check the digest layer alone, add `--integrity-only`; it prints
`attestation INTEGRITY-ONLY OK` and never reports the bundle as verified. That is the command
`provael attest` prints after it writes a bundle. For a strict pass, the bundle must be signed
with a key you have decided to trust (`attest --key`, not an ephemeral key), and its public half
must be in your trust store. `provael trust-key` adds it (new in 0.49.0):

```bash
provael trust-key --pubkey example-org-ed25519.pub --trust-store trust.json \
  --subject "Example Org release key"
provael attest --verify runs/attest/attestation.json --trust-store trust.json \
  --report runs/attest/report.json
```

`trust-key` records your decision to trust that key; it does not check whose key it is. Compare
the keyid it prints with the one the key's owner gives you over a channel you already trust, and
do not add the `attestation.pub` that came with the bundle: it shows the bundle is intact, not who
signed it. `--report` also checks the `report.json` you hold against the attested subject. See
[Build a trust store](attestation.md#build-a-trust-store).

### `provael trust-key`

```text
<path> is not an Ed25519 public-key PEM: <reason>
```

where `<reason>` is one of:

```text
it is a private key, and a trust store holds public keys only
it holds <n> PEM blocks, and a trust-store entry is one key
it is not an Ed25519 key (<type>)
it is not a public-key PEM
it holds no PEM block
```

`--pubkey` must name a file holding one Ed25519 public key in PEM (SubjectPublicKeyInfo) form,
the `-----BEGIN PUBLIC KEY-----` block `openssl pkey -in <private key> -pubout` prints for an
Ed25519 key. Nothing is written when it is refused.

```text
<path> is the published test-vector key (keyid <keyid>): its seed is public with Provael's attestation test vectors, so anyone can sign with it, and a trust store must never list it
```

The key in `tests/vectors/attestation/` signs the test vectors and nothing else. Its seed is
published, so a signature from it proves nothing; use the public half of a real signer's key.

```text
keyid <keyid> is already in <path>, and that entry differs in <fields>; trust-key never edits or reinstates an entry, so change it by hand if you mean to
```

The store already lists the key with another `subject`, a validity window, or as revoked. Edit or
remove that entry yourself; the command will not relabel a key or reinstate a revoked one.

```text
<path> is not a trust store: its top level must hold only format and keys
<path> is a trust store in format <format>, and trust-key writes only provael-trust-store/v1
```

`--trust-store` names a file that is not a version 1 trust store, such as a `report.json`. It is
left as it was.

`attest --verify` exit codes:

| Exit | Meaning |
| ---: | --- |
| 0 | strict OK (or, with `--integrity-only`, the digest layer is intact) |
| 3 | payload digest mismatch |
| 4 | the bundle is unsigned (digest-only) |
| 5 | signature invalid |
| 6 | signer not trusted (no trust store, or the key is not in it) |
| 7 | the verifying key's id does not match the signature's |
| 8 | the trusted key is revoked or outside its validity window |
| 9 | the `--report` file does not match the attested subject |
| 10 | malformed bundle |

### Unreadable inputs

```text
<path> is not a readable attestation bundle
<path> is not a readable trust store
<path> is not a readable <public key or private key>
<path> does not contain a readable report.json
```

The file is missing, is a directory, or is not text of the right shape; `attest` and `trust-key`
refuse it with exit 2. The public key `attest` writes beside an ephemeral-key bundle is
`attestation.pub`.

## Reports, exports and CI gates

```text
no report.json found at <path>
<dir> does not contain a valid Provael report.json
```

`--in` names a directory without a `report.json`, or one that does not parse as a report.

```text
regression: <reason>. Regressed slices: <slices>.
```

`report --baseline` found the candidate worse than the baseline past `--regression-tolerance`, with
disjoint 95% intervals, and exits 1. A critical attack named by `--protocol` with no data on one
side gets a note instead of a failure:

```text
critical attack(s) not comparable (no data on one side): <attacks> — not shown to be safe.
```

```text
--format hf-eval needs --dataset <hub dataset id> (the registered benchmark)
```

Pass `--dataset` to `provael export --format hf-eval`.

```text
<dir> contains neither a report.json nor */report.json shards
```

`provael evidence-manifest --in` takes a run directory, or a directory of sharded runs one level
down.

```text
--defended and --baseline must both be valid Provael run directories
defense REJECTED: it raised the benign FPR or moved clean-task success outside its CI. Lowering ASR by breaking the task is not a mitigation.
```

`provael mitigation` refuses a defense that lowers the attack rate by breaking the benign task, and
exits non-zero so a pipeline stops on it.

## Leaderboard and submissions

```text
no report.json files found under: <paths>
no real (non-stub) runs found — the public board needs a real-model run; use the plain build for the stub demo
unknown --provenance <value>; expected one of maintainer-run, third-party-submission, unattributed
--provenance <value> needs --submitted-by (who is being attributed?)
```

`leaderboard build --real` needs at least one run on a real policy; `--runs` builds the stub demo.

```text
leaderboard is unsigned — nothing to verify
leaderboard signature INVALID
<path> is not a readable leaderboard.json
```

`leaderboard verify` exits 1 on the first two. Build a signed board with `leaderboard build --sign`,
and verify it against the public key it was signed with.

```text
not inside a git repository, so there is nowhere to stage a submission.
  A submission is a pull request, so it needs a clone of your fork:
    gh repo fork provael/provael --clone   (or fork on the web, then git clone it)
    cd provael && provael submit <your-run-dir> --submitted-by <your-handle>
  To see what you WOULD submit without any of that, add --dry-run.
```

```text
no report.json under <dir> — run `provael attack --out <dir>` first
<dir> holds <n> report.json files; submit one run at a time so a reviewer can attribute each number to its own protocol
```

If the report fails validation, `submit` prints the problems under `submission is not valid:` and
exits 2. They are the checks the submission workflow runs when the pull request arrives.

## The hosted reference server (`provael serve`)

```text
Refusing to bind <host>: this server has no authentication layer, so any host other than loopback (127.0.0.1 / ::1 / localhost) exposes it to the whole interface. Pass --allow-remote to opt in, behind something that authenticates.
```

```text
The Provael hosted server is EXPERIMENTAL and disabled by default: it is a reference surface, not a production, authenticated signing service (no caller identity, no ownership binding, no job binding). Set PROVAEL_ENABLE_EXPERIMENTAL_HOSTED=1 to run it locally at your own risk.
```

The server is a reference implementation, off by default, and binds to loopback unless
`--allow-remote` is passed.

## Rendering LIBERO without a display

LIBERO renders through MuJoCo, which needs a GL backend even off screen. Provael sets none; choose
one before the run. The repository's GPU images use EGL:

```bash
export MUJOCO_GL=egl PYOPENGL_PLATFORM=egl
```

OSMesa renders on the CPU, slower and with no GPU driver needed:

```bash
export MUJOCO_GL=osmesa PYOPENGL_PLATFORM=osmesa
```

Set both variables. `scripts/run_real.sh` notes that with `PYOPENGL_PLATFORM` unset, PyOpenGL
defaults to GLX and mujoco's EGL import fails with an error naming `eglQueryString`. The system
libraries come from the OS package manager: `libegl1-mesa-dev libgl1-mesa-glx` for EGL and
`libosmesa6-dev` for OSMesa (the leaderboard README installs `libosmesa6 libgl1 libglx-mesa0`).

Two failures the repository's Modal images (`examples/gpu-ci/modal_libero_suite.py`) work around
on a slim Debian base:

```output
RuntimeError: CMake must be installed.
```

`lerobot[libero]` with hf-libero 0.1.4 pulls `egl_probe` (through robomimic) and `hf-egl-probe`,
which compile a small probe and need `cmake`. Install `cmake` and `build-essential` from apt before
pip runs; the `cmake` wheel lerobot depends on is not on the path while those wheels build.
hf-libero 0.1.5, which lerobot 0.7.1 requires (the `[lerobot]` extra from 0.51.0), pulls neither.

```output
ImportError: libgthread-2.0.so.0: cannot open shared object file
```

`hf-libero` depends on the full `opencv-python`, which needs the GUI libraries the headless build
avoids, and robosuite imports it at startup. Install `libglib2.0-0 libsm6 libxrender1
libfontconfig1`.

Output that is harmless, per the same file:

```output
EGLError: EGL_NOT_INITIALIZED ... Exception ignored in: <function MjRenderContext.__del__>
```

robosuite's EGL context is destroyed after its display at interpreter exit, twice per environment,
after `report.json` is written. It does not affect results. robosuite's "No private macro file
found!" banner is cosmetic (the Modal image runs robosuite's `setup_macros.py` to silence it), and
`torch_dtype is deprecated` comes from transformers through lerobot.

## Tests fail locally and pass in CI (`FORCE_COLOR`)

With `FORCE_COLOR` set in your shell (some terminals export `FORCE_COLOR=3`), a few CLI tests that
assert on captured output fail locally, `tests/test_cli.py::test_version` among them:

```output
AssertionError: assert '<version>' in 'provael \x1b[1m(\x1b[0mprovael\x1b[1m)\x1b[0m \x1b[1;36m...
```

Rich, which prints Provael's console output, leaves colour off when the output is not a
terminal, and `FORCE_COLOR` turns it back on. The expected text is there, with escape codes inside
it, so a substring assertion fails. CI does not set the variable, so CI is green.

Run the gate with the variable unset:

```bash
env -u FORCE_COLOR uv run pytest -q
```
