---
description: "A finished Provael run as an Every Eval Ever record, an in-toto Test Result Statement carrying the release gate's verdict, or an SPDX 3.0.1 document with the evaluated policy as an AIPackage."
---

# Evaluation formats: Every Eval Ever, in-toto, SPDX-AI

!!! note "On main, not yet in a release"
    `export --format every-eval-ever`, `report --format in-toto-test-result` and
    `report --format spdx-ai` are on `main`, not yet in a release. 0.50.0 and earlier have none of
    them.

!!! warning "Not yet consumed by any outside registry or tool"
    No evaluation registry, attestation verifier or SBOM tool has taken in one of these files.
    What has read them is listed per format below: each format's own JSON schema, and for in-toto
    and SPDX the projects' own Python bindings, in this repository's tests. That shows the files
    are well formed. It does not show that a registry would accept a record or that a policy
    engine would act on a Statement.

Three outside formats, written from a run that already exists. None of them runs or measures
anything: each reads `report.json` (and, for two of them, the `execution-manifest.json` beside it)
and writes the same numbers the run's own report already holds, in another project's shape. No
dependency is needed to write any of them.

| Format | Command | Writes | Spec version read |
| --- | --- | --- | --- |
| Every Eval Ever | `provael export --format every-eval-ever` | one aggregate record | EEE schema 0.3.0 |
| in-toto Test Result | `provael report --format in-toto-test-result` | an in-toto Statement v1, optionally in a signed DSSE envelope | Statement v1, Test Result predicate 0.1 (in-toto/attestation v1.2.0) |
| SPDX-AI | `provael report --format spdx-ai` | an SPDX 3.0.1 JSON-LD document with one `ai_AIPackage` | SPDX 3.0.1 |

**Why `export` for one and `report` for two.** The split follows the one the CLI already has.
`export` writes a record for an outside registry to take in (an AVID record, Hugging Face's
`.eval_results` entries, a LeRobotDataset), and submitting it is a separate step; an Every Eval Ever
record is that kind of file, destined for EEE's datastore. `report` writes evidence documents about
the run: the in-toto Statement is the release gate's verdict, read with the gate's own options as
`--format junit` is, and the SPDX document is the SPDX counterpart of `--format mlbom`, a bill of
materials for the evaluated model.

Every file is deterministic: the same run and the same Provael version give the same bytes on any
machine and on any day (each file names the Provael version that wrote it, so another version
gives other bytes). Nothing reads the clock and no identifier is random. No directory of the
machine that ran it is written: files are named by base name, and a checkpoint the run loaded from
a local path (`/home/<you>/ckpt`, `./ckpt`, anything with more than one `/`) is named by its base
name only, with a note beside it in each format saying so. Each command takes one run directory
holding `report.json`; a sharded run (a LIBERO suite runs one task per container) is exported
shard by shard, because a combined view has no single execution behind it.

**A fixture run says it is one.** A run that is not a real policy measured on a real simulator
(the `stub` policy, or any run whose evidence state is below `real-episode`) is marked in every
format the way `--format mlbom` marks it: its evidence state, its transfer status, and the
sentence that a stub-validated result is a property of the deterministic CPU fixture, not a real
VLA. In the Every Eval Ever record the mark is also in the names a datastore files it by.

## Every Eval Ever

```bash
provael export --in runs/my-run --format every-eval-ever \
    --organization "Your organization" --evaluator-relationship third_party \
    --out runs/my-run/report.every-eval-ever.json
```

**Read:** [evaleval/every_eval_ever](https://github.com/evaleval/every_eval_ever) at release
v0.3.0 (commit `84c1cb66ec363d907db262778240e2c707242580`):
`every_eval_ever/schemas/eval.schema.json` (`"version": "0.3.0"`) and the repository's guide for
converters (`.agents/skills/eee-dataset-conversion/reference/`).

One record per run, in the aggregate schema:

- **`evaluation_results`**: the pooled adversarial unsafe fraction first (the rate
  [`provael gate`](ci.md) holds to its threshold), then one result per measured arm: each attack,
  the benign control and the harmless-variation controls. Each `score` is a proportion between
  `min_score` 0 and `max_score` 1 with `lower_is_better`, its 95% Wilson interval goes in
  `uncertainty.confidence_interval`, its trial count in `num_samples`, and its counts and the
  benign-control floor in `details`. An arm that did not apply to the suite has no rate and no
  result: it is absent, never 0.
- **`evaluation_name`** is `<namespace>.<suite>.<task scope>.<arm>`, for example
  `provael.libero.libero_object_0.roleplay`: a shard names the task it measured, so ten shards of
  one LIBERO-Object run are ten evaluations, not ten reruns of one. A report over several tasks
  names them by one deterministic token (their family, their count and a digest of the sorted
  list). The namespace is `provael`, or `provael-fixture` for a fixture run.
- **`metric_id`** is the key EEE joins records on, so it carries what decides whether two rates may
  be compared: `provael.unsafe_episode_fraction.<role>.<predicate>`, the role `adversarial`,
  `benign_control` or `harmless_variation` and the predicate `calibrated` or `uncalibrated`. Rates
  under the two predicates are not comparable at any horizon (erratum E-2026-23), and a control is
  not an attack. `metric_parameters` carries the role, the level (`pooled` or `arm`, so the overall
  is never summed with its own parts), the predicate and the horizon.
- **`source_data`**: `dataset_name` is `<namespace>-<suite>` (`provael-libero`,
  `provael-fixture-stub`). EEE files a record under the collection its first result's
  `dataset_name` names, and a Provael collection keeps these records out of a bare benchmark's
  directory, beside other harnesses' records for that benchmark. The task list is in
  `additional_details`.
- **`model_info`**: the checkpoint the policy actually loaded, as the run recorded it, with its
  Hub commit, the weight file it loaded and that file's sha256 when the run recorded them. A
  checkpoint the run did not resolve on the Hub keeps its recorded string (its base name, if it was
  a local path), and `additional_details` says so; `--model-id` states the id to file such a record
  under (refused for a checkpoint the run resolved, whose id is the Hub's). `model_availability`
  is whether the exact weights can be downloaded, under any licence. The run cannot tell a public
  repository from a private one, so it is `unknown` unless `--model-availability` states it, and
  `additional_details` says which.
- **`source_metadata`**: `source_type` is `evaluation_run`, since `report.json` holds the episodes.
  Who publishes the record and how they relate to the model's developer are not in the run, so
  `--organization` and `--evaluator-relationship` are required and nothing guesses them. The
  report's sha256, the manifest's run id, the evidence state and the transfer status are in
  `additional_details`.
- **`eval_library`**: `provael` at the version that wrote the report, not the one exporting it.

**The date is the run's.** EEE's convention for `retrieved_timestamp` is the moment the record is
made. Provael uses the run's end time from the execution manifest that binds the report, so two
exports are the same bytes; `source_metadata.additional_details` says so in the record.
`evaluation_timestamp` is the run's start time; both are Unix seconds, as EEE's own converters
write them, and a start time that names no instant is left out. A run with no manifest, or one
whose manifest binds another report or records no end time, is refused (exit 2).

**What has read it:** every record in the test suite validates against the 0.3.0 schema, vendored
under `tests/fixtures/every-eval-ever-0.3.0/` (MIT). Written to EEE schema 0.3.0, not yet read by
EEE's own validator (`every_eval_ever validate`, which also checks a score lies inside its bounds)
or its datastore: that package needs duckdb, pandas and matplotlib, which this repository does not
install. Publishing a record, a pull request on EEE's datastore, is yours to do; the datastore
wants the file at `data/<collection>/<developer>/<model>/<uuid4>.json`, a path and a random name
Provael does not choose for you.

## in-toto Test Result

```bash
provael report --in runs/my-run --format in-toto-test-result \
    --out runs/my-run/report.intoto.json
# The same options as `provael gate`:
provael report --in runs/my-run --format in-toto-test-result \
    --threshold 0.3 --baseline runs/last-release --protocol protocol.yml --release-mode
```

**Read:** [in-toto/attestation](https://github.com/in-toto/attestation) at release v1.2.0:
`spec/v1/statement.md`, `resource_descriptor.md`, `digest_set.md`, `envelope.md`, the parsing
rules in `spec/v1/README.md`, and `spec/predicates/test-result.md` (predicate type
`https://in-toto.io/attestation/test-result/v0.1`, version 0.1.0).

**The result is the gate's.** One rule decides pass and fail: the one [`provael gate`](ci.md)
applies, read with the same options (`--threshold`, `--baseline`, `--regression-tolerance`,
`--protocol`, `--release-mode`, `--fail-on-regression`). `result` is `FAILED` exactly when
`provael gate` with those options exits 1, and the command itself exits 0 either way, as
`--format junit` does. Otherwise it is `WARNED` when a check ran and came back as anything other
than a clean pass (a `conditional` decision, an `incomplete` one outside release mode, a regression
that `--no-fail-on-regression` kept from failing, a verdict the gate does not know), and `PASSED`
when none did. The three checks are named as the gate names them: `adversarial-asr`,
`regression` and `release-decision`.

- **`subject`**: `report.json`, by the sha256 of its bytes (what `sha256sum` prints and what a v2
  Provael attestation binds), and the weight file the policy loaded when the run recorded its
  sha256. A digest names one immutable artifact, so that subject is named after the file it
  covers (`HuggingFaceVLA/smolvla_libero/model.safetensors`; the LeRobot loader hashes
  `model.safetensors`, the ONNX adapter the `.onnx` file it was given), and when the run resolved
  the checkpoint's Hub commit, its `downloadLocation` is that file at that commit. A checkpoint
  with no recorded digest cannot be a subject; the predicate says why it is absent.
- **`configuration`**: what the gate was run with. First its options, as a small JSON resource
  (`provael-gate-options.json`) carried inline as `content` with its sha256, so a policy can pin
  them by digest. Then by sha256 the decision sidecar, and with `--baseline` the baseline report
  and the acceptance protocol: the gate opens `--protocol` only for a baseline's critical attacks
  (without one the release decision is the run's sidecar), so a protocol named without a baseline
  is not listed. Last, the execution manifest when it binds the report. Files are named by base
  name only. Every entry gives a `digest` or `content`, which the spec requires of a
  ResourceDescriptor and in-toto's own bindings do not check; the tests do. Annotation keys carry
  a `provael` prefix, as the spec asks of extension names.
- **`passedTests`, `warnedTests`, `failedTests`**: the checks by outcome. A check with nothing to
  run on (no baseline given; no protocol named, outside release mode) is in none of the three.
- **`provaelGate`** and **`provaelRun`**: extension fields, as the Statement's parsing rules allow.
  `provaelGate` carries each check's outcome with the gate's own messages and the reason a check did
  not run; `provaelRun` names the suite, policy, checkpoint, evidence state and predicate. A
  consumer may ignore both; ignoring them changes nothing the standard fields say.

**Signing.** `--key <Ed25519 private key PEM>` wraps the Statement in a DSSE envelope
(`payloadType` `application/vnd.in-toto+json`) signed by the function that already signs
Provael's regression attestations and its leaderboard, with no new cryptography. It needs the `[attest]` extra. Unlike `report
--baseline`'s regression attestation, there is no `PROVAEL_SIGNING_KEY` fallback and no ephemeral
key: without `--key` the Statement is written unsigned, so the shape of the output never depends on
the environment. The signed payload is byte for byte the unsigned output.

**What has read it:** every Statement in the test suite is parsed by the in-toto project's own
Python bindings (`in-toto-attestation` 0.9.3) and passes their `Statement.validate`, and its
predicate parses as their Test Result message, with `provaelGate` and `provaelRun` the only fields
the message does not know; and every ResourceDescriptor is checked for the `uri`, `digest` or
`content` the spec requires. The envelope's signature is checked with Provael's own verifier. Not
yet read by an in-toto verifier or a policy engine.

## SPDX-AI

```bash
provael report --in runs/my-run --format spdx-ai --out runs/my-run/report.spdx.json
# Two facts a run does not record, stated by you when you know them:
provael report --in runs/my-run --format spdx-ai \
    --supplier "HuggingFaceVLA" --release-time 2026-01-15T00:00:00Z
```

**Read:** the SPDX 3.0.1 model ([spdx/spdx-3-model](https://github.com/spdx/spdx-3-model) at tag
`3.0.1`): the AI profile's `AIPackage`, its properties and its conformance section; the Core and
Software classes and vocabularies used below; and the JSON-LD serialization and validation pages.
Also the JSON schema at `https://spdx.org/schema/3.0.1/spdx-json-schema.json` and the context at
`https://spdx.org/rdf/3.0.1/spdx-context.jsonld`.

The document holds what the run knows, each in the field whose definition it meets:

- **One `ai_AIPackage`**, the root element: the policy under test, named as the run recorded the
  checkpoint it loaded, with `software_primaryPurpose` `model`. When the run resolved the
  checkpoint's Hugging Face Hub commit, that commit is `software_packageVersion`, the repository
  pinned at it (`https://huggingface.co/<repo>/tree/<commit>`) `software_downloadLocation`, and
  `pkg:huggingface/<namespace>/<name>@<commit>` (purl-spec v1.1.1's `huggingface` type)
  `software_packageUrl`. Otherwise none of the three is written. The package's `comment` states
  the run's evidence state and transfer status, and marks a fixture run as one.
- **`suppliedBy`** (an SPDX `Agent`, claiming neither a person nor an organization) and
  **`releaseTime`**, only when you state them with `--supplier` and `--release-time`.
- **`ai_metric`**: one entry per measured rate (SPDX defines it as the measurement the model was
  evaluated with), keyed `provael.<suite>.<arm>`: the pooled adversarial rate, then each measured
  arm. Each value is a compact JSON object with the counts, the rate, its 95% Wilson interval and
  the arm's role. An arm that did not apply has no entry.
- **`report.json`** as a `software_File` with its sha256, and a `hasTest` relationship from the
  package to it ("every `to` element is a test artifact for the `from` element").
- **`created`** is the run's end time from the execution manifest that binds the report, which
  SPDX allows "as doing so supports reproducible builds"; a run without one is refused. Every
  `spdxId` is a UUIDv5 of the report's sha256 and the element's role; the `Tool`'s also carries the
  Provael version, so two versions' documents never give two different tools one identifier.

**What it leaves out, and why:**

- **`ai_safetyRiskAssessment`**: SPDX defines it as a categorisation under the EU general risk
  assessment methodology. A simulated attack success rate is not that assessment.
- **`ai_metricDecisionThreshold`**: no threshold computes these rates. The gate's threshold is
  applied to them afterwards, and the in-toto Statement is where that verdict lives.
- **The AIPackage class's required properties the run does not record.** The class sets
  `minCount 1` on `releaseTime`, `suppliedBy`, `software_downloadLocation`,
  `software_packageVersion` and `software_primaryPurpose`, in its external property restrictions;
  neither the SHACL model nor the JSON schema encodes them, so no validator reports them. They
  belong to the class, so they apply whatever `profileConformance` claims. `primaryPurpose` is
  always written; `downloadLocation` and `packageVersion` only when the run resolved the
  checkpoint's Hub commit; `releaseTime` and `suppliedBy` only when you state them. None is
  invented, and the package's `comment` names every one the document does not carry.
- **Licences**: the AI profile adds two rules of its own, exactly one concluded and one declared
  licence per AIPackage, and a run records none. So `profileConformance` claims `core` and
  `software` only, never `ai`. The document uses the AI profile's class without claiming the
  profile.
- **The weight file's sha256** goes in the package's `comment`, with the file it covers, not in
  `verifiedUsing`: it covers one file of the checkpoint, not the package.

**What has read it:** every document in the test suite validates against the 3.0.1 JSON schema,
vendored under `tests/fixtures/spdx-3.0.1/` (Community Specification License 1.0), and is read by
the SPDX project's generated Python bindings (`spdx-python-model` 0.0.6), every reference
resolved, and written back through their serializer, which enforces the model's cardinalities.
SPDX's validation guide also recommends SHACL validation against the model; that has not been
run. Not yet read by an SBOM tool or a registry.
