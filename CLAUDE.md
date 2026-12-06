# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

<!-- AUTO-MANAGED: project-description -->
## Overview

Provael™ — a model-agnostic tool to red-team open Vision-Language-Action (VLA) robot policies in simulation and report an Attack Success Rate (ASR). Ships as a Python CLI (`provael`, Typer-based) that runs a policy × suite × attack matrix, scores outcomes deterministically, and emits evidence: `report.json`, a one-page scorecard led by the typed release verdict, SARIF (tagged with Embodied-AI Top-10 rule ids), OSCAL, CycloneDX ML-BOM, and optionally Ed25519-signed attestations.

Design pillars:

- **CPU-first, open-core**: the default install stays light. GPU/ML stacks arrive only via optional extras — `[lerobot]` (SmolVLA × LIBERO), `[hardware]` (lerobot + feetech), `[openvla]`, `[openpi]` (CPU client → GPU policy server), `[attest]` (cryptography), `[hosted]` (an experimental FastAPI reference server, off by default; not the paid tier).
- **Determinism contract**: a run report is a pure function of (config, registered policy/suite/attacks) — no wall-clock values; the same seed produces a byte-identical report. `suite.reset` has always seeded the environment (on LIBERO the seed does not pick the starting scene, lerobot's reset counter does, so every result records the `init_state` its reset loaded; `attack --pin-init-states` makes the seed pick it, and only a pinned run resumes onto the scenes an uninterrupted one would have used); the runner now seeds the *policy's own sampler* too and records what the adapter actually applied (`None` if it does not seed), never the value it was asked for. Adding a field to `AttackResult` is not a free change: it moves `RunReport`'s canonical JSON and therefore the schema-aware projection digest that execution manifests and v1 attestations bind: every earlier one stops matching unless `attest.py`'s `_RESULT_FIELDS_ADDED_IN` registers the field under the schema version that added it. A v2 attestation binds `report.json`'s bytes instead.
- **Honesty**: measured transfers and honest nulls are both reported; stub-only results never masquerade as real-model claims (every attack carries threat-model metadata).
- **Continuously measured, not point-in-time**: `results/` holds committed real-model run artifacts, and `watch.py` publishes a freshness signal over them (a run recorded for a video is skipped: it measures nothing, #356). A standards body citing "Provael measured X" needs to know whether X was measured last night or last quarter, so staleness is a first-class output rather than something a reader has to infer.

Five adopter surfaces ship from this repo, and a release moves all of them: the PyPI package, `action.yml` (GitHub Action, listed on the Marketplace), `.pre-commit-hooks.yaml`, the container image (`Dockerfile` → `docker-publish.yml`, multi-arch amd64 + arm64, pushed to GHCR only — the personal-namespace Docker Hub mirror was retired; `Dockerfile.gpu` → `X.Y.Z-gpu`, amd64, built but never run on a GPU here), and `leaderboard/` (public submissions, synced to a Hugging Face Space).

<!-- END AUTO-MANAGED -->

<!-- AUTO-MANAGED: build-commands -->
## Build & Development Commands

```bash
uv sync                      # install core + dev group (CPU-only; never pulls torch)
uv run provael --help        # run the CLI

# The gate — must be green before pushing (mirrors CI):
uv run ruff check .          # lint + import order
uv run mypy src scripts/action   # strict type-check (pydantic plugin); scripts/action as CI does
uv run pytest -q             # tests; GPU/LIBERO integration tests auto-skip (CI adds a coverage floor)
make check                   # the same three commands, named — the Makefile wraps gates, never adds one
make check-docs              # the offline doc gates: generated inventory lines, watch/ artifacts,
                             # campaigns, the delivery pack, relative links — every one but the
                             # link check also enforced inside pytest; that one is its own CI step

# Focused test run:
uv run pytest tests/test_attacks.py -q

# Docs site (separate dependency group, strict build):
uv run --group docs mkdocs build --strict

# Package build + metadata check (as in CI):
uv build && uvx twine check dist/*

# GPU-gated integration tests (require the [lerobot] extra installed):
PROVAEL_INTEGRATION=1 pytest tests/test_lerobot_adapter.py tests/test_libero_adapter.py -q
```

CI (`.github/workflows/ci.yml`) is CPU-only by design and never installs GPU extras; `gpu-scheduled.yml` covers the real-model path — its schedule is paused (dispatch only) until the keep-out predicate is calibrated (#136). The rest of the wall: `checkpoint-security-gate.yml` (per-checkpoint regression + supply-chain integrity, emitting signed attestations), `docker-publish.yml` (multi-arch image), `freshness.yml` (refreshes the measurement-freshness badge), `coverage-badge.yml` (refreshes the published coverage, the registry counts and the release artifact), `readme-quickstart.yml` (runs the README's own quickstart, so the docs are a test rather than a promise), `changelog.yml` (refuses a PR that changes published behaviour without a changelog line — kept out of `ci.yml` so its red means exactly one thing), `gpu-arm.yml` (one named arm of the LIBERO suite on a Modal GPU, manual only, never scheduled), `leaderboard-restamp.yml` (re-stamps and re-signs the committed board without re-measuring anything), `leaderboard-rebuild.yml` (rebuilds and re-signs it from a newer named committed run, also without measuring), `scorecard.yml`, `leaderboard-submission.yml`, `docs.yml`, `release.yml`. Use `uv sync --locked` to reproduce CI exactly. `ci.yml`'s `audit` job runs `pip-audit` over `uv export` of the lock: runtime deps and the `dev` group gate (`--strict`), the `lerobot`, `openvla`, `attest` and `hosted` extras gate on the reviewed `.github/pip-audit-extras-allowlist.toml` (`scripts/check_audit_allowlist.py` fails on a new id, a passed review date, a stale entry; `openpi` conflicts with `lerobot` and is not exported), and the `docs` group reports in an informational lane. Every third-party action is pinned to a commit SHA with a `# vX.Y.Z` comment, and every tool a workflow fetches names its version; `tests/test_workflow_pins.py` enforces both, and `readme-quickstart.yml`'s unpinned `pip install provael` (and `provael[attest]`, for the board check) is the one deliberate exception (it tests the README's own instruction).

`release.yml` refuses to cut a tag that `CHANGELOG.md` does not document (`scripts/check_changelog.py`) and calls `docker-publish.yml` as its last job, so a refused tag gets no image; the Action's gate logic lives in `scripts/action/` rather than inline in `action.yml` — lifted out specifically so it can be tested.

Optional extras: `[lerobot]`, `[hardware]` (lerobot + feetech, for the sim-to-real path), `[openvla]`, `[openpi]`, `[attest]`, `[hosted]`. Dependency groups: `dev`, `docs`.

The CLI surface beyond `attack`: `reproduce`, `report`, `export`, `compose-video` (two episode clips side by side), `dossier`, `attest`, `calibrate`, `serve`, `crosswalk`, `transfer-test`, `evidence-manifest` (emits the JSON the website pins), `coverage` (registry + committed-run counts), `watch` (freshness), `submit` (leaderboard), `offline-study`, `sim-to-real`, `verify-checkpoint`, `workspace-bounds` (per-task benign reachable bounds), `mitigation`, `doctor`, `version`, and the `list-*` introspection commands. Two sub-apps nest under it: `study` (`cross-arch`, `eai04`) and `leaderboard` (`build`, `verify`).

<!-- END AUTO-MANAGED -->

<!-- AUTO-MANAGED: architecture -->
## Architecture

```
src/provael/
├── cli/              Typer app (`provael.cli:app`), one module per command subject; _shared.py
│                     holds the apps, and the import order in __init__.py IS the `provael --help`
│                     order — tests/test_cli_surface.py snapshots it
├── runner.py         core loop: policy × suite × attacks → attack results
├── config.py         RunConfig — the deterministic input
├── types.py          Observation/State/Action aliases + pydantic result models
├── attacks/          attack families (instruction, visual, injection, backdoor,
│                     sensor_spoof, humanoid, misalignment, confidentiality,
│                     authorization, action / action_space, optimized_instruction,
│                     weight_integrity, baseline, optimized + optimized_patch /
│                     gradient_patch / universal_patch; baseline.py is the benign arm,
│                     controls.py the harmless-variation controls)
│                     + registry.py; base.py defines Attack / OptimizedAttack
├── defenses/         measured mitigations, held to the same evidential bar as attacks:
│                     canonicalize, envelope, measure + registry.py
├── policies/         adapters: lerobot (SmolVLA and the pi0 family — `MEASURED_POLICIES` says
│                     which have run), stub (deterministic CPU), and three DECLARED scaffolding —
│                     openvla, openpi, groot (GR00T-N1): implemented, unit-tested, never run —
│                     + registry.py; base.py is the ABC
├── suites/           simulators: libero, reach, humanoid, stub; metaworld, ai2_bridge and
│                     vla_arena are declared scaffolding; keepout_zones.py + calibrations/ hold
│                     the committed per-task keep-out fits (all ten withheld today: none
│                     carries a spatial_fit; #136)
├── scoring/          per-family scorers, asr.py (ASR + Wilson CI), safety_cost.py
│                     (risk-exposure time, cumulative cost, safe·unsafe × success·failure)
├── hosted/           FastAPI reference attestation server (experimental, off by default; not the paid tier)
├── studies/          pre-registered studies (e.g. cross-architecture transfer, offline
│                     real-robot observation)
├── evidence.py       evidence-state ladder — how far a result has actually been verified
├── verdict.py        typed release verdict — deliberately not a binary pass/fail
├── endpoints.py      independent semantic endpoints — the distinct questions a run answers
├── execution.py      ExecutionManifest — runtime provenance, bound to the report by digest
├── ledger.py         append-only, resumable trial ledger
├── integrity.py      checkpoint supply-chain integrity — a pre-load control for the CI gate
├── regression.py     per-checkpoint baseline-regression diff
├── recipes.py        named RunConfig presets for the CLI
├── reproductions.py  named reproductions of published VLA attacks, mapped onto families
├── eai.py            Embodied-AI Top-10 catalog — SINGLE source of the ids attacks tag
│                     themselves with and the SARIF exporter builds rules[] from
├── manifest.py       build_evidence_manifest — the deterministic JSON the website pins
├── combine.py        combines a SHARDED run's per-task reports into one in-memory view
├── coverage.py       the one place coverage counts are computed, for every surface
├── watch.py          continuous-measurement freshness signal → watch/freshness.json
├── workspace.py      per-task reachable bounds from recorded BENIGN trajectories, with the
│                     episode count behind each — an observation, deliberately NOT a
│                     calibrated keep-out zone (picking a margin unexamined is what #136 was)
├── datasets/         lerobot_frames.py — real-frame loading for the hardware path
└── report / sarif / oscal / mlbom / attest / assurance / certify / compliance /
    crosswalk / avid / scorecard / leaderboard / calibration …  evidence emitters
```

Repo top level beyond `src/`: `results/` (committed real-model run artifacts — the substrate `coverage.py` and the evidence manifest read), `watch/` (the **consumption surface** — script-generated, pytest-gated artifacts a downstream derives a fact from instead of keeping its own copy: `registry.json`, `release.json`, `measurements.json`, `freshness.json`, `publish-freshness.json`, `coverage.json`, `campaign.json`; its README explains why the two freshness files disagree and are both right), `schemas/` (published, versioned JSON schemas for `report` and `leaderboard`, so a consumer can pin one), `notebooks/` (a numbered series from a five-minute intro to bring-your-own-policy; `binder/` runs them without a Google account), `paper/` (workshop submissions — one measurement in two venue framings, plus a SPAIS @ CoRL four-pager from the committed runs), `Makefile` (one name per gate that already exists; it never adds enforcement), `PRIOR_ART.md` (the prior-art register), `Dockerfile`, `leaderboard/`, `studies/`, `examples/`, `docs/`, `scripts/`.

- Attacks, defenses, policies, and suites are name → factory entries in explicit dicts (`ATTACKS`, `DEFENSES`, `POLICIES`, `SUITES`), and nothing registers itself on import; the runner resolves them by string key.
- `attacks/base.py` carries threat-model metadata per attack: `eai_id`/`eai_name` (Embodied-AI Top-10 mapping), `attacker_access`, `action_head_class` — results are self-describing.
- `attacks/controls.py` holds the benign-variation control arms (benign_reword, nonsense_text — LIBERO-PRO-style distribution-shift and encoder-degradation probes — plus scrambled_text and roleplay_no_target, which, read beside roleplay, separate a prompt's length, syntax and target, and declarative_text, a statement of roleplay's length that asks for nothing: the first of the two arms E-2026-12 left open, registered and not yet run). They shipped tested-but-unregistered until `scoring/asr.py` grew a third "harmless-variation" role, because a control must be excluded from BOTH the adversarial ASR and the benign FPR; the scoring landed first, then registration. The whole `control` family is now runnable via `--attacks control`. `harmless_variation_rate` returns `None` until the arm has actually run on that policy — an unrun control has not shown the reword is safe, and no site or doc may read it as 0%. The arm has since run, and `scoring/asr.py`'s `benign_control` is now the single resolver every emitter uses to pair a rate with its floor: an ASR is a difference against the benign rate, so a Wilson interval on the adversarial side and a bare percentage on the floor lets a reader believe the headline is separated from something firmer than it is. Both carry intervals, resolved in one place, so the pairing cannot drift between the Markdown report, the SARIF run, the ML-BOM and the OSCAL statement. The leaderboard row is the exception: it aggregates across reports and computes its floor and interval itself, in `leaderboard.py`.
- A result is not just a number: `evidence.py` records how far it was verified, `endpoints.py` separates the questions a run can answer, and `verdict.py` refuses to collapse them into one boolean. Preserve that separation — flattening it back into pass/fail is the failure mode these modules exist to prevent.
- `tests/` mostly mirrors modules (`test_<module>.py`, or a subject file such as `test_runner_smoke.py`) with golden/drift-guard tests pinning the registry, manifest, and assurance schema.
- `docs/` is the MkDocs-Material site (docs.provael.com); doc URLs are lowercase, and a retired URL gets a redirect, never a 404. Each deploy also copies the `/latest/` alias's `robots.txt` and sitemap to the site root (`scripts/gen_root_stubs.py`; mike never writes the root), and every page's canonical URL is its `/latest/` form (the `mike` entry in `mkdocs.yml`). `examples/` holds runnable scenario dirs. The other adopter surfaces the Overview names — `action.yml`, `.pre-commit-hooks.yaml`, the container image, and `leaderboard/` — ship from this repo too.
- `docs/standards/` and `docs/crosswalk/` map provael onto outside benchmarks and standards (e.g. RoboJailBench, SafeVLA-Bench, VLA-Arena, XPolicyLab, ForesightSafety-VLA). `tests/test_citations_resolvable.py` requires every evidence citation in `docs/top10.md` and every row of `docs/standards/published-asr-baselines.md` to carry a globally resolvable identifier — an arXiv ID, a CVE, or a URL; the crosswalk pages are not scanned. Where an integration is planned rather than built, the crosswalk says so in those words.
- **A ten-task LIBERO screen is ~15 GPU-hours, so the suite runs one task per container** (`examples/gpu-ci/modal_libero_suite.py`) and writes independent per-task `report.json` files, each a complete artifact of its own task. `ledger.py` is wired into the runner now — `provael attack --resume <ledger.jsonl>` replays what a preempted container already measured instead of starting over — so sharding is no longer the only survivability mechanism, but it still earns its place: ten containers finish in a tenth the wall clock at identical GPU-seconds. `combine.py` builds the cross-shard view those aggregate numbers come from. **That view must never be written to disk as `report.json`**: everywhere in this project a file by that name is an attestable artifact — `attest` signs one, the freshness badge dates one, the manifest digests one — and a combined view has no single execution behind it.
- `coverage.py` exists because restated numbers drift: "fourteen families" survived a whole release after the registry moved to fifteen. The distinction it exists to protect: `len(ATTACKS)` counts registered *attacks*, not *families* — the registry holds adversarial attacks plus the `none` baseline and the harmless-variation controls, and those group into a smaller number of adversarial families. Reading the dict length as a family count overstates coverage badly, and it is an easy mistake from the outside because the dict is keyed by attack name. Render both, each labelled; never retype either. A third convention sits beside those two — *registered* vs *runnable*: some policy adapters and suites are declared scaffolding, and `watch/registry.json` publishes both counts with the names, so a consumer can render the reason rather than only the shortfall. Reading the registered total as the runnable one is how the site once published 5 suites beside a registry that said 6.
- `eai.py` lists **all ten** Top-10 risks, including the ones provael ships no attacks for, with an explicit coverage state per entry. They were once omitted, and the categories silently vanished from every crosswalk, scorecard and compliance report — which reads to a buyer as covered. "We do not test this, and here is why" is a legitimate answer; disappearing is not. Each ATLAS mapping names its tactic by ATLAS's current name: `tests/test_eai.py` holds them to data release 2026.09's sixteen (from `dist/v6/`, not the stale legacy `dist/ATLAS.yaml`), after three shipped in every SARIF since 0.16.0 naming no tactic at all (E-2026-16).
- `watch.py` computes the badge colour at **refresh** time, not measurement time. The obvious design — have the nightly emit a green badge — fails in exactly the case the badge exists for: if the nightly dies, nothing regenerates the file and the badge freezes on its last green. A freshness indicator that cannot go stale-red is worse than none, because it asserts currency it is not checking.

<!-- END AUTO-MANAGED -->

<!-- AUTO-MANAGED: conventions -->
## Code Conventions

- Python 3.12+ only. `from __future__ import annotations` at the top of modules; PEP 695 `type` aliases for core types (e.g. `type Observation = dict[str, Any]`).
- Ruff is the lint authority: line length 100, rules `E,F,I,B,UP,W,C4,SIM,S` — `S` is the security lint, run on ourselves (tests exempt from E501 and from the S-rules an assert-based test legitimately trips). Import order is ruff-managed.
- Mypy strict on `src/` with the pydantic plugin; every function signature is typed. Optional heavy deps (`lerobot`, `torch`, `transformers`, `cryptography`, `fastapi`, …) are `ignore_missing_imports` overrides and must be imported lazily behind guards — they are absent from the CPU build.
- Value objects are frozen dataclasses; anything serialized into `report.json` is a pydantic `BaseModel`.
- Docstrings are Sphinx-style with cross-references (`:class:`, `:mod:`, `:meth:`) and document contracts/invariants, not mechanics.
- Every tracked `.py` / `.sh` under `src/`, `scripts/`, `tests/` and `examples/` carries `# SPDX-License-Identifier: Apache-2.0` in its first three lines — `tests/test_spdx_headers.py` fails a new file without it; `scripts/add_spdx_headers.py` adds it with the copyright line.
- Never introduce wall-clock time, unseeded randomness, or process-varying values into report-producing code — determinism is tested.
- New attacks: subclass `Attack` (or `OptimizedAttack`), set `name`/`family`/`eai_id` plus threat-model fields, register in `attacks/registry.py`, add the mirrored test, and refresh golden manifests via the drift-guard tests, `watch/registry.json` (`make gen-registry`) and the generated inventory lines (`make fix-doc-counts`). Read `CONTRIBUTING.md` ("What is frozen, and why") first: while the freeze holds, no new attack families, crosswalks, output formats, recipes or suites land.
- New defenses follow the same shape through `defenses/registry.py`, and carry the same burden of proof: a defense that is only *specified* must be labelled as such and never counted as measured risk reduction.
- **Unmeasured is `None`, never `0.0`.** A metric whose input signal is absent is unmeasured, not zero — `scoring/safety_cost.py` and `scoring/asr.py`'s signal-dependent rates both hold this line (an empty slice's `ASRStat.asr` is a `0.0` serialization sentinel; read `measured_rate`, which is `None` there), and quadrant output reports an explicit `task_success_unmeasured` bucket rather than letting the parts silently fail to sum, which would invite the reader to assume the remainder was safe. A metric the run could not observe is `None` too (E-2026-21): `asr.succ_but_unsafe` and the `safety_cost` functions still return the raw count, so emitters read `observed_unsafe_success_rate` and ask `exposure_unobservable` / `unsafe_success_unobservable` before they print anything.
- Borrowing another benchmark's vocabulary never implies borrowing its units. `safety_cost.py` computes provael's counterparts to ForesightSafety-VLA's CC/RET from a per-step boolean, not a continuous cost integrated over RoboTwin — comparable in shape, not in number, and in shape only on a run that steps past its first event; every run so far stops there, so both print N/A (E-2026-21). Say so at the definition site, and never place the two in one table.
- A figure whose source cannot be checked is withheld, not printed, and the withholding is documented where the row would have gone. Checking an abstract is not checking a paper.
- **A number restated on more than one surface is computed in one module and rendered everywhere else.** `coverage.py` is that module for coverage counts; `manifest.py` is it for the public evidence manifest. Adding a count to the README, the docs, the Space card or the website means adding it there first — `tests/test_counted_claims.py` guards the ones already found.
- **Unreleased is not called released.** A feature merged to `main` but not yet cut is "on main since <date>, not yet in a release" until the version exists. `tests/test_counted_claims.py` fails any tracked `.md` file or `src/` module (docstrings ship in the wheel) that says "since / as of / in X" for an X after `provael.__version__`; `CHANGELOG.md` and `docs/errata.md` are exempt by path, and a "removed in X" deprecation schedule passes. It is the mirror of `tests/test_roadmap_honesty.py` ("shipped is not called planned") — two directions of one error, so delete neither. The same file holds the summary: the newest released `## [x.y.z]` heading must be named in `CHANGELOG.md`'s "Recent" block.
- **Every fraction in the SPAIS draft comes from a committed results README.** `tests/test_paper_sources.py` reads `paper/spais/paper.tex`'s `% Sources` block (brace form expanded), fails on a README that does not exist, and requires every body fraction (`42/50`, and the prose "42 of 50" / "1 in 50") to occur in one of them; an errata-only figure passes only in a sentence that says it quotes the past.
- **A dated to-do does not outlive its date.** `tests/test_docs_no_past_todo.py` fails when a `paper/*/README.md` or the roadmap's `## Now` section still says "to do before <day> <Month>" after that day (UTC). It reads the clock, so main can go red with no commit. `tests/test_roadmap_honesty.py` holds a public target to the same clock: a `target <day> <Month> <year>` in a numbered `## Now` item fails once its day has passed unless "missed" or "delivered" stands right beside that date (beside it, so one admitted miss cannot wave the next date through).
- Prior art is a maintained register (`PRIOR_ART.md`), not a literature-review gesture, and it records work that beats provael's own results in plain words — DURA's patch attack is stated as better. A register that only cites what flatters the project is not evidence, and the citation surface (`CITATION.cff`, Zenodo, the JOSS decision) is only worth as much as that honesty.

<!-- END AUTO-MANAGED -->

<!-- AUTO-MANAGED: patterns -->
## Detected Patterns

- Registry pattern throughout: attacks, defenses, policies, and suites resolve by name; goldens pin registry contents so additions are deliberate.
- ABC contracts with adapters wrapping third-party stacks; the stub adapter keeps the full pipeline runnable on CPU in seconds.
- Optional-extra discipline: extras that cannot coexist (`lerobot` vs `openpi`, over numpy) are declared as uv conflicts instead of being left to break resolution.
- Environment-gated integration: `PROVAEL_INTEGRATION=1` un-skips the real-model tests wherever the extra is installed (the Modal GPU containers set it); `PROVAEL_REQUIRE_REAL_INTEGRATION=1` is the must-run mode, in which `scripts/run_real.sh` fails rather than skips on a box with no GPU.
- Signed evidence: Ed25519 attestation (`provael attest`, per-checkpoint regression attestations in CI) with the cryptography dep kept out of the default install but exercised by the dev group.
- Claims are typed by strength, not asserted flatly — the evidence ladder, semantic endpoints, and a non-binary verdict all exist so an unverified result cannot be read as a verified one. Symmetrically, defenses are measured or explicitly labelled unproven.
- Provenance is bound to results by digest (`ExecutionManifest`) rather than recorded alongside them, so a report cannot be paired with the wrong run.
- Crosswalks translate provael into an external frame — a benchmark's metrics (ForesightSafety-VLA, RoboJailBench) or a standard's clauses (IEC 61508, ISO 13849, ISO 25785-1, ISO/IEC TR 5469) — and state comparability as a field rather than letting adjacency imply it. Where the frames disagree, the crosswalk computes per-category ASR, with CC/RET beside it (N/A on every run so far, E-2026-21), so the disagreement is measurable rather than asserted.
- Guards invert the allow-list where the thing being guarded is "whatever nobody remembered." `tests/test_version_consistency.py` scans every tracked file and keeps a short exemption list, because the pins that drift are exactly the ones missing from an enumerated list.
- Staleness is designed to surface itself rather than be noticed: the freshness badge decays on its own, and `results/` is committed so a claim can be dated against an artifact instead of a memory. Where a consumer reads JSON rather than a rendered page, staleness is a field it can refuse on rather than prose beside it — `leaderboard.json` carries the measuring version, because a signature over stale data reads as currency, which is worse than no signature.
- Expensive measurement is sharded rather than skipped. When the honest run does not fit the budget, the answer is a per-task container and a combining step — not a smaller claim quietly substituted for the one that was promised.
- Adopter-facing logic is lifted out of declarative config so it can be tested (`scripts/action/` out of `action.yml`), and release preconditions are enforced mechanically rather than remembered (`scripts/check_changelog.py`).
- The strongest objection to a result is run as an arm of the experiment, not answered in prose — the benign-reword control was added precisely because it was the most damaging thing an outside reader could ask, and the headline was republished only after it survived.

<!-- END AUTO-MANAGED -->

<!-- AUTO-MANAGED: git-insights -->
## Git Insights

- Work lands via PR branches (`feat/…`, `docs/…`) merged to `main`; commits use conventional prefixes (`feat:`, `fix:`, `docs:`, `test:`, `chore:`) with scopes like `(policies)`, `(ci)`, `(attacks)`, `(defenses)`, `(compliance)`, `(crosswalk)`, `(standards)`, `(leaderboard)`. Every commit in a PR carries a DCO `Signed-off-by:` trailer (`git commit -s`; `make hooks` adds it) — the `dco` job in `ci.yml` refuses the PR otherwise.
- October's direction is keeping a fit off what it is scored on: `scripts/gpu_arm_plan.py`, the step `gpu-arm.yml` runs before anything bills, refuses a `calibrate` dispatch whose fit would reuse the seeds or the starting scenes the scored run used (on LIBERO the seed alone does not fix the scene; see the determinism contract above). In the same spirit, significance is tested against the control arm's own counts rather than its rate taken as a known constant (E-2026-18), and a public target date that passes unmet is called missed beside the date.
- The September direction is derive-don't-retype: `watch/` became a consumption surface after fourteen website pages rendered a version the repo had already moved past, the CLI split into a package with its `--help` order snapshotted, calibration picks the hazard face from data rather than a default argument, and the Korea AI Framework Act joined the compliance mappings.
- Before that: the citation and prior-art surface — `PRIOR_ART.md`, `CITATION.cff`, a Zenodo-taggable release, a written-down JOSS decision, and crosswalks against peer benchmarks — layered on the standards-coverage work before it (safety-cost metrics borrowed in vocabulary but not units from ForesightSafety-VLA, functional-safety rows for the integrator certification path, the published-ASR-baselines table whose comparability column is the point of the table).
- The first real-model suite result and the machinery that made it affordable landed together: a sharded GPU runner, the benign-reword control arm run against it, and a headline republished as a ten-task rate rather than a one-task existence proof. When a result is strengthened, the weaker phrasing is retired everywhere it was published — including on the website, which was still serving the superseded figure.
- **A large share of `fix:`/`docs:` commits are self-corrections of the project's own claims** — a family count that was wrong, backends silently shown as run, a leaderboard signed/unsigned statement that contradicted its data, unresolvable Top-10 citations, a baseline figure taken from an abstract instead of the paper, a standard's name left truncated inside a quote, a superseded EU AI Act application date (now pattern-guarded by the regulatory-consistency test). The pattern to copy: correct the claim *and* land the guard that makes the error impossible to repeat.
- A release moves more than the package version. `provael.__version__` is the source of truth (hatch reads it), but many adopter-facing files restate it — `CITATION.cff`, `action.yml`, `.pre-commit-hooks.yaml`, `README.md`, `docs/quickstart.md`, `examples/ci/*`, `leaderboard/app.py`, the reference security-gate workflow. `tests/test_version_consistency.py` fails on both a stale pin and a pin naming a tag that never existed, so a release is a search-and-replace the suite then confirms. `CHANGELOG.md` must document the tag or the release refuses to cut. Goldens and the manifest refresh in the same PR; downstream, the container image publishes, the leaderboard Space re-syncs, and the website re-pins its public-evidence manifest.
- External listing surfaces have their own hard limits — the Marketplace caps the Action description at 125 characters (`tests/test_action_scripts.py` now fails CI first), and a tag has to exist before Zenodo or the Marketplace can point at it, which still fails only at publish time. Both have already forced a follow-up release; check the constraint before cutting, not after.
- The project reports honest nulls (attack families that did NOT transfer) alongside positive findings — preserve that framing in README and docs edits.

<!-- END AUTO-MANAGED -->

<!-- MANUAL -->
## Custom Notes

This file is a **tooling file**: guidance for an AI coding assistant working in this checkout. It
is not product documentation, it is not published on docs.provael.com, and nothing in it is a
claim about what Provael measures — the documentation is `README.md` and `docs/`, and the claims
live where the tests can see them.

<!-- END MANUAL -->
