---
description: "What each report.json schema version from 3 to 9 added, which Provael release introduced it, and what a reader of an older report has to do."
---

# Migration: report schema v3 to v9

Every `report.json` declares a `schema_version`. A report without the field is version 1. Version 2,
which split the adversarial headline from the all-episode rate, has its own page:
[Migration (schema v2)](migration-v2.md). This page covers versions 3 to 9.

Every bump in this range is **additive**: it added fields, each with a default, which is what lets
an older report load under a newer model (the published JSON Schemas state the same of every bump
so far). The facts below come from `src/provael/types.py` (the
`schema_version` field's description and the models), the projection tables in
`src/provael/attest.py`, and the CHANGELOG entry that introduced each version. Every field, with
the version that added it, is listed in the [report.json field reference](report-json.md).

## Rules for any reader of an older report

1. **Branch on `schema_version`, and read a missing one as 1.** Fields added after a report's
   declared version are absent from it.
2. **An absent field means "not recorded", never `false` or `0`.** A schema-4 report carries no
   `policy_seed` because the field did not exist, not because the policy's sampler was seeded at 0.
3. **Load it with Provael rather than re-deriving it.** `RunReport` loads every version from 1 to
   9 and fills a newer field with its default. Two readers rebuild what an older report did not
   store: `RunReport.adversarial_headline()` recomputes the adversarial headline from `results`
   when the stored fields are absent, and `provael.scoring.asr.report_rates` rebuilds the `rates`
   block (schema 9) from the counts and episodes an older report did store. Neither changes what
   the report says.
4. **An older Provael refuses some newer fields and silently drops others, so check
   `schema_version` first.** `RunReport` and `DeployedPolicy` are declared `extra="forbid"`: a
   tool that predates a top-level field (schema 6's `deployed_policy`, schema 9's `rates` and the
   rest) or a `deployed_policy` field (schema 9) rejects a report carrying it at load. Each result
   (`AttackResult`), each `calibration.<task>` entry (`CalibrationMeta`) and each `trajectory` are
   not declared that way, in this release or the ones before it: a tool that predates a field
   there loads the report and drops the field without a word. That covers what schemas 3, 4, 5, 8
   and 9 added to each result, schema 7's calibration keys and schema 9's `channels`. Schemas 3, 4,
   5, 7 and 8 added nothing at the top level, so an older tool loads a report of any of those
   versions as if it were the version the tool knows. Compare
   the report's `schema_version` with the newest your Provael writes before you rely on its reading,
   and to read a newer report, upgrade Provael.
5. **Digest a report through `provael.attest.report_projection`, never by re-serialising it.** The
   projection strips every field added after the report's declared version, so a schema-2 report
   digests to its schema-2 bytes whichever Provael is installed, and the execution manifests and v1
   attestations issued for older reports keep verifying. A v2 attestation (from 0.45.0) binds the
   bytes of `report.json` itself, so no model change can move it.
6. **Validate with a published JSON Schema.** `schemas/report.v4.schema.json` to
   `schemas/report.v9.schema.json` are published, and a superseded file stays committed. Each
   accepts a report declaring its own version or lower and refuses a higher one.
   `tests/test_published_schemas.py` holds a superseded file's name, `$id` and version ceiling to
   each other and below the current version, and checks it still accepts the committed reports at
   or below its version; it does not pin the file's bytes. No file was published for versions 1 to
   3; the current schema accepts every committed report, schema 2 included, and the same test
   checks that.

## Version by version

| Schema | First release | Where | What it added |
|---|---|---|---|
| 3 | 0.35.0 | each result | `trajectory` |
| 4 | 0.36.0 | each result | `weight_corruption` |
| 5 | 0.38.0 | each result | `policy_seed` |
| 6 | 0.42.0 | top level | `deployed_policy` |
| 7 | 0.45.0 | each `calibration.<task>` entry | `split`, `eval_fpr`, `binding` |
| 8 | 0.47.0 | each result | `init_state` |
| 9 | 0.48.0 | top level, each result, `deployed_policy`, `trajectory` | listed below |

### Schema 3: per-episode trajectories (0.35.0)

**Added.** `results[].trajectory`: the per-step calibration signal of every episode, benign and
adversarial, stored as base64 zlib float32 with an explicit `shape`. The sample is taken before the
unsafe check ends the episode, so the violating step is included.

**Why.** The signal a keep-out calibration needs was computed on every step and then discarded, so
no finished run could feed a calibration (#136).

**Reading an older report.** A report declaring 2 or lower has no trajectories, and they cannot be
recovered: it can still be read and scored, but it cannot feed a calibration. The CHANGELOG entry
notes that every artifact under `results/` at the time predated schema 3.

### Schema 4: bit-flip parameters per result (0.36.0)

**Added.** `results[].weight_corruption`: the number of flips, the selection rule, its seed, the
parameter count, the bit width, the flipped bit indices, and `emulated`.

**Why.** The flip budget and the selection rule are part of the result: the same rate at a
different budget is a different finding, so they are recorded per result rather than left to a
config the report does not contain.

**Reading an older report.** A weight-integrity result in a report declaring 3 or lower does not
say which budget or selection rule produced it. Take those from the run's own config if you have
it; the report cannot tell you.

### Schema 5: the policy's own sampler seed (0.38.0)

**Added.** `results[].policy_seed`: the seed the policy's own sampler was set to, as the adapter
reports it applied it, or `null` where the adapter does not seed (the openpi client, whose server
protocol has no seed field). The environment seed was always recorded; this is the policy's.

**Why.** Nothing had seeded the policy's sampler, so two rows measured at the same commit were not
comparable. The CHANGELOG entry is explicit that this records the seed and does not claim
bit-identical runs.

**Reading an older report.** Treat each stochastic episode in a report declaring 4 or lower as one
unseeded draw. The leaderboard's `validate_report` refuses a stochastic submission at schema 5 or
later that records no `policy_seed` on any episode, and accepts an older one with a named warning,
because the field did not exist when it was measured.

### Schema 6: the deployed policy (0.42.0)

**Added.** Top-level `deployed_policy`: the policy that actually executed, as the adapter resolved
it at load (its class, the checkpoint loaded and its revision, the action unnormaliser applied, the
controller convention) under one `digest`, beside `model`, which still names what was requested.

**Why.** Two deployments can agree on `model` and execute differently (#227). `combine` refuses to
pool shards whose deployed digests differ, and the execution manifest's checkpoint fields are
filled from this block.

**Reading an older report.** Only the requested `model` is known. Do not assume the executed
checkpoint, revision or unnormaliser matched it; the report does not say.

### Schema 7: how a calibration was split and whether it binds (0.45.0)

**Added.** In each `calibration.<task>` entry: `split` (which split the calibration came from),
`eval_fpr` (its false-positive rate on the evaluation split) and `binding` (`valid`,
`invalid: <reason>`, or `null`).

**Why.** A predicate tuned on the seeds it was scored on and one bound by a held-out evaluation
looked the same in a report.

**Reading an older report.** Per the CHANGELOG, an entry without these keys loads as what it is: a
two-way fit with no binding. Do not read it as a bound calibration.

### Schema 8: the initial state each episode loaded (0.47.0)

**Added.** `results[].init_state`: the fixed initial state the episode's reset loaded. On LIBERO the
seed does not choose the starting scene (lerobot's reset counter does), so without this a report
could not say which state an episode started from.

**Why.** The calibrate plan step needs it to keep a fit off the states a scored run used; with
recorded states it refuses any overlap.

**Reading an older report.** The initial state of each LIBERO episode is unknown, so do not assume
that two arms run at the same seed started from the same state. For a run whose records carry no
states, the plan step falls back to its older check, which can see only each task's first episode.

### Schema 9: runtime identity, scene, ending, inputs and rates (0.48.0)

**Added**, by location:

- **Top level:** `termination_mode` (`first-event`, the default and how every earlier run ended,
  or `fixed-horizon`), `sim_model_digests` (per task, the compiled simulator model's digest),
  `scene_pairing` (how many attacked episodes started from their benign twin's scene), `rates`
  (every rate with its counts, its interval's method and level, and its unjudged count),
  `predicates` (per task, the predicate it was scored against, with a digest), and `competence`
  (the competence pre-run, when a run asks for one).
- **Each result:** `scene_t0_digest` and `scene_t0` (the starting scene, read from the simulator
  after reset), `termination`, `verdict` and `unjudged_reason`, `observation` (whether an exit was
  established, from what vantage, and how many steps had no pose), `failure_cause`, and
  `delivered_inputs` (digests of the instructions and images handed to the policy, and the
  attack's parameters as read).
- **`deployed_policy`:** the rest of the runtime identity: `input_normaliser`, the pre- and
  post-processor and weight digests, `rename_map`, `camera_keys`, `denoising_steps`,
  `control_rate_hz`, and `temporal_ensemble_coeff` and `discrete_state_input` where a policy has
  them.
- **`trajectory`:** `channels`, naming each recorded column.

**Why.** The CHANGELOG gives a reason per field. In short: two loads of one checkpoint can execute
differently; an equal `init_state` is an equal index and not proof of an equal scene (E-2026-19); a
missing pose was being read as "never left the envelope"; and a rate quoted without its counts and
its interval's method invites rebuilding it from a rounded float.

**Reading an older report.**

- **Every episode counts as judged.** A report before schema 9 records no `verdict`, so every
  applicable episode in it is scored exactly as before (`AttackResult.scored`), and no committed
  number moves.
- **Rates.** Read them through `provael.scoring.asr.report_rates`, which returns the stored block
  for a schema-9 report and rebuilds it for an older one from what that report stored.
- **Termination.** A missing `termination_mode` reads as `first-event`, which is how every earlier
  run ended. Succ-But-Unsafe, risk exposure time and cumulative cost cannot be observed on a
  first-event run (E-2026-21), so an older report cannot supply them.
- **Trajectories.** One without `channels` is still decoded by its width, as it always was.
- **Scene, inputs and predicate.** Absent means unrecorded: an older report cannot show which scene
  an episode started from, what the policy was handed, or which predicate scored a task.

Report schema 9 is not the execution manifest's schema, which moved to version 4 in the same
release; the manifest is a separate file with its own version.
