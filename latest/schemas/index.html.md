# Evidence schemas and `provael validate`

Every evidence file Provael writes or reads, apart from the files listed under
[Not covered](https://docs.provael.com/latest/schemas/#not-covered), has a published JSON Schema (draft 2020-12) under
[`schemas/`](https://github.com/provael/provael/tree/main/schemas), and
`provael validate` checks files against them. `report.json` and `leaderboard.json` have had
schemas since well before this page; the other sixteen, and the `validate` command, are new in
0.49.0.

A schema checks a file's shape: which keys it has and what types they hold. It does not check
that the numbers in it are right, that a run happened, or that anyone should trust it. For that,
an attestation binds a report by digest and signature ([Attestation format](https://docs.provael.com/latest/attestation-format/)).

## What is published

| Kind | File it describes | Schema | Source |
| --- | --- | --- | --- |
| `report` | `report.json` | `report.v9.schema.json` | model `provael.types.RunReport` |
| `execution-manifest` | `execution-manifest.json` | `execution-manifest.v4.schema.json` | model `provael.execution.ExecutionManifest` |
| `decision` | `report.decision.json` | `decision.v1.schema.json` | model `provael.verdict.ReleaseDecision` |
| `compliance` | `report.compliance.json` | `compliance.v1.schema.json` | model `provael.compliance.ComplianceReport` |
| `timing` | `timing.json` | `timing.v1.schema.json` | hand-written |
| `attestation` | `attestation.json`, `attestation.*.json`, `*.attestation.json` | `attestation.v2.schema.json` | model `provael.attest.AttestationBundle` |
| `attestation-statement` | the decoded payload of a bundle (`--kind` only) | `attestation-statement.v2.schema.json` | model `provael.attest.AttestationStatement` |
| `trust-store` | `trust.json`, `trust-store.json` | `trust-store.v1.schema.json` | model `provael.attest.TrustStore` |
| `dossier` | `dossier.json` (either profile) | `dossier.v1.schema.json` | hand-written |
| `evidence-manifest` | `evidence-manifest.json` | `evidence-manifest.v2.schema.json` | hand-written |
| `mitigation` | `report.mitigation.json` | `mitigation.v1.schema.json` | model `provael.defenses.measure.MitigationReport` |
| `regression` | `report.regression.json` | `regression.v1.schema.json` | model `provael.regression.RegressionDiff` |
| `regression-attestation` | `report.regression.attestation.json` | `regression-attestation.v1.schema.json` | model `provael.regression.RegressionAttestation` |
| `checkpoint-integrity` | `checkpoint-integrity.json` | `checkpoint-integrity.v1.schema.json` | model `provael.integrity.CheckpointIntegrity` |
| `campaign` | `campaign.json` | `campaign.v1.schema.json` | hand-written |
| `leaderboard` | `leaderboard.json` | `leaderboard.v7.schema.json` | model `provael.leaderboard.Leaderboard` |
| `acceptance-protocol` | `*protocol*.yml`, `.yaml` or `.json` | `acceptance-protocol.v1.schema.json` | model `provael.verdict.AcceptanceProtocol` |
| `recipe` | a recipe YAML (`--kind` only) | `recipe.v1.schema.json` | model `provael.config.RunConfig` |

**Generated, where a model exists.** `scripts/gen_schemas.py` writes each schema from the
pydantic model that writes the file (or, for the three inputs, the protocol, the trust store and
the recipe, the model that reads it), so a schema cannot describe a model that has moved. Each
schema's `$comment` names its model. The registry the script reads, the command validates with and
the tests check against is `provael.evidence_schemas.KINDS`.

**Hand-written, where none does.** The dossier, the evidence manifest, the campaign view and the
timing sidecar are built as plain dicts, so their schemas are written by hand in
`provael.handwritten_schemas` and say `HAND-WRITTEN` in their description. Every key the writer
always emits is required; a key it emits only sometimes is described and optional. The test suite
writes a fresh file of each kind and fails if it carries a key the schema does not describe. Two
nested blocks are typed only as objects, because they have schemas of their own: the campaign's
`report` (a `RunReport`) and the dossier's `attestation_statement`. `provael validate` checks
those through their models too.

**Versions.** A schema's file name carries the version of the format it describes: the file's own
`schema_version` or `manifest_schema_version` (capped with `maximum`: a schema accepts that
version or lower, and refuses a higher one), or the `/vN` of the format id it declares (pinned with
`enum`: any other id is refused). A file that carries no version of its own (the decision, the
compliance report, the regression diff and its attestation, the protocol, the recipe) starts at 1,
and its schema says the file cannot tell a reader which revision it follows, so pin the schema's
`$id`. A protocol's own `version` field is its author's revision of the criteria, not a format
version. When a version moves, a new file is written beside the old one, and the old one stays at
its URL. The attestation envelope carries no version either; its 2 is the version of the statement
format Provael issues.

**Not described.** A `provael-attestation/v1` statement, inside the bundles issued up to 0.44:
its regulatory clock predates the `date_precision` the current model requires
([E-2026-17](https://docs.provael.com/latest/errata/)). Those bundles still verify with `provael attest --verify`.

## `provael validate`

```bash
provael validate runs/attest/report.json runs/attest/execution-manifest.json \
  runs/attest/attestation.json
# ok: runs/attest/report.json [report v9]
# ok: runs/attest/execution-manifest.json [execution-manifest v4]
# ok: runs/attest/attestation.json [attestation v2]

provael validate --kind recipe examples/recipes/ci-gate.yml
```

The kind comes from each file's name (an exact name before a pattern, so
`report.regression.attestation.json` is a regression attestation), or from `--kind` for every
file given. The content is never sniffed to guess a kind.

It prints one line per file on stdout: `ok`, `invalid` with the first problem and a count of the
rest, `unknown` (no kind for the name; a SARIF, OSCAL, CycloneDX or AVID file, or a `*.schema.json`,
is named as such), or `unreadable`. The problems after the first go to stderr.

| Exit code | Meaning |
| --- | --- |
| 0 | every file is valid |
| 1 | every file was checked, and at least one is invalid |
| 2 | at least one file could not be checked: unreadable, or no kind for its name; also an unknown `--kind` |

2 outranks 1: a file that was never checked has not been shown valid, so a gate that reads only
"non-zero" cannot take a partial check for a clean one. A file that was read but does not parse as
JSON (or YAML, for a protocol or a recipe) is invalid, not unreadable.

**What it checks with.** The `jsonschema` package is a development dependency of Provael, not a
runtime one, so `validate` does not use it. A model-backed kind is loaded through the pydantic
model its schema is generated from (`model_validate_json`, or `model_validate` for YAML), in
pydantic's default mode, the same loading Provael applies to the files it reads back. That also
applies the model's cross-field rules, such as a numerator above its denominator or a date written
more finely than its precision, which the schema cannot express; and pydantic's default mode
accepts a few values a strict JSON Schema validator refuses, such as a number written as a string.
A hand-written kind is checked against its schema object by
`provael.evidence_schemas.check_instance`, which implements only the keywords those schemas use and
refuses any other; the tests hold it to `jsonschema` case by case. Either way, a version or format
id the schema does not document is refused.

To check a file against the published schema itself, use any draft 2020-12 validator, for example
the `jsonschema` package:

```python
import json
from jsonschema import Draft202012Validator

schema = json.load(open("schemas/report.v9.schema.json", encoding="utf-8"))
Draft202012Validator(schema).validate(json.load(open("report.json", encoding="utf-8")))
```

## Not covered

- **Third-party formats**, which have schemas of their own: SARIF 2.1.0 (`report.sarif`,
  `report.regression.sarif`), OSCAL (`report.oscal.json`, `dossier.oscal.json`), CycloneDX
  (`report.mlbom.json`), AVID (`report.avid.json`), Every Eval Ever (`export --format
  every-eval-ever`), the in-toto Test Result Statement (`report --format in-toto-test-result`),
  SPDX 3.0.1 (`report --format spdx-ai`; the three are on
  [Evaluation formats](https://docs.provael.com/latest/eval-formats/), with the outside schemas their tests validate against)
  and JUnit XML (`report --format junit`, the release gate's checks as test cases;
  [Test reports and an HTML page](https://docs.provael.com/latest/ci-reports/)), which is XML and is not JSON Schema's to
  describe.
- **The `watch/` files** (`registry.json`, `release.json`, `measurements.json`, `freshness.json`,
  `publish-freshness.json`, `coverage.json`, and `watch/campaign.json`, which is the campaign
  *progress* format `provael-campaign-progress/1`, not a campaign view: `validate` reports it
  invalid as a `campaign`). `results/rfm_submission_2026-11/campaign.json` is that submission's
  own record and is not a campaign view either.
- **Other outputs**: the crosswalk exports (`crosswalk.*.json`), study summaries
  (`summary.json`), `offline-observation.json`, the transfer-test JSON (`transfer-test --out`),
  calibration artifacts, the Hugging Face `.eval_results/*.yaml` entries
  (`provael export --format hf-eval`, Hugging Face's format), the LeRobotDataset directory
  `provael export --format lerobot-dataset` writes (LeRobot's v3.0 format, with Provael's
  `meta/provael.json` and `meta/provael_manifest.json` described on
  [its page](https://docs.provael.com/latest/lerobot-dataset/)), the MCAP file `provael export --format mcap` writes (MCAP's
  format; each topic's JSON Schema travels inside the file, and [its page](https://docs.provael.com/latest/mcap/) describes
  them), the `.eval` log `provael export --format inspect-eval` writes (Inspect AI's format, read
  back by its own reader; [its page](https://docs.provael.com/latest/inspect/)), the JSON lines logs
  (`defense-log.jsonl`, trial ledgers, and the `trials.jsonl` and run-level `watch.jsonl` that
  `provael watch` keeps in its `--dir`), `chunks.npz`, the episode videos, and the Markdown and
  HTML renders (`report.md`, `report.*.md`, the page `report --format html` writes,
  `dossier.html`).
- **Other inputs**: the `--init-states` JSON `provael attack` reads, the operator profile
  `provael dossier --component-metadata` reads, the scheduled GPU lane's campaign plan
  (`studies/scheduled_campaign/plan.json`, format `provael-campaign-plan/1`; a campaign view
  repeats part of it as `plan`, which the campaign schema describes), and the Ed25519 keys in PEM
  (`--key`, `--pubkey`, and the `attestation.pub` that `attest` writes beside a bundle).

The `policy-server-*.v1.schema.json` files in the same directory describe the messages of the
[policy server protocol](https://docs.provael.com/latest/policy-server-protocol/), not files, and `validate` does not check them.
