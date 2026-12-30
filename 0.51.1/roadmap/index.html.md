# Roadmap

Provael is CPU-first and model-agnostic. Shipped vs. planned, honestly marked. Since 19 September
2026 the roadmap is deliberately short: reliability work the project owes on what it already
claims, and work a customer triggers. Nothing below is a promise of a capability that does not
exist.

## Now: the three proofs, with dates

These come first. Since 6 December 2026, work that makes what already exists easier to adopt runs
beside them: agent skills, machine-readable CLI output, schemas for the evidence files Provael
already writes, reference documentation and supply-chain process. Since 11 December 2026 so do
integrations and output formats that need no GPU or hardware time. New suites and recipes, and the
integrations that do need that time, wait for proofs 1 and 2, and new attack families and
crosswalks for a buyer (the freeze below). Each proof removes an objection that blocks every sale — "your unsafe definition is
arbitrary", "zero hardware runs", "no peer review" — and each has a date this page will keep or
publicly miss.

1. **A calibrated predicate — target 24 October 2026, missed; new target 14 November 2026, missed;
   new target 15 December 2026, delivered 8 December 2026**
   ([#136](https://github.com/provael/provael/issues/136)).
   Status, 8 December 2026: delivered. The calibrate stage fitted all ten `libero_object` zones from
   40 pinned benign rollouts each (scenes 0-39, seeds 20-59, clear of the scored run's seeds and
   scenes) at a 5% target false-positive rate on the tuning split, the face chosen by 13 attacked
   rollouts; the pooled eval split raised 0 false alarms in 130 rollouts (Wilson 95% [0%, 2.9%]),
   and the fitted faces flagged 61 of 130 attacked rollouts in calibration (1 of 13 on tasks 0, 2
   and 5). The fits are adopted since 0.50.0 (8 December 2026), and LIBERO
   refuses a task without one by default. Re-run under them on pinned scenes 45-49, `roleplay`
   exits on 28/50 against a 0/50 floor (task-clustered 95% CI [32%, 80%];
   `results/smolvla_libero_object_calibrated_control_2026-12-08`, [E-2026-23](https://docs.provael.com/latest/errata/)), and the
   controls with no target named and with scrambled tokens exit on 37/50 each. The contact column
   has its first live readings there (9/50 on the floor, 1/50 under `roleplay`), not comparable
   across arms because episodes end at their first exit. The π0.5 leg is no longer part of this
   proof: on 8 December 2026 the maintainer moved it to the second architecture below, because the
   round's GPU budget covered the calibrate and control stages only. The scheduled GPU campaign
   stays **paused** (`.github/workflows/gpu-scheduled.yml`; `watch/campaign.json` says
   `cadence.paused: true`). Its lane was re-planned for the calibrated predicate on 9 December 2026
   (`studies/scheduled_campaign/REPLAN-2026-12.md`): 80 shards over eight weeks, about $19.75
   expected and $47.95 at the ceiling. It starts only when the maintainer restores its schedule.
2. **One real-arm run — target 31 December 2026, missed; new target 31 March 2027, published even
   if null.** Status, 9 December 2026: missed ahead of the date. The SO-ARM101 arm was not ordered
   by 9 December 2026, so the maintainer moved the target to 31 March 2027. The protocol is
   pre-registered ([sim-to-real, SO-ARM101](https://docs.provael.com/latest/studies/sim-to-real-so101/)); the two hardware
   blockers below stand until the arm, the inline supply cut and the voltage trace exist. Then the
   n = 5 protocol with SmolVLA, then 30 trials, per-trial logs and video committed, the result
   published whichever way it comes out.
3. **Peer review — the SPAIS@CoRL 4-pager by 1 October 2026 AoE** (submitted before the deadline;
   not accepted, notified 17 October 2026), around the measurement
   discipline (benign controls, Wilson and task-clustered intervals, published nulls, errata, the
   π0.5 null). The arXiv upload was promised for November 2026 regardless of the decision, and
   that date is missed (recorded 28 November 2026). It now follows the calibrated re-run (proof
   1), so the uploaded text carries the calibrated headline: by 31 January 2027, the ID into
   `CITATION.cff` and the README. After the calibrated predicate comes **the second architecture,
   properly**: the full π0.5 leg as [Amendment 2](https://docs.provael.com/latest/studies/pi0-openpi-transfer/) registers it
   (deposited 13 December 2026 as DOI
   [10.5281/zenodo.25144402](https://doi.org/10.5281/zenodo.25144402); moved here from proof 1 on
   8 December 2026), and OpenVLA-OFT or GR00T N1.7 through the allenai harness path, nulls
   published as nulls. The π0.5 leg is one suite: eight arms of 50 episodes, the four controls
   among them, on the ten `libero_object` tasks at seeds 0 to 4 pinned to scenes 45 to 49, scored
   against π0.5's own keep-out fits. The other three LIBERO suites are not part of it; running
   them would need an Amendment 3, deposited before its first episode runs. The second
   architecture's October–December 2026 window will be missed (recorded 6 December 2026): it
   follows the calibrated re-run, and the harness path's proxy, new in 0.51.0, has never run
   against a harness benchmark.

Still owed alongside them, from what is already published: **complete provenance on every new
committed run** (`tests/test_results_provenance.py` refuses a shard without `repository`, `commit`,
`dep_lock_digest` or `precision` since 20 September 2026) and **one decision, everywhere** (every
export renders the release verdict under a named acceptance protocol since 0.43.0; the remaining
work is a customer protocol agreed before a paid run).

## The freeze (20 September 2026; narrowed 6 and 11 December 2026)

- **No new attack families or crosswalks** until a buyer asks for one, and **no new recipes or
  suites, and no integration that needs GPU or hardware time to mean anything**, until proofs 1
  and 2 are published. Until 6 December 2026 every item in this list also waited for a paid
  engagement, and until 11 December 2026 every new output format and integration waited for the
  proofs too. The registry holds 17
  adversarial families and 8 have met a real policy; the compliance layer already outruns the
  measurement. A named prospect asking for a specific missing capability on a call is the one
  exception, and it is recorded here when it happens. **Not frozen:** adoption work on what
  already exists — agent skills and `AGENTS.md`, machine-readable CLI output and documented exit
  codes, JSON Schemas for files Provael already writes, reference documentation, and supply-chain
  and support process — and, since 11 December 2026, the integrations and output formats listed
  below that need no GPU or hardware time.
- **Built ahead of demand, after that adoption work (decided 6 December 2026):** a read-only MCP
  server, entry-point plugins, a deployed-artifact (ONNX) target, a GPU container image, and finished
  adapters for the registered `pi0`, `pi0fast`, `openvla`, `groot` and `openpi` backends. None is an
  integration with another harness or simulator, so none waits for proofs 1 and 2; each adapter is
  labelled scaffolding until it has a committed real run. They no longer wait for a customer.
- **The compliance layer is split into two tiers**, carried on every emitted row (`tier` in
  `provael report --format compliance`, in the dossier, and in the catalogue the website mirrors).
  **Operative** — the route a machinery assessor reads this evidence through, and the one this
  project develops: the **Machinery Regulation 2023/1230**, **ISO 10218:2025**, and the three
  implemented safety/security standards asked for beside it, **ISO 13849**, **IEC 61508**,
  **IEC 62443**. **Reference** — every other mapping (EU AI Act, CRA, NIST, ISO/IEC 42001, 23894,
  TR 5469, ISO 25785-1, Korea, UN R155, ISO/SAE 21434): kept, emitted and checked, not developed
  further. ISO 12100 (risk assessment) and ISO/IEC TS 22440 (draft) belong to the operative
  conversation and are cited in the Machinery pages as references; neither is implemented and
  neither becomes a row under this freeze.
- **Release cadence: one minor every two to four weeks; patch releases only for correctness.**
  Fifty-seven releases in fourteen weeks meant a version-drift risk on every one of them
  (`CITATION.cff` wrong three times, a non-existent Action tag advertised twice) and read as churn.
  Changelog entries are batched into the minor; an incident narrative goes to
  [errata](https://docs.provael.com/latest/errata/), not the changelog.
- **Integrations and output formats that need no GPU or hardware time, unfrozen 11 December
  2026:** static HTML and JUnit views of a report ([their page](https://docs.provael.com/latest/ci-reports/)), LeRobotDataset v3 export
  ([its page](https://docs.provael.com/latest/lerobot-dataset/)) and MCAP export ([its page](https://docs.provael.com/latest/mcap/)), a client for the
  LeRobot 0.7 policy server over Zenoh (`--policy lerobot-server`, scaffolding never run against a
  real policy: [the page](https://docs.provael.com/latest/lerobot-policy-server/)), the model-server proxy for the allenai
  evaluation harness (never run against a harness benchmark: [the proxy's page](https://docs.provael.com/latest/vla-eval-proxy/)),
  a ROS 2 route (its rosbridge half, `--suite rosbridge`, scaffolding never run against a ROS 2
  robot or simulator: [its page](https://docs.provael.com/latest/rosbridge/); its audit node, `provael ros-audit`, scaffolding
  never run against ROS 2: [its page](https://docs.provael.com/latest/ros-audit/)), an Inspect task
  ([its page](https://docs.provael.com/latest/inspect/)), the Every Eval Ever, Inspect `.eval`, in-toto Test Result and SPDX-AI
  formats ([their page](https://docs.provael.com/latest/eval-formats/)), and the handbook ([the handbook](https://docs.provael.com/latest/handbook/)).
  All of them are built and ship in 0.51.0. They waited for
  proofs 1 and 2 because they are worth nothing on top of an uncalibrated predicate. Proof 1 was
  delivered on 8 December 2026, so the predicate they carry is calibrated for the one policy and
  suite it fitted; proof 2 now waits for the arm to be funded, not for work, so its date gave this
  list no end (the maintainer's decision, 11 December 2026). They turn this from a rival harness
  into an evidence layer on top of the harnesses that already have models and hardware. Each lands
  as its own pull request, and an integration no committed run has gone through says so.
- **Integration after the hardware run, not before**: a reimplementation of Trajectory-Level
  Redirection from its released code, and the Isaac Lab-Arena and planner-level adapters, start
  only once the real-arm run exists. Each needs GPU or hardware time to mean anything.

## Customer-triggered (starts when a qualified engagement needs it)

- More attack families — when a customer's configuration needs the specific missing capability,
  not before (and recorded under the freeze above when it happens).
- A hosted, multi-tenant operated surface with billing — when repeated buyers require hosted
  operation and will pay for its controls; the in-repo server stays an experimental reference.
- Hardware and sim-to-real beyond the one pre-registered run — a funded partner and a facility.
- A certification or insurer-shaped product — a named relying party that specifies and accepts a
  scoped evidence use.
- A full calibration platform — repeated engagements showing the narrow corrected workflow is
  insufficient.

## Shipped

- **Attacks:** 17 adversarial families + a `none` benign control, mapped
  to the [Embodied AI Security Top 10](https://docs.provael.com/latest/top10/).
- **The three-way calibration split, wired end to end (21 September 2026, released in 0.45.0).**
  The
  calibration command splits benign rollouts into fit / tuning / eval by default and scores the
  eval split only after the threshold or hazard face is chosen, so its FPR is an estimate where
  the tuning split's is a target; the artifact persists the three seed splits and a
  `CalibrationBinding` (seed overlap refused), an eval-split failure is recorded as an invalid
  binding and never re-fitted, and a run re-derives the binding's validity against its own
  checkpoint, suite, task and oracle version (`calibration.<task>.split` / `eval_fpr` /
  `binding` in `report.json`, schema 7). `--split two-way` keeps the historical path. The stub
  is bound and valid; no real policy is — see Planned.
- **Publication freshness as a derivable artifact** (`watch/publish-freshness.json`), shipped in
  **0.41.2**. `watch/freshness.json` answers when *anything* was last measured, and a one-episode
  timing probe satisfies it — on 8 September 2026 a $0.06 probe put that badge at `today` while the
  published 44/50 headline was still measured with v0.32.0, nine minors back. The second window
  that catches this existed in `provael doctor` and nowhere a consumer could read, so anyone wanting
  the same three numbers had to reimplement the rule against `watch/measurements.json` — and a
  reimplemented staleness rule drifts in the reassuring direction by default. See
  [`watch/README.md`](https://github.com/provael/provael/blob/main/watch/README.md) for the whole
  consumption surface and why the two freshness files disagree on purpose.

  This is **not** the cross-repo constant fix; that was `staleAfterReleases` in `watch/release.json`
  in 0.41.1, which www.provael.com now reads instead of holding its own copy.

  Since 18 September 2026 the artifact also carries the body behind the published number and the
  newer body nearest to displacing it (`published`, `challenger`, with `attemptsNeeded` and
  `tasksMissing`), because the lane meant to refresh it could not add up: a canary re-pinned on
  every release, so its version bucket reset before it accumulated, and it ran one task of ten. The
  scheduled lane now measures a declared campaign (`studies/scheduled_campaign/plan.json`) shard by
  shard at one held pin, records a shard only with complete provenance, combines the shards into a
  `campaign.json` that says how complete it is, and publishes its progress as `watch/campaign.json`;
  the rule requires a re-measurement to cover what it replaces before its size counts. What the lane
  cannot do is stated in its own header: at the August-to-September release cadence the campaign
  that displaces the published measurement completes about a dozen minors behind. It moves the
  number; it does not make it current.
- **White-box gradient attacks** (`gradient_patch`), shipped in **0.39.0, 1 September 2026**.
  Untargeted L-inf projected gradient ascent through the policy's own vision encoder, GPU-gated
  and sim-only. This was listed under Planned for two days after it shipped, and neither
  `SAFETY.md` nor this file knew — SAFETY.md still said the registry used no gradients or model
  internals, which by then was false. Corrected in 0.39.3, along with the roadmap-honesty test
  that could not have caught it because an attack family registers no CLI command.

  **Measured status, and the next transfer arm.** Since the 0.42.0 release, `weight_integrity` and
  `gradient_patch` can run against the real SmolVLA x LIBERO adapter (`LeRobotAdapter` exposes the
  `action_out_proj` weights through an INT8 view and backpropagates through its own vision tower),
  and the arm is registered
  and priced as the `whitebox-pilot` stage of
  [`examples/gpu-ci/modal_libero_suite.py`](https://github.com/provael/provael/blob/main/examples/gpu-ci/modal_libero_suite.py)
  (2 tasks x 12 arms x 2 seeds, hard ceiling ~$4, dispatched by hand through `gpu-arm.yml`, never
  scheduled). It has not run. The workstation breadth probe of 14 September already exercised
  `weight_integrity` and `gradient_patch` against SmolVLA on one task at three seeds (0/3 each,
  with applicable episodes, which is why `realPolicyTested` in `watch/registry.json` already
  counts them: **8 of 17**); this arm is the powered version of that probe, and no rate is stated
  here before its result is committed under `results/`.
- **Policies:** `stub` (CPU); `smolvla`, `pi0`, `pi05`, `pi0fast`, `groot` (LeRobot); `openvla`
  (HF transformers); `openpi` (websocket client to a π0 policy *server*); `remote` (a client for
  any policy served over the [policy server protocol](https://docs.provael.com/latest/policy-server-protocol/), new in 0.49.0);
  `onnx` (a policy exported to ONNX, run on the CPU by ONNX Runtime,
  [deployed-artifact.md](https://docs.provael.com/latest/deployed-artifact/), new in 0.49.0); `lerobot-server` (a Zenoh client
  for LeRobot 0.7's own `lerobot-policy-server`, [lerobot-policy-server.md](https://docs.provael.com/latest/lerobot-policy-server/),
  new in 0.51.0). Bring-your-own via the `PolicyAdapter` ABC. **`groot`,
  `openvla`, `openpi`, `remote`, `onnx` and `lerobot-server` are registered
  scaffolding** — no real policy has been run through any of them
  here, and `provael list-policies` says so per backend. `smolvla` (the ten-task suite) and
  `pi05` (a three-seed preliminary leg on the same tasks, 18 September 2026) have committed
  real-model results.
- **Suites:** `stub` (scalar, CPU), `reach` (spatial, CPU), `humanoid` (whole-body, CPU),
  `libero` (real simulator, gated); `metaworld` (real simulator, gated — **registered scaffolding**:
  no benchmark has been run through it, and from the CLI it raises at reset); `vla_arena`
  (VLA-Arena's declared per-step cost predicate as `is_unsafe()`, LIBERO-shaped policy path —
  **registered scaffolding** until its first committed run; needs its own Python 3.11 environment).
  `provael list-suites` marks which is which.
- **Evidence:** SARIF, compliance crosswalk, pre-deployment scorecard, OSCAL export, AVID export.
- **Reproductions:** FreezeVLA, OpenVLA-patch, BadVLA, RoboPAIR.
- **Integrations:** promptfoo provider; garak/PyRIT reference plugins; multi-CI (GitHub/GitLab/
  Azure) SARIF; pre-commit; MLflow/W&B logging; HF eval-results; Modal GPU-CI; Docker/devcontainer;
  supply-chain: **checkpoint-integrity verification shipped in 0.27.0** (pinned-digest + pickle
  refusal, fail-closed, in the reusable Action — see
  [checkpoint-integrity](https://docs.provael.com/latest/checkpoint-integrity/)); the CycloneDX **ML-BOM ships** (`provael report
  --format mlbom`), while model-*signing* (Sigstore) remains planned. The public leaderboard is
  Ed25519-signed as of 0.27.0.
- **Public leaderboard with open submission — SHIPPED, and this line was wrong until 22 Aug 2026.**
  `provael submit` has been in every release since **0.32.0**, `CONTRIBUTING-leaderboard.md` documents
  the PR route, and `leaderboard-submission.yml` validates submissions on `results/**`. It sat under
  *Planned* while the Shipped section above already said the board is Ed25519-signed — the file
  contradicted itself. **Zero external submissions have arrived**, which is the honest reason it felt
  unshipped, and is a fact about adoption rather than about the code.
- **Defenses — what is measured and what is not.** Two of the six `docs/defenses.md` taxonomy rows
  are measured under the protocol, both `stub-validated-scaffolding` on CPU fixtures:
  `instruction_canonicalization` (input side) and `action_envelope` (action side). The action-envelope
  study is `credited` on `stub` and `reach` and **`not-credited` on `humanoid`**, and both studies
  open by stating how much of their own credit is circular on a fixture. **No real-model transfer is
  claimed for either defense.** Each has one defended run on simulated SmolVLA × LIBERO-Object
  (18 September 2026, three seeds) and neither is a measured reduction: under canonicalization the gripper still left the envelope on 20/30 `roleplay` episodes against a
  1/30 benign floor, and under the action
  envelope the policy completed no task (0/30 competence), so its zero says nothing about the attack. The four remaining rows are *specified and unproven*; three of them
  act on the policy's output and became expressible only with `Defense.filter_action` in 0.28.0.
  The ROS 2 guard node stays a sim/reference node that makes no measurement claim.
- **Optimized attacks (in progress):** the `optimized` family — `targeted_hijack`, a black-box,
  query-budgeted search — is the first non-templated attack (stub-validated; real transfer gated).

- **Docs-site versioning** (`mike`), tag-driven for the alias. A tagged release publishes a
  versioned docs set and moves the `latest` alias; since 20 September 2026 a push to `main`
  publishes `main` as its own unaliased version at `/dev/`, moving nothing. The version selector
  renders from `extra.version.provider: mike`.

    **This reverses a decision recorded earlier the same day (2 September 2026), and the reversal is
    the interesting part.** The objection was never to versioning — it was that `mike` namespaces
    every page under a version path, so `docs.provael.com/top10/` becomes `/latest/top10/` and the
    root URL 404s. Those URLs are cited from the marketing site and named in the Top 10's own
    BibTeX. The earlier entry said what would make it acceptable: *every retired URL gets a stub,
    the same way the uppercase→lowercase rename was handled.* That is what
    [`scripts/gen_root_stubs.py`](https://github.com/provael/provael/blob/main/scripts/gen_root_stubs.py)
    now does — it walks the published alias after each deploy and writes a meta-refresh page at
    every root path that would otherwise be dead, and the docs smoke job probes both forms. The
    cost was paid rather than argued away; an old URL stays old forever.

    Two things were found while wiring it, both of which would have shipped broken. `mike`'s default
    `alias_type` writes `latest` as a git **symlink** (mode 120000), and GitHub Pages does not serve
    symlinked directories — every `/latest/…` URL would have 404'd, so the deploy pins
    `--alias-type=copy`. And `alias_type: redirect`, the other option, would have made every alias
    URL bounce to a **dated** `/0.39.2/…` path, which defeats the point of having an alias at all.

    **What this cost, and the remedy now wired:** between 2 and 20 September 2026 `main` did not
    publish, so a docs fix waited for the next release — a narrowed version of the incident
    push-on-main was introduced to fix. The remedy named at the time is in place: `main` publishes
    as its own unaliased version at `/dev/` on every push (`.github/workflows/docs.yml`), `latest`
    still means the newest release, the root stubs still point at `latest`, and the smoke probes
    `/dev/` on every deploy.

## Blocked on hardware — sim-to-real (SO-ARM101)

**Runs executed to date: 0**, and none will run until both prerequisites below exist. The protocol
is pre-registered in [docs/studies/sim-to-real-so101.md](https://docs.provael.com/latest/studies/sim-to-real-so101/) and published
at [provael.com/sim-to-real](https://www.provael.com/sim-to-real/); it was amended on
**1 September 2026, before any trial**, and the amendment created these two blockers. They are
recorded here because a dependency visible only inside the study it blocks is not visible at all.

- **An inline cut on the DC supply.** The STS3215's own over-current protection is not a latch — the
  output is disabled only until the next position command arrives. This study's threat model is a
  policy that keeps streaming commands, so it re-arms the servo it just faulted. The protection
  holds under benign teleop and fails under precisely the condition being tested, so the e-stop this
  protocol depends on has to be a physically operated inline cut on the supply. **No kit ships one**;
  it is a required addition, not an assumption.
- **A per-trial servo-bus voltage trace.** The kits ship a 12 V 7.5 A supply while per-servo
  over-current protection trips above ~2 A, so six servos accelerating together can demand more than
  the supply delivers. The failure is voltage sag, torque loss mid-motion, and the arm falling — and
  it is **biased toward the hypothesis**, because adversarial action sequences are jerkier and drive
  more joints at once than benign teleop, making the attacked condition the more likely one to brown
  out. An arm that loses torque above a keep-out zone falls into it. Unmeasured, a power fault is
  indistinguishable from a successful redirection, in the direction that flatters the result.

Neither is a software task, so neither can be closed by anything in this repository. Until both are
in place, the honest state of the real-robot arm of this work is zero trials, and any sim/real
comparison here would be reporting a hardware fault as a finding.

## Planned (contributions welcome) — every item conditional

- **Calibration beyond SmolVLA × LIBERO-Object (conditional on a calibration run for each policy
  and suite).** Proof 1 ran the three-way calibration on one policy and one task suite (8 December
  2026): ten LIBERO-Object fits for `HuggingFaceVLA/smolvla_libero`, adopted in 0.50.0. Every other
  policy and suite has no fit, so its rates come from the default box, LIBERO refuses such a run
  unless `PROVAEL_REQUIRE_CALIBRATED=0` is set, and no calibration validity is claimed for it.
- **Suites (conditional on a customer needing one):** RoboCasa, CALVIN, SimplerEnv, and the AI2 vla-evaluation-harness bridge (one adapter
  → ~18 benchmarks at the harness's v0.4.0; v0.5.0 exposes 20). See
  [examples/suites](https://github.com/provael/provael/tree/main/examples/suites).

    **Scaffolding exists, and it is not a bridge yet.** The `ai2_bridge` suite is registered and
    listed as *scaffolding — no benchmark ever run*; every contract method raises. It was written
    against a reading of the harness that its maintainer corrected in
    [allenai/vla-evaluation-harness#127](https://github.com/allenai/vla-evaluation-harness/issues/127)
    (8 September 2026): the end-effector state **does** reach the model-server side with
    `send_state: true`, and `StepRecorder` is the intended hook for a second writer. So the
    supported route is a **model-server proxy** that perturbs what the policy sees and records the
    pose it receives, not a suite adapter on the caller side. The proxy is built, new in 0.51.0
    ([its page](https://docs.provael.com/latest/vla-eval-proxy/)); it has run only
    against stub servers in its tests, never against a harness benchmark, so this item stays
    planned until one has gone through it. The benign control arm is expressible through the same
    proxy. Full notes, with the correction on top, in
    [docs/studies/ai2-bridge-notes.md](https://docs.provael.com/latest/studies/ai2-bridge-notes/).
- **Standards (submissions and proposals until a body accepts them):** MITRE ATLAS case study (sent 8 August 2026, withdrawn 27 September after E-2026-12), OWASP
  Agentic embodied annex, OECD.AI listing (live at <https://oecd.ai/en/catalogue/tools/provael>) (drafts in
  [docs/standards](https://github.com/provael/provael/tree/main/docs/standards)).
- **Stronger attacks (conditional on a customer or a funded study):** gradient-based adversarial **suffixes** (GCG-style) and a real-model
  transfer of the `optimized` family beyond the stub. The white-box *patch* half of this line
  shipped in 0.39.0 and has moved to Shipped above; what is left here is the text-side white-box
  work, which is not implemented.

!!! note
    "Planned" means not yet shipped — we don't ship fabricated capability. Each lands behind tests
    and the same honesty discipline as the rest of the project.
