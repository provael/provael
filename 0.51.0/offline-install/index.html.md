# Offline and air-gapped install

The CPU core needs no network once it is installed: a stub run opens no connection
([privacy and network use](https://docs.provael.com/latest/privacy/) lists every call the package can make). This page moves the
install itself across an air gap, two ways, and then lists what a real-policy run must bring with
it.

Throughout, `X.Y.Z` is the release you intend to run. Use the same one on both sides.

## Before you start

Do the download on a connected machine with the **same operating system, CPU architecture and
Python minor version** as the air-gapped target (CI tests Python 3.12 and 3.13). Several
dependencies (`numpy`, `pydantic-core`, `pillow`, `pyyaml`) ship compiled wheels per platform, and
pip picks wheels and evaluates the lock's platform markers for the machine it runs on. A wheelhouse
downloaded on a Mac will not install on a Linux server.

## Route 1: a wheelhouse built from the lock

On the connected machine, in a checkout of the release tag. `uv export` turns `uv.lock` into a
requirements file with a sha256 hash for every archive, so pip refuses anything that does not
match the lock:

```bash
git clone https://github.com/provael/provael && cd provael
git checkout vX.Y.Z
uv export --locked --no-dev --no-emit-project --format requirements.txt \
  --output-file requirements.txt
python3.12 -m pip download --only-binary=:all: -r requirements.txt -d wheelhouse
python3.12 -m pip download --no-deps provael==X.Y.Z -d wheelhouse
```

Add `--extra attest` to the `uv export` line if you will sign attestations on the target; it adds
`cryptography` and its two dependencies. Before you carry the Provael wheel across, check it
against its release signature as
[SECURITY.md describes](https://github.com/provael/provael/blob/main/SECURITY.md#verifying-a-release).

Copy `requirements.txt` and `wheelhouse/` to the target, then:

```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install --no-index --find-links wheelhouse -r requirements.txt
pip install --no-index --find-links wheelhouse --no-deps provael==X.Y.Z
provael doctor --offline
provael attack --recipe quick --out runs/quick
```

The first `pip install` runs in hash-checking mode because every line of the file carries a hash.
`doctor` without `--offline` would try PyPI, wait up to six seconds and print "unavailable";
`--offline` skips that.

What was run for this page (6 December 2026, on `main`, macOS arm64, Python 3.12.7,
uv 0.9.18): both `uv export` commands, with `--offline`; a wheel built from the checkout with
`uv build --offline --wheel`; an install of the exported requirements and that wheel into a fresh
virtual environment from uv's local cache with `uv pip install --offline --require-hashes`; then
`provael doctor --offline` and `provael attack --recipe quick` in it, which wrote `report.json`,
`report.md` and `execution-manifest.json`. The two `pip download` lines need the network and the
`pip install --no-index` lines need a wheelhouse they fill, so neither was run here; they are pip's
documented flags, used as documented.

## Route 2: the container image

The image on GitHub's container registry is the CPU core, built from the `Dockerfile` in this
repository, for `linux/amd64` and `linux/arm64`. It is tagged with each release's version and with
`latest`; use the version tag, so the tarball says what it holds. On the connected machine:

```bash
docker pull --platform linux/amd64 ghcr.io/provael/provael:X.Y.Z   # or linux/arm64, to match the target
docker save -o provael-X.Y.Z.tar ghcr.io/provael/provael:X.Y.Z
sha256sum provael-X.Y.Z.tar > provael-X.Y.Z.tar.sha256
```

Carry both files across. On the target:

```bash
sha256sum -c provael-X.Y.Z.tar.sha256
docker load -i provael-X.Y.Z.tar
mkdir -p runs
docker run --rm --network none --user "$(id -u):$(id -g)" \
  -v "$PWD/runs:/home/provael/runs" \
  ghcr.io/provael/provael:X.Y.Z attack --recipe quick --out runs/quick
```

`--network none` gives the container no network interface, so the run itself shows it needs none.
The image's own user is uid 10001 and its working directory is `/home/provael` (see the
`Dockerfile`). `mkdir -p runs` makes the mounted directory yours before Docker can create it as
root, and `--user` runs the container as you, so it can write the report there and the report
outlives `--rm`. The image is not signed today: the checksum covers the transfer, not the origin.
None of the Docker commands was run for this page, because each needs the image download.

## What a real-policy run must pre-fetch

This part covers the `[lerobot]` extra: SmolVLA or π0.5 on the LIBERO simulator, on Linux with a
GPU. **This project has not run it on an air-gapped machine.** The list below comes from what the
code loads, and the last step tells you how to find a gap while you still have a network.

### 1. The Python packages

The same export, with the extra (this command was run for this page):

```bash
uv export --locked --no-dev --no-emit-project --extra lerobot --format requirements.txt \
  --output-file requirements-lerobot.txt
```

`--only-binary=:all:` does not work for this one. Three packages in the export publish only a
source archive: `antlr4-python3-runtime`, `bddl` and `docopt` (read from `uv.lock` on
11 December 2026). Build their wheels with `pip wheel` on a connected machine that matches the
target. Before the lerobot 0.7.1 pin, whose hf-libero 0.1.5 dropped them, the export also held
`egl-probe`, `hf-egl-probe` and `robomimic`, and the first two compile a probe in their build step,
which needs `cmake` and a C++ compiler (`examples/gpu-ci/modal_libero_suite.py` records the failure
without them). The hashes in the export cover the archives pip downloads, not the wheels you build
from them, so check them while downloading and carry the built wheels with a checksum of your own.

### 2. The checkpoint and the repos it names

Provael's code reads no `HF_*` variable itself;
`huggingface_hub`, which lerobot uses, keeps its cache under `HF_HOME` (default
`~/.cache/huggingface`), and with `HF_HUB_OFFLINE=1` it makes no HTTP call and serves only cached
files ([its environment variables](https://huggingface.co/docs/huggingface_hub/package_reference/environment_variables)).
Fill the cache on the connected machine:

```bash
export HF_HOME=/data/hf
hf download HuggingFaceVLA/smolvla_libero
hf download HuggingFaceTB/SmolVLM2-500M-Instruct
```

The second repo is the backbone and tokenizer the SmolVLA checkpoint's own files name. Every
backbone or tokenizer repo Provael will let a checkpoint load is listed in
`provael.integrity.KNOWN_BACKBONE_REPOS`, with the checkpoint it was read from; for the π0.5 leg
that is `lerobot/pi05_libero_finetuned_v044` and `google/paligemma-3b-pt-224`. Pass `--revision` to
`hf download` to pin the commit you mean to measure. A gated repo needs your own Hub login
(`hf auth login` or `HF_TOKEN`) on the connected side only. Copy `$HF_HOME/hub` to the same
location on the target.

### 3. LIBERO's assets

`hf-libero` fetches its asset bundle into `~/.cache/libero` the first time
an environment is built, and reads that path itself rather than from an environment variable. Run
one LIBERO episode on the connected machine and copy `~/.cache/libero` to the same path on the
target. Leave `~/.libero/config.yaml` behind: when it is missing, Provael imports LIBERO once with
its first-run prompt answered and LIBERO writes a default one (`src/provael/suites/libero.py`;
`LIBERO_CONFIG_PATH` moves it).

### 4. On the target

Set the cache location and turn the Hub off before the run:

```bash
export HF_HOME=/data/hf HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 MUJOCO_GL=egl
PROVAEL_INTEGRATION=1 provael attack --policy smolvla --suite libero \
  --model HuggingFaceVLA/smolvla_libero --tasks libero_object/0 \
  --attacks none,instruction --seeds 5 --horizon 280 --out runs/smolvla
```

Provael's pre-load check reads the checkpoint's three JSON files through `hf_hub_download`, which
in offline mode returns the cached copies. `MUJOCO_GL=osmesa` is the software fallback where EGL is
missing.

### 5. Rehearse while you still have a network

After steps 2 and 3, set `HF_HUB_OFFLINE=1` on the
connected machine and run the step-4 command there. A file you did not pre-fetch fails that run,
where you can still download it, instead of failing on the far side of the gap.
