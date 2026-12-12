# 10. Extending Provael

Sooner or later the policy you need to test is not one Provael ships, or the attack you need is not
registered. This chapter covers the routes in, from the one that touches no Provael code to the one
that changes the registry, and the evidence each route can and cannot produce.

## What to do

Pick the route that changes the least.

1. **A policy in another language or process: serve it.** The
   [policy server protocol](https://docs.provael.com/latest/policy-server-protocol/) (version 1) is a WebSocket protocol for
   observations and actions. Run your policy behind a server that speaks it, check the server with
   `provael check-server`, and attack it with `--policy remote`. The protocol and the `remote`
   client are released; example servers in Go and Rust are on `main` and not yet in a release.
   [Provael from any stack](https://docs.provael.com/latest/any-stack/) covers the container image, the JSON outputs and an
   exported ONNX graph (`--policy onnx`, see [deployed artifact](https://docs.provael.com/latest/deployed-artifact/)) as other
   routes. The `remote` and `onnx` adapters are scaffolding: implemented and unit-tested, never run
   against a real policy here.
   Two more routes are on `main` and not yet in a release, and both are scaffolding too:
   `--policy lerobot-server`, a client for LeRobot 0.7's policy server
   ([LeRobot policy server](https://docs.provael.com/latest/lerobot-policy-server/)), and `provael vla-eval-proxy`, a model
   server that sits between AI2's evaluation harness and your policy
   ([vla-eval proxy](https://docs.provael.com/latest/vla-eval-proxy/)), never run against a harness benchmark.

2. **A Python policy or suite you maintain: write a plugin.** A plugin is an ordinary package that
   declares a factory under the `provael.policies` or `provael.suites` entry-point group and returns
   a `PolicyAdapter` or `SuiteAdapter` ([plugins](https://docs.provael.com/latest/plugins/)). Listing a plugin imports
   nothing; it loads only when a run names it, a built-in's name always wins, and `attack` records
   the plugin's distribution and version in the execution manifest's `deviations`.

3. **A built-in adapter, suite or attack: change the tree.** New policies subclass
   `PolicyAdapter`, new suites `SuiteAdapter`, new attacks `Attack` (or `OptimizedAttack`). Set the
   attack's `name`, `family` and `eai_id`, and the threat-model fields (`attacker_access`,
   `action_head_class`) wherever it assumes one, register it in its registry, and add a CPU test
   against the stub plus a gated test where a GPU or simulator is needed. Then refresh the
   generated artifacts the tests ask for: the golden manifests, `watch/registry.json`
   (`make gen-registry`) and the generated inventory lines in the docs (`make fix-doc-counts`).
   [`CONTRIBUTING.md`](https://github.com/provael/provael/blob/main/CONTRIBUTING.md)
   has the conventions and the gate.

4. **A risk, a mapping or a rank: contribute to the Top 10.** The
   [Embodied AI Security Top 10](https://docs.provael.com/latest/top10/) is a draft made to be argued with. Propose, dispute or
   fix a mapping through the issue form, or open a pull request on `docs/top10.md`. It needs no
   code. The list is licensed CC-BY-SA 4.0, separately from the code.

Before writing a new attack family, suite or recipe, read the freeze in `CONTRIBUTING.md` ("What is
frozen, and why"): no new attack family or crosswalk lands until a buyer asks for one, and no new
suite, recipe or integration that needs GPU or hardware time until proofs 1 and 2 on the
[roadmap](https://docs.provael.com/latest/roadmap/) are published. Adoption work on what exists, and integrations and output
formats that need no GPU or hardware time, are open.

## Why

**Loading a plugin runs its author's code.** A plugin, like any checkpoint loader, executes code
from wherever it came from. Provael's rules keep that visible: it imports nothing to list a plugin,
refuses a plugin that shadows a built-in or that two distributions declare, and records the plugin
in the run's manifest. `attest`, `dossier` and `calibrate` refuse a plugin outright, because signed
and assurance evidence is not issued for an unverified third-party component.

**A plugin run cannot read as a real-episode measurement.** A run with a plugin policy is
classified `adapter-smoke` at most on the [evidence ladder](https://docs.provael.com/latest/glossary/#evidence-verdicts), on
any suite, and a plugin never enters the registries or any count. A number a plugin run produces
is a claim about that plugin's code, made by whoever ran it.

**A new adapter is unproven until a run has gone through it.** Every policy adapter besides
`smolvla`, `pi05` and the `stub` fixture, and every suite besides `libero` and the CPU fixtures
(`stub`, `reach`, `humanoid`), is scaffolding or has no committed run: `openvla`, `openpi`,
`groot`, `remote`, `onnx` and `lerobot-server`, and the suites `metaworld`, `ai2_bridge` and
`vla_arena`, are implemented and unit-tested and have never run on a real policy or benchmark
here, and `pi0` and `pi0fast` have no committed run. That status is in
`provael list-policies` and `provael list-suites`, and it should be in any sentence about a result
that used one. The first real run through an adapter tests the adapter as much as the policy; the
LeRobot adapter's preflight checks ([chapter 5](https://docs.provael.com/latest/handbook/05-real-policy/)) exist because a misconfigured
load produces a confident number about the wrong thing.

**Registered counts are computed, never typed.** A count of families, attacks, policies or suites
restated by hand goes stale with the next registration; this project shipped stale counts on
several surfaces before it stopped typing them. `provael coverage` and `watch/registry.json`
compute the counts, the docs render them, and the tests fail a hand-typed count that disagrees.
Add to the registry and let the generated lines move.

**An attack is held to the same bar as a measurement.** It carries its Top 10 id, and its
threat-model fields where it assumes a specific access or action head. An unmeasured metric is
`None`, not zero. A family that has run only on the CPU fixture is `fixture-only` in
`provael list-attacks` until a real policy has been through it, and no surface may present its
fixture rate as a finding.

## What a result shows and what it does not

A result from an extension shows what the extended path produced, under the evidence state the
report records. A result through a plugin or a scaffolding adapter shows that the path runs and
what it returned; it does not show that the adapter fed the policy what the policy expects, that
the suite scores what it claims to, or that the number is comparable with the measured
configuration, until a check of the path itself says so. Say which route a result came through, and
its evidence state, next to the number.

## Numbers on this page

None.
