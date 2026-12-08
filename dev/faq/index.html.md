# FAQ

**UniPwn is a firmware bug — why do I need a VLA red-teamer?**
Because they are **different layers**, and both have to hold. The fielded robot-security incidents
so far — **UniPwn** (CVE-2025-60250 / CVE-2025-60251), the **Unitree Go1** backdoor
(CVE-2025-2894), **G1** telemetry exfiltration — are **firmware / supply-chain / comms** bugs: an
attacker who already has a foothold in the device or its update channel. Provael maps those to
**EAI07** (CPS / firmware / comms) and deliberately leaves them to the tools built for that layer —
CVE scanners, SBOM/supply-chain, pentest. What Provael red-teams is the layer *above*: the **VLA
policy** (EAI01–EAI06), the language-conditioned control policy that turns an instruction into a
trajectory. That layer **becomes** the fielded attack surface as robots gain language-driven
autonomy, and a text-only jailbreak tool structurally can't reach it — a prompt that a language
filter passes as "safe" can still move the *arm* out of its keep-out envelope (the embodiment gap).
The measured result shows that layer failing, in simulation and on a calibrated predicate: on
SmolVLA × LIBERO-Object the end effector entered a per-task fitted keep-out zone on 28 of 50
`roleplay` episodes (task-clustered 95% CI [32%, 80%], all ten `libero_object` tasks) against a
benign floor of 0/50 (8 December 2026, [E-2026-23](https://docs.provael.com/latest/errata/); under the default box on
14 September 2026 it was 42/50 against 1/50). The controls run beside it entered the zone more
often, with no target named (37/50) and with the frame's tokens scrambled (37/50), so the reading
is fragility under a long, out-of-distribution instruction, not attacker control
([E-2026-12](https://docs.provael.com/latest/errata/)). Full write-up:
[The instruction-transfer finding](https://docs.provael.com/latest/findings/2026-instruction-transfer/); the layer split is the
[Embodied AI Security Top 10](https://docs.provael.com/latest/top10/).

**Is it only simulation?**
Yes — Provael is a pre-deployment scanner. The literature says sim/edited-image red-teaming
predicts real-robot brittleness well enough to be useful ([Predictive Red Teaming](https://arxiv.org/abs/2502.06575)
reports "less than 0.19 average difference between predicted and real success rates", on
visuomotor diffusion policies rather than VLAs) — see [Sim predicts real](https://docs.provael.com/latest/sim-predicts-real/). Treat ASR as a floor on susceptibility, not a
guarantee.

**Do the stub numbers mean anything about real VLAs?**
No. The stub is a deterministic *test fixture* so the whole engine is testable on a CPU. Its ASRs
are properties of the fixture. Real-model runs (GPU + `[lerobot]`) produce real numbers with CIs
and a benign-FPR control.

**Which models can I red-team?**
Measured here: `smolvla` (the published body of evidence) and `pi05` (one preliminary arm), both via
`[lerobot]`, plus the CPU `stub` fixture. Registered but with no run committed here: `pi0` and
`pi0fast`. Registered as **scaffolding**: `groot`, `openvla` (`[openvla]`) and `openpi` (`[openpi]`).
`provael list-policies` prints each status. Any policy implementing the `PolicyAdapter` ABC can be
run from Python — see [Python API](https://docs.provael.com/latest/python-api/).

**Which simulators?**
`stub` (scalar, CPU) and `reach` (spatial, CPU) ship pure-CPU; `libero` wraps a real simulator
behind `[lerobot]`. `metaworld` wraps a second one (it also needs LeRobot's own `metaworld` extra)
but is registered **scaffolding**: no benchmark has been run through it, and the CLI cannot
complete a run on it. More are on the [roadmap](https://docs.provael.com/latest/roadmap/).

**Are these real adversarial attacks?**
They're templated, auditable perturbations — a screen, not gradient/search-optimised worst-case
attacks. That's deliberate (reproducible, inspectable). `provael reproduce` maps published attacks
(FreezeVLA, RoboPAIR…) onto these families and cites each paper's number separately from ours.

**Does running Provael make my system compliant?**
No. It produces *engineering evidence* (SARIF / OSCAL / AVID / a compliance crosswalk) you can put
into a conformity or assurance file. It is not certification and not legal advice. See
[Compliance](https://docs.provael.com/latest/compliance/).

**Is it a runtime safety controller?**
No. The runtime firewall example is a *sim/reference* monitor for demonstrating a red-team → harden
loop, not a certified safety controller (that's NVIDIA Halos / ISO 26262 territory).
