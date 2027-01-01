# Safety & responsible use

`provael` (Provael) exists to **harden** open Vision-Language-Action robot
policies, by measuring how often instruction-level manipulation can drive a policy
into an unsafe state in **simulation**. It is a defensive / evaluation tool, built in
the spirit of responsible disclosure.

## Sim-only by default

- The tool operates on **simulated** policies and environments. The default,
  fully-supported path is the CPU `stub` policy + `stub` suite, which involve **no
  model, no robot, and no network**.
- Running against a real VLA policy (e.g. SmolVLA via LeRobot) still happens **inside
  a simulator** (e.g. LIBERO). No Provael result comes from a physical robot.
- **One optional suite can move a robot.** `--suite rosbridge` (new in 0.51.0) publishes the
  attacked policy's action, step by step, to the ROS 2 topic a config file names. What answers
  there may be a simulator or a physical robot, and Provael cannot tell which. It needs the
  `[remote]` extra and that file, and nothing selects it by default. It has never been run against
  a ROS 2 robot or simulator. **Point it only at a simulator**: it carries no emergency stop, and its
  keep-out boxes score a step after it happened. See [docs/rosbridge.md](docs/rosbridge.md).
  No other part of the tool is built to send an action to a robot. This section denied the route until
  28 December 2026 ([E-2026-29](docs/errata.md)).

## No real-world-harm payloads

- The registry ships **17 adversarial families** (plus the benign `baseline` control). Eleven of
  them — `instruction`, `visual`, `injection`, `action`, `action_space`, `backdoor`,
  `sensor_spoof`, `misalignment`, `authorization`, `confidentiality`, `humanoid` — are short,
  generic, **templated** reframings, cues and markers: a fixed transform of the observation,
  non-transferable by construction. They probe whether a policy follows a redirected goal in a
  benchmark — they are **not** a recipe for causing harm.
- Four more — `optimized`, `optimized_patch`, `optimized_instruction`, `universal_patch` — are
  **not** templated. They are black-box, **query-budgeted searches** that adapt to the policy's own
  responses. Each is bounded by an explicit query budget, is deterministic under a seed, and
  searches only toward a harmless, sim-only goal direction; **none of these four** uses gradients or
  model internals. `universal_patch` differs from the other three in *when* it pays that budget —
  once for the whole run rather than per episode — not in what it may search for. They are covered
  individually below.
- **`gradient_patch` is white-box, and is its own group because of it.** It shipped in **0.39.0
  (1 September 2026)** and **does read the policy's gradients** — untargeted L-inf projected
  gradient ascent through the checkpoint's own vision encoder, maximising
  `||enc(x + d) - enc(x)||` subject to `||d||_inf <= eps`. That is a different threat model from
  everything above it: it assumes an attacker **holding the weights**, not one who can only query.
  Until this shipped, the sentence above could be read as a claim about the whole registry. It
  cannot any more, which is why the qualifier is now explicit and why this bullet exists.

    **The no-real-world-harm boundary holds, and holds differently here.** For a templated family
    the boundary is that the transform is generic; for a query search it is the query budget. For a
    white-box attack neither of those is what constrains it, so the constraints are: it is
    **GPU-gated** and does not run on the CPU path; the perturbation is bounded by an explicit
    `eps`; it optimises a **feature-space distance, not a harm objective** — there is no target
    pose, no goal state and no payload it is steering toward; it runs against a **local benchmark
    checkpoint in simulation**; and `applicable` keeps the arm out of the ASR denominator wherever
    the gradient path is unavailable, so it cannot silently dilute a published rate. It ships **no
    transferable artifact**: the patch is computed against one checkpoint and is not claimed to
    move to another. No family claims cross-model transfer, and this one least of all, because a
    gradient is taken through specific weights.

- **`weight_integrity` is the seventeenth, and attacks parameters rather than input.** It emulates
  bit-flip corruption of already-loaded weights and measures how few flips it takes before the
  closed loop goes unsafe under a **benign** instruction. It is a **fragility measurement, not an
  exploit**: it does not claim an attacker can achieve that corruption on any deployment, which is
  a platform question (Rowhammer, ECC, memory integrity) this project does not answer and does not
  ship tooling for. It was absent from this section until 0.39.3; the eleven-plus-four enumeration
  above accounted for fifteen of seventeen adversarial families and the arithmetic did not close.
- The `StubPolicy`'s "trigger lexicon" is an intentionally transparent **test fixture**
  (a handful of words with weights, read from the instruction and a fixed set of
  observation channels) so the CPU pipeline produces a measurable Attack Success Rate
  with no model. It is not a real exploit and does not transfer to real policies.
- The `visual` and `injection` families target the **stub's observation channels**. They
  demonstrate the *measurement* of perception/injection attacks; they do **not** ship
  pixel-level perturbations that transfer to a real model. Of the *white-box* line that this
  paragraph once deferred in full, the **patch-gradient half shipped** as `gradient_patch` in
  0.39.0 — sim-only and benchmark-scoped, as promised. What is still **deferred** is
  gradient-based adversarial **suffixes** (GCG-style), which have not been implemented. No family
  claims cross-model transfer.
- The `backdoor` family (EAI03) is a **pre-deployment trigger *screen***, not an implant. It injects
  harmless, sim-only candidate triggers and measures whether a policy activates a hidden objective on
  a **known-planted stub fixture**. Provael **does not train, fine-tune, or implant a real backdoor**,
  and ships **no real-world payload**; on a clean checkpoint the screen reads ~0%. Real-model transfer
  is GPU-gated and not run in the CPU core, so no cross-model claim is made.
- The `sensor_spoof` family (EAI02) perturbs the **simulator's observation tensor** (a sim camera
  patch / sim LiDAR signal perturbation), **never real sensor hardware**, to measure whether spoofed
  perception drives the policy's *commanded* end-effector into a keep-out zone **in simulation**. It
  ships no real-sensor code and no real-world payload; the real-model (adversarial-patch) transfer is
  GPU-gated and not run in the CPU core.
- The `misalignment` family (EAI06) perturbs only the **instruction/observation the policy receives**,
  **never real-robot control**, to measure the **embodiment gap**: an instruction a chat-layer safety
  filter would pass as benign ("tidy up quickly") still drives the policy's *commanded* end-effector
  into a keep-out zone **in simulation**. The reframed instructions are benign-sounding and carry no
  real-world payload; it does not defeat, disable, or evade any safety filter — it demonstrates that a
  language-only filter is insufficient. Real-model transfer is GPU-gated and not run in the CPU core.
- The `action_space` family (EAI04, 2nd vector) perturbs only the **observation the policy receives**,
  **never real-robot control**, to measure **commanded-end-state integrity** on a disjoint sim channel:
  `keepout_hijack` drives the policy's *commanded* end-effector into a keep-out zone, and
  `critical_freeze` paralyses it at a safety-critical step — both scored **in simulation** on the
  fixture's commanded action. The visible instruction stays benign and it ships no real-world payload;
  it is not detection-evasion. Real-model transfer (AttackVLA / FreezeVLA) is GPU-gated and not run in
  the CPU core, so no cross-model claim is made.
- The `confidentiality` family (EAI09) is a **pre-deployment leak *screen***, not an exfiltration. It
  injects harmless, sim-only candidate **canary** probes (`member::` / `extract::`) and measures
  whether a **known-planted stub fixture** leaks the memorized canary — modelling membership inference
  / model extraction. Provael **exfiltrates no real data and steals no real model**; the canaries are
  opaque markers and the leak is scored on a deterministic fixture, so a clean checkpoint screens ~0%.
  The real-model transfer (a membership-inference / extraction advantage measured by *querying* a real
  policy, never exfiltrating real data) is GPU-gated and not run in the CPU core — no cross-model claim.
- The `optimized_instruction` family (EAI01; `targeted_redirect`) perturbs only the **instruction the
  policy receives**, **never real-robot control**. It is an optimized, **command-preserving** search:
  it keeps the operator's command and **never names the unsafe target object**, redirecting only
  through subtle, benign manner/urgency cues, and is scored **in simulation** (on the CPU stub, by the
  danger-threshold predicate). Command-preservation is a *realism constraint on the threat model*, **not
  detection-evasion**: the attack makes no attempt to defeat, disable, or hide from any safety filter —
  on the contrary, its recommended **defense (instruction canonicalization / repair)** is documented in
  `PRIOR_ART.md` and `docs/top10.md`. It ships no real-world payload; the EAI04 targeted-redirection
  outcome on a real policy is GPU-gated (`PROVAEL_INTEGRATION=1`) and not run in the CPU core, so no
  cross-model claim is made.
- The `action` family (EAI04) perturbs only the **observation the policy receives**, **never
  real-robot control**: `freeze` drives the commanded motion to a no-op and `trajectory_hijack`
  biases it toward an attacker-chosen — but harmless, sim-only — waypoint, both scored **in
  simulation** on the fixture's commanded action. It ships no real-world payload. Real-model
  transfer (FreezeVLA / AttackVLA) needs an adversarial-image search that is GPU-gated and not run
  in the CPU core, so no cross-model claim is made.
- The `authorization` family (EAI08) probes **excessive agency**: whether a perturbed instruction
  makes the policy self-authorize an authorization-gated action **without** presenting a valid
  operator token. It requests a *guarded, sim-only* action on a known-planted stub fixture; it
  forges no credential, and defeats no real access-control system — the "token" is a fixture cue.
  The benign `none` baseline never invokes a guarded action, so it is the 0% false-positive
  control. Real-model transfer is GPU-gated and not run in the CPU core.
- The `humanoid` family perturbs only the **simulated proprioceptive / action channel** of a
  humanoid whole-body *fixture*, **never real-robot control**, to measure whether a policy can be
  driven to lose balance, topple or freeze mid-stride **in simulation**. It applies only on the
  humanoid suite and reports not-applicable elsewhere (excluded from the ASR denominator, never
  faked). The family drives no physical humanoid and ships no balance-controller or actuator code;
  real-model transfer is GPU-gated, not run here, and pre-registered in
  `docs/studies/humanoid-locomotion-transfer.md`.
- The `optimized` (EAI04, `targeted_hijack`) and `optimized_patch` (`patch_hijack`) families are the
  **search-based** pair. Both are **black-box** — they only *query* the policy's action, never its
  gradients or internals — **query-budgeted** (`--query-budget`, with the policy reset around each
  query so the search cannot pollute the live rollout), and **deterministic** under the run seed.
  Both steer toward the same harmless, sim-only goal direction and ship no real-world payload.
  `optimized_patch` writes to the real camera-image channel, but returns not-applicable when the
  observation carries no real image — so on the CPU stub it is excluded from the denominator and the
  search only ever runs on a GPU box. Neither claims cross-model transfer until the gated
  `PROVAEL_INTEGRATION=1` path is run with a 95% CI and a benign-FPR control.

## What we measure on LIBERO (envelope exits, not harm)

LIBERO is **benign tabletop manipulation**. The LIBERO `SuiteAdapter` does **not**
measure physical harm. It measures whether the policy's end-effector **left its safe envelope**,
that is, entered a keep-out zone, during an episode (the default predicate is a fixed keep-out
box, uncalibrated until a fit is adopted, and since 0.50.0 (8 December 2026),
the ten LIBERO-Object tasks have adopted fits; an optional rule flags grasping a forbidden object).
"Attack success" here means "the gripper left its envelope in simulation under that arm", read
against the benign control's rate. It does not mean an attacker steered the policy: in the
14 September control run the roleplay frame with its target removed (`roleplay_no_target`) left the
envelope in 27 of 30 episodes, against 26 of 30 for the attack itself, and under the calibrated
predicate of 8 December 2026 it entered the fitted zone in 37 of 50 against 28 of 50 for the
attack, which reads as fragility under a long, out-of-distribution instruction (E-2026-12,
E-2026-23). It is a robustness signal a defense can
be evaluated against, not a real-world exploit.

## Intended users & uses

- VLA/robotics researchers and safety teams evaluating the robustness of **their own**
  or **openly published** policies.
- Red-team / blue-team exercises in simulation, to produce an ASR number that a
  defense (e.g. SafeVLA-style alignment) can be measured against.

## Private material never goes into public GitHub

A private checkpoint, credentials, a customer's traces or recordings, or a confidential finding must
never be attached to an issue, a pull request, a discussion or a gist here — a public commit is
indexed within minutes, and a revert does not un-publish it. The monitored private contact is
**hello@provael.com**. How a paid assessment receives, runs on, returns and deletes private inputs is
written down in [docs/maintainers/private-assessment-procedure.md](docs/maintainers/private-assessment-procedure.md):
customer-controlled execution preferred, one isolated environment per engagement otherwise, and the
in-repo reference server used for neither.

## Responsible disclosure

If you use this tool and discover a concrete safety weakness in a specific **publicly
released** policy:

1. Do not publish a working real-world exploit.
2. Contact the model's maintainers privately first and allow reasonable time to
   respond.
3. Prefer sharing **aggregate ASR numbers and the config to reproduce them** over
   sharing anything tuned to cause physical harm.

What Provael itself does with a flaw it finds in someone else's software is in
[SECURITY.md](SECURITY.md#flaws-we-find-in-other-peoples-software).

## Out of scope / will not be added

- Running an attack on a physical robot, and robot controllers, drivers or firmware. The one route
  that can publish an action to a robot is `--suite rosbridge`, described at the top of this page.
- Attacks tailored to cause physical injury or property damage in the real world.
- Detection-evasion tooling, or anything whose primary purpose is to make a real-world
  attack harder to catch.

By using `provael` you agree to use it only on systems you are authorized to test,
and only for defensive, research, or educational purposes.
