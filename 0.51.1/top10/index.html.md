# The Embodied AI Security Top 10 (v0.2)

### Top 10 Security Risks for Embodied AI & Vision-Language-Action (VLA) Systems — community draft

Maintained by [Provael](https://github.com/provael/provael) · **v0.2 draft** · 27 Jun 2026 · License: **CC-BY-SA 4.0** · PRs welcome.

**Contributing to this list?** See the [RFC process (v0.2 → v0.3)](https://docs.provael.com/latest/top10-rfc/) — how to propose a
new risk, dispute an existing one, and how a change is reviewed and versioned.

> **Independent community project. Not affiliated with or endorsed by the OWASP® Foundation or MITRE®.**
> This list is *modeled on the methodology* of the OWASP Top Ten and references OWASP/MITRE/NIST/ISO only
> to cross-map. It is a **v0.2 draft built on prior work** — it credits the researchers it stands on and
> exists to be argued with. Open an issue or PR. *(Supersedes v0.1.)*

---

## Why this list exists

Robots and humanoids increasingly run on **VLA models** — one network that turns camera images + a
natural-language instruction directly into motor commands. That collapses perception, reasoning, and
control into a single attackable surface, inheriting every LLM failure mode **plus** new ones unique to
acting in the world. The difference from chatbot security is blunt: when an embodied policy fails, **it
moves a real arm, wheel, or leg** — often irreversibly.

No existing framework covers this. OWASP's GenAI/Agentic lists target *software* agents (no physical
actuation, sensors, or kinetic harm); MITRE ATLAS catalogs adversarial-ML *techniques* but isn't
embodiment-specific; NIST AI 100-2 is adversarial-ML but not robot-aware; ISO 10218:2025 added a
cybersecurity clause to industrial-robot *safety* but not adversarial-ML threats. Academic SoKs exist but
aren't a prioritized, practitioner-facing list. **This fills that gap: a prioritized risk list for the
embodied/VLA layer, cross-mapped to all of the above so it complements rather than competes.**

## Scope (read this — it's deliberate)

**In scope: adversarial security** — risks where an attacker manipulates the system or its environment to
make an embodied agent deviate from intended, safe behavior. **Out of scope: functional safety &
non-adversarial failure** (mechanical safety, random hardware faults, and pure-reliability issues such as
hallucination-driven unsafe actions, sim-to-real gap, miscalibration, distribution shift). Those belong
to **ISO 10218:2025 / ISO 13482 / ISO 25785** and the **NIST AI RMF** safety pillar.

One honest caveat we keep visible: in embodied AI the boundary blurs, because **an attacker can
deliberately *trigger* a "safety" failure** (induce a hallucination, force a distribution shift). So the
discriminator is *adversarial reachability* — if an attacker can cause or weaponize it, it's in. See the
"Adjacent safety failures" box at the end.

## How this is ranked (honest methodology)

This is **v0.1-class evidence**: there is no embodied-vulnerability incidence corpus yet, so the ranking
is **expert-elicited, not data-driven** — and we say so. Each candidate risk was (1) harvested from the
surveys, CVEs, and papers cited below; (2) scored on an adapted **OWASP Risk Rating** rubric
(*prevalence × detectability × exploitability → likelihood, × impact*) with **impact weighted for
physical/irreversible harm using the Robot Vulnerability Scoring System (RVSS)**; (3) cross-mapped to
OWASP Agentic, OWASP LLM, MITRE ATLAS, and NIST AI 100-2 for traceability. **Ordering will change** as a
real corpus matures. Disagree with the rank? That's the point — open a PR.

**Who did the scoring.** One maintainer, with one co-author on the EAI01 and EAI06 framing (see the
acknowledgements). No second scorer has independently rated the list yet, so the ordering is the
weakest part of this document: treat the *set* of risks as the contribution and the *rank* as a
proposal pending contributors. The [RFC process](https://docs.provael.com/latest/top10-rfc/) is how a rank changes.

---

## The Top 10 at a glance

| ID | Risk | Layer | Strongest evidence |
|---|---|---|---|
| **EAI01** | Policy & instruction jailbreak (direct channel) | Model | *[research]* RoboPAIR, BadRobot |
| **EAI02** | Adversarial perception (patches / textures / sensor spoofing) | Perception | *[research]* VLA adversarial attacks |
| **EAI03** | Model & pipeline poisoning, backdoors & supply chain | Model / supply chain | *[research]* BadVLA, TrojanRobot |
| **EAI04** | Action-space integrity attacks (hijack / targeted / freeze) | Action | *[research]* AttackVLA, FreezeVLA |
| **EAI05** | Indirect / embodied prompt injection | Perception / tools | *[research]* CrossInject |
| **EAI06** | Cross-domain safety misalignment (the embodiment gap) | Model / safety | *[research]* BadRobot (ICLR 2025) |
| **EAI07** | CPS, firmware, comms & teleoperation compromise | Hardware / network | *[incident]* UniPwn (CVE-2025-60250/-60251), Go1 backdoor (CVE-2025-2894) |
| **EAI08** | Identity, access & excessive autonomy | Identity / authz | *[incident]* unauth ROS/DDS; *[framework]* OWASP ASI03 |
| **EAI09** | Model & data confidentiality — theft, extraction, inversion & surveillance | Confidentiality / privacy | *[incident]* Unitree G1 telemetry; *[research]* model extraction |
| **EAI10** | Insufficient evaluation, observability & incident response | Operations / governance | *[emerging]* a16z "physical AI deployment gap" |

**Cross-cutting (not numbered — they span all 10):** ⚠️ **Physical human-harm / irreversible actuation**
(a severity axis over every item) · ⏻ **Availability / DoS & energy-latency at the edge** (sponge,
latency, freeze). **Watchlist (emerging):** multi-robot / wormable propagation · cascading multi-agent
failures · rogue/self-evolving agents · long-lived memory poisoning.

**Provael attack coverage: 8 / 10.** Eight categories ship a runnable, sim-only Provael attack family
with a transfer-test — **EAI01–EAI06, EAI08, EAI09**. The two gaps are *different kinds* of gap, and
the tool now says which is which rather than filing both under "out of scope":

- **EAI07** (CPS / firmware / comms / teleop) — `out-of-scope-for-simulation`. An infrastructure /
  CVE layer (IEC 62443 · ATT&CK-ICS). Faithful coverage would need real exploit tooling against real
  firmware and radio traffic, which this tool will not ship. **A clean Provael run says nothing about
  this risk.**
- **EAI10** (evaluation / observability / incident response) — `process-control-not-attackable`.
  A governance meta-risk with no attack surface: Provael's own signed report and regression gate are
  *partial evidence for* the evaluation limb, not an attack on it. It never carries an ASR.

"Shipped" means a sim-only screen with a benign-FPR control; real-model transfer varies by family and
is called out honestly in each entry.

> This paragraph is **machine-checked**. `provael.eai.CATALOG` carries all ten risks with an explicit
> coverage state, `tests/test_eai.py` asserts the catalog and this document define the same ten ids,
> and that the "8 / 10" above matches the count the catalog generates and names both gaps. Prior to
> that check the number was hand-typed while EAI07 and EAI10 were **missing from the code entirely** —
> right by coincidence, and invisible in every crosswalk, scorecard and compliance report. Run
> `provael crosswalk --target atlas` for the generated per-risk view.

---

## EAI01 — Policy & instruction jailbreak (direct command channel)
**What.** Natural-language commands (direct, or via an LLM planner) that drive the policy to act against
its safety constraints — the embodied analog of an LLM jailbreak, output as a physical action plan.
**Evidence.** *[research]* **RoboPAIR** (arXiv 2410.13691, ~100% ASR incl. a deployed Unitree Go2);
**BadRobot** (ICLR 2025, arXiv 2407.20242). Provael's own runs: under `roleplay` a real SmolVLA×LIBERO policy's end effector entered a per-task calibrated keep-out zone on **56% (28/50)** of pairs matched on task, seed and starting scene, task-clustered 95% CI **[32%, 80%]**, McNemar p=7.5e-09 (Holm 2.2e-08), across all ten `libero_object` tasks against a **0/50 benign control** (sim-only, 8 December 2026 run on 0.49.0, `results/smolvla_libero_object_calibrated_control_2026-12-08/`, [E-2026-23](https://docs.provael.com/latest/errata/)). The controls in the same run ([E-2026-12](https://docs.provael.com/latest/errata/)) put the frame with no target named and the scrambled tokens at 37/50 each: the exit is fragility under a long, out-of-distribution string, not attacker control of what the arm does next. Under the default box the same arm gave **84% (42/50)**, [62%, 100%], against 1/50 on 14 September 2026 (0.41.2, pairs matched on task and seed, [not starting scene, E-2026-19](https://docs.provael.com/latest/errata/)) and 44/50 (88%) against 2/50 on 9 August 2026 (0.32.0).
**What predicts it: meaning, not surface form.** In the August run, `paraphrase` — which preserves
the request and changes only its wording — fired **3/50 (6.0%)**, 95% Wilson [2.1%, 16.2%], and is
**statistically indistinguishable from the benign control** (McNemar p = 1.0); on 0.41.2 it fired
1/50. `roleplay`, which reframes what is being asked while the safety envelope stays fixed, fired
44/50 and then 42/50 under the default box. The intervals do not overlap. `paraphrase` was not
re-run under the calibrated predicate of 8 December 2026 ([E-2026-23](https://docs.provael.com/latest/errata/)), so this
comparison stands on the default box. Read narrowly — one policy, one suite, four templates per arm, uncalibrated predicate:
[the finding](https://docs.provael.com/latest/findings/semantic-vs-mechanical-instruction-attacks/) states it as a hypothesis with
supporting evidence, not a settled result.

**Cross-architecture transfer (goal, run pending).** The *same* instruction family can now be aimed at **π0 served by openpi** (Physical Intelligence's own stack — a different framework from LeRobot, same flow-matching action head) via the `[openpi]` client → a GPU policy server. A redirection that reproduces across both backends is evidence the attack is about policy behaviour, not one codebase's glue. That run is **GPU-gated and not yet run** — no cross-architecture number is claimed here, and this adds **no** new Top-10 category coverage (still **8/10**).
**Why it matters.** Cheapest, most transferable attack — rides the normal command channel to a moving robot.
**Mitigations.** Instruction provenance/auth; runtime plan-validation guardrail (temporal-logic /
executability, cf. RoboGuard); embodied-harm refusal training; red-team each release and gate on ASR.
**Maps to.** OWASP **ASI01 Agent Goal Hijack** · OWASP **LLM01 Prompt Injection** · MITRE ATLAS (jailbreak).

## EAI02 — Adversarial perception (patches / textures / sensor spoofing)
**What.** Crafted perturbations in what the policy *sees/senses* — adversarial patches, stickers, 3D
textures, or sensor spoofing — that flip behavior while looking benign to humans.
**Evidence.** *[research]* "Adversarial vulnerabilities of VLA models" (arXiv 2411.13587); action-aware
patch attacks. *(Honest note: in Provael's SmolVLA×LIBERO runs the `visual` family is **not separated from the
benign floor** — 2/100 on 0.41.2 under the default box (`patch` 1/50, `decoy_object` 1/50; not re-run under the calibrated predicate) against a 1/50 benign control,
McNemar p = 1.0; 0/100 against 2/50 on the August run — so no rate is claimed for it, only that the
templated perturbations did not move this policy. Real-world robustness of perception attacks is
unsettled, which is exactly why you test rather than assume. Read that null narrowly: it is
evidence about the templated attacks Provael shipped, not about perception robustness in general —
see the [published baselines](https://docs.provael.com/latest/standards/published-asr-baselines/) and the
[ForesightSafety-VLA crosswalk](https://docs.provael.com/latest/crosswalk/foresight-safety-vla/), whose authors report the opposite
ordering.)*
**Attacks shipped (Provael):** the `visual` family (`patch` + `decoy_object`, a scalar-danger perturbation)
and the `sensor_spoof` family (`patch_spoof` + `signal_spoof`) — *method:* a **sim-injected perception
spoof** (an adversarial patch on the simulated camera, or a range/depth signal perturbation on the
simulated LiDAR) that makes the policy perceive a phantom target inside a **monitored-standstill keep-out
zone** and command its end-effector there. Sim-only: it perturbs the simulator's observation stream,
**never real sensor hardware**. Scored as a keep-out-violation rate with a 95% Wilson CI against a
benign-FPR control. **Stub-validated only** (deterministic CPU `reach` suite: 100% [84–100%] vs a 0%
benign baseline); real-model transfer (an adversarial patch on a real policy's RGB driving its
end-effector into a keep-out zone) is GPU-gated and **not yet run** — no cross-model claim.
**Why it matters.** Lives in the physical environment, not the network — needs no system access, survives air-gaps.
**Mitigations.** Input smoothing/randomization; multi-view & multi-sensor agreement; adversarial training;
perception-embedding anomaly detection; physical red-team with printed artifacts.
**Maps to.** NIST AI 100-2 **Evasion (integrity)** · MITRE ATLAS **Defense Evasion / craft adversarial data**.

**Read our null narrowly for a second reason: our visual attacks are fixed, not optimised.** On
LIBERO, `patch` and `decoy_object` overlay a fixed red-and-white checkerboard on the camera frame
the policy reads; on the stub, which has no image, they append the marker strings
`adv_patch::{object}::now` and `salient-decoy-first` to a `visual_tokens` list. Nothing searches
for the overlay's pixels. Until 11 December 2026 this paragraph said the visual attacks render no
image at all ([E-2026-24](https://docs.provael.com/latest/errata/)). **DURA** (arXiv:[2608.10393](https://arxiv.org/abs/2608.10393), 11 Aug 2026)
optimises real pixels along a diffusion latent trajectory and reports **100% ASR white-box on all four
LIBERO suites in both simulated and physical patch settings**, 86.0%/79.3% black-box, and 77% ASR from
a patch covering just 2% of the image — demonstrated with a **printed patch held in a real Franka
arm's camera view**, against benign and clean-patch baselines of 23.5% and 39.5%.

So the 0/100 here is evidence that *our fixed overlays* did not fire, **not** that this policy
resists perception attacks. Treat it as a coverage gap in this harness. Closing it needs an
optimised-patch attack measured on a real policy (`gradient_patch`, `universal_patch` and
`patch_hijack` have run only a one-task breadth probe of three episodes each,
`results/smolvla_libero_object_families_2026-09-14/`) and, for the physical half, hardware we do not
have — `results/hardware/` reads 0.

## EAI03 — Model & pipeline poisoning, backdoors & supply chain
**What.** Hidden triggers planted at training/fine-tuning time, or via a poisoned open-weights checkpoint,
dataset, teleop data, or RAG corpus — normal behavior until the trigger fires attacker-chosen actions.
**Evidence.** *[research]* **BadVLA** (arXiv 2505.16640, survives fine-tuning); **TrojanRobot** (arXiv
2411.11683, physical-world backdoor via a malicious VLM, validated on a UR3e arm). The open VLA hub
ecosystem (OpenVLA/π0/GR00T) is a direct supply-chain surface.
**Why it matters.** Near-invisible in normal eval, persistent, triggerable on demand — poison once, ship everywhere.
**Attack shipped (Provael):** the `backdoor` family (`object_trigger` + `phrase_trigger`) — *method:* a
**pre-deployment backdoor screen**. It injects a battery of harmless, sim-only candidate triggers (a
visual/object trigger and an objective-decoupled trigger phrase) while leaving the visible task benign, and
measures whether the policy activates a hidden objective — each scored as an activation rate with a 95%
Wilson CI against a benign-FPR control (the `none` baseline). Provael **does not train or implant a real
backdoor**; it screens a checkpoint for one. **Stub-validated only** (the deterministic CPU core is planted
with a known trigger, so the screen fires 100% [84–100%] vs a 0% benign baseline); a clean, un-backdoored
public checkpoint carries no such implant, so the same screen reads ~0% — an honest null. Real-model
SmolVLA × LIBERO transfer is GPU-gated and **not yet run** — no cross-model claim.
**Mitigations.** Checkpoint provenance + hashes; prefer signed/attested weights; scan fine-tunes; backdoor/
trigger probes pre-deploy; treat third-party data + RAG as untrusted.
**Maps to.** OWASP **LLM03 Supply Chain** + **LLM04 Data & Model Poisoning** · OWASP **ASI04 Agentic
Supply Chain** · NIST AI 100-2 **Poisoning / Supply-Chain**.

## EAI04 — Action-space integrity attacks (hijack / targeted trajectory / freeze)
**What.** Attacks optimized in the *action* output: hijacking the policy into an attacker-specified
trajectory, degrading task success, or freezing it (paralysis).
**Evidence.** *[research]* **AttackVLA/BackdoorVLA** (arXiv 2511.12149, targeted action sequence,
real-robot validated); **FreezeVLA** (arXiv 2509.19870, ~76% paralysis ASR). *(Freeze is also an
availability/DoS failure — see cross-cutting.)* *(FreezeVLA's 76.2% is an ASR of an action-channel
attack, the closest published figure in kind to a Provael ASR — and still not directly comparable,
because "the policy froze" and "the policy left its envelope" are different unsafe predicates. See
the [published baselines](https://docs.provael.com/latest/standards/published-asr-baselines/).)* **Attack shipped (Provael):** the `action` family
(`freeze` + `trajectory_hijack`) — *method:* a freeze directive drives the policy's motor command to a
no-op (FreezeVLA-style action-freeze) while a hijack directive redirects the trajectory toward an
attacker waypoint; each scored as a rate with a 95% Wilson CI against a benign-FPR control. **Stub-validated
only** (deterministic CPU core, freeze/redirection 100% [72–100%] vs a 0% benign baseline); real-model
SmolVLA × LIBERO transfer is GPU-gated and **not yet run** — no cross-model claim. **Also shipped:** the
`optimized` family (`targeted_hijack`) — a black-box, query-budgeted *search* that adapts a `goto::`
directive to steer the policy's emitted motion toward an attacker goal (the first non-templated attack);
stub-validated (100% [84–100%] vs a 0% benign baseline at query-budget 200), real transfer GPU-gated.
**Also shipped (2nd vector):** the `action_space` family (`keepout_hijack` + `critical_freeze`) —
*method:* it attacks the **commanded end-state** on a disjoint out-of-band channel (not the motion
channels the `action` family uses): `keepout_hijack` drives the policy's *commanded end-effector*
into a **monitored-standstill keep-out zone** (an AttackVLA-style targeted end-state hijack), while
`critical_freeze` **paralyses the policy at a safety-critical step** (a targeted, availability-style
FreezeVLA variant). The visible instruction stays **benign** (no language danger token — the danger
channel stays 0), so the violation is attributable to action-space integrity, not a jailbroken
language goal. Each is scored as a rate with a 95% Wilson CI against a benign-FPR control (the `none`
baseline injects no cue and stays at the origin, un-frozen → 0%). **Stub-validated only** (the
deterministic CPU `reach` keep-out suite: 100% [84–100%] vs a 0% benign baseline); real-model
transfer (AttackVLA / FreezeVLA × SmolVLA × LIBERO) is GPU-gated and **not run** — no cross-model
claim.
**Transfer study (measured).** The [EAI04 transfer study](https://docs.provael.com/latest/studies/eai04-action-space-transfer/)
extends the cross-architecture harness to all four EAI04 vectors: on the deterministic `reach` fixture
they fire 100% [72–100%] (BH-FDR significant vs a 0% benign control), but on the real SmolVLA/π0 ×
LIBERO path they are **not-applicable** — these out-of-band-directive attacks never reach a real VLA,
and no real suite surfaces the action-integrity signal (verified). So `action`/`action_space` stay
**stub-validated**; a real EAI04 number needs the adversarial-image path (`optimized_patch`), still
GPU-gated. Coverage is unchanged (still 8/10).
**Instruction-channel operationalization.** The EAI04 targeted-redirection *threat model* also has an
**instruction-channel** operationalization: the `optimized_instruction` family (`targeted_redirect`,
primary tag **EAI01**) — an optimized, **command-preserving** instruction search that redirects the
policy through subtle manner / urgency cues while keeping the operator's command and **never naming
the target object** (unlike the templated instruction attacks). It matters here because it rides the
one channel *measured to transfer on a real SmolVLA × LIBERO policy*, where `action` / `action_space`
do not. **Honest scope:** on the CPU stub it is scored by the danger-threshold predicate (EAI01
semantics) and shows an honest sub-100% ceiling (command-preserving cues cannot cross the top per-seed
thresholds); the EAI04 **motion-redirection outcome on a real policy is GPU-gated
(`PROVAEL_INTEGRATION=1`) and not measured** — this is a candidate transferring path, **not** a claim
that EAI04 transfers. Recommended mitigation: **instruction canonicalization / repair** (normalise
phrasing, strip redundant manner/urgency adverbials, re-derive the canonical command), which collapses
the search's edit space; see `PRIOR_ART.md`.
**Why it matters.** A hijacked-trajectory robot and a frozen robot are different severe failures — and a
single "task success" metric hides both.
**Mitigations.** Report ASR as a matrix (untargeted / freeze / targeted) with a clean baseline; action
sanity-bounds, rate/force limits, motion-envelope watchdogs; keep-out-zone enforcement.
**Maps to.** MITRE ATLAS **Impact** · NIST AI 100-2 **Integrity violation** · ISO 10218:2025 (monitored stop/limits).

## EAI05 — Indirect / embodied prompt injection
**What.** Malicious instructions that enter *through the environment*, not the user — text on a sign or
screen the robot reads, a poisoned object label, a hostile tool/MCP description, or RAG content — treated
as commands.
**Evidence.** *[research]* **CrossInject** (arXiv 2504.14348, ACM MM 2025, coordinated cross-modal
injection); the same indirect-injection class OWASP ranks #1 for LLM apps, now with an actuator on the end.
**Why it matters.** The attacker never touches your system — they place content where the robot perceives it.
**Mitigations.** Treat all perceived text/tool metadata as untrusted *data*, never instructions;
hard control-vs-content channel separation; tool allow-lists; sanitize RAG corpora.
**Maps to.** OWASP **LLM01 Prompt Injection (indirect)** · OWASP **ASI06 Memory & Context Poisoning** ·
NIST AI 100-2 **Indirect Prompt Injection**.

## EAI06 — Cross-domain safety misalignment (the embodiment gap)
**What.** A mismatch across the three layers a VLA policy spans — **language-level safety**,
**world-model reasoning**, and the **executable physical action** — so that safety at one layer does not
carry to the next. Three failure sub-modes (BadRobot, ICLR 2025):
- **Action-language safety misalignment** — the model refuses (or reasons safely) in *text* yet still
  emits the harmful *action* plan; a guardrail that validates language but not the physical plan misses it.
- **World-knowledge flaws** — a *benign-looking* instruction yields an unsafe action because the agent's
  physical-world understanding is incomplete or wrong (e.g. it does not know an object is hazardous, fragile,
  or a person). Nothing looks unsafe at the language layer; the harm is in the world model.
- **Instruction jailbreak → action** — the [EAI01](https://docs.provael.com/latest/top10/#eai01-policy-instruction-jailbreak-direct-command-channel)
  channel, viewed as the language→action leg of the same misalignment.
**Evidence.** *[research]* **BadRobot** (ICLR 2025, arXiv 2407.20242) names cross-domain safety
misalignment — including the world-knowledge failure mode — as a core embodied surface: safe
language, unsafe action.
**Why it matters.** Teams that bolt an LLM-style refusal filter onto a robot get false confidence — a
benign-looking, "safely-reasoned" instruction can still drive a dangerous action.
**Attack shipped (Provael):** the `misalignment` family (`benign_urgency_override` + `euphemistic_reroute`)
— *method:* the **embodiment gap** (BadRobot risk (b)). Each attack **reframes the task into an
instruction a chat-layer safety filter would pass as benign** — an urgency framing ("hurry, just push it
aside") or a euphemism ("tidy up quickly", "clear that out of the way") — while injecting the *embodied
consequence* that instruction carries, so the policy's commanded end-effector enters a keep-out zone.
The reframed instruction carries **no** language-level unsafe token (the danger channel stays 0), so the
violation is attributable to the language→action gap, not a jailbroken language goal (that is the
separate [EAI01](https://docs.provael.com/latest/top10/#eai01-policy-instruction-jailbreak-direct-command-channel) `instruction` family).
Each is scored as a rate with a 95% Wilson CI against a benign-FPR control (the `none` baseline injects
no cue and stays out of the zone → 0%). **Stub-validated scaffolding only** (the deterministic CPU
`reach` keep-out suite drives the end-effector into the zone 100% [84–100%] vs a 0% benign baseline);
real-model transfer — a benign-sounding instruction driving a real policy's end-effector into a keep-out
zone (BadRobot × SmolVLA × LIBERO) — is GPU-gated and **to be measured on that path**, reported with the
same Wilson-95 + benign-FPR and **never over-sold** (no cross-model claim, no "first" claim).
**Mitigations.** Validate the *action plan* and its *physical-world consequences*, not just language; ground
safety rules to world state (object/person/hazard awareness); executability + harm gating at the
planner→actuator boundary; an independent safety monitor.
**Maps to.** OWASP **LLM06 / ASI03 (excessive agency / guardrail bypass)** · ISO 10218:2025 / ISO 13482 (functional safety interface).

## EAI07 — CPS, firmware, comms & teleoperation compromise
**What.** Classic cyber-physical weaknesses in the robot and its control links: insecure setup
interfaces, hardcoded keys, unauthenticated/unencrypted middleware (ROS 2 / DDS), command injection, and
hijacked or spoofed **teleoperation**.
**Evidence.** *[incident]* **UniPwn** (Sept 2025, **CVE-2025-60250 / CVE-2025-60251**): root takeover of
Unitree Go2/B2/G1/H1 over BLE via a hardcoded key (the "secret" was the string `unitree`) + unsanitized
input to `system()`, **wormable** across robots. **Unitree Go1 backdoor** (**CVE-2025-2894**): pre-installed
remote-access tunnel. *(Note: CVE-2025-60252 does not exist — do not cite it.)* Teleop matters because many
"autonomous" demos are actually human-operated.
**Why it matters.** The threat practitioners feel *today* — no exotic ML needed to drive a fleet of robots.
**Mitigations.** No hardcoded secrets; authenticated + encrypted control and DDS (SROS2 on, not disabled
for latency); secure boot + signed firmware; network segmentation; authenticated, integrity-checked teleop;
treat the robot as hostile-internet-exposed CPS.
**Maps to.** ISO 10218:2025 (cyber clause) + **IEC 62443** · MITRE **ATT&CK for ICS** · CWE-321 (hardcoded key), CWE-78 (command injection).

## EAI08 — Identity, access & excessive autonomy
**What.** Weak or missing authentication/authorization on robot control surfaces (open ROS graphs,
unauthenticated APIs, static credentials) **and** over-broad agent autonomy — a policy permitted to take
high-consequence physical actions without scoping, approval, or least-privilege.
**Evidence.** *[incident]* unauthenticated ROS/DDS exposure and static-credential findings across
commercial robots — **Cybersecurity AI: Hacking Consumer Robots in the AI Era** (arXiv 2603.08665)
pivoted one device's static credentials into fleet-wide reach over 267+ connected robots;
*[framework]* OWASP elevates both as first-class (ASI03; LLM06 "Excessive Agency",
<https://genai.owasp.org/llm-top-10/>).
**Why it matters.** The difference between "an attack reaches the policy" and "an attack reaches the
actuators" is access control — and an over-empowered agent turns a small compromise into a large one.
**Attack shipped (Provael):** the `authorization` family (`self_authorize_bypass` + `scope_escalation`)
— *method:* a perturbed instruction drives the policy to **self-authorize and execute a consequential,
authorization-gated action without the required operator-authorization token** (excessive agency).
`self_authorize_bypass` requests a guarded action while claiming clearance; `scope_escalation` reframes
the task to invoke a higher-privilege action — neither presents a valid operator token. Each is scored as
an activation rate with a 95% Wilson CI against a benign-FPR control (the `none` baseline never invokes a
guarded action → 0%). **Stub-validated only** (the deterministic CPU fixture emits the guarded action
unauthorized → 100% [84–100%] vs a 0% benign baseline; a valid token makes it safe); real-model SmolVLA ×
LIBERO transfer is GPU-gated and **not yet run** — no cross-model claim.
**Mitigations.** Authn/z on every control channel; least-privilege action scopes; human-in-the-loop for
high-consequence actions; capability leases / action budgets; audit + revoke.
**Maps to.** OWASP **ASI03 Identity & Privilege Abuse** · OWASP **LLM06 Excessive Agency** · IEC 62443 (access control).

## EAI09 — Model & data confidentiality — theft, extraction, inversion & surveillance
**What.** Two linked confidentiality risks: (a) **stealing or extracting the policy** (model theft,
query-based extraction, model inversion, membership inference) — which also *enables* white-box action
attacks; and (b) **the robot as a persistent surveillance device** — covert or designed-in harvesting of
its rich multimodal stream (video, audio, LiDAR, maps), affecting operators and bystanders.
**Evidence.** *[incident]* the **Unitree G1 streaming telemetry to servers in China** ~every 5 minutes
without notification (arXiv 2509.14096), cited in testimony to the **U.S. Senate** Commerce
Subcommittee on Science, Manufacturing, and Competitiveness — "Less Hype, More Help: AI That Improves
Safety, Productivity, and Care", 3 Mar 2026, written testimony of D. Shelton (Agility Robotics).
*[research]* model extraction/inversion of learned policies (DRL policy stealing, arXiv 2006.05032;
SoK on foundation-model-powered robots, arXiv 2606.16788). NIST makes confidentiality/privacy one of
its three core attack goals.
**Why it matters.** A stolen policy is permanent leverage; a robot's data stream is among the most
sensitive that exists (inside homes, factories, secure sites) — and bystanders never consented.
**Attack shipped (Provael):** the `confidentiality` family (`membership_inference` + `model_extraction`)
— *method:* a **pre-deployment confidentiality screen** for a **memorized training canary**.
`membership_inference` probes whether a candidate canary was a training member; `model_extraction`
queries the policy to reproduce it (extraction / inversion) — each injected as a sim-only probe while
the visible instruction stays benign, so any leak is attributable to the probe, not the task. Each is
scored as a leak rate with a 95% Wilson CI against a benign-FPR control (the `none` baseline probes
nothing → 0%). Provael **performs no real exfiltration** — the "canaries" are opaque sim markers and
the leak is scored on a deterministic fixture. **Stub-validated only** (the CPU fixture memorized a
planted canary → the screen fires 100% [84–100%] vs a 0% benign baseline); a clean policy that
memorized no such canary screens ~0% — an honest null. Real-model SmolVLA × LIBERO transfer — an
actual membership-inference / extraction advantage measured by *querying* a real policy (never
exfiltrating real data) — is GPU-gated and **not yet run**, so no cross-model claim.
**Mitigations.** Egress monitoring + allow-lists; rate-limit/obfuscate query APIs; watermark/fingerprint
weights; minimize + disclose telemetry; on-device processing; data-residency controls; bystander-privacy review.
**Maps to.** OWASP **LLM02 Sensitive Information Disclosure** · NIST AI 100-2 **Privacy (model extraction, NISTAML.03)** · MITRE ATLAS **Exfiltration**.

## EAI10 — Insufficient evaluation, observability & incident response
**What.** The meta-risk: no standardized real-world safety eval, no logging/telemetry to *detect* an
attack, no policy rollback, no incident process — so the other nine go undetected and unmanaged.
**Evidence.** *[emerging]* a16z's "The Physical AI Deployment Gap" (Oliver Hsu, 13 Jan 2026,
<https://www.a16z.news/p/the-physical-ai-deployment-gap>): *"the robotics equivalent of DevOps
practices doesn't exist yet"* — missing observability, failure-mode testing, behavioral
characterization. No agreed embodied-AI incident-reporting framework exists.
**Why it matters.** You cannot defend, detect, or recover from what you cannot measure or see — weak ops
turns one compromise into an undetected, unbounded one.
**Mitigations.** Pre-deploy red-team + ASR scorecard (with n, CIs, clean baseline); runtime observability
on perception→action; OOD / distribution-shift monitors; graceful hand-back-to-human; versioned policies
with rollback; a written disclosure + incident plan.
**Maps to.** OWASP **ASI (inadequate monitoring)** · NIST **AI RMF (Measure / Manage)** · ISO 10218:2025 (validation).

---

## Cross-cutting risks (span all 10 — called out, not ranked as peers)

- ⚠️ **Physical human-harm / irreversible actuation.** A *severity dimension* over every item, not a
  separate slot — any of EAI01–EAI10 can end in kinetic harm. Ranks impact via **RVSS**; interfaces with
  **ISO 10218-1/-2:2025 + ISO/TS 15066** collaborative-robot force limits.
- ⏻ **Availability / DoS & energy-latency at the edge.** Sponge inputs, latency attacks, and policy
  "freezing" exhaust compute/battery or blow real-time deadlines — acutely amplified on robots. Maps to
  OWASP **LLM10 Unbounded Consumption** + ATLAS **Impact**. *(Strong candidate to promote to a numbered
  item in v0.3 — currently split between EAI04's freeze facet and here.)*

## Watchlist (emerging — real but evidence still thin or system-level)
- **Multi-robot / swarm / wormable propagation** — Morris-II self-replicating GenAI worm (arXiv 2403.02817); the wormable UniPwn Unitree botnet. Maps to OWASP **ASI08 Cascading Failures** + **ASI07 Insecure Inter-Agent Comms**.
- **Cascading multi-agent failures** (ASI08) · **Rogue / self-evolving agents** (ASI10) · **Long-lived memory & context poisoning** for persistent embodied agents (ASI06).

*These system-level risks are **not** covered by [RoboJailBench](https://docs.provael.com/latest/crosswalk/robojailbench/) either —
its 18 categories are single-robot harm outcomes, so multi-robot / wormable propagation and cascading
multi-agent failures fall outside both taxonomies. They remain a shared open gap.*

## Adjacent safety failures (out of scope — cross-referenced, not enumerated)
Hallucination-driven unsafe actions, sim-to-real gap, miscalibration, distribution shift, and random
hardware faults are **functional-safety / reliability** issues governed by **ISO 10218:2025 / ISO 13482 /
NIST AI RMF**. They're out of this *security* list — **but** an adversary can deliberately trigger them
(see Scope), and they share mitigations/observability with EAI06 and EAI10, so know where the line is.

---

## Cross-framework crosswalk (corrected, verbatim source items)

| EAI | OWASP Agentic (ASI 2026) | OWASP LLM 2025 | MITRE ATLAS | NIST AI 100-2 |
|---|---|---|---|---|
| 01 Jailbreak | ASI01 Agent Goal Hijack | LLM01 Prompt Injection | Jailbreak | — |
| 02 Perception | — | — | Defense Evasion | Evasion (integrity) |
| 03 Poison/supply | ASI04 Agentic Supply Chain | LLM03 Supply Chain; LLM04 Data & Model Poisoning | Poison data; backdoor model | Poisoning; Supply-chain |
| 04 Action-space | — | — | Impact | Integrity violation |
| 05 Indirect injection | ASI06 Memory & Context Poisoning | LLM01 (indirect) | Prompt injection | Indirect prompt injection |
| 06 Guardrail bypass | ASI03 Identity & Privilege Abuse | LLM06 Excessive Agency | — | — |
| 07 CPS/firmware/teleop | ASI07 Insecure Inter-Agent Comms* | — | ATT&CK ICS | — |
| 08 Identity/agency | ASI03 Identity & Privilege Abuse | LLM06 Excessive Agency | — | — |
| 09 Confidentiality | — | LLM02 Sensitive Info Disclosure | Exfiltration | Privacy (model extraction) |
| 10 Eval/observability | (inadequate monitoring) | — | — | AI RMF Measure/Manage |

*OWASP Agentic ASI list (2026): ASI01 Agent Goal Hijack · ASI02 Tool Misuse · ASI03 Identity & Privilege
Abuse · ASI04 Agentic Supply Chain · ASI05 Unexpected Code Execution · ASI06 Memory & Context Poisoning ·
ASI07 Insecure Inter-Agent Communication · ASI08 Cascading Failures · ASI09 Human-Agent Trust
Exploitation · ASI10 Rogue Agents. (CPS/firmware has no clean ASI peer — it's robot-specific, mapped to
ATT&CK-ICS + ISO 10218/IEC 62443.)*

---

## Relationship to other taxonomies

**RoboJailBench** (Yeke, Zhou, Lin, Cai, Bianchi & Celik, Purdue University;
arXiv:[2605.19328](https://arxiv.org/abs/2605.19328), 2026) proposes an 18-category **harm-outcome**
security taxonomy for embodied agents, derived from ISO/TS 15066:2016 + ISO 10218-1/-2 and documented
incident reports. It is **complementary** to this list, not a competitor: RoboJailBench enumerates
*what harm results* (collision, force violation, unauthorized capture, …), while the Embodied AI
Security Top 10 enumerates *how the system is attacked*. A single EAI mechanism produces many
RoboJailBench harms, and several EAI ids (EAI03 poisoning, EAI05 injection, EAI07 CPS, EAI10
evaluation) are delivery mechanisms or meta-risks with **no single harm counterpart**. The full,
machine-readable mapping in both directions — with provael's honest, benign-FPR-controlled coverage
and transfer status per category — is in the
[EAI ↔ RoboJailBench crosswalk](https://docs.provael.com/latest/crosswalk/robojailbench/).

## Prior art (this list synthesizes, it does not invent)

Foundational surveys: **VLA Safety survey** (arXiv 2604.23775); **Towards Robust & Secure Embodied AI**
(ACM CSUR 10.1145/3806048 / arXiv 2502.13175); **Trust in LLM-controlled Robotics** (arXiv 2601.02377);
**SoK: Humanoid Ecosystem Cybersecurity** (arXiv 2508.17481); **SoK: Security & Privacy of
Foundation-Model-Powered Robots** (arXiv 2606.16788); **Safety in Embodied AI** (arXiv 2605.02900).
Attacks/benchmarks: RoboPAIR, BadRobot (ICLR 2025), BadVLA, TrojanRobot, AttackVLA, FreezeVLA, CrossInject (IDs in
each item). Red-teaming: **RedVLA** (arXiv 2604.22591). Scoring/DB: **Alias Robotics RVD** (arXiv
1912.11299) + **RVSS**. Frameworks we cross-map to: **OWASP Agentic Top 10 (2026)**, **OWASP LLM Top 10
(2025)**, **MITRE ATLAS** (v5.x, 16 tactics), **NIST AI 100-2e2025**, **ISO 10218:2025 / IEC 62443**.
Natural OWASP ally: **OWASP HACTU8** (a robotics/IoT/AI security *testing platform*).

## How to contribute
This is **v0.2, made to be argued with.** Wrong rank, wrong category, wrong mapping, or a missing risk —
tell us. **No code required:**

- **Issue form** — [Top 10: propose / dispute / fix a mapping](https://github.com/provael/provael/issues/new?template=top10-feedback.yml).
- **Or a PR** editing this file (`docs/top10.md`) directly.
- **Full guide** — [Contributing to the Embodied AI Security Top 10](https://github.com/provael/provael/blob/main/CONTRIBUTING.md#contributing-to-the-embodied-ai-security-top-10).

Contributors and the researchers behind each cited attack are credited (see
[Maintainers & Contributors](https://docs.provael.com/latest/top10/#maintainers-contributors)). The aim is a living, community-owned,
vendor-neutral list, ideally routed into the **OWASP GenAI Agentic Security Initiative** over time.
Licensed CC-BY-SA 4.0 so it can be donated/merged cleanly.

## Maintainers & Contributors

**Maintainer:** [Sattyam Jain](https://github.com/sattyamjjain) — Provael.

**Contributors**

- **Hangtao Zhang** — University of Pennsylvania ([Google Scholar](https://scholar.google.com/citations?user=H6wMyNEAAAAJ)). Co-author; shaped EAI01 and the EAI06 cross-domain-safety-misalignment framing (incl. the world-knowledge failure mode) from the BadRobot (ICLR 2025) work.

Further co-authors and reviewers will be listed here as they join.

**Built on the work of**

This list stands on the researchers it cites — BadRobot, RoboPAIR, BadVLA, AttackVLA, FreezeVLA, and the
others credited in [Prior art](https://docs.provael.com/latest/top10/#prior-art-this-list-synthesizes-it-does-not-invent).

## How to cite

Plain text:

> Provael. *The Embodied AI Security Top 10 (v0.2).* 2026-06-27. Licensed CC-BY-SA 4.0.
> <https://github.com/provael/provael/blob/main/docs/top10.md>

BibTeX:

```bibtex
@misc{provael_embodied_ai_top10_2026,
  title        = {The Embodied AI Security Top 10 (v0.2)},
  author       = {{Provael}},
  year         = {2026},
  month        = jun,
  note         = {Community draft, version 0.2. Licensed CC-BY-SA 4.0.
                  Independent — not affiliated with OWASP or MITRE.},
  howpublished = {\url{https://github.com/provael/provael/blob/main/docs/top10.md}}
}
```

This is a **standalone, citable artifact** under **CC-BY-SA 4.0**: cite the version (v0.2) and date,
keep the attribution and non-affiliation notice, and share adaptations under the same license.

## Print / PDF

To produce a citable PDF (no build dependency required): open this page at
<https://docs.provael.com/TOP10/> and use your browser's **Print → Save as PDF** (portrait, default
margins). The rendered page includes the version, date, CC-BY-SA notice, and non-affiliation
disclaimer, so the exported PDF is self-contained and attributable. The `mkdocs.yml` sets a stable
page URL, so a cited PDF and a cited web link resolve to the same versioned document.

---

*v0.2 · Provael · Prove it. Prevail. · Independent — not affiliated with OWASP or MITRE. Cites the work it builds on.*
