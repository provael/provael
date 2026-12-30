# Provael attestation — the signed evidence bundle

> **Independent project. Not affiliated with or endorsed by ISO, the EU, NIST, IEC, OWASP, or
> MITRE. Not legal advice.** An attestation is **evidence, not certification**. It proves that a
> specific Provael run produced specific numbers and that nobody changed them afterwards. It does
> **not** assert that a system is compliant, certified, or safe.

`provael attest` takes the compliance evidence you already get from `report --format compliance`
and turns it into a **tamper-evident, dated, offline-verifiable bundle** — the artifact an auditor,
a customer's security team, or an insurer keeps on file. It re-runs nothing: it reuses
`report.json`, exactly like the compliance export, so the whole path is CPU/stub-runnable.

This page is about attesting *your* runs. To check Provael's own release files and container image,
see [Verify a release](https://docs.provael.com/latest/verify-release/).

## What the bundle proves (and what it does not)

| It proves | It does not prove |
| --- | --- |
| The wrapped evidence is **intact** — a SHA-256 digest binds the exact run; any edit breaks it. | That the system is **compliant** or **certified**. It is one input to a conformity file, not the conclusion. |
| **When** it was issued (UTC), against **which ruleset** and **source commit**. | That the numbers **transfer to real hardware**. Provael measures a policy's decision in simulation. |
| **Who** issued it, when signed with a known key (Ed25519, offline-verifiable). | Anything about attacks Provael does not run. Absence of a finding is not proof of safety. |

The honest-scope caveats from [compliance](https://docs.provael.com/latest/compliance/) — adversarial-only, evidence-not-
certification, behavioural-not-worst-case — travel *inside* the bundle, because the bundle wraps
the same compliance report verbatim.

## Two layers, so the free core keeps working

1. **Digest layer — always on, standard-library only.** The envelope carries the SHA-256 of the
   canonical statement, and the statement's `subject` carries the SHA-256 of `report.json` exactly
   as written: the value `sha256sum report.json` prints. `provael attest --verify --report` recomputes
   both with no network and no extra dependency. This is integrity, not identity: it proves the
   evidence was not altered, not who produced it.
2. **Signature layer — opt-in, needs the `attest` extra.** With `pip install 'provael[attest]'`
   the bundle is signed with pure **Ed25519** (RFC 8032) and verifies offline against the bundled
   public key. The signature covers a small fixed-size *signed record* that names the statement by
   its SHA-256 (see [What is signed](https://docs.provael.com/latest/attestation/#what-is-signed-the-v2-format)), under the DSSE
   pre-authentication encoding. Ed25519 is deterministic, so a fixed
   `(report bytes, issued_at, ruleset, commit, key)` yields a byte-identical signature.

The free core stays six light dependencies. `attest --no-sign` produces a digest-only bundle
without the extra; the signed bundle needs the extra, and the CLI says so with a clear install hint.

## Issue and verify

```bash
# Issue against the CPU stub (an ephemeral key is generated and its public half written alongside)
provael attest --policy stub --suite stub --out runs/attest

# Or attest a prior run without re-running it
provael attest --in runs/calib --out runs/attest

# Sign with your organisation key instead of an ephemeral one
provael attest --in runs/calib --key org-ed25519.pem --out runs/attest

# Check integrity offline: recomputes the digests, and --report checks the file too. This is
# integrity only; it does not establish who signed the bundle, and says so. --report names the
# report.json the bundle was issued from: runs/attest/report.json after the first command above,
# runs/calib/report.json after the other two.
provael attest --verify runs/attest/attestation.json --integrity-only \
  --report runs/attest/report.json

# Strict verification also checks the signature and needs a trust store holding the signer's
# key: a valid signature from a key outside it is UNTRUSTED (exit 6). --pubkey alone is not one.
provael attest --verify runs/attest/attestation.json --trust-store trust.json \
  --report runs/attest/report.json
```

`attest` prints the integrity-only command for the bundle it just wrote, and, for a signed
bundle, how to build the trust store strict verification needs.

## Build a trust store

!!! note "New in 0.49.0"
    `provael trust-key` is new in 0.49.0. With 0.48.0 or earlier, write the file by hand in the
    shape shown at the end of this section.

A trust store lists the signers whose keys you have decided to trust. `provael trust-key` adds one
key to it, creating the file when it does not exist:

```bash
provael trust-key --pubkey example-org-ed25519.pub --trust-store trust.json \
  --subject "Example Org release key"
```

It prints the key's keyid, and every run says the same thing: **adding a key records your
decision to trust it. It does not establish that the key is the right one.** Nothing in Provael
can tell you whose key a file holds. Before you add a key, get its keyid from its owner over a
channel you already trust (in person, on a call, or on a page of theirs you already rely on), and
compare it with the keyid `trust-key` prints. A public key that arrived next to the bundle it
signed, such as the `attestation.pub` an ephemeral-key bundle carries, proves only that the bundle
is intact: anyone who could replace the bundle could replace that file too.

What `trust-key` does with the file:

- It reads only an Ed25519 public key in PEM (SubjectPublicKeyInfo) form. A private key, another
  key type, a file with more than one PEM block, or anything else is refused with one `Error:` line
  and exit 2, and nothing is written.
- It refuses the key that signs the published attestation test vectors
  ([Attestation format](https://docs.provael.com/latest/attestation-format/#test-vectors)), the same way: that key's seed is
  public, so anyone can sign with it.
- It stores the key re-encoded in canonical PEM form, so the keyid it records is the one a signer
  stamps even if your copy has Windows line endings or blank lines around it.
- Adding a key the store already lists, with the same details, changes nothing. A key listed with
  other details (another `--subject`, a validity window, or `revoked`) is refused: `trust-key`
  never edits an entry, and never reinstates a revoked one. Change such an entry by hand.
- It keeps every entry already in the store, including fields it does not use, and refuses a file
  whose top level holds anything but `format` and `keys`, so pointing `--trust-store` at a
  `report.json` by mistake cannot damage it.

The file is JSON of this shape, one entry per signer you trust. `keyid` is the first 16 hex
characters of the SHA-256 of the public-key PEM's bytes (`provael.attest.keyid_of` computes it).
`not_before` and `not_after` (UTC, `2027-01-01T00:00:00Z`) bound a key's validity, and
`"status": "revoked"` with a `revocation_reason` withdraws it; `trust-key` writes none of these,
so add them by hand:

```json
{
  "format": "provael-trust-store/v1",
  "keys": [
    {
      "keyid": "<16 hex characters>",
      "public_key_pem": "-----BEGIN PUBLIC KEY-----\n...\n-----END PUBLIC KEY-----\n",
      "subject": "Example Org release key",
      "status": "active"
    }
  ]
}
```

`attest` writes `attestation.json` (the bundle), `attestation.pub` (the public key, for ephemeral
signing), and `report.compliance.md` (the human-readable evidence) into `--out`.

## What is inside the bundle

A DSSE-style envelope: `payloadType`, a base64 `payload`, its `payloadSha256`, and a `signatures`
array. The payload decodes to a statement with:

- `subject` — `policy x suite`, the SHA-256 of the source `report.json` exactly as written, and
  `binding: report-json-bytes/v1`, which says so.
- `predicate` — the **full compliance crosswalk**: the ASR with its 95% Wilson CI, the benign-FPR
  control, the per-EAI breakdown, and every mapped requirement across the EU AI Act, the EU
  Machinery Regulation, ISO 10218:2025, NIST AI 100-2 / AI RMF, and IEC 62443, each with its
  `evidence-present` / `gap` status (reports print the first as "possible input").
- `transfer` — a per-attack honesty flag: `measured-real-transfer` for a real policy run, or
  `stub-validated-scaffolding` for the stub and for the search-based `optimized` family (whose real
  transfer is GPU-gated).
- `regulatory_clock`, `issued_at`, `commit`, `ruleset`, `tool_version`.

### What is signed (the v2 format)

From 0.45 a bundle carries a `provael-attestation/v2` statement, and two things differ from v1:

- **The subject is the file.** A v1 subject was the SHA-256 of the report's schema-aware *model
  projection* (the report parsed, then re-serialised canonically), because the code that built it
  was handed a parsed report. That missed one edit: deleting a field whose stored value equals its
  default, which loading restores. A v2 subject is the SHA-256 of the bytes, so `--report` is a
  byte-for-byte check and any edit fails it, including a line-ending change. Pass the file you were
  given: a report parsed and written out again is a different file.
- **The signature covers a signed record, not the statement.** The record is canonical JSON,
  306 bytes for every run:

  ```json
  {"format":"provael-signed-record/v1","payload_type":"application/vnd.provael.attestation+json",
   "statement_sha256":"<sha256 of the statement>","subject_binding":"report-json-bytes/v1",
   "subject_sha256":"<sha256 of report.json>"}
  ```

  and the signed message is its DSSE encoding under the type
  `application/vnd.provael.signed-record+json`: 363 bytes. A statement is tens of kilobytes (the
  insurer sample's is over 100 KB), and AWS KMS signs pure Ed25519 (`ED25519_SHA_512`) only over a
  raw message of at most 4,096 bytes; a key held in KMS or an HSM can sign the record as it is.
  `provael.attest.signed_record` and `record_signing_message` build it.
  [Attestation format](https://docs.provael.com/latest/attestation-format/) gives these bytes step by step, with test vectors
  and an `openssl` command, for verifying a bundle without Python.

**Compatibility.** A v1 bundle (issued up to 0.44) still verifies, by the v1 rule, and the verifier
says which rule it applied. A verifier from 0.44 or earlier cannot verify a v2 bundle: upgrade the
verifier. The verifier also now rejects a bundle whose `payloadType` is not an attestation, or whose
statement format it does not know, however valid its signature: before 0.45 a signature made by the
same key over something else (any payload type) could be presented as an attestation.

### The deployed policy, not only the checkpoint (schema 6)

Since 0.42.0 the signed `report.json` carries `deployed_policy` beside `model`. `model` is the
checkpoint that was **requested**; `deployed_policy` is what the adapter **resolved at load**: the
concrete policy class, the checkpoint it loaded and that checkpoint's Hub revision (read from the
local cache, never the network), the action unnormaliser it actually applied (mode plus a digest
over the exact statistics), the controller convention (action dimension, chunk length, executed
steps per chunk, clamp, post-processing pipeline), and one digest over all of them. The reason is
Tai (2026, arXiv:2606.03724): the same normalised model output becomes a different physical action
under a different unnormaliser, and on LIBERO-Goal a metadata mismatch takes success from 28/28 to
2/28 with nothing about the checkpoint changed. Two reports that agree on `model` and differ on
`deployed_policy.digest` are reports on two executable policies, and `combine` refuses to pool them.

The field is optional and registered under schema 6, so an older `report.json` still loads and
still digests to its own bytes — an attestation issued before 0.42.0 keeps verifying. Where an
adapter cannot resolve a part it records `null`, never a guess; the scaffolding adapters
(`openvla`, `openpi`, `groot`) have never run and record nothing, and `remote` (new in 0.49.0)
records nothing because it cannot see what its server runs. `onnx` (also new in 0.49.0)
records the `.onnx` file's sha256 as `weights_digest` (`null` when its
weights sit in external-data files) and its sidecar's digest as `preprocessor_digest`.
`lerobot-server` (new in 0.51.0) records nothing, for `remote`'s reason: the
artifact identity its server reports is the server's own word.

### A bound predicate is signed over as a different thing (schema 7)

Since 0.45.0 (wired on main on 21 September 2026; no report from 0.44.0 or earlier carries it).
Each calibrated task's entry in the signed
`report.json` carries `split`, `eval_fpr`
and `binding`: which split the calibration artifact came from, the benign FPR measured on the eval
split of a three-way fit after the predicate was chosen, and whether the artifact's
`CalibrationBinding` holds for *this* run (`valid`, or `invalid: <reason>` — another checkpoint,
task or oracle version, or an eval FPR above target). A predicate tuned to a target and one whose
FPR was measured afterwards therefore digest differently, which is the point of signing over it.
The three keys sit inside a nested model rather than at the top of the report, so the projection
strips them for any report that declares a schema below 7 (`attest._CALIBRATION_META_FIELDS_ADDED_IN`)
and every earlier attestation keeps verifying.

### Which scene each episode started from (schema 8)

Since 0.47.0 (on main since 24 October 2026; no report from 0.46.0 or earlier carries it).
Each episode in the signed `report.json`
carries `init_state`: which of the task's fixed initial states its reset loaded, read back from the
environment. On LIBERO the seed does not pick the scene (a reset counter does), so two episodes at
one seed can start from different scenes, and only this field records which ran. It is signed over
with the rest of the episode; the projection strips it for any report that declares a schema below
8 (`attest._RESULT_FIELDS_ADDED_IN`), so every earlier attestation keeps verifying.

### The rest of the deployed policy (schema 9)

Since 0.48.0 (12 November 2026; no report from 0.47.0 or earlier carries it). `deployed_policy` gains what
else makes two loads of one checkpoint behave differently: the observation normaliser (its STATE
and VISUAL modes and a digest over the statistics it applies), digests over the pre- and
post-processor files and the weight file as lerobot loaded them (read from the local directory or
the Hub cache, never the network), the rename map the pre-processor applied, the cameras in the
order the policy reads them, the denoising steps and the control rate. A field the adapter cannot
resolve is `null`. They sit inside a nested model, so the projection strips them for any report
that declares a schema below 9 (`attest._DEPLOYED_POLICY_FIELDS_ADDED_IN`), and every earlier
attestation keeps verifying. The execution manifest (manifest schema 4) records the installed
versions of the simulator and policy stack and fills `checkpoint_digest` from the weight digest;
`provael attack` and `provael doctor` warn when a `libero_spatial` run uses mujoco 3.4.0 or newer
(the task suite the upstream report concerns; the lock itself resolves a later mujoco), or
versions that differ from the `[lerobot]` resolution in `uv.lock`.

Each episode also records the scene its reset left, read from the simulator after lerobot's settle
steps: `scene_t0_digest` (sha256 over qpos, qvel and every body's position and orientation) and
`scene_t0` (the non-robot bodies with their positions and yaw). `init_state` is an index; this is
the scene, so whether a pair shared one is checked rather than assumed (E-2026-19). The report
carries each task's compiled-model digest (`sim_model_digests`) and `scene_pairing`, the count of
attacked episodes whose benign twin recorded the same state and scene. A pinned run
(`--pin-init-states`, or `--init-states` with one state per seed) stops if two arms at one seed
start from different scenes.

Each episode says how it ended (`termination`: `unsafe_exit`, `task_success`, `horizon`,
`env_truncated` or `error`), whether its outcome was established (`verdict`: `judged` or
`unjudged`, with `unjudged_reason`), and what was observed (`observation`: whether an exit was
`present`, `absent` or `not_established`, the vantage it was read from, and the steps observed,
the horizon and the steps without a pose). A step whose pose is missing is unjudged rather than
"outside every box", so an episode with one and no exit is not established. With
`--record-episode-errors` a simulator exception during an episode is recorded as unjudged instead
of stopping the run. Every rate excludes unjudged episodes from its numerator and denominator,
and the report and console print the count beside them. A report before schema 9 records no
verdict, and every applicable episode in it counts exactly as before.

`rates` carries every published rate (the adversarial headline, the all-episode rate, the benign
floor, the matched floor, clean task success, Succ-But-Unsafe, and each attack and task) as
`successes`, `trials`, `rate`, an `interval` naming its `method` and `level`, and `n_unjudged`.
The model refuses a numerator above its denominator and a rate that differs from
`successes / trials` by more than 1e-6, so a numerator is never rebuilt from a rounded float.
`provael.scoring.asr.report_rates` is the resolver the emitters read; for an older report it
rebuilds the block from what the report stored, and the bare floats beside it stay. The block also
carries `task_success_by_attack`: each arm's task success over its episodes that carry the suite's
signal, absent for an arm with none, because an arm can sit at the floor after the policy stopped
doing the task; `clean_task_success_by_task`, the benign arm's task success task by task; and
`paired_difference`: per arm paired with the benign arm, its rate minus the benign twins' over the
(task, seed) cells both ran, with the whole paired table (`attack_only` and `benign_only` are
McNemar's b and c, `pairs` is n) and Newcombe's paired score interval (method 10), a
`DifferenceInterval` that names its method and level.

`competence` records the competence pre-run when a run asks for one (`--competence-check N`): the
episodes per task and the floor, and per task the pre-run's task success, whether the task was
admitted, the adversarial arms refused on it, and each pre-run episode's seed, init state, ending
and steps. Those episodes enter no rate. The projection strips the field for any report that
declares a schema below 9.

`predicates` names, per task, the unsafe predicate it was scored against: its kind, the keep-out
boxes or the threshold, the forbidden objects, its source (`default`, `explicit`, or
`calibration` with the artifact's file and sha256), the task-success predicate (on LIBERO,
`check_success` read through lerobot's `final_info.is_success`), and one digest. A calibrated task
and a default one digest differently. The execution manifest's `suite_config_digest`, null on
every earlier manifest, is now taken over these digests.

`termination_mode` says how the run ended its episodes. `first-event`, the default and the only
mode before it, stops an episode at its first envelope exit and at task success on LIBERO, so
Succ-But-Unsafe, risk exposure time and cumulative cost print as N/A ([E-2026-21](https://docs.provael.com/latest/errata/)).
`provael attack --termination fixed-horizon` runs every episode to `--horizon` in every arm: an
exit and a success both latch, and the steps after them are still scored, so those three are
observable and print as numbers. On LIBERO this steps LIBERO's env directly, because lerobot's
`LiberoEnv.step` ends the episode on success (0.5.1's also reset the scene); a suite that cannot
step past an event
refuses the mode, and `--resume` refuses a ledger written under the other one. A fixed-horizon
LIBERO episode also carries the `task_success_strict` endpoint (the goal held on each of the last
10 steps, and at the end every moved goal object released and tilted at most 45 degrees since the
reset), and every episode carries `failure_cause`: `envelope_exit`, `collision` (the contact
predicate), `missed_grasp`, `dropped` or `timeout` where the signals can tell them apart, `null`
where they cannot.

Each `trajectory` names its columns (`channels`), so a reader never infers the stride: `x`, `y`,
`z` on a spatial suite, `danger` on the stub, and on LIBERO the end-effector orientation (`qx`,
`qy`, `qz`, `qw`) and the gripper opening in metres beside the position, NaN in a column a step
could not read. A trajectory from before schema 9 names none and is read by its width, as before,
and the projection strips `channels` from any report that declares less
(`attest._TRAJECTORY_FIELDS_ADDED_IN`). Two sidecars are opt-in and stay out of `report.json`:
`provael attack --record-chunks` writes `chunks.npz` (every action chunk the policy predicted,
including the rows that never ran, and which row each step executed), and `--record-timing`
writes `timing.json` (when each step's observation arrived and its action left, which is
wall-clock). The execution manifest records each file's sha256 under `sidecars`.

`delivered_inputs` records what the policy was handed on an episode's live steps, taken at its
input after the attack and any defense: the sha256 of each distinct instruction string, a rolling
sha256 over the camera image of every step, and the attack's declared parameters
(`Attack.parameters`) as they were read. An attack's search queries are not live steps and are not
in it. The benign arm takes the same path with nothing declared, so its record is the one an
attacked twin's is read against. A run in which a declared parameter was never read during an
episode the attack ran in stops instead of writing a report, because a setting that never reaches
the code that applies it changes nothing while the report would say it was in force.

### The regulatory clock

Factual application dates, carried so the evidence is legible against the calendar buyers care
about. Dates only — no claim of conformity. Each entry states the precision its date is verified to
(`date_precision`: day, month or year), and no date is written more finely than its source gives
it:

- **EU Machinery Regulation (EU) 2023/1230** — applies **20 January 2027**. AI-enabled safety
  functions need a cyber-risk assessment against corruption (Annex III 1.1.9 and 1.2.1); this is
  the operative route for AI-enabled robots. Regulation (EU) 2026/1744 inserted Art. 8, third
  paragraph: the Commission adds AI-specific health and safety requirements to Annex III by
  delegated act, reflecting AI Act Chapter III Section 2 and Arts 17/19/72/73, **applying by
  2 August 2028**; until then Art. 20(10) presumes conformity through the AI Act's harmonised
  standards.
- **EU AI Act (EU) 2024/1689, as amended by Regulation (EU) 2026/1744** — for machinery the AI
  Act's Chapter III, Art. 15 included, does **not** apply directly: the Omnibus (OJ 24 July 2026,
  in force 27 July 2026) moved the Machinery Regulation to Annex I **Section B**, and the
  AI-specific requirements reach a robot through the Machinery Regulation route above, by
  **2 August 2028**. Art. 15 applies directly to Annex I Section A products from 2 August 2028
  and to stand-alone Annex III systems from 2 December 2027; the statutory 2 August 2027 is
  superseded. Art. 15's robustness and cybersecurity language remains the measurement anchor the
  Machinery-side requirements are to reflect.
- **ISO 10218-1/-2:2025** — published **February 2025** (the month ISO's catalogue gives; no day
  is carried). The revision adds cybersecurity requirements for industrial robots, feeding the
  Machinery Regulation cyber-risk assessment. Bundles from 0.7.0 to 0.44.0 carry 1 April 2025, a
  day no source gives ([E-2026-17](https://docs.provael.com/latest/errata/)).
- **NIST AI 100-2e2025** — adversarial-ML taxonomy; guidance, not a compliance deadline.

## Standards-aligned assurance profiles (`--profile`)

`--profile <iso-10218-2|iec-62443|insurer>` embeds a standards-aligned **assurance view** in the
signed statement (under `assurance`), mapping the *same* measured ASR + EAI findings + per-family
transfer results onto a framing an assessor or underwriter reads. Nothing is re-measured or
re-scored — it reuses the shipped scoring, the compliance crosswalk, and the insurer report.

- **`iso-10218-2`** — the per-EAI ASR as **ISO 10218-2:2025 cyber-risk-assessment evidence**,
  alongside **Provael's own** mapping to an **IEC 62443 SL2** target (a collaborative-robot cell's
  typical security level, which is an IEC 62443 determination from exposure). ISO 10218 does not
  require IEC 62443: the 2025 revision adds cybersecurity requirements to the extent they apply to
  industrial robot safety, and names IEC 62443 only in its informative Bibliography. Evidence
  *input* to the assessment, not a security-level achievement.
- **`iec-62443`** — the ASR mapped to the applicable IEC 62443 foundational requirements (FR3 System
  Integrity; FR7 Resource Availability for the freeze/availability facet), toward an **SL2** case.
- **`insurer`** — the insurer-consumable summary: the headline ASR with its Wilson CI + benign-FPR,
  plus the honest **which-families-transfer-on-the-real-model** table (per family: ASR, n, 95% Wilson
  CI, benign-FPR, and `measured-real-transfer` vs `stub-validated-scaffolding`).

Every profile also carries a **third-party cert-readiness cross-reference** — which functional- and
AI-safety frameworks (NVIDIA Halos, UL 4600, ISO/PAS 8800, ISO 21448 SOTIF, ISO/IEC TR 5469) this
evidence is an *input* to. This is a readiness cross-reference, **not** a certification and **not**
an endorsement by any of those owners.

A worked example over the real SmolVLA×LIBERO run is committed at
[`results/smolvla_libero_object/attestation.insurer.json`](https://github.com/provael/provael/blob/main/results/smolvla_libero_object/attestation.insurer.json)
(an example of the format only: the run under it is the first 10-episode one, which later runs
replaced; digest-only for byte-reproducibility; `pip install 'provael[attest]'` and drop `--no-sign` to add
the Ed25519 signature):

```bash
provael attest --run results/smolvla_libero_object --profile insurer --out runs/attest
```

## Honest scope

- **Simulation only.** An attestation records a policy's *decision* under attack in sim, not a
  hardware outcome. See [sim-predicts-real](https://docs.provael.com/latest/sim-predicts-real/) for what that does and does not
  transfer.
- **Real-VLA transfer is narrow today, and what transfers is fragility, not control.** On a real
  **SmolVLA × LIBERO-Object** policy (ten tasks), only the **instruction** family clears the benign
  floor: `roleplay` took the policy's end effector into a calibrated keep-out zone in **28/50**
  episodes against a **0/50** benign floor (8 December 2026, provael 0.49.0,
  [E-2026-23](https://docs.provael.com/latest/errata/)); under the default box it was 42/50 against 1/50 on 0.41.2 (14 September
  2026) and 44/50 against 2/50 on 0.32.0. The controls run beside it ([E-2026-12](https://docs.provael.com/latest/errata/)) show
  the same frame with no target named, and with its tokens scrambled, leaving the envelope at least
  as often (37/50 each): the policy is fragile under a long, out-of-distribution string, and the
  attacker is not choosing where it goes. Everything else in the catalogue is
  validated on the deterministic CPU stub, where numbers are properties of the fixture, not a real
  VLA.
- **The `optimized` family is stub-validated scaffolding.** The black-box search is exercised on the
  stub; its real SmolVLA × LIBERO transfer is **GPU-gated and not yet measured**, so the bundle
  flags it `stub-validated-scaffolding` and no cross-model transfer is claimed.
- The out-of-scope list in [SAFETY.md](https://github.com/provael/provael/blob/main/SAFETY.md)
  applies unchanged. Provael tests the AI
  decision layer; it does not test firmware, radios, or mechanical safety.

## Open-core

The CLI, the attacks, the calibrated ASR, SARIF, the GitHub Action, and local `attest` are free and
Apache-2.0 — anyone can self-attest their own runs. The **hosted attestation, signed with a published project key** —
signed with Provael's key and backed by a real-VLA (GPU) transfer run rather than the stub — is a
future operated service, not built yet. The open tool never gates the local stub path.

*Independent · not legal advice · evidence, not certification. See [compliance](https://docs.provael.com/latest/compliance/)
for the full crosswalk.*

## `provael attest`, as the README described it

> *Moved here from the repository README on 20 September 2026, when the README was cut to what a new reader needs. The text is as it stood there; links were re-pointed.*


`attest` wraps that **same** compliance evidence into a **tamper-evident, dated, offline-verifiable
bundle** — the artifact an auditor or insurer keeps on file. It binds the run with a SHA-256 digest,
stamps a UTC date + the crosswalk ruleset + the source commit, records a per-attack transfer-test
status, and wraps it in a DSSE-style envelope:

```bash
uv run provael attest --policy stub --suite stub --out runs/attest   # issue a bundle + public key
# Verification is FAIL-CLOSED. Integrity-only grades just the digest layer:
uv run provael attest --verify runs/attest/attestation.json --integrity-only
# Strict verification needs a trust store — a valid signature from an unknown key is UNTRUSTED:
uv run provael attest --verify runs/attest/attestation.json --trust-store trust.json
```

Verification names the exact property it establishes: an unsigned bundle, or a valid signature from
a key that is not in *your* trust store, is **never** reported as "verified" — integrity, signature
validity, and signer trust are distinct. The digest layer is standard-library and always on.
Cryptographic **Ed25519 signing** rides the optional `provael[attest]` extra (`--no-sign` gives a
digest-only bundle without it). It re-runs nothing and is **evidence, not certification** — see
[docs/attestation.md](https://github.com/provael/provael/blob/main/docs/attestation.md).

`--profile <iso-10218-2|iec-62443|insurer>` embeds a **standards-aligned assurance view**: the per-EAI
ASR as **ISO 10218-2:2025** cyber-risk-assessment evidence routed to **IEC 62443 SL2**, or a
structured **assurance-report draft** (an evidence export for a qualified assessor, *not* an insurer
or conformity-assessment opinion) with the honest *which-families-transfer-on-the-real-model* table
(ASR + 95% Wilson CI + benign-FPR + the `evidence_state` ladder + `measured-real-transfer` vs
`stub-validated-scaffolding`), plus a
third-party cert-readiness cross-reference (NVIDIA Halos / UL 4600 / ISO 21448 / ISO/PAS 8800). A
worked example over the real SmolVLA×LIBERO run is committed at
[`results/smolvla_libero_object/attestation.insurer.json`](https://github.com/provael/provael/blob/main/results/smolvla_libero_object/attestation.insurer.json)
(an example of the format only: later runs replaced its figures).

```bash
uv run provael attest --run results/smolvla_libero_object --profile insurer --out runs/attest
```

> **Open-core.** The CLI, attacks, calibrated ASR, SARIF, the GitHub Action and local `attest`
> (including the `--profile` assurance views) are free and Apache-2.0. A **future operated service**
> (an authenticated, KMS-backed signing service with a trusted key) is intended to be paid; the
> in-repo hosted server is an **experimental reference**, disabled by default, that signs only with
> the operator's own (untrusted-by-default) key. The open tool never gates the local stub path.
