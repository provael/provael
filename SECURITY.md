# Security Policy

`provael` is a **defensive** security-research tool that measures policies in **simulation**. This file covers
reporting vulnerabilities **in the tool itself** (the code, the package, the CI/release
pipeline). For the scope and responsible-**use** expectations of what the tool *does* —
sim-only by default, the one optional suite that can reach a robot, no real-world-harm payloads — see
[SAFETY.md](SAFETY.md).

## Supported versions

Deliberately version-free: a pinned version line goes stale between releases and silently
tells a reporter their finding is out of scope.

| Version | Supported |
| --- | --- |
| the latest release on [PyPI](https://pypi.org/project/provael/) | ✅ |
| any earlier release | ❌ (please reproduce on the latest) |

Fixes land in the latest release — please reproduce on the current version before reporting.

## Reporting a vulnerability

Please report security issues **privately — do not open a public issue**:

- **Preferred:** open a [GitHub private security advisory](https://github.com/provael/provael/security/advisories/new).
- **Email:** **hello@provael.com** — use this if you can't open an advisory.

GitHub's private advisory form has been enabled for this repository since 9 December 2026
(private vulnerability reporting is on), so anyone can open one from the *Security* tab.

<!-- This address must match the Contact: line in the website's .well-known/security.txt. The two
     disagreed (security.txt said hello@provael.com, this file said a gmail address), which leaves a
     researcher choosing between two channels with no way to tell which is monitored — at exactly
     the moment you want the report to arrive somewhere. Both sides now pin the same literal and
     each repo tests its own copy, because they are different runtimes and cannot share a constant:
     tests/test_security_contact.py here, check-facts.mjs there. Change one, change both. -->


Please include reproduction steps, affected version(s), and impact. Good-faith reports are
welcome and credited unless you'd prefer to stay anonymous.

A machine-readable **security.txt** ([RFC 9116](https://www.rfc-editor.org/rfc/rfc9116)) is served at
<https://www.provael.com/.well-known/security.txt>.

## Disclosure timeline

- We aim to **acknowledge within 3 business days**.
- We follow a **90-day coordinated-disclosure window**: we'll confirm the issue, work a fix,
  and coordinate public disclosure (with credit) within 90 days of your report. If a fix ships
  earlier we disclose earlier; if more time is genuinely required we'll agree it with you.

## What happens after you report

The timeline above, as steps. This section adds no promise; anything that would is under
*Proposed* below, and is not in force until the maintainer moves it up here.

1. **Acknowledge.** Within the acknowledgement time above. One person handles every report: this
   project has one maintainer.
2. **Confirm.** The maintainer confirms the issue on the latest release. What is in scope is
   stated above: the code, the package and the CI and release pipeline. Misuse of the tool is
   [SAFETY.md](SAFETY.md)'s subject, and flaws in optional dependencies are tracked under
   *Dependency advisories* below.
3. **Fix.** Fixes land in the latest release (see *Supported versions*).
4. **Disclose.** Public disclosure is coordinated with you, with credit unless you ask to stay
   anonymous, within the 90-day window above. If a fix ships earlier, disclosure is earlier; if
   more time is genuinely required, it is agreed with you.

### Embargo

Coordinated disclosure means the details stay out of public until the date agreed with you, so
please keep them private until then. How the maintainer keeps his side of it is proposed below,
not yet committed.

### The GitHub Security Advisory and CVE route

A report filed through GitHub's private vulnerability reporting form stays private
on GitHub as a draft advisory until it is published. A report that arrives by e-mail instead can be
opened as a draft advisory by a maintainer himself. From a draft, a maintainer can open a
temporary private fork to develop the fix, and can request a CVE ID from GitHub, which is a CVE
Numbering Authority. Per [GitHub's documentation](https://docs.github.com/en/code-security/security-advisories/working-with-repository-security-advisories/about-repository-security-advisories)
(read 6 December 2026), GitHub usually reviews a CVE request within 72 hours, and requesting one
does not publish the advisory. That figure is GitHub's, not a commitment of this project.

As of 6 December 2026 no advisory has been published for this repository.

### Proposed (maintainer to decide)

Nothing in this subsection is in force. Each item is a promise or a number this project has not
made, written down so the maintainer can accept, change or delete it. An accepted item moves into
the sections above, and this list shrinks.

- **An assessment target:** a written decision, in scope or not and why, with a severity, within
  10 business days of acknowledgement. Today the file promises only that the issue is confirmed.
- **Severity by CVSS:** each confirmed issue's advisory carries a CVSS v4.0 base score and vector.
- **Fix targets by severity:** a release that fixes a critical or high issue within 30 days of the
  assessment; medium and low issues in the next scheduled minor release, inside the 90-day window
  either way.
- **Status updates:** the reporter hears from the maintainer at least every 14 days until
  disclosure, even when there is no news.
- **A CVE for every confirmed issue** that affects a released version, requested through the
  advisory, so downstream scanners see it.
- **How the embargo is kept:** discussion stays in the private advisory or in e-mail; fixes are
  developed in the advisory's temporary private fork; no public issue, pull request, branch name
  or commit message describes the issue before the advisory is published; the advisory, the
  release and the changelog entry go out together.
- **If it goes public early:** if the issue becomes public or is exploited before a fix exists, the
  disclosure date is agreed again with the reporter.
- **Corrections:** a published number the issue made wrong is corrected in
  [docs/errata.md](docs/errata.md) as well as in the advisory.
- **When the window runs out:** if no fix has shipped by day 90, the advisory is published anyway,
  with whatever mitigation exists, and the reporter is free to publish too.

## Flaws we find in other people's software

Testing a robot policy sometimes turns up a security flaw in a library, simulator or model server
that Provael did not write. This is what happens then, from 1 January 2027:

1. **Private first.** We report it through the project's own private security channel, or by email to
   its maintainers if it has none. No public issue, pull request, commit or page here describes it
   before that.
2. **90 days.** The details stay private until a fix ships or 90 days pass, whichever comes first.
   If the maintainers give a reason to wait longer, we agree a new date once.
3. **No reply.** We try once more, through a second route if there is one. After 90 days we may
   publish what users need to protect themselves, and say that there was no reply.
4. **Already public, or already being used in attacks.** The wait does not apply. We still tell the
   maintainers, and any page here says that the details were public first.
5. **What gets published.** The affected versions, the effect and the workaround or fix. Never a
   working exploit for a real robot.

The maintainer decides each step. An attack success rate measured on someone else's policy is a
test result, not a software flaw, and follows
[Measuring someone else's policy](docs/leaderboard-disclosure.md) instead. If we break this policy,
the [errata page](docs/errata.md) says so.

## Regulatory context, stated so you know what we are and are not

One dated statement of the facts, and no scope conclusion this project is not in a position to draw.
As of **19 September 2026**:

- `provael` is Apache-2.0 software, published free on PyPI and GitHub, and maintained by **one
  natural person**. There is **no legal entity** behind it.
- Paid assessment services are offered against it at listed prices. Nothing has sold: zero customers,
  zero revenue.
- **No legal advice has been taken** on whether the EU Cyber Resilience Act (Regulation (EU)
  2024/2847) places manufacturer obligations on this project. The test is whether a product with
  digital elements is made available on the EU market *in the course of a commercial activity*;
  whether offering paid services beside freely-licensed software meets it is counsel's to settle, not
  this file's. Added 29 December 2026: Commission guidance
  [C/2026/6013](http://publications.europa.eu/resource/celex/52026XC06013),
  published on 17 November 2026, has a similar case (paragraphs 55 and 56, Example 18): a free and
  open-source command-line tool whose publisher separately offers optional professional services is
  not considered placed on the market. The services it names are consultancy, training and
  professional services for using, documenting, configuring and deploying the software. It does not
  name paid assessments. The maintainer reads the answer as most likely no today, as
  [provael.com](https://www.provael.com/compliance/eu-cyber-resilience-act/) says. A paid edition of
  the tool would be placed on the market (paragraph 57). Until counsel confirms this reading,
  this project claims **neither** that it is in scope **nor** that it is exempt.
- The Act's **open-source software steward** route (Article 3(14)) is available only to a *legal
  person*. There is no entity here, so the project is **not** a steward and does not claim the
  steward obligations or their later reporting date. If an entity is incorporated, this section
  changes with it — and counsel is asked before it does.
- What the timetable would mean if the project were in scope: manufacturer reporting under Article 14
  applies from 11 September 2026 (early warning within 24 hours of awareness of an actively exploited
  vulnerability or severe incident, notification within 72 hours, a final report within 14 days of a
  corrective measure being available, or within a month of the 72-hour notification for a severe
  incident, through the ENISA Single Reporting Platform); steward reporting under Article 24(3)
  applies from 11 December 2027, per Article 71(2). Source: [European Commission, Cyber Resilience
  Act reporting obligations](https://digital-strategy.ec.europa.eu/en/policies/cra-reporting),
  verified 12 September 2026.

The disclosure route and the response timings above are published now, whichever way the scope
question lands: a disclosure policy written under deadline pressure is worse than one written
without it, and anyone integrating this harness into a product that *is* in scope needs to know what
they can expect from upstream.

### If you are a manufacturer in scope

If an actively exploited vulnerability in Provael contributes to a reportable incident on your
product, mail **hello@provael.com** with **REPORTABLE** in the subject line. We will treat it as an
acknowledge-within-24-hours case and give you what we know in writing, whether or not we agree the
vulnerability is ours. That is a tighter commitment than the ordinary timeline above, and it is
scoped deliberately: it exists so your 24-hour clock is not spent waiting on us.

We are not your CSIRT and cannot report on your behalf. The notification duty is yours.

## Scope notes

- The core installs no GPU/ML stack, and a stub run makes no network call
  (`tests/test_no_network.py` runs the CLI with the network cut). Two commands reach out when you
  ask them to: `provael doctor` asks PyPI for the newest version unless you pass `--offline`, and
  `provael submit` pushes a branch and opens a pull request unless you pass `--dry-run`. There is
  no telemetry and no analytics; every touchpoint is listed in
  [docs/privacy.md](docs/privacy.md). Real policies and the LIBERO simulator are isolated behind
  the optional `[lerobot]` extra and a `PROVAEL_INTEGRATION=1` gate. Releases publish to PyPI via
  OIDC trusted publishing (no stored tokens).

### Verifying a release

From 0.44.0 every GitHub Release asset (wheel, sdist, CycloneDX SBOM, `SHA256SUMS`) ships with a
Sigstore bundle beside it, `<asset>.sigstore.json`, signed keyless by `release.yml` through the
repository's OIDC identity, and with a SLSA build-provenance attestation in GitHub's store. PyPI
carries PEP 740 attestations for the wheel and sdist. Any of the three names the workflow, the tag
and the commit that built the file:

```bash
cosign verify-blob --bundle provael-X.Y.Z-py3-none-any.whl.sigstore.json \
  --certificate-identity-regexp '^https://github\.com/provael/provael/\.github/workflows/release\.yml@refs/tags/v[0-9]+\.[0-9]+\.[0-9]+$' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  provael-X.Y.Z-py3-none-any.whl
gh attestation verify provael-X.Y.Z-py3-none-any.whl --repo provael/provael
```

Releases 0.42.0 to 0.43.0 carry the build-provenance attestation and the PyPI attestations but
no bundle beside the asset; `gh attestation verify` works for them. Earlier releases carry the PyPI
attestations only.

From 0.49.0, each release also carries the provenance attestation as a
file, `provael-X.Y.Z.intoto.jsonl`, and an OpenVEX document, `provael-X.Y.Z.openvex.json`, stating
for each dependency advisory on the reviewed allow-list whether the release is affected; and each
container image (`X.Y.Z`, and the GPU image `X.Y.Z-gpu`, which is new in 0.49.0) carries a
keyless cosign signature, SLSA provenance and a CycloneDX SBOM attestation, by
digest. The images are built only after the release they belong to is published, so a tag the
release workflow refuses has none. No release or image up to and including 0.48.0 carries any of
these. The `.sigstore.json` bundles are in the format cosign 3 writes: cosign 3.x reads them by
default, cosign 2.4 or later needs `--new-bundle-format`.
[docs/verify-release.md](docs/verify-release.md) has the commands and the identity to pin.

**The uv that built the images (11 December 2026).** The CPU images of releases 0.33.0 to 0.50.0,
and the GPU images 0.49.0-gpu and 0.50.0-gpu, were built with uv 0.9.18, which has three
advisories: CVE-2026-119327 (GHSA-hq85-5cpj-mr62: its bundled CA store trusts the emSign ECC Root
CA - G3, under which eight intermediate CA keys are compromised; fixed in uv 0.13.4),
CVE-2026-114109 (GHSA-4gg8-gxpx-9rph: a file write through a wheel's entry-point names; fixed in uv
0.11.15) and CVE-2026-114110 (GHSA-pjjw-68hj-v9mw: a file deletion through a wheel's RECORD entries;
fixed in uv 0.11.6). uv ran only in the build stages (`uv sync --locked`, and `uv python install
3.12.12` in the GPU image) and is in neither runtime image. Every package it installed from
`uv.lock` was checked against the lock's hashes, and the GPU image's CPython against the hash uv
ships with. What the lock does not cover is build requirements: Provael's own build backend
(hatchling, in every image) and, in the two GPU images, the build requirements of the seven
packages they built from source (antlr4-python3-runtime, bddl, docopt, egl-probe, evdev,
hf-egl-probe, robomimic) were fetched from PyPI without a hash, over TLS checked against the CA
store CVE-2026-119327 is about. So the reach was an attacker on a build's network path holding a
certificate from one of those intermediates. This states what the builds trusted; it is not a
report that any build was attacked. The images of 0.51.0 will be the first built with a fixed uv
(0.13.14), and CI now audits the uv version the Dockerfiles pin.

### Network egress, by path

Three paths, three different answers; stating them together is what stops the CPU claim being read
as a claim about the GPU path.

| path | downloads and egress | credentials |
| --- | --- | --- |
| **CPU CLI** (`pip install provael`, the `stub` / `reach` / `humanoid` suites, every export) | none at run time, tested. `pip install` itself reaches PyPI once; `doctor` without `--offline` asks PyPI for the newest version, and `submit` without `--dry-run` pushes to your git remote and opens a pull request ([docs/privacy.md](docs/privacy.md)). | none read; the execution manifest's environment block is an allow-list (`provael.execution.ENV_ALLOWLIST`) and secrets never reach an artifact |
| **optional model loaders** (`[lerobot]`, `[openvla]`, `[openpi]`, `[remote]`, `[onnx]`, `[lerobot-server]`) | the Hugging Face Hub for the checkpoint the run names (and LeRobot's simulator assets); `[openpi]` opens a websocket to the policy server the operator configures, and so do `--policy remote` and `provael check-server` (`[remote]`, new in 0.49.0, to the URL the operator names), sending that server the camera frames, state vector and instruction of each step and nothing else. `provael vla-eval-proxy` (`[remote]`, new in 0.51.0) listens on loopback for a vla-eval benchmark and forwards each observation, perturbed by the named attack, to the model server the operator names. `--policy onnx` (`[onnx]`, new in 0.49.0) reaches no network: it reads the `.onnx` file, its sidecar and the external-data files the graph names inside the model's directory. `--policy lerobot-server` (`[lerobot-server]`, new in 0.51.0) opens a Zenoh session to the LeRobot policy server the operator names (`PROVAEL_LEROBOT_ENDPOINT`), plain TCP unless a Zenoh config file adds TLS, and sends it the declared features of each step and the instruction; it decodes MessagePack only, never pickle. `--suite rosbridge` (`[remote]`, new in 0.51.0) opens a websocket to the rosbridge server the operator's config file names (`PROVAEL_ROSBRIDGE_CONFIG`), subscribes to the topics it names, calls its reset service and publishes each step's action there; it reads JSON text frames only. `provael ros-audit` (`[remote]`, new in 0.51.0) opens a websocket to the rosbridge server its config file names and only subscribes: it publishes nothing, advertises nothing and calls no service, pings the server every 20 seconds to notice a dead connection, and reads JSON text frames only. Nothing else. | a Hub token if the checkpoint is gated, supplied by the operator's own environment; never logged, never written into `report.json` or the manifest |
| **customer execution** (a paid assessment) | the customer's network, under the customer's policy; the isolated-environment variant limits egress to the checkpoint host — see [the procedure](docs/maintainers/private-assessment-procedure.md) | granted and revoked by the customer's access owner |

`provael serve` (the `[hosted]` extra) binds loopback only unless `--allow-remote` is passed, has no
authentication, and is not used for private workloads.
- The tool ships **no real-world-harm payloads**. One optional suite, `--suite rosbridge`, publishes
  a policy's actions to the ROS 2 topic the operator's config file names, which can be a physical
  robot's. It is meant for a simulator and has never been run against either. Misuse
  against systems you do not own or have permission to test is out of scope and not condoned —
  see [SAFETY.md](SAFETY.md).

## Dependency advisories (supply-chain hygiene, not Provael findings)

These are advisories in Provael's **dependencies**, tracked here for transparency. They are **not
vulnerabilities in Provael**. The Pillow entry is about a core dependency; the others are about
optional extras, and the core install (6 deps, no GPU/ML stack) does not pull those in.

- **[CVE-2026-111497](https://nvd.nist.gov/vuln/detail/CVE-2026-111497): PyPI's pyarrow wheels
  before 26.0.1 bundle a Brotli decoder with an out-of-bounds write.** A crafted file can corrupt
  memory and may run code
  ([GHSA-9v8h-qqgm-4m35](https://github.com/advisories/GHSA-9v8h-qqgm-4m35)). CISA lists it as
  exploited. One Provael command can reach it: `provael offline-study --no-dry-run --dataset <repo>`,
  in 0.33.0 and later, reads that dataset's Parquet files through LeRobot and pyarrow. If you ran it
  with an affected pyarrow on a dataset you do not trust, treat that machine as exposed.
  `provael attack` reads no Parquet, and the `lerobot-dataset` export only writes it. The core
  install has no pyarrow. From 0.51.1, `[dataset]`, `[lerobot]` and `[hardware]` require 26.0.1.
  The GPU images 0.49.0-gpu to 0.51.0-gpu hold 24.0.0, so use 0.51.1-gpu. On an older release, run
  `pip install 'pyarrow>=26.0.1'`.
- **[CVE-2026-137940](https://nvd.nist.gov/vuln/detail/CVE-2026-137940): Pillow through 13.0.0 can
  crash in `ImageMath`.** An integer divide or modulo of the lowest 32-bit value by -1 stops the
  process ([GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9)). Provael needs
  Pillow in every install and never imports `ImageMath`, so its own code does not reach the crash.
  No fixed release exists as of 22 December 2026; Pillow names 13.1.0 as the patched version. If
  your own code runs `ImageMath` on images you do not trust, keep -1 out of the divisor until then.
- **[CVE-2026-145808](https://nvd.nist.gov/vuln/detail/CVE-2026-145808): the `transformers serve`
  server before 5.25.0 lets a client load another model.** The server ignores its `force_model` pin
  on two routes ([GHSA-p9cj-vqc4-6qf6](https://github.com/advisories/GHSA-p9cj-vqc4-6qf6)). The
  `[lerobot]` extra installs an affected version, because `lerobot==0.7.1` requires transformers
  below 5.23.0. Provael never starts that server. If you run `transformers serve` yourself, use
  5.25.0 or later in a separate environment.

- **[CVE-2026-25874](https://nvd.nist.gov/vuln/detail/CVE-2026-25874) — LeRobot unauthenticated
  pickle-deserialization RCE (CVSS 9.8), affecting `lerobot` through `0.6.1`** (OSV, record updated
  8 December 2026; NVD's CPE range still ends at `0.5.1`). The flaw is in
  LeRobot's **async-inference `PolicyServer`**, which `pickle.loads` untrusted payloads over an
  unauthenticated gRPC endpoint (TCP/50051). Provael 0.50.0 and earlier pin `lerobot==0.5.1` in
  the optional `[lerobot]` extra, an affected version, **but Provael never starts that
  PolicyServer or any gRPC endpoint**: it uses LeRobot only for **in-process** policy loading and
  the LIBERO simulator, behind the `[lerobot]` extra and the `PROVAEL_INTEGRATION=1` gate. So the
  vulnerable code path is not reachable through Provael, on CPU or GPU. If you **separately** run LeRobot's
  async inference, require auth/mTLS on the PolicyServer. The advisory
  ([GHSA-f7vj-73pm-m822](https://github.com/advisories/GHSA-f7vj-73pm-m822)) lists no patched
  version, and the fix *proposed* in [LeRobot PR #3048](https://github.com/huggingface/lerobot/pull/3048)
  (replacing pickle with safetensors + JSON) closed unmerged on 7 October 2026; this note used to
  say "fixed in PR #3048", which overstated it. LeRobot 0.7.0 and 0.7.1, outside the OSV range,
  ship no async-inference server, and their remote inference decodes without pickle. Their
  reinforcement-learning learner still unpickles gRPC messages from an actor
  (`lerobot.rl.learner` through `lerobot.transport.utils`), and Provael imports neither. From
  0.51.0 the extra pins `lerobot==0.7.1` (no release pinned 0.7.0): 0.7.1 asks the caller's
  consent before it imports a processor class or runs tokenizer code a checkpoint names, which the
  checkpoint check below now hands it. **The pin moves by a validated run, never
  by a version-string edit:** a release ships the new pin only after the `repin` stage of
  `examples/gpu-ci/modal_libero_suite.py` has run the supported checkpoint on a GPU, after a CPU
  load of it through the adapter (`pyproject.toml` records what changed between the versions). The
  `repin` stage passed under 0.7.0 on 9 December 2026 and under 0.7.1 on 12 December 2026, with
  the same counts both times: `none` succeeded 9/9 with 0/9 unsafe and `roleplay` left the envelope
  9/9 (gpu-arm.yml run 48927365877; like the 0.7.0 run, not committed under `results/`).
  CI's dependency audit of the GPU extras keeps this justification on its reviewed allow-list
  (`.github/pip-audit-extras-allowlist.toml`), with a review date. That audit cannot see the advisory
  itself: as of 7 November 2026 neither PyPI's feed nor OSV maps it to `lerobot`, and GitHub lists it
  as unreviewed with no package attached, so a green audit says nothing about this CVE either way.
  Enabling LeRobot's separate inference server is not a shortcut to that and is not done.
- **PYSEC-2026-2290: transformers 5.3.0 lets a loaded config turn on remote code.**
  `LightGlueConfig` passes a `trust_remote_code` it reads from a repo's `config.json` to a nested
  `AutoConfig.from_pretrained`, so a model repo can run its own code when the caller never asked.
  transformers 5.5.0 fixes it. `lerobot==0.5.1` pins `transformers==5.3.0` exactly, so the
  `[lerobot]` extra of Provael 0.50.0 and earlier installs 5.3.0; from 0.51.0, the `lerobot==0.7.1`
  pin and `uv.lock` resolve transformers 5.22.2 for every extra, and the audit no longer reports
  the advisory. lerobot loads
  whatever repos a checkpoint's own files name, and releases up to 0.47.0 do not check those
  files, so there `provael attack --model <repo>` can reach this bug through any repo it is
  pointed at. From 0.48.0, `LeRobotAdapter.load()` reads the checkpoint's
  `config.json`, `policy_preprocessor.json` and `policy_postprocessor.json` before anything
  loads, and refuses the checkpoint if they:
  - turn `trust_remote_code` on anywhere, or carry `auto_map` in `config.json`;
  - name a backbone or tokenizer outside three repos read off known-good checkpoints on
    10 November 2026;
  - use a policy type other than `smolvla`, `pi0` or `pi05`, or a processor step this project has
    not read in the pinned lerobot (0.5.1, and 0.7.1 from 0.51.0, read 11 December 2026). Other
    types and steps load models their own config names, and lerobot 0.5.1 and 0.7.0 pass
    `trust_remote_code=True` themselves for `pi0_fast` and `groot` (0.7.1 passes the caller's
    consent instead), so `--policy pi0fast` and `--policy groot` are refused too;
  - name a step class outside lerobot, or a step with no registered name, which lerobot imports
    and calls with the step's config;
  - build `action_tokenizer_processor` without `trust_remote_code: false`, or set `use_peft`,
    which makes lerobot load a second checkpoint this check never reads.

  lerobot is then handed the copy that was checked, so a repo its owner changes during the load
  is not what loads. `provael verify-checkpoint --path` runs the same check on a local checkpoint.
  With the 0.7.1 pin (from 0.51.0), lerobot holds a second lock of its own: its
  config and processor loads take a `trust_remote_code` argument that no saved file can turn on,
  and without it lerobot refuses a step class outside lerobot and a step whose config asks for
  remote code. The adapter passes `trust_remote_code=True` only for a checkpoint the check above
  refused and the operator loaded with `PROVAEL_TRUST_CHECKPOINT_CODE=1`; every other load passes
  `False`. That is the same class of flaw that
  [CVE-2026-115533](https://nvd.nist.gov/vuln/detail/CVE-2026-115533) describes (NVD, published
  26 October 2026: lerobot's `from_pretrained` imports the class a processor configuration
  names). NVD lists no affected versions, lerobot's 0.7.1 changes do not name the CVE, and this
  project does not claim that 0.7.1 fixes it.
  The check is `checkpoint_code_problems` in `src/provael/integrity.py`, and CI's audit of the GPU
  extras listed this advisory as not reachable on its strength while the lock held 5.3.0. Three things remain. The three
  backbone repos still load as their owners publish them, unpinned, so a change their owners make
  is outside this check. Setting
  `PROVAEL_TRUST_CHECKPOINT_CODE=1` loads a refused checkpoint anyway, and its author's code may
  then run: that is the variable's purpose, so set it only for a checkpoint you trust, on a
  machine with no secrets to lose. The execution manifest records the variable when it is set.
  The OpenVLA adapter loads with `trust_remote_code=True` on purpose, because OpenVLA ships its
  model code on the Hub, so naming a checkpoint for `--policy openvla` already means trusting it.

## Scope under the EU Cyber Resilience Act

Regulation (EU) 2024/2847. Article 14 reporting obligations apply from **11 September 2026**;
the Regulation applies in full from 11 December 2027.

Two different questions get asked here, and they have different answers.

### Does the CRA place obligations on this repository?

The facts are the dated statement under *Regulatory context* above, and they are not repeated here
so that the two sections cannot drift apart: no entity, no counsel taken, the steward route
unavailable to a natural person, the manufacturer question unconfirmed. This project does not settle that
question by asserting an answer in its own security policy.

### Does the CRA place obligations on you, if you integrate Provael?

If your product is in CRA scope, the reporting duty is yours. Provael does not discharge it and
does not emit a CRA notification. What it can evidence is one narrow thing: whether a learned
policy behaves unsafely under adversarial instruction or observation, measured with a control
arm. Open a discussion and we will make the handoff explicit rather than leave you guessing.

### What we did instead of a scope claim

Published the disclosure route and the response timings above before the date rather than
after. That is useful whichever way the scope question lands, and being early costs nothing.
