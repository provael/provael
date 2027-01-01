# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

**Recent, in twenty lines.** This file is long because it records reasoning as well as changes;
the entries below are the ones a reader arriving today needs, newest at the top. Every heading is a
release the tag exists for; the Unreleased section holds what is merged and not yet cut.

- **0.51.1 (30 Dec 2026)** — pyarrow 26.0.1 for CVE-2026-111497 in the lock, the GPU image and three
  extras; CI's dependency audits ask OSV; corrections E-2026-26 to E-2026-31; reports say "possible
  input"; `provael mcp` ready for the MCP Registry. Re-measures nothing.
- **0.51.0 (12 Dec 2026)** — what the 11 Dec freeze narrowing let in: HTML/JUnit views and the
  LeRobotDataset v3, MCAP, EEE, Inspect .eval, in-toto and SPDX-AI formats; a LeRobot 0.7 server
  client, the vla-eval proxy, rosbridge and Inspect, none run on a real policy; `ros-audit`, a
  subscribe-only rosbridge observer never run against ROS 2; the handbook. Also lerobot 0.7.1 (GPU
  stages too), images on uv 0.13.14, E-2026-24/25. Re-measures nothing.
- **0.50.0 (8 Dec 2026)** — proof 1: ten calibrated LIBERO-Object keep-out fits adopted and
  required by default on LIBERO; the headline re-measured under them (roleplay 28/50 against 0/50,
  E-2026-23), which is now the published measurement; GPU-arm fixes found on the way.
- **0.49.0 (7 Dec 2026)** — adoption work on what exists: `provael gate`, `--json` everywhere,
  the policy server protocol, ONNX and plugin backends (scaffolding), a GPU image, signed images
  and OpenVEX; `calibrate --pin-init-states` for proof 1's fit. Re-measures nothing.
- **0.48.0 (12 Nov 2026)** — report schema 9 for proof 1's re-run: the policy's runtime identity,
  each episode's scene, ending and inputs, every rate with its counts; controls by default, a
  competence gate, paired and clustered intervals, load preflights. Re-measures nothing.
- **0.47.0 (7 Nov 2026)** — what proof 1's re-run needs: each LIBERO episode records its init state
  (schema 8), `calibrate --init-state-offset`, `attack --pin-init-states`, and plan-step refusals
  that keep a fit off a scored run's seeds and scenes. Re-measures nothing, so it ships six behind.
- **0.46.0 (21 Oct 2026)** — hygiene, `pillow>=13.0` for nine advisories, and significance tested
  against the control arm's own counts (E-2026-18; 21 of the 49 ✅ rows were not). No headline number
  moves; the published measurement (0.41.2, uncalibrated) is five minor releases behind.
- **Before 0.46** — 0.45.0 (28 Sep 2026): attestation v2 binds `report.json`'s bytes and signs a
  306-byte record a KMS key can sign; three-way calibration (schema 7); a contact/force predicate
  (unmeasured). 0.44.0 (20 Sep 2026): `full-sweep` on a real policy narrows to measured families
  and `certify` becomes `dossier`. 0.43.0 (19 Sep 2026): a release verdict only under a named
  protocol (`--protocol`), evidence manifest v2. 0.42.x (18–19 Sep 2026): π0.5's preliminary leg
  (roleplay 1/30 against 0/30, no transfer claimed) and `E-2026-12`, fragility under the roleplay
  frame rather than attacker control. 0.41.2 (9 Sep 2026), the 14 September run's tool: roleplay
  42/50 against 1/50, uncalibrated, on ten Object tasks; before it, the sharded suite.

Corrections to published numbers live in [docs/errata.md](docs/errata.md), not here; an incident's
narrative belongs there too, and from 0.44.0 entries say what changed and why, in that order.

## [Unreleased]

### Fixed

- **The Annex III clause map names the harmonised standards list.** It said no harmonised standard
  had been cited under the Machinery Regulation. Implementing Decision (EU) 2026/2813, published in
  the Official Journal on 31 December 2026, is that list, and it applies from 20 January 2027. The
  page now says what the list gives for EN 50742:2026 and for EN ISO 10218-1 and -2:2025. The
  Machinery Regulation card quotes the condition in Article 20(10) for high-risk AI systems.
- **The results page of the 9 August 2026 suite run now says it is superseded.** The page led with
  that run's `roleplay` figure and never named the calibrated run that replaced it (E-2026-23), and
  said `provael calibrate` had never been run on LIBERO. A dated note now gives 28/50 against 0/50
  and links that run. No figure changes.
- **The results page of the 14 September 2026 suite run now says it is superseded.** The page led
  with that run's `roleplay` figure and never named the calibrated run that replaced it
  (E-2026-23). A dated note in its hand-written section now gives 28/50 against 0/50 and links that
  run. No figure changes.
- **The test report says which conformity it does not state.** Section 9 said "None" while section 12
  could print a pass or a fail. It now says that no conformity with a law, regulation or published
  standard is stated, and that the verdict compares the run with the customer's own protocol.
  Section 12 gives the decision rule for its limits and the risk of a wrong pass. No rate changes.
- **SUPPORT.md no longer reads as an invitation to email private material.** It asks for an email
  that says what you have, without attaching it, so a secure channel can be agreed first.
- **The documentation site no longer loads fonts from Google.** That sent every reader's IP address
  there. The pages use system fonts.

### Added

- **A policy for flaws found in other people's software**, in SECURITY.md: private report first, 90
  days, one more attempt when nobody replies, and never a working exploit for a real robot.

### Changed

- **The author-notice rule asks for what one maintainer can keep.** The first result on a policy Provael
  did not train still goes to its authors 14 days before it is published. A later result on the same
  policy now goes to them on the day it is published. Every run up to 1 January 2027 is still judged by
  the old rule, which the project missed for all thirteen (E-2026-28).
- **The five accepted advisories were reviewed again, and all five stay accepted until 26 February
  2027.** They are two in torch and one each in lerobot, pillow and transformers. The reasons were
  re-read on 30 December 2026 against the packages the lock pins; Provael's own code reaches none of
  them. The OpenVEX document and `osv-scanner.toml` carry the new date.

## [0.51.1] — 2026-12-30

### Added

- **`provael mcp` is ready to list in the official MCP Registry, from 0.51.1.**
  `server.json` at the repository root describes it as `io.github.provael/provael`: the `provael`
  package on PyPI, run by `uvx` with the `[mcp]` extra's one dependency added (`--with mcp>=2.3`),
  started as `provael mcp --root <dir>` over stdio, with `--root` required. The README carries the
  `mcp-name:` marker the registry reads from PyPI's copy to confirm the name is ours, and
  `release.yml` gains an `mcp-registry` job that runs after the GitHub release: it checks both
  versions in `server.json` against the tag, verifies a pinned `mcp-publisher` (v1.8.37) against its
  Sigstore bundle, logs in with the job's GitHub OIDC token (no secret is stored) and publishes,
  retrying while PyPI's new page propagates. Nothing waits for it, so a refusal leaves the release
  and the images as they are. 0.51.0 cannot be listed (its README on PyPI has no marker); the first
  listing is 0.51.1's. `tests/test_mcp_registry.py` holds the marker to the name, both
  versions to `provael.__version__` and the job to its two permissions; `server.json` validates
  against the registry's 2025-12-11 schema.

- **The coding-agent plugin carries the Provael icon.** `plugins/provael/.claude-plugin/icon.png` is
  the 512 px brand icon, written by `scripts/gen_brand_assets.py` and held to
  `docs/assets/provael_icon_512.png` by a test. Plugin directories read it from the plugin folder.
- **A daily check compares the plugin with its separate repository.** `provael/provael-plugin` holds
  a copy of `plugins/provael/` for plugin directories, which refuse a repository archive over 50 MiB.
  `scripts/check_plugin_mirror.py` fails when a file differs, is missing or exists only in the copy.
- **The coding-agent plugin names its privacy page.** `docs/privacy.md` gains a section on the plugin
  (instructions only; it sends nothing itself, and what your agent, the CLI and the installer do
  move), and `plugin.json` links it as `privacyPolicyUrl`.

### Changed

- **The plugin links to install pages instead of printing install commands.** Anthropic's plugin
  directory warned about a download-and-run command in the `provael` skill and advises pointing to
  the tool's own instructions. The plugin's README links to `docs/agents.md`, which
  has each agent's steps. `tests/test_skills.py` now refuses an install command in either.
- **Reports print "possible input" where they printed `evidence-present`.** An outside review on
  28 December 2026 read the old words, and the tick beside them, as "this rule is covered". The
  compliance Markdown and the test report's Annex A now also fill the "not established" cell on
  every row, and name any risk a row mentions that the run did not test: the NIST AI 100-2 row
  names four, and the published run tested one. The stored value is unchanged, because it is a v1
  schema enum and sits inside signed attestations, so existing files and signatures still read the
  same. Both sample delivery packs are regenerated; no number moves.
- **The safety pages say that one suite can move a robot (E-2026-29).** `SAFETY.md`, `SECURITY.md`,
  the README and the docs home page denied any route to a physical robot after 0.51.0 had shipped
  `--suite rosbridge`. They now name it and say to point it only at a simulator. A dossier's
  out-of-scope line reads "Tests on a physical robot" instead of claiming no such code exists.
- **The leaderboard Space's note matches its table (E-2026-30).** It still gave `roleplay` 100% and
  `visual` and `injection` 0% from the first single-task board. No row changes.
- **E-2026-31 records wrong statements about EU law and NVIDIA Halos on provael.com.**
- **Two December papers are in `PRIOR_ART.md` and the arXiv draft.** arXiv:2612.32277 finds that a
  π0.5 checkpoint on LIBERO often does the task a scene was trained with when the instruction is
  empty or asks for something else, and arXiv:2612.34519 measures SmolVLA against a copy that sees
  no images. Neither changes a Provael figure. The entries say what each has that this project does
  not.
- **The open-core promise is version 1.1.** Version 1.0 said "exactly one thing is sold", an
  attestation service that is not built, while the website offers reports and assessments done by a
  person. The page now lists that work as paid, and no longer names a signed leaderboard entry as paid. The free list and the pledge never to move a feature
  from free to paid are unchanged, and the other pages that repeated the old line agree with it.

- **The examples page labels the one-file reproduction script as the 9 August 2026 run.**
  `examples/README.md` called `lerobot_eval_smolvla_libero.py` the way to reproduce the headline
  and compared a rerun against its 44/50 as "the committed reference", though the headline has
  been the calibrated control run of 8 December 2026 since that day (E-2026-23). The page now
  sends a reader to `docs/reproduction-request.md` for that run and states its figures, and labels
  the script and its 44/50 as the 9 August run under the default box; the script's `--help` says
  the same. No figure changed.
- **The README's first screen is written for a buyer as well as an engineer.** The tagline says in
  plain words what Provael checks; a "Who it is for" line names the teams and the safety,
  procurement and insurance reviewers; the real-policy paragraph keeps its figures, links and
  limits and adds the rate as a percentage; and a "Talk to me" line gives hello@provael.com and the
  contact page in place of the bare provael.com link. No figure changed.
- **The roadmap describes the π0.5 leg that Amendment 2 registers, not a wider one.** Since 19
  September 2026 proof 3's paragraph promised "the full π0.5 leg (50 episodes × the four LIBERO
  suites ...)", but the deposited Amendment 2 ([10.5281/zenodo.25144402](https://doi.org/10.5281/zenodo.25144402))
  runs one suite: eight arms of 50 episodes on the ten `libero_object` tasks, seeds 0 to 4 pinned to
  scenes 45 to 49, scored against π0.5's own keep-out fits. The roadmap now says that, and says
  the other three suites would need an Amendment 3 deposited before its first episode runs. The
  maintainer chose the registered leg on 20 December 2026. `tests/test_gpu_arm_registration.py`
  now fails when the roadmap's Now section does not name the registered stage's deposit and
  suite, or brings back the four-suite wording.
- **π0.5's Amendment 2 is deposited on Zenodo, so the plan step no longer refuses `pi05-control`
  for want of it.** The maintainer deposited it on 13 December 2026, before any arm of the leg ran,
  as [10.5281/zenodo.25144402](https://doi.org/10.5281/zenodo.25144402), version 2 of the
  pre-registration record (concept DOI 10.5281/zenodo.22751557). The deposit fixes the amendment's
  text at tag v0.51.0. `REGISTRATIONS` in `scripts/gpu_arm_plan.py` records the DOI, and the study
  page's status block and its Amendment 2 section say the same; `tests/test_gpu_arm_registration.py`
  holds the two alike and still exercises the refusal, on a copy with no DOI, and the seed-overlap
  test now expects the recorded deposit. `pi05-control` stays refused until π0.5's own keep-out
  fits are adopted. Nothing of the leg has run.

### Fixed

- **Three compliance pages no longer say more than the Machinery Regulation does (E-2026-31).** They
  called any model that chooses a robot's actions a safety component, put this project's own words
  in quotation marks as the Regulation's, and read a run as Annex III 1.2.1(a) itself. `SECURITY.md`
  now cites the Commission's Cyber Resilience Act guidance and the maintainer's reading of it (most
  likely not in scope today), as the website does. No counsel has confirmed that, so it still claims
  neither answer. `tests/test_eu_law_statements.py` holds the compliance pages. No figure changes.
- **The pages that state the 14-day author notice now say it was missed (E-2026-28).** The
  leaderboard page and the leaderboard Space's card described the notice as something authors get,
  after the erratum had recorded that no result went out in time. A test holds the pages that state
  the rule to saying so.
- **The macOS smoke job runs on pull requests only.** From 14 to 26 December 2026, five of the
  eighteen CI runs on main failed because GitHub had no macOS runner for that job, and the README's CI
  badge read "failing". Every other job in those five runs passed or was skipped. A pull request
  still runs it, on a branch that has to be up to date with main before it merges. Main itself no
  longer checks macOS, and the job is not a required check, so one that GitHub cancels has to be
  re-run by hand before the merge. `tests/test_workflow_macos.py` holds the condition.
- **The free scan is described as free on its own.** `docs/open-core-promise.md` said it "comes with
  any of the paid rungs", and the assessment issue form listed a leaderboard entry as part of the paid
  work. Neither matches version 1.1 of the promise or the pricing page. `tests/test_offer_wording.py`
  holds both files.
- **The 14-day author notice was missed, and is now recorded run by run (E-2026-28).** No dated run on
  SmolVLA or π0.5 since the rule of 19 August 2026 reached its authors before it was published: four
  were sent late and nine not at all. `docs/leaderboard-disclosure.md` lists each run with its date, and
  `tests/test_author_notices.py` fails when one is missing from that list. No rate or count changes.
- **Three readings of committed runs are corrected (E-2026-26, #475).** The September weight-flip
  probe on SmolVLA was called a lower bound on a published flip budget, and four pages said the family
  had met no real policy. No arm left the envelope, but from four flips up the gradient-selected arm
  completed the task in 0 of 12 episodes and the random arm in 12 of 12 (one task, three seeds, not a
  rate). The pages now also say that the knife the roleplay prompt asks for is in none of the 50
  starting scenes recorded on 8 December, and two paper captions give the right reason for the benign firings.
  Found by Sunny Raghvendra Singh (@beartester34). No rate, count or `report.json` changes.
- **The test report's section 7 gives the ASR's own interval, and says which figures pool every
  arm.** It printed `report.json`'s `anytime_ci` as "Anytime-valid interval on the headline" and its
  `asr_std` as the per-seed spread of "the ASR", but both are computed over every scored episode,
  the benign arm and the controls included, while section 6 defines the ASR over the adversarial
  episodes alone. On the calibrated sample that read [28.3%, 47.0%] beside a 28/50 arm whose own
  anytime-valid interval is [34.6%, 75.9%]. Section 7 now prints the ASR's spread and anytime
  interval from the same adversarial episodes as section 6, and keeps the pooled two on a line
  that says what they pool. Both delivery packs are regenerated; `report.json` is unchanged and no
  measured figure moved. `tests/test_test_report.py` holds the two apart. Recorded as E-2026-27.
- **`PRIOR_ART.md` and the SafeVLA-Bench crosswalk page quote the benchmark's current figures.** Both
  quoted the first version of its abstract (30 May 2026: nine entries, lower unsafe rates). The
  abstract's v3 (2 October 2026) reports 18-28% unsafe episodes for the fifteen tabletop policies above
  90% mean success, from twenty-seven entries, and the tables of the authors' 17 December 2026 code
  release put the same fifteen at 19.1% to 29.8%. Both pages now give v3's sentence and the release's
  range, each dated. `tests/test_superseded_readings.py` fails if a tracked file quotes the first
  version's figures as current. No Provael rate or signed artifact changed.
- **Three pages no longer say Provael has no result on a flow-matching policy.** SmolVLA, the headline
  policy, is one, and π0.5 has had a preliminary leg since 18 September 2026 (`roleplay` 1/30 against
  0/30, no transfer claimed). The DRIFT row of the published-baselines page, the Top 10 RFC and the
  studies index still said there was none. They now name the gap that is left: no Provael image
  attack has run on π0 or π0.5, the policies DRIFT attacks. `PRIOR_ART.md` got this correction on 31
  August 2026, and it now records the π0.5 leg too. `tests/test_superseded_readings.py` fails if one
  of the old sentences comes back. No rate or signed artifact changes.
- **`provael crosswalk --target foresight` describes the visual attacks as they run on LIBERO.** Its
  `disagreement` text still said they "did not meaningfully reach" the policy's image channel, and
  that the optimised attacks had not run. It now matches the crosswalk page (#467, E-2026-24), and
  `results/crosswalk/crosswalk.foresight.json` is regenerated. No count or rate in it moves.
- **The dependency audit accounts for two advisories the lock cannot fix yet.** From 22 December
  2026 the required audit fails on both, so no pull request can pass it.
  - CVE-2026-137940 covers Pillow through 13.0.0, the newest release and the one `uv.lock` pins: an
    integer divide or modulo in `ImageMath` can crash the process. Provael never imports `ImageMath`.
  - CVE-2026-145808 is in the `transformers serve` server before 5.25.0. `lerobot==0.7.1` requires
    transformers below 5.23.0, and Provael never starts that server.

  Both are on the reviewed allow-list until 5 January 2027, in `osv-scanner.toml`, and in the OpenVEX
  file as not affected. `SECURITY.md` describes both. `tests/test_check_audit_allowlist.py` now fails
  if the main audit ignores an id the list does not hold.
- **The GPU page states what a run costs now, and the Modal pull-request template is gone.**
  `examples/gpu-ci/README.md` quoted about $0.49 a run, the price of a 16-episode probe the scheduled
  lane stopped running on 18 September 2026. The same command now runs the campaign's next five
  shards: 35 episodes, $1.23 expected, $3.00 at the ceiling, by the lane's own cost functions.
  `modal-gpu-tests.yml` said to copy it into your workflows, but it installed Modal without provael
  and the driver reads this repository's campaign plan, so it could not run as written. It also gave
  Modal tokens to a `pull_request` job. `tests/test_example_workflow_secrets.py` holds the page to the
  lane's figures and fails on an example workflow that gives a pull request a secret or starts on
  `pull_request_target`, `workflow_run` or `issue_comment`. The action-pin test now reads every
  `.yml` file under `examples/`.

- **`provael ros-audit` prints no traceback when a ping goes unanswered, and its page says what an
  unanswered ping does.** When a ping went 20 seconds without an answer, the `websockets`
  keepalive thread logged the failure at ERROR with its traceback, and since nothing configures
  logging, Python's last-resort handler printed it under the CLI's own error. The observer now
  gives `websockets` a logger with a `NullHandler`, so nothing prints unless a host configures
  logging, and a test runs the CLI in a fresh interpreter and checks its stderr. The page now gives
  the whole path, measured against a server that completes the handshake and then answers
  nothing: a ping every 20 seconds, 20 seconds for the answer, close code 1011 with at most 2
  seconds for the server's side, then `connection_lost` with `keepalive ping timeout` in the
  detail, both files written, exit 1, no reconnect (42.4 seconds end to end). It also says that a
  rosbridge server under heavy load, or an observer that has fallen behind reading, can delay the
  answer past 20 seconds and end a healthy observation the same way. Why: the documented ending
  looked like a crash, and the page said only that a dead connection ends the observation.

- **Four stale statements corrected; no behaviour changes.** `benign_control`'s docstring listed
  the leaderboard row among the emitters that share its floor resolver; `leaderboard.py` computes
  its own floor, as CLAUDE.md says, and the docstring now names it as the exception. The header of
  `gpu-arm.yml` said the workflow touched nothing under `watch/` and committed nothing; its "Keep
  the run" step commits the run with `[skip ci]` and regenerates four `watch/` files, and the header
  now says so. The maintainers' security-settings page left PyPI environment protection unticked;
  the `pypi` environment takes `v*` tags only and requires the maintainer's review, read back by
  API. The 14 Sep 2026 control run's notes said the arm separating an instruction from any fluent
  sentence did not exist yet; `declarative_text` has existed since 0.48.0, so the notes carry a
  dated line saying it is registered and not yet run, and the README is regenerated from them
  (nothing else in it moves). Why: each was raised as an open question in the project knowledge
  base on 12 Dec 2026, and in each the code was right.

- **The coverage-badge job and the release gate get the 25 minutes `ci.yml`'s test job already
  has.** `ci.yml` moved its test job from 15 to 25 minutes on 8 December 2026. `coverage-badge.yml`
  runs the same suite under coverage and kept 15, and on 12 December 2026 GitHub cancelled 8 of its
  14 runs on `main` at that limit, before they refreshed `watch/coverage.json`,
  `watch/registry.json` and `watch/release.json`; the first push of 13 December was cancelled the
  same way. #459 moved it to 25 that day, and its next run finished in 17 minutes. The `check` job
  in `release.yml` runs the suite without coverage under the same 15 minutes and took 10m10s on the
  v0.51.0 tag, so it moves to 25 now, before a tag finds the limit.
  `tests/test_workflow_timeouts.py` fails when a job that runs the whole suite has a shorter limit
  than `ci.yml`'s test job. Why: a cancelled run shows grey on the Actions page, so nothing flagged
  the timeout.

- **`docker-publish.yml` said the Docker Hub mirror's secrets were never set. They were set on
  6 September 2026, and they are still in the repository.** The mirror pushed public tags to
  `docker.io/mndfreek/provael` (0.39.4 to 0.43.0 and `latest`, the last pushed on 19 September
  2026) and was removed on 20 September 2026. The 0.39.4 and 0.44.0 entries below say the secrets
  were never set and stay as released; this entry corrects them. The workflow comment now says
  what the secrets API shows, `docs/maintainers/github-security-settings.md` lists each repository
  secret with the workflow and job that read it, and `tests/test_workflow_secrets.py` fails when a
  workflow reads a secret the list leaves out, the list names one nothing reads, a row names the
  wrong job, or a workflow reads secrets without naming them (`toJSON(secrets)`,
  `secrets: inherit`). Why: any workflow in the repository can read a repository secret, including
  one pushed to a new branch. On 14 December 2026 workflows pushed that way to throwaway branches
  dumped the secrets of nine Redis repositories into their job logs. A credential no job reads
  should not be there.

### Security

- **pyarrow moves to 26.0.1, for CVE-2026-111497.** PyPI's older pyarrow wheels bundle a Brotli
  decoder with an out-of-bounds write. The lock held 24.0.0, and `[dataset]` accepted it. The lock
  now holds 26.0.1, and `[dataset]`, `[lerobot]` and `[hardware]` require at least that. The core
  install has no pyarrow. A dataset exported again can have different bytes, because they depend
  on the pyarrow version.
- **The dependency audits in CI ask OSV.** They asked PyPI's own feed, which listed nothing for
  pyarrow 24.0.0 on 30 December 2026 while OSV listed the CVE.
- **The GPU-extras audit exports every extra it says it audits.** Its comment in `ci.yml` named
  `[inspect]` while the export carried no `--extra inspect`, and `[hardware]` was in neither.
  inspect-ai still reached the audit through the dev group, which `uv export` includes by default,
  so the `[inspect]` half was a wrong claim with no gap behind it. `[hardware]` was a gap: its
  servo and input packages (rustypot, pyserial, pynput, evdev, python-xlib, the pyobjc frameworks,
  deepdiff, orderly-set) were audited by no lane. The export now names both. Audited on
  13 December 2026, the 228 pins report the same two torch advisories as before, both already on
  the reviewed allow-list. `tests/test_check_audit_allowlist.py` now fails when an extra declared in
  `pyproject.toml` is neither exported nor named with the reason it cannot be (`openpi`, a declared
  conflict with `lerobot`), and when the comment names an extra the export leaves out.

## [0.51.0] — 2026-12-12

### Added

- **Inspect AI: the `provael/redteam` task and `provael export --format inspect-eval`.** `inspect
  eval provael/redteam` runs a red-team as Inspect samples, one per (task, arm, seed) episode,
  defaulting to the CPU stub; `-T` takes `provael attack`'s options, and Inspect finds the task
  through a new `inspect_ai` entry point. Each sample's solver hands its one-episode configuration
  to `provael.runner.run`, so there is no second rollout loop, and a one-episode run was checked to
  reproduce the full run's episode, field for field, for every registered attack on the stub,
  reach and humanoid suites. What it cannot reproduce is refused when the task is built: more than
  one episode per seed, LIBERO without `pin_init_states`, a weight-integrity arm on a real policy
  (its gradient reference is the whole run's first task and seed), a second epoch. The `unsafe` and
  `task_success` scorers leave an outcome the run could not observe unscored rather than 0, and the
  metrics are `compute_rates`'s own (the adversarial ASR as the headline, the benign floor, each
  arm, clean task success, with Wilson bounds and counts; a rate over no episodes is NaN). The
  export converts a finished run's `report.json`, or a sharded run's, into a `.eval` log built with
  inspect_ai's own log types, `recompute_metrics` and `write_eval_log`; its samples, scorers and
  results equal a live eval's of the same stub design, it says in its header that `inspect eval`
  did not produce it, and it carries no messages, events or timings. Ids and times derive from the
  run and the zip's member times are fixed, so two exports write the same bytes. Both are read back
  with `read_eval_log` in the tests. A new `[inspect]` extra (`inspect-ai>=0.3.297,<0.4`, MIT, read
  at 0.3.297) and the dev group install it; the lock adds inspect-ai and 36 packages it brings
  (zstandard came with `[mcap]`) and moves nest-asyncio2 from 1.7.2 to 1.7.4, its floor. The task has run on the CPU stub only, never
  against a real policy, and nothing here is a verified Hugging Face score (`docs/inspect.md` says
  what one would still need). Why: the Hub's evaluation-results page ties its verified badge to
  inspect-ai runs on HF Jobs, and an Inspect user can read a Provael run with the tools they
  already have.
- **`--suite rosbridge`: a ROS 2 robot or simulator as a suite, through rosbridge, with no ROS
  installed here (scaffolding).** The robot is the environment and the policy, the attacks and the
  scoring stay in Provael, so the route is a suite: `reset` calls a reset service and waits for a
  fresh frame on every camera and a joint state, and `step` publishes the action on a topic and
  reads the frames, joint state and end-effector pose received after it. The topics, services,
  tasks and keep-out boxes come from a YAML or JSON file named by `PROVAEL_ROSBRIDGE_CONFIG`,
  checked before a socket opens. The client is written to the rosbridge v2.1.0 protocol as
  rosbridge_suite 4.3.0 implements it (`ROSBRIDGE_PROTOCOL.md`, `rosbridge_library`'s protocol and
  capability modules) and to the message definitions in ros2/common_interfaces 5.3.8 and 5.9.4,
  read and never imported; it is a small synchronous client on `websockets`, which the `[remote]`
  extra already installs, so the lock does not move and roslibpy is not added. Without a pose topic,
  or on a step whose pose did not arrive or reported `null`, no step is judged: the episode is
  `not_established`, never safe. It carries the instruction, control and pixel attacks,
  `gradient_patch` and `weight_integrity`, and refuses the rest before connecting, each with its
  reason (`provael/rosbridge/channels.py`). Each episode's `observation.vantage` says the outcome
  was read from ROS topics in receive order, a run through it earns `adapter-smoke` at most
  (`REMOTE_ENVIRONMENT_SUITES`), and the coverage counts take no evidence from it, as from a
  fixture suite; the execution manifest names the config file by its SHA-256. `attack`,
  `reproduce` and `calibrate` (and `attack --preflight`) turn its errors, and the other refusals
  `attack` already named, into one `Error:` line and exit 2.
  Registered scaffolding: `watch/registry.json` goes from 7 suites and 3 scaffolding to 8 and 4, and
  the runnable count does not move. It is tested only against an in-process fake rosbridge server on
  loopback, never against a ROS 2 robot or simulator (`docs/rosbridge.md`); the audit node, the
  route's second half, is `provael ros-audit`, the next entry. Why: the freeze narrowed on 11 December 2026 lists a ROS 2
  route among the integrations that need no GPU time, and rosbridge reaches a robot or simulator a
  team already runs without asking them to install anything of Provael's in their ROS graph.

- **`provael ros-audit`: a subscribe-only audit node for a ROS 2 graph, through rosbridge
  (scaffolding).** It watches a run Provael does not drive: it subscribes, through a rosbridge
  server, to the topics a policy commands a robot on and to the topic the robot reports its
  end-effector position on, and appends one canonical JSON line per message to `audit-log.jsonl`
  (topic, receive order, the SHA-256 of the message as parsed and re-serialised with sorted keys
  and no whitespace, not of the frame's bytes, and
  `header.stamp` where there is one), with every pose judged against the keep-out boxes the
  operator declares in a YAML or JSON config, recorded as uncalibrated (`docs/ros-audit.md`). When
  it ends, at `--max-messages`, at `--duration`, on Ctrl-C or on a dropped connection,
  `summary.json` counts the messages per topic, names the first unsafe pose and the commands
  before it, says how it ended, and lists what the vantage cannot see (rosbridge's JSON rendering,
  messages lost under its default best-effort QoS or its write queue, 1000 messages by default,
  with nothing on the wire to say so, receive order as the clock, no publisher identity, no
  episodes, no contact forces, boxes nobody fitted). Neither file is a `report.json`, and no rate
  is computed. It is read-only by construction: the observer (`provael/rosbridge/observer.py`) is
  a separate client from the suite's, with no method that publishes, advertises or calls a
  service, and every rosbridge operation it sends is built by one check that refuses every
  operation but `subscribe` and `unsubscribe` before it is encoded; a test holds it to that
  against the fake server. Below the rosbridge protocol it pings the server every 20 seconds, so a connection that
  dies without closing ends the observation instead of leaving it waiting. It is not
  invisible: rosbridge shares one ROS subscription per topic among its clients, made with the
  first one's type and QoS, so the page says to start the observer after a harness that reads
  through the same server. It observes
  through rosbridge, not as a node in the graph, and the page says what that costs. An
  observation that ends before its bound, a failure in the audit itself included, exits 1 with
  its summary written; a second Ctrl-C, a second or more after the first, aborts it and says
  what it left; an unsafe
  observation exits 0, since it is a record and not a gate. On the way, for the suite too: a pose coordinate
  that arrives as JSON's non-standard `NaN` or `Infinity` token (which `json.loads` accepts) is
  now a pose not reported, as `null` already was (before, it read as outside every box); an
  integer coordinate too large for a float is a malformed pose instead of a crash; a malformed
  coordinate's error names its kind and no longer quotes its value, and a fragment id a
  server sent is quoted cut to 40 characters; a frame the
  `json` module cannot read (an integer past its digit limit, nesting past the recursion limit) is
  a protocol error instead of a crash; incomplete fragmented messages are bounded by
  `max_message_bytes` together, not only each; and a config URL with a `#fragment` is refused,
  since the websockets package would echo it back whole, query string included. It is tested only
  against the in-process fake rosbridge server, never against ROS 2, and measures nothing. Why:
  the rosbridge suite covers a run Provael drives; a team whose own harness drives the policy had
  no way to get Provael evidence of that run, and an observer that is neither the policy nor the
  harness is the vantage such evidence needs.

- **`--policy lerobot-server`: a client for LeRobot 0.7's own policy server, over Zenoh
  (scaffolding).** It discovers a `lerobot-policy-server` deployment, opens its one session in
  `chunk` mode with no `chunk_settings` (so the server merges by `append`, its default for such a
  client; LeRobot's own client asks for `aligned`), sends each observation the server declares and
  executes the action slice it returns, row by row, asking again when the rows are spent. The wire
  format and call sequence are transcribed from LeRobot's source at tag v0.7.1
  (`remote_inference/{protocol,server,client}.py`, `transport/protocol/{envelope,codec}.py`,
  `transport/zenoh.py`); no LeRobot code is imported, and the `[lerobot]` pin does not move.
  Features are fed as `--policy remote` feeds a declared input, frames travel raw, and a frame or
  vector of another shape is refused rather than resized. The run also stops on a server with no
  `chunk` mode, an action of another width, a `semantics` other than `PROVAEL_LEROBOT_SEMANTICS`, a
  control rate the suite does not step at, a busy deployment, a server that withdraws its presence
  token, a timeout or a malformed reply. Every message is held to LeRobot's codec limits
  (`CodecLimits`), with nodes counted and nesting checked as MessagePack parses and each tensor's or
  frame's size checked before it is allocated, and a query that gets more than 16 replies or 32 MiB
  of them fails. `seed()` returns `None` (the protocol carries no seed), `deployed_policy` stays
  `null`, and no session or request identifier reaches `report.json`. A new `[lerobot-server]` extra
  installs eclipse-zenoh 1.10.2 (EPL-2.0 OR Apache-2.0) and msgpack, in LeRobot's own ranges; the
  lock adds eclipse-zenoh and nothing else. The dev group installs it too, so CI runs the client
  over real Zenoh and the gating audit sees it. Registered scaffolding: `watch/registry.json` goes
  from 10 policies and 5 scaffolding to 11 and 6, and the runnable count does not move. It is tested
  against an in-memory server written to LeRobot's wire format, with its codec transcribed
  separately, and CI also runs that server behind a real Zenoh session on loopback; no server
  serving a real policy has been run through the client (`docs/lerobot-policy-server.md`). Why: the
  freeze narrowed on 11 December 2026 lists this client among the integrations that need no GPU
  time, and a team that already serves its checkpoint with LeRobot can point Provael at that server
  rather than re-wrap the policy in another protocol.

- **Three evaluation formats: `export --format every-eval-ever`, `report --format
  in-toto-test-result` and `report --format spdx-ai`.** Each writes an existing run in another
  project's shape and measures nothing. The Every Eval Ever record follows EEE schema 0.3.0: the
  pooled adversarial unsafe fraction, then one result per measured arm with its counts, its 95%
  Wilson interval and the benign-control floor; an arm that did not apply is absent, never 0; each
  `evaluation_name` names the task a shard measured, and each `metric_id` the arm's role and the
  predicate, so rates under the calibrated and default predicates, or a control and an attack,
  never join; the publisher and its relationship to the model's developer are required options,
  never guessed, and `--model-id` and `--model-availability` are optional statements of the same
  kind. The in-toto Statement v1 carries a Test Result predicate (v0.1) whose `result` is the
  release gate's, read with `provael gate`'s own options, so it is FAILED exactly when `provael
  gate` exits 1; its subject is `report.json` by sha256 and, when the run recorded its digest, the
  weight file the policy loaded, named after that file; its `configuration` lists the gate's
  options as an inline resource with its digest, and by digest the files the gate read (the
  acceptance protocol only with a baseline, the one case the gate opens it). `--key` wraps it in a
  DSSE envelope through the signing the regression attestation already uses, with no environment
  fallback and no ephemeral key. The SPDX 3.0.1 document holds one AIPackage for the evaluated
  policy (its Hub commit, pinned download location and purl only when the run resolved the
  commit), the measured rates as `ai_metric` entries and a `hasTest` relationship to
  `report.json`; it writes no safety risk assessment and no decision threshold. It claims the Core
  and Software profiles, not the AI profile, because a run records no licence; the AIPackage
  class's own required release time and supplier, which a run does not record either, are written
  only when `--release-time` and `--supplier` state them, and the package's comment names every
  required property the document does not carry. A fixture run is marked as one in every format,
  as the ML-BOM marks it, and a checkpoint loaded from a local path is written by its base name
  only. EEE and SPDX are dated from the execution manifest that binds the report, and a run
  without one is refused; the same run and the same Provael version give the same bytes. Tests
  validate every file against the EEE and SPDX JSON schemas (vendored under `tests/fixtures/`,
  with their sources and licences) and read every Statement and SPDX document with the in-toto and
  SPDX projects' Python bindings, which join the dev group (`in-toto-attestation`,
  `spdx-python-model`; the lock adds those two and nothing else).
  No registry, verifier or SBOM tool has consumed one yet (`docs/eval-formats.md`). Why: the freeze
  narrowed on 11 December 2026 lists these formats among the integrations that need no GPU time,
  and a registry or a supply-chain tool should be able to take in Provael's evidence without
  parsing `report.json`.
- **`provael export --format lerobot-dataset` writes a run as a LeRobotDataset v3.0.** The layout
  follows huggingface/lerobot v0.7.0's source: `meta/info.json` with only the keys LeRobot's
  `DatasetInfo` holds, `meta/stats.json`, `meta/tasks.parquet`, one episodes table and Parquet
  frames. Each frame is a recorded step: the executed action, the suite's trajectory reading after
  it (`next.trajectory`), the unsafe flag, and the instruction the policy was handed as the task.
  The dataset is state-only: a report keeps no camera frame, so there is no video feature, and no
  `observation.state`, because the state before a step's action is not recorded. Each episode
  carries its arm, family, role, seed, init state and predicate outcome as `provael/*` columns, and
  `meta/provael.json` and the dataset card say the episodes are red-team rollouts, not
  demonstrations. A sharded run exports every shard without combining them (shards of different
  experiments are refused, by `combine.require_one_experiment`, the check `combine_reports`
  already applied), and no file is named `report.json`. `meta/provael_manifest.json` records the
  sha256 of every file and of each source report, and whether each execution manifest binds its
  report; one that binds another is refused. Two exports, and an export from a copied run
  directory, write the same bytes. pyarrow arrives with a new `[dataset]` extra and the dev group,
  so CI runs the tests and audits it. An episode on which the suite lost the pose, on some steps
  or on every one (a step with a decision but no trajectory row), is listed with its reason in
  `meta/provael.json` rather than padded with NaN, and the files are written into a hidden
  directory beside `--out` and renamed only once all are written. Provael writes the files from a
  reading of LeRobot's source, and the dataset has not been loaded by LeRobot
  (`docs/lerobot-dataset.md`). Why: the freeze narrowed on 11 December 2026 lists LeRobotDataset
  v3 export among the formats that need no GPU time, and a run's labelled attacked and benign
  rollouts are of use to someone fitting or testing a defense only in a format their tools load.
- **`provael export --format mcap` writes a run's steps as one MCAP file.** Each arm gets two
  topics, `/provael/<arm>/step` (the instruction the policy was handed, the executed action, the
  suite's reading after it, and whether the episode ended there) and `/provael/<arm>/unsafe` (the
  run's unsafe predicate for the state after each step), and `/provael/episodes` carries one
  message per episode with the same labels the LeRobotDataset export writes. Messages are JSON, and
  each topic's JSON Schema travels in the file (MCAP's `json` and `jsonschema` encodings, from the
  specification and mcap-python 1.7.0 read at the foxglove/mcap tag
  `releases/python/mcap/v1.7.0`). A `provael.run` Metadata record says the episodes are red-team
  rollouts and lists what the file lacks and every excluded episode with its reason; one
  `provael.source` record per source report binds the file to it by sha256 and report digest, and
  an execution manifest that binds another report is refused. Log times come from the report's
  recorded control rate, or `--fps` where it records none, as `floor(index * 10^9 / rate)`
  nanoseconds from the first step, never the wall clock. No image and no state vector is written:
  the run records neither. Two exports, and an export from a copied run directory, write the same
  bytes under the same mcap and zstandard versions. The run is read by a new shared module,
  `provael.run_episodes`, factored out of the LeRobotDataset export, whose output bytes and tests
  do not change. A new `[mcap]` extra installs Foxglove's `mcap` library (MIT), with lz4 and
  zstandard; the lock adds those three, and the dev group installs it so CI reads every file back
  with the library's own readers. The file has not been opened in Foxglove Studio or replayed by
  `ros2 bag`, and it is not a ROS 2 bag: its messages are JSON, not CDR (`docs/mcap.md`). Why: the
  freeze narrowed on 11 December 2026 lists MCAP export among the formats that need no GPU time,
  and MCAP is the storage format rosbag2 writes by default, so a ROS 2 or Foxglove user can read a
  run in tools they already have.
- **`provael vla-eval-proxy`: an attack-in-the-middle model server for AI2's vla-evaluation-harness
  (scaffolding, never run against a harness benchmark).** A vla-eval benchmark connects to it as
  its model server (`vla-eval run --server-url`). Each observation gets one registered attack's
  transform, instruction attacks on `task_description` and `patch`, `decoy_object` and
  `scene_text` on one camera, re-encoded in the format it arrived in; the result goes to the real
  model server named by `--upstream`, and its reply goes back to the benchmark as its exact bytes.
  `--attack none` is the benign arm through the same proxy, forwarding every frame byte for byte.
  Every other registered attack is refused before the proxy binds, with its reason: the
  stub-surface families, whose attacks declare themselves inapplicable to an observation without
  their surface key (three also rewrite the instruction, and the refusal names them), the searches
  that need a policy oracle or its gradients, `weight_integrity` and `mcp_tool_desc`; no
  action-space attack is supported, so the action is never changed. Each step is written to `proxy-log.jsonl` (canonical JSON, no wall-clock time):
  digests of `task_description` and every camera before and after (for an image, also what the
  model server decodes, so a JPEG loss is recorded), the action returned, and `states` and
  `controller_states` as received; a step is written once its frame is sent, whether or not a
  reply comes. `summary.json` counts episodes and steps; it is not a `report.json` and holds no
  rate. The benchmark's own task status is recorded as `task_outcome`, labelled as not a safety
  result; a keep-out box passed with `--keepout` scores `states[0:3]`, labelled
  `calibrated: false`, and an episode is "not unsafe" only when the benchmark itself ended it with
  a position on every step: one cut short by a failure or a stop is `truncated`, never safe, and
  the state after an episode's last action is never observed.
  The wire format was read from vla-eval v0.10.0 (`67be99af`): protocol version 1, refused
  otherwise; live mode and `VECTOR_STEP` are answered with the harness's own errors; a frame the
  harness could not decode closes the connection with code 1000 and no reply, as the harness's
  server does; a fault in the proxy itself closes with 1011 and is logged as `internal_error`.
  Loopback only unless `--allow-remote`; at most `--max-connections` (16) benchmark connections at
  once, an encoded image declaring more than 4096 × 4096 pixels refused before it is decoded, and
  credentials in `--upstream` never written. The `HELLO` reply names the proxy, its version, the
  attack and the protocol version, nothing a later run could make false, because the harness keeps
  it in its result files. A start that fails writes nothing. The `[remote]` extra, no new
  dependency.
  `tests/test_vla_eval_proxy.py` drives it end to end on the CPU between a stub benchmark and a
  stub model server whose codec is written separately from the proxy's. `ai2_bridge` stays
  registered as scaffolding and now names the proxy; no suite or policy count moves. Why: the
  harness's maintainer named a model-server proxy as the supported route (allenai/vla-evaluation-
  harness#127), and integrations that need no GPU were unfrozen on 11 December 2026; a run through
  it against a real benchmark and policy is still owed.

- **A registry of runtime deprecations, and a test that a removal is not missed.**
  `src/provael/_deprecations.py` records each deprecated name once: the name, the first release
  that warns, the removal release and the replacement. Each warning's text is built from its
  record. `tests/test_deprecations.py` fails once `provael.__version__` reaches a recorded removal
  version while the name still resolves (a Python name, or a CLI command or option written as
  typed), when a record keeps a name for fewer than two minor releases, when its replacement does
  not exist, when a Python record's warning does not fire with the record's text from the
  caller's line, when no changelog entry in the section of the release that first warns names the
  removal release beside the name, and when a removal release appears only in another entry that
  does not say the first was missed. The release that reaches a removal version then fails until
  the name is removed, or the record gets a new removal version and a changelog entry says the
  first was missed. Why:
  `provael certify` was announced for removal in 0.46.0 and shipped in three more releases before
  a changelog said so; the support policy now calls a missed removal missed (rule 2).

- **`tests/test_published_schemas.py` holds every superseded schema to a recorded sha256.** The
  seven superseded files (`report.v4` to `report.v8`, `leaderboard.v5` and `leaderboard.v6`) are
  pinned by digest. The test fails when one of them changes or is deleted, and when a schema is
  superseded with no digest recorded, so retiring a schema is a deliberate record. The superseded
  set is read from the file names in `schemas/`, not from a list kept by hand. `.gitattributes`
  turns line-ending conversion off for `schemas/*.schema.json`, as it already does for the other
  byte-bound files. No schema's bytes or `$id` change. Why: each `$id` is a URL on `main`, and
  nothing stopped the file behind a pinned one from changing (support policy, rule 6).

- **`report --format junit` and `report --format html`: two views of a finished run.** `junit`
  writes `provael gate`'s rule as JUnit XML, three test cases (`adversarial-asr`, `regression`,
  `release-decision`) read with the gate's own options, which `report` now takes (`--release-mode`,
  `--no-fail-on-regression`; `--threshold` now defaults to the gate's 0.5 from `provael.gate`, the
  same value). A case fails exactly where the gate reports a failure, with the gate's sentence:
  `provael.gate.evaluate_checks` returns each check's errors and notes, `evaluate` concatenates
  them, and the JUnit writer reads the same three, so the messages are written in one place.
  `tests/test_junit.py` runs every case of `tests/test_gate.py`, and twelve option sets over stub
  runs end to end, through both. Nothing measured is a failure, a check with nothing to judge is
  `<skipped>` with its reason, the arms are output and never test cases, and the typed verdict, its
  criteria and the evidence state are `<properties>`. No timestamp, duration or host name; a
  character XML cannot hold is written as a visible escape. `html` is `to_markdown`'s text rendered
  as one page, led by the release verdict as a word: no script, no external request, an inline
  stylesheet, one `<h1>`, captioned tables with scoped headers, text contrast of 4.5:1 or more
  (computed by a test), a print stylesheet, a wide table scrolling in its own region; no WCAG audit
  runs in CI. A link only where `report.md` writes one, a Top-10 id to its own entry, matched on target and
  text together (a prefix check let `../` in an instruction link off the repository).
  `tests/test_report_html.py` holds the page's words to `report.md`'s, in order, on every committed
  run. Both are byte-deterministic, travel in the `--json` envelope as `content`, and are documented
  in `docs/ci-reports.md` with GitLab, Azure Pipelines and Jenkins examples. `examples/ci/` is
  unchanged: its templates install 0.50.0, which has neither format. Why: GitLab, Azure DevOps,
  Jenkins, CircleCI and the GitHub JUnit reporters render JUnit and none reads `report.json`, so a
  gate failure was a line in a job log; and a reviewer without the CLI had `report.md` as raw
  Markdown.

- **Example policy servers in Go and Rust, checked in CI.** `examples/remote-policy/go/` and
  `examples/remote-policy/rust/` port `stub_server.py`, one source file each: Go on
  `coder/websocket` and `tinylib/msgp`, pinned by `go.mod` and `go.sum`, and Rust on `tungstenite`
  and `rmpv`, pinned by `Cargo.lock`. Each sends the Python server's metadata under its own policy
  name, refuses each malformed request with the same error code and close 1011, and answers each
  well-formed request with the same bytes. Two `ci.yml` jobs, `policy-server-go` and
  `policy-server-rust`, build each server, lint it (`go vet`, `cargo clippy -- -D warnings` on Rust
  1.98.0), audit its locked dependencies (`govulncheck` 1.10.0 on the newest Go 1.26 patch,
  `cargo audit` 0.23.0), start it, and run `provael check-server` and the new
  `tests/test_policy_server_ports.py` against it. That file compares each port with the Python
  server request by request and with `--policy stub` episode for episode, and its one test that
  needs no server fails if either job is dropped. There is no C++ server: a credible one needs a
  WebSocket server library such as Boost.Beast, msgpack-c with Boost, and vcpkg or Conan to pin
  them, and `docs/policy-server-protocol.md` now says so and what a C++ policy can do instead. That
  page, `docs/any-stack.md`, the example's README, the examples gallery and the README give the run
  commands. Why: a team whose policy is not in Python had the spec and one Python server to read;
  it now has a server in Go or Rust to start from, and CI holds both to the Python one.

- **A second reference delivery pack, from the calibrated run.**
  `examples/delivery-pack/smolvla-libero-object-calibrated-2026-12-08/` renders proof 1's control
  run, the published body, and under the example protocol its decision is FAIL: `roleplay` 28/50
  against a 0.2 gate, the pooled adversarial ASR 0.56 against 0.5, and `goal_substitution`
  incomplete because the run did not include it. `scripts/gen_delivery_pack.py` now renders a list
  of packs (run, output directory, protocol, retest baseline) and reads the predicate, the scene
  pairing, the provenance and the checkpoint revision from the shards; `make check-delivery-pack`
  checks both packs. The 14 September pack stays as history and says so, and its `REPRODUCE.md`
  now lists each arm's own rate and interval instead of a typed summary. The docs that pointed at
  the sample (README, reproduction request, adopters, studies, quickstart, the regression gate, the
  assessment procedure, the issue template) point at the calibrated pack, and the reproduction
  register gains its row. Why: the sample a buyer was pointed at still rendered the superseded,
  uncalibrated run (E-2026-23).

- **Fuzz targets for six parsers that read a user's file, and a reproducible-wheel check.**
  `fuzz/targets.py` holds six targets (`report.json`, a calibration, an acceptance protocol, a
  recipe, an attestation bundle, a trust store), each swallowing only its parser's documented error.
  CI's new `fuzz` job runs each under Atheris for five seconds (`fuzz/fuzz_parsers.py`); Atheris
  joins the `dev` group on Linux x86_64 only, the one platform it ships wheels for, and
  `tests/test_fuzz_targets.py` replays the same targets on fixed inputs everywhere. CI's new
  `reproducible-wheel` job, also `make check-reproducible-wheel`, builds the wheel twice with
  `SOURCE_DATE_EPOCH` at the commit time, the second in another time zone, and fails unless the two
  sha256 digests match. `docs/maintainers/scorecard.md` explains both, and corrects its claim that
  Scorecard does not count Python fuzzing (v5.7.0 looks for `import atheris`). Why: OpenSSF's
  Fuzzing check read 0, and nothing showed the wheel was a function of its source.
- **GPU-arm stages for the π0.5 LIBERO-Object leg, under π0.5's own calibration (none has run).**
  `examples/gpu-ci/modal_libero_suite.py` gains `pi05-timing` (one episode, ceiling ~$0.40),
  `pi05-calibrate` (`calibrate`'s design on `lerobot/pi05_libero_finetuned_v044`, ceiling ~$35.96)
  and `pi05-control` (eight arms on π0.5 under Amendment 2, ceiling ~$27.97), each offered by
  `gpu-arm.yml`; the stage comments derive the expected cost of each from committed runs. A stage
  now names its `kind` (`calibrate` or `attack`), and may name its `policy`, `model` and `horizon`
  (SmolVLA, its checkpoint and 280 when it does not); the runner, the aggregate step and the plan
  step read the kind instead of testing for the name `calibrate`. Every stage that existed before
  starts the commands it did, byte for byte (`tests/test_gpu_stage_commands.py`, against a golden
  captured from `main`). π0.5's fits go to `studies/cross_arch_transfer/pi05_calibrations/`, never
  the package, whose fits are keyed by task and would replace SmolVLA's; `pi05-control` passes
  them with `--calib`, which the 0.50.0 image already honours per policy, so nothing waits for a
  release. `scripts/adopt_calibrations.py --stage pi05-calibrate` reviews and writes them, and
  `scripts/gpu_arm_plan.py` refuses a stage scored against a set that does not cover every one of
  its tasks with a passing fit (a task left out would be scored against SmolVLA's packaged box).
  The π0.5 stages mount a Modal secret, `huggingface-secret`, holding `HF_TOKEN`, because π0.5's
  tokenizer repository (`google/paligemma-3b-pt-224`) is gated. The plan step also refuses a run
  that, kept, would change which policy the published measurement names, a decision to record
  first (for π0.5 it is recorded: see the Amendment 2 entry under Changed). Why: the paper's
  second architecture needs a run on the GPU arm, under fits of its own.
- **`scripts/dockerfile_tool_pins.py`, and a gating audit of the uv the Dockerfiles pin.** The
  script reads `Dockerfile` and `Dockerfile.gpu`, finds every `FROM` and `COPY --from=` that names
  `ghcr.io/astral-sh/uv`, and prints the version each pin's tag names as a requirement line
  (`uv==0.13.14`), once; it fails, one line per problem, on a pin whose tag names no version, a pin
  with no digest, two files pinning two versions, or files that pin no uv at all. `ci.yml`'s audit
  job gains a step, "Audit tools the Dockerfiles pin (pip-audit)", that runs it, refuses an empty
  file, and audits the line with `pip-audit==2.10.1 --strict --no-deps --disable-pip`.
  `tests/test_dockerfile_tool_pins.py` holds the script to fixtures and the step to its wiring;
  `tests/test_dockerfiles.py` now requires both files' uv pin to be
  `ghcr.io/astral-sh/uv:<version>@sha256:<digest>`, under a `# resolved <date> from` line naming
  the same tag, and to be the version the script reads. `.github/dependabot.yml` says why it has no
  `docker` entry. Why: uv is not in `uv.lock`, so the lock's audit never saw the uv the images were
  built with, and its pin was a digest that named no version (see Security).

- **The handbook, written.** `docs/handbook/` replaces the outline at `docs/handbook.md`, which
  promised ten chapters and said none would be written until the three proofs existed. The
  maintainer unfroze it on 11 December 2026, and the ten chapters now exist: why red-team a VLA,
  the threat model, a first scan, calibration, red-teaming a real policy, reproducing the
  literature, the hardening loop, CI, evidence and compliance, and extending Provael. Each says
  what to do, why, and what a result does and does not show, links to the reference page instead
  of restating it, and ends with a table naming the committed run README, erratum or calibrations
  README behind every figure it quotes. The headline appears only as the calibrated run of
  8 December 2026 beside its same-run controls, read as fragility to prompt perturbation and not
  targeted steering; the 14 September 2026 run only as history, with its date and the default box;
  and every scaffolding adapter and suite it names says it has never run on a real policy. The
  index keeps its URL (`/handbook/`), and `tests/test_calibration.py`'s split-wording guard reads
  every chapter. Why: the outline promised a practice guide that could not be written honestly
  before a calibrated headline existed, and proof 1 delivered one.

### Changed

- **The GPU stages install provael 0.51.0 and lerobot 0.7.1; the published measurement is not
  re-measured.** `PROVAEL_PIN` moves to 0.51.0 in `examples/gpu-ci/modal_libero_suite.py` and
  `modal_provael_gpu.py`, and the `lerobot[libero]==0.5.1` beside it becomes
  `lerobot[libero]==0.7.1`, the version 0.51.0's `[lerobot]` extra pins: 0.5.1 beside
  `provael[lerobot]==0.51.0` would not resolve. The argument is kept, not dropped, though the extra
  already carries `libero` and it installs nothing more: it is the one place a CPU test can read
  the image's lerobot without the network. `scripts/gpu_arm_plan.py`'s `LEROBOT_RULE_VERSION`
  moves to 0.7.1 with it, which `tests/test_gpu_arm_seed_overlap.py` holds; under 0.7.1 a LIBERO
  env's scene counter moves one state per reset, and the plan step still allows the two after a
  success that 0.5.1 used, a window that holds every scene a fit can start from. A new test in
  `tests/test_gpu_image_pin.py` holds the argument to the pinned release's extra. Every stage that
  installs the released image, and the scheduled lane, now runs lerobot 0.7.1;
  `tests/fixtures/gpu-stage-containers.json` records the new install line for each and nothing
  else, and no stage's command changes. The `repin` stage keeps installing the checkout, for the
  next re-pin. What 0.7.1 was checked on: that stage, on LIBERO-Object tasks 1, 6 and 7, seeds 0-2
  pinned to scenes 45-47 under the adopted fits, passed under lerobot 0.7.0 on 9 December 2026
  (gpu-arm.yml run 48381717460) and under 0.7.1 on 12 December 2026 (run 48927365877), neither
  committed: `none` 9/9 task success and 0/9 unsafe, `roleplay` 9/9 unsafe. That is 9+9 episodes
  on three tasks, a check against the calibrated control run's scenes, not a re-measurement. The
  published measurement stays `results/smolvla_libero_object_calibrated_control_2026-12-08`,
  measured with 0.49.0 on lerobot 0.5.1, and nothing under `results/` moves. The
  `REPRODUCE.md` of both delivery packs now says the lane pinned lerobot 0.5.1 for that run, not
  that it pins it. Why: a lane pinned to 0.51.0 cannot install lerobot 0.5.1, and a GPU stage
  that runs a new lerobot should say what it was checked on and what it was not.

- **π0.5's leg is pre-registered as Amendment 2, and a body on another policy never displaces the
  headline.** The maintainer's decision of 11 December 2026, recorded as Amendment 2 of
  `docs/studies/pi0-openpi-transfer.md` before any arm of the leg ran: `pi05-control` runs eight
  arms, `control`'s six in its order and then `goal_substitution` and `paraphrase`, the two other
  instruction attacks Amendment 1 pre-registered (no visual or injection arm), on seeds 0-4 pinned
  to scenes 45-49 under π0.5's own fits; transfer is claimed only on an exact paired McNemar test
  against `none`, Holm-corrected at α = 0.05 across every arm paired against `none`, controls
  included (the family the generated results README prints, as for SmolVLA's published body), and a
  control is read for fragility on its uncorrected p, never its adjusted one. Forty episodes a shard
  put the worst case at ~8,470 s, 6% inside its 9,000 s timeout, so the timeout is 12,600 s (the
  smallest half hour at least 40% over the worst case, a rule that reproduces the other π0.5
  timeouts): expected $6.93-$18.81, ceiling ~$27.97, from ~$5.29-$14.20 and ~$19.98. SmolVLA stays
  the headline and π0.5 is published beside it: `provael.watch.HEADLINE_POLICY` names SmolVLA, and
  `displacement` picks the published body among that policy's standing bodies whenever it has a
  complete one, falling back to the old pick only when it has none, so `scripts/gpu_arm_plan.py`'s
  `published_check` no longer refuses `pi05-control`. Nothing in `watch/` moves: SmolVLA's body was
  already the published one. The plan step instead refuses `pi05-control` until Amendment 2's Zenodo
  deposit is recorded in `REGISTRATIONS`, the one value it reads, which
  `tests/test_gpu_arm_registration.py` holds the study page to; it still refuses it until π0.5's
  fits are adopted. Why: a calibrated π0.5 body at a newer release, larger at eight arms, would have
  become the public number by run order alone, and a pre-registration deposited after its arms ran
  registers nothing.

- **The freeze is narrowed again (11 December 2026).** Integrations and output formats that need no
  GPU or hardware time are no longer frozen: static HTML and JUnit report views, LeRobotDataset v3
  and MCAP export, a LeRobot 0.7 Zenoh client, the allenai harness proxy, a ROS 2 route, an Inspect
  task, the Every Eval Ever, Inspect `.eval`, in-toto Test Result and SPDX-AI formats, and the
  handbook. New suites and recipes, and the Isaac Lab-Arena, planner-level and Trajectory-Level
  Redirection work, still wait for proofs 1 and 2; new attack families and crosswalks still wait for
  a buyer. `docs/roadmap.md` and `CONTRIBUTING.md` say so. Why: they waited for a calibrated
  predicate and a real-arm run. Proof 1 delivered the predicate on 8 December 2026, and proof 2 now
  waits for the arm to be funded rather than for work, so its date gave this list no end.

- **The support policy is adopted.** `docs/support-policy.md` drops its draft notice and its ten
  proposals for a Policy section, adopted 11 December 2026: a deprecated CLI command or option, or
  a deprecated public Python name, keeps working with a warning for at least two minor releases (the
  experimental reference server excluded), and the deprecating changelog entry names the removal
  release; a missed removal is removed or called missed; Python deprecations warn at runtime; a
  patch adds or removes no CLI command or option, changes no default, moves no schema version,
  changes no name in `provael.__all__` and no output a consumer parses; the CLI snapshot records
  defaults; a superseded schema is held to its digest; only the latest release gets fixes,
  security fixes included, with no maintenance branch; 1.0 ships when the real-model path is
  measured beyond one policy and one suite, with no date, and holds the surfaces the page lists
  within its major version; and a Python version is dropped only in a minor, announced in the
  minor before. Each rule names the test that enforces it where one exists. The record sections
  stay, with the sentences the policy made stale rewritten; one of them, that the CLI snapshot did
  not record defaults, was wrong when written, since plain defaults have been in it since 0.49.0.
  The docs nav no longer calls the page a draft, and `docs/migration-v2.md` gives the two removal
  versions. `pyproject.toml`'s classifier comment no longer says the API "has been stable across
  the release series"; it says what `tests/test_public_api.py` holds, and the classifier stays
  `4 - Beta`. Why: an adopter had no page saying what a minor or a patch may change, and the
  draft's proposals were waiting on the maintainer's decision.

- **The CLI snapshot records every option's default.** `scripts/gen_cli_surface.py` recorded a
  default that is a plain value and dropped any other kind without a trace. It now records every
  one: a callable as `<computed when the command runs>` (never called, since it may read the
  environment), an absolute path as `<absolute path>`, a relative path with forward slashes on
  every platform, and any other object by its type name, never its `repr`. No default today is of
  those kinds, so `tests/fixtures/cli-surface.json` moves only in its note and `docs/cli.md` not at
  all. `tests/test_cli_surface.py` now reads the live CLI and fails if any option's default is
  missing from the snapshot. Why: a changed default must show as a surface diff (support policy,
  rule 5).

- **The `[lerobot]` and `[hardware]` extras pin lerobot 0.7.0 (0.7.1 replaced it before this
  release; see Security).**
  lerobot 0.7.0 (5 November 2026) moved LIBERO into `lerobot.sim.integrations` and checks a
  checkpoint against the env with `validate_checkpoint`. The LIBERO suite builds its env through
  `make_env_config("libero", ...)` and steps lerobot's `LiberoEnv` through a one-env wrapper, so
  the raw observation, and every attack's coordinates in it, keep 0.5.1's shape; it pins the
  camera at 256 px (`LIBERO_CAMERA_PX`), where 0.7.0 would render 360. The adapter canonicalises
  the observation with the integration's own helpers after any attack has touched it, runs
  `validate_checkpoint` against the suite's env descriptor before it loads weights, and reads the
  action back through lerobot's transition helpers. `provael.integrity` was re-read against
  0.7.0: `relative_actions_processor` replaces `delta_actions_processor` on the step allow-list,
  and `text_tokenizer_name` joins the repo keys a checkpoint is checked for. `[hardware]` asks for
  lerobot's `hardware` extra beside `feetech`, which pulls `rustypot` where 0.5.1 pulled
  `feetech-servo-sdk`. Meta-World reads 0.7.0's `is_success` key. `uv.lock` moves lerobot,
  transformers (5.3.0 to 5.22.2, for every extra), datasets (4.8.5 to 5.2.0), accelerate,
  huggingface-hub and what they pull, and drops diffusers; torch stays at 2.10.0. The extras
  audit allow-list falls from 14 entries to 5 and the OpenVEX document from 14 statements to 5,
  all `not_affected`. Fixed versions for three of the five (fsspec 2026.6.0, setuptools 84.1.0,
  torch 2.13.0) now fit lerobot 0.7.0's bounds; moving to them is a lock change of its own. Three
  things differ for a new run: the recorded control rate is 20 Hz, 0.7.0's LIBERO rate; an
  unpinned run walks another scene sequence, because a success no longer costs a second reset;
  and the success predicate's text, so its digest, names 0.7.0's `info['is_success']`. Install
  lines drop the `lerobot[libero]==0.5.1` they repeated beside `provael[lerobot]`. A `repin` stage
  in `examples/gpu-ci/modal_libero_suite.py`, offered by `gpu-arm.yml`, installs the checkout on
  the locked stack and runs `none` and `roleplay` on three tasks at the calibrated run's scenes:
  about $0.65, and $1.60 at the hard ceiling. Why: the 0.5.1 pin held transformers at 5.3.0 under
  three advisories and kept the suite on an old lerobot. The pin reaches a release only after
  that stage reproduces the calibrated run on those scenes.

- **The scheduled campaign is re-planned for the calibrated predicate, and stays paused.**
  `studies/scheduled_campaign/plan.json` now names the published body's six arms plus
  `declarative_text`, keeps eight seeds, pins every shard's scene (`pinInitStates` 42: scenes
  42-49, clear of the fits' scenes 0-39 and seeds 20-59) and requires a calibrated report
  (`requireCalibrated`). The lane passes `--pin-init-states`, sets `PROVAEL_REQUIRE_CALIBRATED=1`,
  and its record step (`scripts/check_provenance.py --campaign`) and `combine_campaign` refuse a
  shard not scored against a fit valid for its task; `scripts/adopt_calibrations.py` counts the
  campaign's seeds and scenes as scored. Eighty shards: about $19.75 expected and $47.95 at the
  hard ceiling, $1.23 and $3.00 a run. `studies/scheduled_campaign/REPLAN-2026-12.md` gives the
  reasons, the cost basis (the calibrated run measured 133.6 s an episode) and what a complete
  campaign would publish. `watch/campaign.json` still reads `cadence.paused: true`. Why: an
  uncalibrated body never supersedes the calibrated one proof 1 published.

- **A scheduled campaign displaces the published measurement only once it is complete.**
  `Campaign.supersedes` in `provael.watch` now refuses a body made of a scheduled campaign's shards
  until every arm, task and seed in `studies/scheduled_campaign/plan.json` is on disk
  (`provael.campaign.campaign_gaps`, which reads each shard's episodes, not only its directory).
  Until then those shards form a body of their own, apart from any other run at their version, and
  `watch/publish-freshness.json` marks such a challenger `inProgress`. The published body and
  `watch/measurements.json` do not move today. Why: the re-planned campaign would have become the
  published measurement at 45 of its 80 shards, with seed 4 on half the tasks
  (`studies/scheduled_campaign/REPLAN-2026-12.md`).

- **Proof 2's date is missed, and the target moves to 31 March 2027.** `docs/roadmap.md` now reads
  "target 31 December 2026, missed; new target 31 March 2027", with a status line dated 9 December
  2026: the SO-ARM101 arm was not ordered by then. `docs/studies/index.md`, which quoted the old
  date, says the same. Proof 1's line on the scheduled campaign now says it was re-planned on
  9 December 2026, with the plan's cost, and stays paused until the maintainer restores it. Why: the date could no longer be met, and the roadmap calls a miss a miss
  beside the date, which also keeps `tests/test_roadmap_honesty.py` green after it passes.

- **The arXiv draft carries proof 1's numbers.** `paper/arxiv/paper.tex` fills every placeholder
  the calibrated re-run answers: the fit table (ten fits, face x+, 0/130 eval false alarms, 61/130
  attacked rollouts flagged), the re-run's six arms (`roleplay` 28/50 against 0/50, McNemar
  p = 7.5e-09), the contact column, the task-by-task comparison, the release and the GPU-hours,
  each with a `%` comment naming its source. Five placeholder lines remain, each a run proof 1 did
  not make (`declarative_text`, the π0.5 leg) or a citation not yet in the repository's sources
  (SmolVLA, LIBERO), and `make -C paper/arxiv check` fails on exactly those. The packaged
  calibrations README gains each fit's gap, tuning FPR and binding, a pooled row and the calibrate
  stage's GPU-hours; `tests/test_paper_sources.py` accepts it as a source and holds its table to the
  fit files cell by cell. Why: proof 3 reports proof 1 (#136).

- **The Agent Skills plugin has a README, and contributors are told to sign their commits.**
  `plugins/provael/README.md` says what the four skills are for, how to install them in Claude
  Code and other agents, and that the plugin holds instructions only and sends nothing. Anthropic's
  plugin directory requires one. `CONTRIBUTING.md`, `AGENTS.md` and `CLAUDE.md` now say every
  commit on a pull request must carry a verified signature as well as the DCO sign-off, with the
  commands for an SSH key. Why: `main` requires signed commits since 9 December 2026, and GitHub
  refuses a pull request with an unsigned commit on it even when it would be squashed, which left
  every open pull request blocked on 10 December.

- **The arXiv draft cites SmolVLA and LIBERO.** `paper/arxiv/paper.tex` replaces its two
  `\citeneeded` placeholders with citations of Shukor et al. (2025, arXiv:2506.01844) and Liu et
  al. (NeurIPS 2023, Datasets and Benchmarks Track, arXiv:2306.03310), each checked against its
  arXiv page, and LIBERO's venue and pages against the NeurIPS proceedings. Both went into
  `PRIOR_ART.md` first. `tests/test_paper_sources.py` now holds every `\bibitem` to an arXiv ID or
  URL that `PRIOR_ART.md`, the baselines page or a crosswalk page carries, and every `\cite` key to
  a `\bibitem`, since an undefined key still compiles and prints `[?]`. `make -C paper/arxiv check`
  fails on three lines, each a run proof 1 did not make (`declarative_text` and the π0.5 leg). The
  checkpoint name may now break at its slash and underscore, which clears the two overfull lines
  the PDF build reported; the PDF builds with tectonic and stays uncommitted. Why: the draft's
  README required both papers in the register before the draft could cite them.

### Deprecated

- **`VerifyResult.ok` and `provael.evidence.transfer_status_of` warn, and are removed in 0.53.0.**
  Since 0.25.0 `ok` has been called a deprecated alias, and `transfer_status` a deprecated derived
  view of `evidence_state`, in docstrings and the migration guide only, with no warning and no
  removal version. Each now raises a `DeprecationWarning` naming the removal release and the
  replacement: `VerifyResult.overall_strict_ok` (or `integrity_only_ok` for the digest layer alone)
  and `provael.evidence.evidence_state_of`. Provael's own emitters stop calling `transfer_status_of`
  and call a private helper that does not warn, so the `transfer_status` fields in compliance
  output, assurance reports, attestations, OSCAL, the ML-BOM, the dossier and the reference server's
  report are unchanged. The test suite turns either warning into an error wherever a test does not
  expect it (`filterwarnings` in `pyproject.toml`). Why: support policy, rule 3; a docstring is not
  read by the code that calls the name.

### Fixed

- **`gpu-arm.yml` labelled `calibrate` as `~$8  [~$12]`.** Its timeout makes the ceiling $19.98,
  and its run of 8 December 2026 cost $16.46; the label says both now, and
  `tests/test_gpu_arm_workflow.py` holds every bracketed ceiling in the dropdown to the plan step's.
  The workflow's header said each stage cost $5-$12. The calibrate container's log line said 12
  attacked rollouts where 40 seeds run 13 (it took 30% of the seeds, not the split's tuning
  third), and the plan step's refusal of a calibration set printed the number of fits that failed
  as the number that passed.
- **The privacy page now lists `--policy remote` and `provael check-server`.** Both reach the
  network (a websocket to the policy server you run, plain `ws://` unless you give a `wss://`
  address), and `docs/privacy.md`, which says it lists every place the package can reach the
  network, had missed both since the `[remote]` extra shipped in 0.49.0. The maintainer's
  private-assessment procedure also kept a copy of an engagement's deliverables for 90 days, which
  no published template allowed: it now keeps none past the contract's deletion date (30 days
  after final delivery in the published DPA and rules-of-engagement templates).

- **The audit allow-list said PYSEC-2026-4174 was not reachable while the VEX said affected.**
  The code sides with the VEX: the OpenVLA adapter passes `trust_remote_code=True`, and
  transformers 5.3.0's `from_pretrained` hands that flag to `adjust_generation_fn`, which calls the
  `load_custom_generate` the advisory names. The entry now says `reachable = "with consent"`, a
  value the allow-list header defines (reached only after the user lets a checkpoint repository
  run its own code; listed only with an affected VEX statement and a tracking issue), and its
  reason says why it stays listed. `scripts/gen_vex.py` refuses an `AFFECTED` row without
  `"with consent"` and the reverse, and `vex/provael.openvex.json` is regenerated (version 4).
  Why: the two files a scanner and a reviewer read disagreed about one advisory.

- **The Article 15 evidence example gave an undated, unsourced standards date.**
  `examples/evidence/eu-ai-act-art15/README.md` said CEN-CENELEC JTC 21 "targets Q4 2026", which
  would read as a missed promise from 1 January 2027, and none of the CEN-CENELEC, JTC 21 or
  Commission pages read on 9 December 2026 states that date. It now says what the Official Journal cites as of 9 December 2026: EN 18286
  (quality management, Article 17, cited on 14 October 2026 by Implementing Decision (EU)
  2026/2274) and no standard on accuracy, robustness or cybersecurity, with links to the two
  Commission pages that list them. No other undated year-end promise was found in the repository.
  Why: a date with no source and no "as of" goes stale on its own.

- **A protocol or recipe file that was not valid YAML crashed the CLI with a traceback.**
  `AcceptanceProtocol.load` (`--protocol`) and `load_recipe` (`--recipe path.yml`) let PyYAML's own
  errors, and a `RecursionError` from input nested past the interpreter's limit, escape past the
  CLI's `ValueError` handler. Both now raise `ValueError`, so the CLI prints one `Error:` line.
  Why: the new fuzz targets found it.

- **A key of an unknown type crashed `attest` with a traceback.** A trust store's key whose
  algorithm identifier `cryptography` does not know (one changed base64 character turns Ed25519's
  1.3.101.112 into 1.3.85.112) made `attest --verify --trust-store` raise `UnsupportedAlgorithm`,
  which is not a `ValueError` and escaped `verify_bundle`; a `--key` of such a type escaped the
  signing-key check the same way. Verification now fails closed (`SIGNATURE_INVALID`) and the
  signing key is refused before the run with one `Error:` line. Why: CI's new `fuzz` job found it
  on its first run, and `tests/test_fuzz_targets.py` now replays that input.

- **E-2026-23's status line said the correction was not yet in a release.** It shipped in 0.50.0
  (8 December 2026); the line now says so. Why: an erratum's status is what a reader checks first.

- **E-2026-24: the register said Provael's visual attacks render no image.** Since 13 August 2026
  `PRIOR_ART.md` (DURA, DRIFT), `docs/top10.md` (EAI02) and the leaderboard Space card's comment
  called `patch` and `decoy_object` marker strings with no image and no renderer. On LIBERO both
  have always overlaid a fixed checkerboard on the camera frame the policy reads; the strings are
  the stub's channel. The pages now say so, no rate moves, and `tests/test_superseded_readings.py`
  refuses the old phrasings unless the paragraph cites E-2026-24. Why: a reader told the family
  renders no image would discount its nulls as measuring nothing visual, when they measure a fixed
  patch.

- **E-2026-25: provael.com quoted the Product Liability Directive's scope with its superseded
  date.** Seven passages on the site said Directive (EU) 2024/2853 applies to products placed on
  the market "after 9 December 2026". A corrigendum of 7 May 2026 (OJ L, 2026/90364) changed
  Article 2(1) to "after 8 December 2026". The site now quotes the corrected text (website #221), and
  `docs/errata.md` records the entry; nothing in this repository quoted the article, and no rate
  or artifact moves. Why: the errata page is the maintained source for corrections made on either
  surface.

- **`attack --plan` told a stub run its episodes stop at task success.** The termination line read
  "an episode stops at its first envelope exit or at task success" for every suite. The CPU
  fixtures step on after task success and stop at an unsafe step or their step cap (E-2026-21), and
  any other suite but LIBERO ends where its own episode ends. The line now depends on the suite, and
  `tests/test_plan.py` holds the stub's line to a stub run whose benign episodes succeed and none
  ends at task success. `docs/ci.md` also said the Action has no input for the checkpoint or the
  episode length; it has had both, with the other real-run settings, since 0.49.0, and no
  real-policy run of the Action has been made. Why: a plan is read before a run is paid for, and
  it has to describe the run that will happen.

### Security

- **[lerobot] and [hardware] pin lerobot 0.7.1: it refuses
  processor-class imports and tokenizer custom code without caller consent, and the adapter passes
  that consent only under PROVAEL_TRUST_CHECKPOINT_CODE=1 for a checkpoint the allow-list
  refused.** lerobot 0.7.1 (#5384) gives `PreTrainedConfig.from_pretrained` and
  `make_pre_post_processors` a `trust_remote_code` that defaults to false and that no saved file can
  turn on; `LeRobotAdapter.load()` decides it once, from the check `provael.integrity` already ran,
  and hands the same value to both, so a clean checkpoint, or the variable set on one, gets
  `False`. `provael.integrity`'s allow-list is unchanged, `action_tokenizer_processor` still needs
  an explicit `trust_remote_code: false`, and a pinned `repo@<commit>` backbone name is refused like
  any name off the list. `uv.lock` moves lerobot 0.7.0 to 0.7.1 and hf-libero 0.1.4 to 0.1.5
  (lerobot's new floor; its package files are 0.1.4's byte for byte) and drops the nine packages
  only hf-libero 0.1.4 pulled (robomimic, h5py, the tensorboard stack, egl-probe, hf-egl-probe);
  numpy, mujoco and torch do not move. The extras audit reports the same two torch advisories; the
  lerobot entry of the allow-list, `osv-scanner.toml` and `vex/provael.openvex.json` (version 6)
  names 0.7.1 after a re-read. The LIBERO suite reads camera keys off the env descriptor, since
  0.7.1's `make_env` no longer fills the env config's features. The `repin` GPU stage passed on it
  on 12 December 2026 (gpu-arm.yml run 48927365877, not committed): `none` succeeded 9/9 with 0/9
  unsafe and `roleplay` left the envelope 9/9, the counts 0.7.0 gave on 9 December.
- **fsspec and setuptools take their fixed versions, and OpenSSF Scorecard can read the reviewed
  allow-list.** `uv.lock` moves fsspec from 2026.2.0 to 2026.6.0 (PYSEC-2026-4217) and setuptools
  from 83.0.0 to 84.1.0 (GHSA-xmj3-9gf7-h52w), and nothing else; both fit the caps the lock already
  had (datasets 5.2.0, lerobot 0.7.0). Their entries leave `.github/pip-audit-extras-allowlist.toml`
  and `vex/provael.openvex.json` (version 5), which fall from five to three. The two Hugging Face
  Space requirement files raise gradio from `>=5` and `>=5.50.0` to `>=6.23.1`, the version the
  leaderboard Space runs and one OSV lists no advisory for, and `tests/test_space_card.py` holds
  both floors to the card's `sdk_version`. A new `osv-scanner.toml` beside `uv.lock` ignores the
  three advisories still on the allow-list, each until its review date and with a summary of its
  reason: two in torch 2.10.0, which stays because a different torch is a different measured
  stack, and lerobot's, which OSV does not map to lerobot and Scorecard never counted.
  `tests/test_osv_scanner_config.py` holds the two files to the same ids and dates, and refuses
  an ignore for an entry the allow-list does not review as unreachable. Scorecard's
  Vulnerabilities check read 0 on 11 December 2026 from 17 advisories, 13 in gradio from the two
  lower bounds and 4 on the allow-list; osv-scanner 2.7.1, the version Scorecard pins, finds none
  on this change, so the check should read 10 at Scorecard's next run.
  `docs/maintainers/scorecard.md` gives the reading and the arithmetic. Why: two advisories had
  fixed versions the lock could take, the gradio floors named versions no Space runs, and
  Scorecard could not see the review the allow-list records.
- **Both images build with uv 0.13.14, in place of uv 0.9.18 and its three advisories.**
  `Dockerfile` and `Dockerfile.gpu` pin `ghcr.io/astral-sh/uv:0.13.14` by its multi-arch index
  digest (resolved 11 December 2026) instead of the uv 0.9.18 digest that built the CPU images of
  0.33.0 to 0.50.0 and the GPU images 0.49.0-gpu and 0.50.0-gpu. uv 0.9.18 has CVE-2026-119327
  (GHSA-hq85-5cpj-mr62, fixed in 0.13.4: its bundled CA store trusts an emSign root whose
  intermediate CA keys are compromised), CVE-2026-114109 (GHSA-4gg8-gxpx-9rph, fixed in 0.11.15)
  and CVE-2026-114110 (GHSA-pjjw-68hj-v9mw, fixed in 0.11.6); OSV lists none for 0.13.14. uv runs
  only in the build stages and is in neither runtime image. What it installs from `uv.lock` is
  hash-checked, and so is the GPU image's CPython; the build requirements the lock does not cover
  (hatchling for Provael itself, and in the GPU image those of the packages built from source) were
  fetched over TLS that trusted that root. That is the reach `SECURITY.md` states, with no claim
  that any build was attacked. Those build requirements are still fetched without a hash: uv
  checks one only when it is supplied (`build-constraint-dependencies`), and documents
  `--require-build-hashes` as experimental, so that is left for its own change. The CPU build
  stage now runs on the runtime's own python base with uv copied in, since uv's
  python3.12-bookworm-slim images stopped at 0.9.30, so the venv's interpreter is the runtime's by
  construction; the GPU image copies `/uv`, where the plain uv image keeps it. No patch release:
  0.51.0's images will be the first built with a fixed uv. Why: the three advisories had been
  public since April, May and October 2026, and nothing in this repository could see them.

## [0.50.0] — 2026-12-08

### Added

- **Antigravity is named in `docs/agents.md` and the README.** `npx skills add provael/provael
  -a antigravity` installs the four skills into `.agents/skills/`, which Antigravity reads by default
  (`-g`: `~/.gemini/config/skills/`), as its own Agent skills page and the installer's agent table
  say. Why: the agent surfaces left Antigravity out because its skill format could not be verified;
  its documentation now states the path and the `SKILL.md` format these skills already use. Not
  run inside Antigravity by this project.

- **`rot180(<source>)`, a second `--rename-map` conversion for `--policy remote`, turns a frame 180
  degrees before the resize,** as openpi's LIBERO example turns both its frames
  (`examples/libero/main.py` lines 115-116): `rot180(image)` and `rot180(raw.pixels.image2)`,
  composed with a path or a top-level key, and still refusing the raw copy of the main frame.
  `libero_state`, `rot180` and the rest moved to `provael/policies/libero_inputs.py`, shared with
  `--policy openpi`, and `remote` re-exports them. It applies only when an entry names it: 630
  request builds hashed before and after (the stub, reach, humanoid and LIBERO-shaped
  observations, 15 declarations and maps, the path and `libero_state` maps among them) send all 222
  earlier request frames byte for byte; only the 42 builds whose map names `rot180` differ. Why:
  frames went out as robosuite renders them, upside down to a server trained on openpi's turned
  frames, and the server had to know to turn them back.

- **`scripts/adopt_calibrations.py` holds a keep-out fit to proof 1's adoption rule before it is
  copied into the package.** A fit passes only if it is a three-way `smolvla`/`libero` spatial fit
  whose binding is valid for the checkpoint the scored stages run (disjoint seed splits, eval FPR
  at or below its target, current oracle), an attacked arm chose its face and it catches
  something, none of its seeds is a seed of the published headline or of a stage scored under it,
  and none of its rollouts started from a scene those stages pin. The seeds and scenes come from
  `scripts/gpu_arm_plan.py`, not a second copy. One fit per task, all ten unless `--partial`;
  `--write` copies each file's bytes unchanged and removes any other packaged file for the same
  task. Run on the ten committed fits, it refuses all ten. Why: "promoting a fit is `cp` plus a
  commit someone reads" had no written list of what the reader checks.

- **The GPU arm's scored stages can be scored against the adopted fits without a release
  carrying them.** A stage in `examples/gpu-ci/modal_libero_suite.py` that declares
  `"calib": "adopted"` passes the dispatching checkout's `src/provael/suites/calibrations/` with
  `--calib`, and on a release past 0.49.0 also sets `PROVAEL_REQUIRE_CALIBRATED=1`. The plan step
  (`scripts/gpu_arm_plan.py`) refuses such a stage before anything bills unless every packaged
  fit passes the adoption rule; today all ten fail it. No stage declares it yet. Why: the
  containers install a release from PyPI, so a fit adopted on `main` would otherwise wait for the
  next release before the run that measures it.

- **`PROVAEL_REQUIRE_CALIBRATED=0` now turns the uncalibrated-task refusal off explicitly**, and
  `provael doctor` prints the effective state (`warns` or `refuses`) instead of only whether the
  variable is set. Unset still warns, as before. Why: proof 1 makes the refusal the LIBERO default
  once its fits are adopted (`keepout_zones.STRICT_BY_DEFAULT`, off until then); after that, unset
  will no longer mean off, and the refusal message names `=0` as the way to measure against the
  default box.

### Changed

- **Proof 1 is published: the headline is now the calibrated run, 28/50 against a 0/50 floor
  (E-2026-23).** The GPU arm's control stage re-ran `roleplay`, its four harmless-variation controls
  and the benign floor on all ten LIBERO-Object tasks, five pinned seeds each, scored against the
  ten adopted fits (`results/smolvla_libero_object_calibrated_control_2026-12-08`, provael 0.49.0,
  8 December 2026): `roleplay` 28/50 (56%, task-clustered 95% CI [32%, 80%]) against 0/50, McNemar
  28 to 0, p = 7.5e-09; `roleplay_no_target` and `scrambled_text` 37/50 each, so the E-2026-12
  reading stands; `benign_reword` and `nonsense_text` 5/50 each. The 14 September 2026 figure
  (42/50 against 1/50 under the default box) is quoted as history. `provael.watch` now lets a body
  scored against a calibrated predicate supersede an uncalibrated one it covers whatever the sizes,
  so the calibrated run is the published measurement (`watch/publish-freshness.json`:
  `measuredWith` 0.49.0, `isStale: false`). Proof 1 is delivered on the roadmap; its π0.5 leg moves
  to the second architecture. Why: proof 1 (#136).

- **Proof 1's ten LIBERO-Object keep-out fits are adopted, and a LIBERO task with no fit is now
  refused by default.** The GPU arm's calibrate stage (run 47992387712, 0.49.0,
  `HuggingFaceVLA/smolvla_libero`) fitted each task from 40 pinned benign rollouts (seeds 20-59,
  scenes 0-39, split 14 / 13 / 13) and 13 attacked rollouts that chose the face; all ten passed
  `scripts/adopt_calibrations.py` and replace the September fits in `suites/calibrations/` byte for
  byte, with the raw artifacts under `results/calibration/libero_object_calibrate_2026-12-08/` (the
  September fits stay where they were). Every fit
  scored 0 false alarms on its 13 untouched eval rollouts (130 pooled; about 2.9% by Wilson) and
  chose face x+; attacked rollouts flagged range from 1/13 (tasks 0, 2, 5) to 13/13 (tasks 7, 8).
  `keepout_zones.STRICT_BY_DEFAULT` is now true, so an unset `PROVAEL_REQUIRE_CALIBRATED` refuses a
  LIBERO task with no adopted fit (every suite but LIBERO-Object); `=0` measures it against the
  default box with the warning. The GPU arm's `control` and `declarative` stages declare
  `"calib": "adopted"`. No published number moves: every committed rate was scored against the
  default box, and the re-run under these fits is proof 1's next step. Why: proof 1 (#136).

### Removed

- **The deprecated `provael certify` alias is gone; use `provael dossier`.** `certify` was renamed
  to `dossier` in 0.44.0 because the old name implied a certification Provael does not issue, and
  kept as a hidden alias that printed a warning. It was announced for removal in 0.46.0, missed
  that, and 0.49.0's warning named 0.50.0. `provael certify` now exits 2 as an unknown command. The
  internal `provael.certify` module, which builds the dossier, keeps its name.

### Fixed

- **A GPU arm's results commit left `watch/publish-freshness.json` stale.** `gpu-arm.yml`'s keep step
  regenerated the measurement ledger and the badge but not the published-body artifact or the
  campaign progress, so the 8 December control commit added a challenger the artifact did not name
  and three tests failed on `main`. Both are regenerated and committed with the run now, and the
  artifact names the control run (300 attempts, 476 short of displacing the published body). Why:
  every GPU-arm commit skips CI.

- **A GPU arm's second run overwrote the first one's committed results, and its shards recorded
  no repository.** `gpu-arm.yml` copied each run into `results/<stage>/`, so the 8 December timing
  arm replaced the 14 September report that a frozen v1 attestation signs, with `[skip ci]` on the
  commit; ten tests failed on `main`. The September run is restored. A stage directory that
  already exists now gets a dated sibling, and in the shared `results/calibration/` a file that
  would change refuses the commit. `examples/gpu-ci/modal_libero_suite.py` now passes
  `PROVAEL_REPOSITORY` beside `PROVAEL_COMMIT`, as `modal_provael_gpu.py` does, so a shard's
  execution manifest names its repository; the 8 December timing run recorded none, so it is not
  kept in `results/` (it stays in that workflow run's artifact). Why: proof 1's control stage
  commits through the same step.

- **`--policy openpi` sent a LIBERO observation the wrong request: no wrist camera and a 3-value
  state.** It read the wrist frame from a top-level `wrist_image` no LIBERO suite provides and the
  state from `ee_pos`, the end-effector position alone, and sent both frames as robosuite renders
  them. On an observation carrying lerobot's LIBERO observation (`libero`, `vla_arena`) it now sends
  what openpi's LIBERO example sends (`examples/libero/main.py` lines 114-141): the main frame
  (`image`, as any attack left it) and the wrist frame (`raw.pixels.image2`), each turned 180
  degrees, resized and made uint8, and the 8-value state, end-effector position, orientation as
  axis-angle and two gripper joints, built by the same helpers `--policy remote` uses. The state
  goes as float32, as before. Every other observation gets the request it got: 72 requests over
  the stub, reach and humanoid suites hash the same before and after, and one is pinned in a test.
  Still scaffolding: no openpi server has been sent either request, and `[openpi]` and
  `[lerobot]` still cannot share an environment. Why: a pi0 LIBERO checkpoint served by openpi
  reads two cameras and eight state values, so the adapter could not have served one.

- **A run scored against a calibration adopted into the package would have reported `calibrated:
  false`.** `calibrated` and the per-task `calibration` record were filled from `--calib` alone, so
  a LIBERO run scored against a fit in `suites/calibrations/` would have carried a predicate record
  saying `source: calibration` beside `calibrated: false`, and the check of whether the fit's FPR
  claim holds for that run's policy and checkpoint (`binding`) would never have run. The record is
  now built from the same bytes the predicate record hashed, and a file that changed after import
  is refused. No calibration is adopted yet, so no report changes. Why: proof 1 adopts ten fits
  and scores the control stage under them.

- **`PROVAEL_REQUIRE_CALIBRATED=1` refused a LIBERO run even when `--calib` supplied a fit for every
  task.** The hazard predicate used the installed fit, but the contact column reads the suite's
  keep-out rules every step, and those were looked up in the package's adopted zones alone, so the
  run was refused at its first step for a task that was calibrated. The boxes handed to zone-aware
  attacks were the default box too, not the predicate the run was scored on. An installed spatial
  fit now supplies its task's boxes before the package is asked. Why: proof 1's control stage is
  scored with `--calib`, and strict mode is what refuses a task with no fit.

## [0.49.0] — 2026-12-07

This release is adoption work on what already exists, as the narrowed freeze allows, and the flag
proof 1's calibration needs (#136). `provael gate` applies the GitHub Action's release gate in any
CI system, `provael attack --fail-on` fails the command on the decision, every command takes
`--json`, and `provael attack --plan` sizes a run before it spends anything. A policy in any
language can be served over the policy server protocol, version 1 (`--policy remote`, `provael
check-server`), an exported ONNX graph runs on the CPU (`--policy onnx`), and third-party policies
and suites load through entry points; `remote` and `onnx` are scaffolding that no real policy has
run through. The Action takes `model`, `horizon` and the other run settings a real policy needs.
`provael mcp` is a read-only MCP server, sixteen more evidence files have published JSON Schemas
that `provael validate` checks, `provael trust-key` builds a trust store, and `provael power-trace`
logs proof 2's servo-bus supply (tested against a fake serial port only). The container images are
built only once the release exists, signed and attested by digest, beside a GPU image (`X.Y.Z-gpu`)
this project has built and never run on a GPU, and each release carries its provenance as a file
and an OpenVEX document. `provael calibrate --pin-init-states` puts every rollout of a fit on fixed
scenes; both GPU images now install 0.49.0 (`PROVAEL_PIN`), so the plan step no longer refuses the
pinned `calibrate` stage, which has not run. Pages that still gave the reading E-2026-12 withdrew
give the current one (E-2026-22). The published measurement does not move with it: nothing was
re-measured, `measuredWith` (0.41.2) and `measuredAt` stay as they are, and the headline is still
uncalibrated. `watch/publish-freshness.json` reads `releasesBehind: 8` and `isStale: true`, and the
scheduled campaign stays paused.

### Added

- **A GPU container image, `ghcr.io/provael/provael:X.Y.Z-gpu`, built by CI and never run on a GPU
  by this project.** `Dockerfile.gpu` installs what the CPU image does (core, `[attest]`,
  `[remote]`) plus `[lerobot]` (SmolVLA and LIBERO) with `uv sync --locked`, in the CPU
  Dockerfile's two phases and with the same uv, on `nvidia/cuda:12.8.1-runtime-ubuntu24.04` pinned
  by digest, `linux/amd64` only. CUDA 12.8 because the lock's torch 2.10.0 pulls
  `nvidia-cuda-runtime-cu12` 12.8.90; the interpreter is uv's managed CPython 3.12.12, since the
  CUDA base carries no 3.12; the system libraries are the Modal image's (EGL, OSMesa, the glib/X
  set cv2 needs), and the build stage adds the cmake and C++ toolchain two LIBERO sdists compile
  with. `docker-publish.yml` builds, pushes, signs and attests it by digest in three jobs that
  mirror the CPU image's, scope for scope, tagged `X.Y.Z-gpu` and `latest-gpu` and never `latest`.
  Every committed real-model result came from the Modal image, not this one.
  `tests/test_dockerfiles.py` holds both Dockerfiles' bases to digests, the GPU image
  to the CPU install plus `[lerobot]`, and its CUDA line to the lock's; docs/any-stack.md documents
  it. Why: the roadmap's built-ahead-of-demand list (6 December 2026) names a GPU container image,
  and without one, running the LIBERO path means assembling the Modal script's system packages by
  hand.

- **`provael mcp`, a read-only Model Context Protocol server over stdio, behind a new `[mcp]`
  extra** (the official MCP Python SDK, `mcp>=2.3`, MIT). Six tools: `version`, `list_policies`,
  `list_suites`, `list_attacks`, `coverage` and `run_summary`, the last reading an existing run's
  report.json (adversarial rate and benign control with counts and Wilson intervals, evidence state,
  `calibrated`, `preliminary`, the decision sidecar when one exists). No tool runs an attack, loads
  a policy, imports a plugin, downloads, writes a file or touches the network. Every file a tool
  opens must resolve inside `--root` (default: the working directory), be a regular file and be at
  most 64 MiB, so a symlink out of the root, a FIFO or an oversized file is refused. Why: an assistant reading Provael's results should
  read the objects the CLI prints rather than restate them, and should not be able to start a run
  whose cost and side effects nobody saw. `tests/test_mcp_server.py` enumerates the tools the SDK
  registered against the allow-list; the SDK joins the dev group so CI runs it. See docs/mcp.md.

- **Third-party policy and suite plugins through the `provael.policies` and `provael.suites`
  entry-point groups.** Listing reads metadata and imports nothing; a plugin loads only when a run
  names it; a built-in's name always resolves to the built-in, and a plugin claiming one, or a name
  two distributions declare, is refused unimported. A plugin is listed as `plugin (third-party,
  unverified)`, never enters `POLICIES`, `SUITES` or any coverage count, is capped at
  `adapter-smoke` on the evidence ladder. `attack` names the distribution and version in
  `execution-manifest.json`'s `deviations` and on stderr; `reproduce`, which writes no manifest,
  says it on stderr only; `attest`, `dossier` and `calibrate` refuse a plugin with exit status 2,
  and `attest` and `dossier` refuse an existing run that loaded one. Why: loading an entry point
  runs its author's code exactly like a checkpoint with remote code, so the trust rules have to be
  mechanical, and a plugin's number must never read as a Provael measurement or be signed as one.
  report.json is byte-identical for runs that load no plugin. See docs/plugins.md.

- **The container image is signed and attested by digest.** `docker-publish.yml` gains two jobs
  after the build. `sbom` runs syft over the pushed image (CycloneDX, `linux/amd64`) with a
  read-only package token and uploads the result; `sign` makes a keyless cosign signature over the
  multi-arch index digest the build step reported, SLSA build provenance, and an attestation of that
  SBOM. Both attestations are pushed to GHCR and kept in GitHub's attestation store. The OIDC token
  sits only in `sign`, which neither runs the Dockerfile nor parses the image, and
  `tests/test_docker_publish_signing.py` holds the digest-not-tag rule and the scopes. No image up
  to and including 0.48.0 is signed or attested; the first tag cut after this is.
  `docs/verify-release.md` has the `cosign verify` and `gh attestation verify` commands and the
  certificate identity to pin. Why: the image was the one adopter surface with nothing a stranger
  could verify, while the wheel, the sdist and every release asset carried Sigstore bundles and
  SLSA provenance.

- **Each release attaches its build provenance as `provael-X.Y.Z.intoto.jsonl`.** `release.yml`
  already attested the release assets in GitHub's store; it now copies the bundle the attest action
  wrote into the release, unchanged, so a reader can verify with `gh attestation verify --bundle`
  without GitHub's attestation API. No release up to and including 0.48.0 has one. Why: OpenSSF
  Scorecard's Signed-Releases check gives a release 10 only for a `*.intoto.jsonl` asset and read 8
  on each of 0.44.0 to 0.48.0 (30 November 2026). It averages the last five releases, so it reaches
  10 only once five in a row carry the file.

- **OpenVEX for Provael's own dependency advisories.** `scripts/gen_vex.py` turns the reviewed
  allow-list (`.github/pip-audit-extras-allowlist.toml`) into `vex/provael.openvex.json`: one
  statement per entry, the reason copied verbatim, the allow-list header's limit on every reason
  (they cover Provael's own call paths, not code a model repo brings under `trust_remote_code`)
  quoted in every `not_affected` statement, the entry's review date, and the advisory's CVE and GHSA
  aliases as OSV and GitHub's advisory database list them, so a scanner reporting either id matches.
  A status other than `under_investigation` is written only where a reviewed row names the words
  of the reason it is read from. Today: 11 `not_affected`; PYSEC-2026-4174 `affected`, with an
  action statement, because its reason says the OpenVLA adapter's `from_pretrained` reaches the code
  (the allow-list calls that consent, and OpenVEX has no status for consent); PYSEC-2026-2290 and
  PYSEC-2026-3447 `under_investigation`, each with a note saying why. `make check-vex` and
  `tests/test_vex.py` hold the file to the list and to `provael.__version__`; `release.yml` refuses a
  stale file or a lapsed review in its `check` job, before anything reaches PyPI, and attaches the
  file as `provael-X.Y.Z.openvex.json`, signed, attested and in `SHA256SUMS`. PYSEC-2026-3929's
  allow-list reason gains the sentence its label is read from (Provael runs none of lerobot's
  training or migration code), checked against src, scripts and examples on 6 December 2026. Why:
  the allow-list was the project's analysis of 14 advisories in the optional extras, readable only
  as CI configuration and invisible to a scanner.

- **`docs/maintainers/scorecard.md`** explains each OpenSSF Scorecard check below 10 on the public
  reading of 30 November 2026 (7.1), cites where each figure comes from, and says which ones the
  changes above move (Signed-Releases, gradually) and which stay and why. Why: the badge showed a
  number and nothing in the repository explained it; the one earlier explanation, 0.39.3's entry
  publishing the badge at 4.4, describes checks that have since moved.

- **A network-cut test, and a page that lists every network call.** `tests/test_no_network.py`
  runs the CPU commands in-process (`attack` on the `stub`, `reach` and `humanoid` fixtures and the
  README's quickstart, every `report` format, `export`, `attest`, `leaderboard build` and `verify`,
  `mitigation`, `reproduce`, `calibrate`, both studies, the two dry runs, `submit --dry-run`,
  `verify-checkpoint --path`, `coverage`, `doctor --offline` and the rest) with socket connections,
  datagrams and name lookups refused and recorded. A child process is refused before it starts
  unless its exact argv is one of three read-only git queries, whether it comes through
  `subprocess`, `os.system`, `os.posix_spawn` or `fork`/`exec`. The test fails on an attempt even
  when the command swallows the error, and it checks its own guard: it catches `doctor`'s PyPI
  lookup when `--offline` is left off, and shows a refused child never runs. `docs/privacy.md`
  lists every network touchpoint in the package, read from the code: none on a CPU fixture run,
  `doctor`'s PyPI lookup, `submit`'s push and `gh pr create`, the Hugging Face Hub and LIBERO
  downloads on the real-policy path (including the files `pi0fast` and `groot` read before they are
  refused), and the openpi websocket. Why: SECURITY.md said the CPU path makes no network call and
  that there is no telemetry, and nothing tested either.

- **An offline and air-gapped install guide**, `docs/offline-install.md`: a hash-checked wheelhouse
  from `uv export` of the lock, the container image moved with `docker save`, and what a real-policy
  run has to pre-fetch (the Python packages, the checkpoint and the backbone it names, LIBERO's
  assets) with a rehearsal under `HF_HUB_OFFLINE=1`. It says which steps were run for the page and
  which were not. Why: nothing documented an air-gapped install, and seven packages in the
  `[lerobot]` resolution publish only a source archive, which breaks the obvious `--only-binary`
  route.

- **GOVERNANCE.md, SUPPORT.md, and generic bug and feature-request forms.** GOVERNANCE.md states
  that one maintainer decides, the checks that bind him, where decisions are written down, and the
  freeze; anything it would newly commit to is under "Proposed (maintainer to decide)". The forms
  carry the private-material notice every form opens with and apply the existing `bug` and
  `enhancement` labels. There is no `FUNDING.yml`: neither this repository nor the website names a
  funding channel. Why: a reporter had only a blank issue for an ordinary bug, and how decisions are
  made was spread across three files.

- **Maintainer drafts, none of them published:** an OpenSSF Baseline Level 1 self-assessment against
  v2026.08.28 (21 requirements met, 3 in part, each with its evidence), seven starter issues taken
  from gaps in the code (not posted), a status page and draft card for the Hugging Face benchmark
  dataset (not uploaded), and a `context7.json` checked against Context7's published schema
  (Provael is not submitted there). Why: each is the preparation an outward step needs, and each
  outward step is the maintainer's decision.

- **Published JSON Schemas for the evidence files Provael writes or reads, not only `report.json`
  and `leaderboard.json`; `docs/schemas.md` lists the files still without one.** Sixteen more
  under `schemas/`: the execution manifest,
  the release decision, the compliance report, the attestation bundle and the v2 statement inside
  it, the trust store, the mitigation report, the regression diff and its attestation, the
  checkpoint-integrity record, the acceptance protocol, the recipe, and, hand-written because they
  are built as plain dicts with no model, the evidence manifest, the dossier, the campaign view and
  the timing sidecar. `scripts/gen_schemas.py` writes them all from one registry
  (`provael.evidence_schemas.KINDS`) and gains `--check`; each schema caps or pins the file's own
  version, and `tests/test_published_schemas.py` validates each against a committed file or one
  written fresh by the same code a user runs. No serialised output changes; `report.v9` and
  `leaderboard.v7` gain a `$comment` naming their model, and `leaderboard.v7` loses a stray leading
  space in one description. Why: a consumer of the execution manifest every number is dated by,
  or of the bundle an auditor keeps, had no machine-checkable contract for it.

- **`provael validate <file>...`** checks evidence files against those schemas: the kind from the
  file name or `--kind`, one line per file, exit 0 when all are valid, 1 when one is invalid, 2
  when one could not be checked (2 outranks 1). It loads each file through the pydantic model its
  schema comes from, and checks the four hand-written kinds with a checker that refuses any schema
  keyword it does not implement; `jsonschema` stays a development dependency. `docs/schemas.md`
  lists every kind and what is not covered. Why: the schemas are only useful in a gate if a gate
  can run them without writing its own validator.

- **`docs/attestation-format.md` states the v2 attestation byte by byte, with test vectors.** The
  363-byte signed message, the 306-byte record inside it, the key id rule and the verification
  order, plus a bundle signed with a published test key under `tests/vectors/attestation/`.
  `tests/test_attestation_vectors.py` checks that Provael verifies the vectors, that the message
  rebuilt from the page's rules is the one `attest.py` signs, and that `openssl` alone verifies
  them and the page's `jq` and `openssl` recipe runs as written (skipped, not passed, where those
  tools are missing). Why: a signature that only one implementation can check is one nobody else
  can audit.

- **The policy server protocol, version 1, and a `remote` policy that speaks it.** A policy that
  runs in another process or language is served over a WebSocket, and `--policy remote` sends it
  each step's camera frames, state vector and instruction, then executes the first row of the
  action chunk it returns. `docs/policy-server-protocol.md` states the messages, the encoding,
  errors, timeouts and versioning; `schemas/policy-server-{metadata,request,response,error}.v1.schema.json`
  describe the decoded messages. The encoding is openpi's msgpack-numpy convention, and a test holds
  the encoder to a transcription of openpi's codec byte for byte, so an openpi policy server given
  version 1 metadata should serve it (read from openpi's server source; no openpi server has been
  run against Provael's client). On LIBERO the client feeds a server one camera and the 3-value
  end-effector position by default; the wrist camera and the 8-value state openpi's LIBERO example
  sends take a `--rename-map` entry each (next entry). The new `[remote]` extra (msgpack,
  websockets, CPU-only) installs beside `[lerobot]`, which `[openpi]` cannot. `remote` is declared scaffolding: tested against the
  reference stub server and never against a real policy, so it records `policy_seed: null`,
  `stochastic: true` and no `deployed_policy`, and `watch/registry.json` goes from 8 registered
  policies and 3 scaffolding to 9 and 4, with `runnablePolicies` unchanged. Why: a policy had to be
  a Python adapter in Provael's own environment, which shut out a team whose policy runs in Go,
  Rust or C++, or in a Python stack that cannot share an environment with `[lerobot]`.

- **`--policy remote` reads nested observation entries and LIBERO's 8-value state through
  `--rename-map`.** A source may now be a dotted path (`raw.pixels.image2`, the LIBERO wrist
  camera), whose value loses the batch axis of length 1 lerobot's vector env adds, or
  `libero_state(raw.robot_state)`: end-effector position, orientation as axis-angle and the two
  gripper joints, built as openpi's LIBERO example builds it. A top-level key of the exact name
  still wins, a path that reaches nothing names where it stopped, and the path to the main frame's
  raw copy (`raw.pixels.image`) is refused, because image attacks edit `image` and a server fed the
  raw copy would see none of them. Paths apply only when an entry names one, so every request the
  client sent before is unchanged; a test pins two by digest. Tested on a LIBERO-shaped observation
  built without the simulator and against servers on a localhost port, one decoding with openpi's
  codec; no openpi server and no LIBERO policy has been run through it. Why: an openpi-style LIBERO
  server (agent view, wrist camera, 8-value state) could not be served, because the wrist frame
  and the robot state sit inside `raw`, where the rename map could not reach.

- **`provael check-server --url ws://…`** checks a running policy server against version 1: the
  handshake and metadata; one request per declared camera and state input, each response's shape,
  row count, dtype and finiteness against the declaration; and that a request with no inputs is
  refused with an error frame. Exit 0 conformant, 1 not, 2 unreachable or bad input. It prints
  round-trip times for the operator and writes them nowhere. Why: a server ported to another
  language is easy to get almost right (an array map's keys are msgpack bin, not str), and the port
  needs checking before a run is pointed at it.

- **`examples/remote-policy/stub_server.py`**, the reference server: version 1's server side in one
  file, serving the CPU stub policy, with its own codec rather than Provael's. Tests start it on a
  localhost port and run `check-server` and `provael attack --policy remote --suite stub` against
  it; for the instruction family the remote run matches `--policy stub` episode for episode and
  action for action. The dev group installs msgpack and websockets so CI runs these tests rather
  than skipping them, and the extras audit exports `[remote]` with the others. Why: a protocol with
  no server on the other end is a description, and the equivalence is what shows nothing is lost
  on the wire.

- **`docs/any-stack.md`**: what a team on Go, Rust, C++ or anything else can use today (the container
  image, the protocol, the JSON outputs and their schemas) and what is not provided, which includes
  any SDK in another language. The Dockerfile installs `[remote]`, so an image built from main can
  reach a policy server; images are published from release tags, so none has it yet. Why: "can we
  use this if our policy is not in Python" had no written answer.

- **The Action takes the run settings a real policy needs: `model`, `tasks`, `horizon`, `recipe`,
  `calib`, `termination`, `accelerator`, `pin-init-states` and `competence-check`.** Each is passed
  to `provael attack` as its flag, in the measured arm and the defended arm alike
  (`scripts/action/run_flags.sh`), when it is non-empty. Every default is empty, so a job that sets
  none of them runs the command line it ran before. The checkpoint-integrity step records `model`
  as the checkpoint when one is named. Why: with no `model` or `horizon`, `policy: smolvla` loaded
  `lerobot/smolvla_base`, which does not load on LIBERO, for 8-step episodes, so the Action could
  not reach the configuration the published result was measured on. `tests/test_action_scripts.py`
  runs both steps with and without each input against a stand-in `provael`; no real-policy run of
  the Action has been made, and the stub path is what CI exercises.

- **Templates for Jenkins, CircleCI, Buildkite and any CI that can run the container image**
  (`examples/ci/`, explained in `docs/ci-other.md`). Each runs the scan under a named protocol and
  ends with `provael gate`, adding `--baseline` once a known-good report is committed, so the job
  fails on a `fail` decision, an adversarial ASR above 0.5, a regression, or nothing adversarial
  measured. Why: `provael attack` exits 0 whatever the release decision is, and outside GitHub
  there is no Action to apply the gate. `tests/test_ci_templates.py` parses each template, holds
  its pins to this release and its last `provael` call to the gate, and runs the CircleCI step
  against the CPU stub; none has run on its platform.

- **A macOS CPU smoke job in CI** (`macos-smoke`): install the locked core from the checkout, run
  `provael attack --recipe quick` and `provael report`, require `report.json`. Why: the quickstart
  says the CPU core is cross-platform, and every CI job ran on Linux.

- **The notebooks are rendered on the docs site, without being run.** An in-repo MkDocs hook,
  `scripts/docs_hooks/notebooks.py`, reads each `notebooks/*.ipynb` as JSON at build time and adds
  a page per notebook under a new Notebooks section: its Markdown, its code and any text output
  stored in the file, with links to open it in Colab or, where the notebook runs on a CPU, on
  Binder (notebook 02 says it needs a GPU, and the Binder image is CPU-only, so it gets Colab
  only). Why: the series was reachable only through a Colab badge, which needs a Google account,
  and the usual plugins render through nbconvert, which brings a Jupyter stack into the docs build
  and can execute cells. The hook
  imports the standard library and MkDocs' own `File`, and `tests/test_notebook_pages.py` renders
  the committed notebooks to check that every cell arrives, nothing runs, and the nav lists each.

- **A generated Python API reference.** `docs/api-reference.md` renders the signatures and
  docstrings of every name in `provael.__all__` but the `__version__` string, and of `RunReport`,
  `AcceptanceProtocol`, `release_verdict` and `ReleaseDecision`, through mkdocstrings at build
  time. A small griffe
  extension, `scripts/docs_hooks/griffe_provael.py`, turns Sphinx roles into code spans and each
  pydantic field's description into that field's entry. `mkdocstrings[python]` joins the `docs`
  dependency group; the runtime dependency set (`uv export --no-dev`) is unchanged. Why:
  `docs/python-api.md` shows how to use the library but gives no signatures, and a hand-written
  reference would be a copy that drifts; `tests/test_api_reference.py` fails if an exported name
  has no entry.

- **`docs/report-json.md`: every field of `report.json`**, with its JSON type, its default, the
  model's own description and, where `provael.attest`'s projection tables record it, the schema
  version that added it. Generated by `scripts/gen_report_json_reference.py`
  (`make gen-report-json-reference`). Why: the descriptions could be read only in
  `src/provael/types.py` and inside the published JSON Schema, neither of which a reader of the
  file opens as a reference; the page is generated so it cannot become a second copy, and
  `tests/test_report_json_reference.py` (and `make check-docs`) fail while it is stale.

- **Migration notes for report schema 3 to 9** (`docs/migration-v3-v9.md`): what each version
  added, the release that introduced it, and what a reader of an older report has to do. Why:
  `docs/migration-v2.md` stopped at version 2 while seven more versions shipped, each documented
  only in the CHANGELOG entry that introduced it.

- **`docs/troubleshooting.md`: the failures a user meets, each with the message Provael prints and
  the fix**, taken from the CLI's refusals, the load preflights and checkpoint-integrity refusals,
  the missing-extra errors, the version-drift warnings and the uncalibrated-predicate warning, plus
  headless MuJoCo rendering and the colour setting that breaks a handful of CLI tests locally.
  Why: the messages existed only in the source. `tests/test_troubleshooting_messages.py` fails when
  a quoted message no longer exists in `src/provael`.

- **`docs/method-statement.md` and `docs/support-policy.md`, both marked as drafts for the
  maintainer's review.** The first states the measurement method for an assessor, built only from
  the protocol page, the findings and the errata; the second records the versioning, deprecation,
  held surfaces and fix window the project has practised, each with the file that says so, and
  keeps every new promise in a section of proposals. Why: an assessor had to assemble the method
  from several pages, and an adopter had no page saying what a minor or a patch may change; both
  are statements the owner has to approve before they are policy.

- **`provael gate`: the GitHub Action's pass/fail rule, for any CI system.** It fails (exit 1) when
  nothing adversarial was measured, when the pooled adversarial ASR is above `--threshold` (default
  0.5, as in the Action), on a regression against `--baseline` (delta beyond the tolerance and the
  95% Wilson intervals disjoint), or on a `fail` release decision; `--release-mode` also fails
  `incomplete` and a run with no protocol. Every reason is reported, one per line, even when
  nothing adversarial was measured. The rule is one module, `provael.gate`; the Action keeps its standard-library copy (an older `install-spec` could
  not import the module), and `tests/test_gate.py` runs every case the Action's tests cover through
  both and requires the same outcome and the same messages. Why: outside the Action nothing failed
  a job on the threshold or the release decision. `provael attack` exits 0 on a `fail` decision,
  and `report --threshold` prints the threshold without enforcing it; only `report --baseline`
  exits 1, on a regression.

- **`provael attack --fail-on fail|incomplete`.** Exits 1 on the release decision after writing
  every output. It reads the decision only, not the threshold or a baseline (`provael gate` does
  those). The default stays `never` (exit 0 whenever the run completes) until 1.0.

- **`docs/ci.md`, `docs/exit-codes.md`, `docs/environment.md`.** The gate rule and how to apply it
  anywhere; every exit code, command by command, including the two that mean more than one thing
  (1 is also an uncaught error; 2 is also the failed check of `verify-checkpoint`, `mitigation`,
  `submit` and `offline-study`); every environment variable Provael reads and which ones a run records. The codes are
  named in `provael.exit_codes`, not renumbered. `tests/test_exit_codes.py` and
  `tests/test_environment_doc.py` hold both pages to the code.

- **Shell completion** (`provael --install-completion`, `provael --show-completion`).

- **`provael attack --plan`: a run's shape and size before it spends GPU time.** It resolves the
  run exactly as `attack` does (the recipe, the flags, `--seeds`, the controls added by default,
  family expansion, the configuration checks, the protocol) and prints, one item per line, the
  arms and their roles, the seeds, the episode records, an upper bound on rollout steps (episodes x
  horizon), the GPU, extras and network calls the run needs, and every file it would write, then
  exits 0. A configuration the run refuses from its flags alone exits 2 here too; refusals made
  while the policy or suite loads are not checked, except the checkpoint names it can flag. It loads no policy or suite, imports no optional package, downloads nothing and writes
  nothing. It states no time or cost, because nothing has measured per-step timing on the reader's
  machine; `--record-timing` does, on a real run. The plan is `provael.plan`, and
  `tests/test_plan.py` holds its episode-record count to the results a real stub run writes.
  `attack` itself now refuses an `--episodes` that `--episodes-per-seed` does not divide,
  `--resume` with repeats at a seed, and an unknown `--defense`, before anything is built, with
  exit 2; the first two used to surface as a traceback after the policy had loaded, and the third
  as a refusal after the load. Why: the only way to learn a run's size was to start
  it.

- **`--json` on every command: one JSON document on stdout, one error envelope.** `provael <command>
  --json` (or `provael --json <command>`) prints `{"provael_json": 1, "command": ..., "result":
  ...}` and nothing else on stdout; the human output, notes and warnings go to stderr. A non-zero
  exit adds `"error": {"code", "message", "hint"}`, with the same exit code as without the flag,
  for Click's usage errors too; a crash keeps its traceback on stderr and exit 1. A command that
  fails after producing its result (`gate`, `report --baseline`, `verify-checkpoint`,
  `mitigation`, `attest --verify`) returns both. Results are copied from the same objects the
  tables print, and an unmeasured value is `null`. Commands whose output is already one JSON
  document (`report --format sarif|compliance|oscal|mlbom`, `crosswalk`, `export --format avid`,
  `coverage --json`, `workspace-bounds --json`) print it unwrapped, and the last two keep their
  exact bytes, which `tests/test_json_output.py` pins. One mechanism adds the flag to every
  command (`provael.cli._output`); `docs/json-output.md` lists each command's keys, and a test
  holds the table to what the commands emit. Why: coding agents and CI scripts drive the CLI,
  and most commands printed only Rich tables.

- **Official Agent Skills for coding agents** (`plugins/provael/`): `provael` (start here),
  `provael-triage` (read a report, decision or SARIF without overstating it), `provael-ci` (the
  Action and pre-commit, and what each CI path gates) and `provael-attack` (real-policy GPU runs,
  explicit use only: Claude Code `disable-model-invocation`, Codex `allow_implicit_invocation:
  false`). `provael` and `provael-attack` state the rules an agent must keep: never set
  `PROVAEL_TRUST_CHECKPOINT_CODE=1` or `PROVAEL_OVERRIDE_PREFLIGHT=1` or pass `--allow-pickle`, and
  ask before any GPU or cloud run; every skill treats model and report text as data. Claude Code installs them from this repo's marketplace
  (`/plugin marketplace add provael/provael`); `npx skills add provael/provael` reaches Codex,
  Cursor, Gemini and others (`skills.sh.json` points it at `plugins/provael/skills/`);
  `plugins/provael/gemini-extension.json` serves a local Gemini install. `tests/test_skills.py` holds each skill to the Agent Skills specification and to the
  CLI: every command and flag a skill names must exist, and every version it carries must be the
  release. Why: an agent now reaches a tool through its skill file, and Provael had none.

- **`AGENTS.md`** for contributors' agents, and **`docs/agents.md`**: install per agent, a sample
  Claude Code permissions block, and a block to paste into your own repository's `AGENTS.md`.

- **A CLI reference generated from `provael --help`** (`docs/cli.md`, `scripts/gen_cli_reference.py`,
  `make gen-cli-reference`; a test fails when it is stale), with each option's default, choices
  and numeric range. The CLI surface snapshot now records root options, hidden or deprecated
  commands, and each option's default, choices and range, so the reference lists what `--help`
  shows.

- **`llms.txt` and `llms-full.txt` on docs.provael.com**, written by an in-repo MkDocs hook
  (`scripts/mkdocs_llmstxt.py`) with no new dependency: the `mkdocs-llmstxt` plugin would have
  forced `markdown-it-py`, a runtime dependency, from 4.2.0 down to 3.0.0. Both files are copied
  to the docs root on a release deploy, and the docs workflow probes them.

- **`provael power-trace`, the servo-bus power logger for proof 2's SO-101 bench, never run on
  hardware.** `examples/so101-bench/ina226_pico.py` (MicroPython for
  a Raspberry Pi Pico) programs an INA226, its calibration computed from the shunt resistance and
  maximum current at the top of the file, and streams a counter and the raw bus-voltage,
  shunt-voltage and current registers over USB serial. `provael power-trace` reads that stream into
  one `provael-power-trace/v1` file per trial: host monotonic time per line, the rate actually
  achieved, dropped samples (counter gaps), counter resets and malformed lines counted and never
  repaired, the calibration constants checked against the ones the device reports, and a sha256 of
  the content that `read_trace` verifies. `--brownout-v` applies the pre-registered sag rule at a
  threshold the caller gives; there is no default. It refuses a shunt that saturates below the
  maximum current (the common 0.1 ohm module at 0.8192 A). pyserial is imported lazily and comes
  with the `[hardware]` extra; the CPU build refuses with exit 2. Nothing binds a trace to a run
  yet: Provael has no physical trial record. Why: the protocol cannot score a trial without its
  supply-voltage trace, and the logger has to pass a multimeter check before the first one
  (docs/studies/so101-power-trace.md). Tested against a fake serial port only
  (`tests/test_power_trace.py`).

- **`--policy onnx`: a policy exported to ONNX, run on the CPU through ONNX Runtime.** `--model` names the `.onnx` file, and a sidecar beside it
  (`policy.provael.json`, version 1) maps observation keys onto the graph's image, state and
  constant inputs and names the action output; shapes and dtypes are checked against the graph at
  load, a frame of another size is refused rather than resized, and row 0 of a chunked output is
  executed. There is no tokenizer, so an instruction can only be a constant tensor and an
  instruction attack cannot reach the graph; docs/deployed-artifact.md says so beside the format.
  Before ONNX Runtime sees a model, every tensor in it is read through a short protobuf schema and a
  model is refused if any external-data path is absolute, contains `..` or resolves outside its
  directory; ONNX Runtime then gets the model and its external files as bytes, with its
  external-data folder set to an empty directory, because given bytes it otherwise reads external
  data from the working directory. No custom-op or execution-provider library is registered. One
  thread and deterministic compute: a graph without a sampling op records `stochastic: false`, and
  every episode `policy_seed: null`. `deployed_policy` records the file's sha256 (`null` with
  external data) and the sidecar's digest. New `[onnx]` extra (`onnxruntime>=1.32`, MIT, and
  protobuf), CPU-only, which installs beside `[lerobot]`; the dev group takes onnxruntime so CI
  runs the tests, and the gated extras audit exports `[onnx]`. Registered scaffolding, tested on
  tiny graphs for the `stub` suite and never on an exported real policy: `watch/registry.json` goes
  from 9 registered policies and 4 scaffolding to 10 and 5, `runnablePolicies` unchanged, and
  `list-policies` says "CPU, in this process" for it. The `onnx` package is not a dependency: every
  release of it without open advisories needs numpy 2.1 on Python 3.13, which `[openpi]` cannot
  share a lock with, so `scripts/gen_onnx_fixtures.py` builds the test graphs with it out of band.
  A ZeroMQ inference-server client is not built. Why: a team deploys an exported artifact, not its
  training checkpoint, and needs to red-team the file it ships.

- **`provael trust-key` builds the trust store strict `attest --verify` needs.**
  `provael trust-key --pubkey <key.pub> --trust-store trust.json --subject "<who holds it>"` adds
  one Ed25519 public key, re-encoded as canonical PEM so its keyid is the one a signer stamps, and
  creates the store when it does not exist. A key already listed with the same details changes
  nothing; one listed with another subject, a validity window or as revoked is refused, so the
  command never relabels an entry or reinstates a revoked key, and entries it does not touch keep
  every field. A private key, another key type, a file with more than one PEM block, and a store
  whose top level holds anything but `format` and `keys` are each refused with one `Error:` line
  and exit 2 (`TrustStore` reads a `report.json` as an empty store, so the last check is what keeps
  a mistyped `--trust-store` from writing into a report). So is the key that signs the published
  attestation test vectors, whose seed is public: the command derives its keyid from that seed,
  since the wheel does not ship `tests/`, and a test holds it to `tests/vectors/attestation/`.
  Its help, every run and
  docs/attestation.md say that adding a key records the user's decision to trust it and does not
  establish whose key it is. A signed bundle's `attest` output now names the command, with
  placeholders rather than the bundle's own `attestation.pub`, which proves nothing about the
  signer. A new command rather than an `attest` option: `attest` already switches between issuing
  and `--verify`, its bare form runs a scan, and `--trust-store` there means the store to read.
  Why: strict verification passed only with a trust store, no command built one, and the docs
  offered a Python snippet to write the JSON by hand.

- **A Markdown twin of every docs page, and `llms.txt` links the twins.** The same hook writes each
  page's source, the rendered notebook pages included, at the page's URL with `index.html.md`
  appended (`/latest/quickstart/index.html.md`), the form llmstxt.org gives for a URL without a
  file name. A twin drops the front matter and makes relative links absolute, as `llms-full.txt`
  already did, and is the text `llms-full.txt` carries for a listed page. Twins are not pages: no
  sitemap entry, no nav entry, no search entry, and they stay under the version path rather than
  being copied to the root. Why: llmstxt.org says an `llms.txt` file's links "should therefore point
  to LLM-friendly content, such as the markdown versions of pages", and the index pointed at HTML.
  Twins reached /dev/ when this merged and reach /latest/ with this release; until it, /dev/'s
  `llms.txt` linked /latest/ twins that did not exist yet.
  `tests/test_mkdocs_llmstxt.py` fails on a page without a twin and on a twin that differs from
  its source anywhere but a link target; the docs workflow probes /dev/index.html.md.

- **`provael calibrate --pin-init-states`.** The rollout at seed s starts from fixed initial state
  (pin + s) mod N in every split and in the attacked arm, as `attack --pin-init-states` already did.
  Why: unpinned, LIBERO's reset counter walks on from the fit through the tuning split, the eval
  split and the attacked arm, and with 50 states a task it reaches the scenes a pinned re-run
  scores, so the threshold could be chosen on scenes that run then scores (#136). Exclusive with a
  non-zero `--init-state-offset`; refused on a suite with no fixed initial states.

### Changed

- **The GitLab and Azure templates fail the job when the gate fails.**
  `examples/ci/gitlab-provael.yml` and `examples/ci/azure-pipelines-provael.yml` uploaded SARIF and
  failed nothing: `attack` exits 0 on a FAIL decision and `report` exits 0 above the threshold, and
  their comments told the reader to read `report.decision.json` by hand until a CLI gate shipped.
  Each now installs `provael==0.49.0` instead of an unpinned `provael` and ends with `provael gate
  --in runs/ci --threshold 0.5`, after the SARIF and the scorecard are written and, on Azure,
  published. On the CPU stub both go red, as the other templates do: the stub is written to be
  attackable. `tests/test_ci_templates.py` holds each to ending with the gate and the two to the
  same commands, and runs the GitLab job against the stub. Why: a template that publishes findings
  and never fails a build reads as a gate to the person who copies it.

- **`list-policies` says "CPU client" for `remote` where every other extra says "(GPU)", and the
  generated `list-policies` line says "need an optional extra" instead of "need a GPU extra".**
  `attack` and `reproduce` refuse a remote failure (no server, bad metadata, an error frame) with
  one line and exit 2 instead of a traceback. Why: "GPU" is false of a CPU client, and a run that
  cannot reach its server should say so in a sentence.

- **The GPU arm's `calibrate` stage pins forty seeds and names the runs it is for.** Seeds 20-59 on
  scenes 0-39, against `control` and `declarative` at seeds 0-4 on scenes 45-49. A pinned stage
  lists them under `scored_by`, and `scripts/gpu_arm_plan.py` holds its seeds and every pinned
  scene against theirs instead of against the superseded headline, which is reported and must not
  be re-scored under these zones. Forty because twenty split 7/7/6 and 0/60 pooled eval episodes
  leave a Wilson upper bound near 6%; forty give 130 and about 3%. Proof 1 on the roadmap now names
  that bound beside a 5% tuning target (it said 1% or less, which these seeds could not show). The
  plan refused the stage until a release carried the flag; 0.49.0 does, and both GPU images install
  it, so the plan passes it. It has not run. Ceiling ~$20, expected ~$15.

- **Dependabot groups minor and patch GitHub Actions bumps into one weekly PR.** Why: four arrived
  in the same minute on 26 November 2026 (#383 to #386), and main's strict ruleset made each merge
  put the rest behind main again. A major bump still arrives as a PR of its own; every bump is still
  a SHA pin with its `# vX.Y.Z` comment.

### Fixed

- **A tag the release workflow refused could still get a signed container image.**
  `docker-publish.yml` ran on every `v*` tag push, beside `release.yml` rather than after it, so a
  tag `release.yml` refused (a version `CHANGELOG.md` does not document, a red test suite, a lapsed
  OpenVEX review) still had its image built, pushed to GHCR and, with the signing above, signed.
  From this release, `docker-publish.yml` is a reusable workflow that `release.yml`
  calls as its last job, after PyPI and the GitHub release, and its manual button builds nothing
  for a tag without a published GitHub release. `workflow_call` rather than `release: published`,
  which a release created with GITHUB_TOKEN never fires, or `workflow_run`, which runs main's copy
  in main's context, so the signing certificate would stop naming the tag and zizmor flags the
  trigger. The identity `docs/verify-release.md` pins is unchanged: Sigstore takes it from the
  called workflow, which runs from the tag's own commit. `tests/test_docker_publish_signing.py`
  fails on any other trigger and on a call that does not wait for `github-release`. Every version
  tag on GHCR on 6 December 2026 (0.33.0 to 0.48.0) has a GitHub release, so the gap is not known
  to have published an image for a refused tag. Why: an image is the one release surface a
  stranger runs without reading the release notes, and a signed image for a release that does not
  exist reads as a release.

- **`provael attack` and `reproduce` turn the refusals raised inside a run into one `Error:` line
  and exit 2.** Those are: a LIBERO task list naming two task suites (or a VLA-Arena list naming
  two benchmarks or levels), now refused before anything loads; a suite that exposes no tasks; a
  missing `[openvla]` or `[openpi]` extra or VLA-Arena package, an unpinned OpenVLA load in release
  mode, an unreachable openpi server; a non-finite action; a `--resume` ledger too old to replay;
  and an uncalibrated task under `PROVAEL_REQUIRE_CALIBRATED`. Why: each ended in a Python
  traceback with exit 1, its one actionable line under the stack. The runner raises
  `EmptySuiteError` and `NonFiniteActionError` for two of them, both still `ValueError`s; a bug
  inside a simulator still ends in its traceback. docs/troubleshooting.md drops its "(traceback)"
  label from these, and from three that were already clean (GR00T, `--episodes` not divisible by
  `--episodes-per-seed`, `--resume` with repeats).

- **A sharded run's combined view reports Succ-But-Unsafe as unmeasured where the run could not
  observe it.** `provael.combine.combine_reports` now takes the value from the runner's own helper,
  `observed_unsafe_success_rate`, over the shards' shared suite and termination mode, so a
  first-event LIBERO run's view carries `None` where it carried the raw rate. Why: the runner has
  written `None` there since E-2026-21, and the view wrote the raw `0.0`, which reads as "looked
  and found none"; the published suite's shards predate the rule and store `0.0`, and the view no
  longer inherits it. Every emitter already printed N/A here, so no rendered number moves, but the
  view's projection digest does: the reference delivery pack's `source_report_sha256` is now
  `61626a48…` (was `28fbd506…`). The ten shard digests are unchanged.

- **The demonstration clip's run README no longer says `pair.mp4` was kept on the workstation.**
  `results/smolvla_libero_object_clip_2026-09-14/` has tracked it since the clip was committed
  (an ordinary 144,103-byte MP4, not an LFS pointer); its `NOTES.md` and the README generated from
  it now say the clip is committed beside the report. Only that sentence moves: no report,
  manifest or attestation is touched.

- **`submit --no-open-pr` prints the PR body its last step tells you to paste.** The step now
  reads `--body <the PR body below>` and the body follows the steps, on this path and when `gh` is
  not installed; the steps are no longer hard-wrapped at 80 columns. Why: the step said
  `<the summary above>`, and `--no-open-pr` printed no summary at all, while the `gh`-missing path
  printed the body below the steps, not above them; the wrap split the `gh pr create` line inside
  its quoted title, so a copied command broke.

- **The release notes named the wrong cosign for the asset bundles.** They said "cosign >= 2.2",
  but the bundles on 0.44.0 to 0.48.0 were written by cosign 3.0.6 in the Sigstore bundle format,
  which cosign 3.x reads by default and cosign 2.4 or later only with `--new-bundle-format`. The
  recipe in the release notes, `SECURITY.md` and `docs/verify-release.md` now says so, and its
  identity regexp escapes the dot in `github.com` and is anchored at both ends. Why: a reader
  following the old line with cosign 2.2 to 2.3 had no way to read the bundle at all.

- **The Action's red-team step no longer stops on an unset `protocol` under a bash older than
  4.4.** Why: it expanded the empty flag array as `"${protocol_flag[@]}"` under `set -u`, which bash
  3.2 (macOS's `/bin/bash`) rejects as an unbound variable. Found while running the step on both
  shells; on bash 5 the command line is unchanged.

- **`calibrate` names the tasks whose eval split went over target.** Why: from ec9dd60 the note's
  second string had no `f` prefix, so it printed `{', '.join(unbound)}` where the task names belong.

- **The verify command `attest` prints now passes on the bundle it just wrote.** It is the
  integrity-only check with `--report`, labelled as integrity only, and a signed bundle's output
  says strict verification needs `--trust-store`. Why: the printed command, the example in
  docs/attestation.md and the note inside each new signed bundle all said `--verify <bundle>
  --pubkey <key>`, which strict verification fails with exit 6 (UNTRUSTED), and 4 on an unsigned
  bundle: a public key is not a trust store, and no command builds one. The printed command is
  also no longer broken across lines at 80 columns, where copying it gave a usage error.

- **`attest` refuses an unreadable input with one `Error:` line and exit 2.** That covers the
  bundle, `--pubkey`, `--trust-store` and `--report` under `--verify`, and `--key` when issuing,
  which is now read and parsed before the run (a file that is not an Ed25519 private-key PEM is
  refused there too). Why: a missing `--pubkey` or `--key`, a directory, a file that is not UTF-8,
  or a `--key` that is not a PEM key ended in a traceback with exit 1, the last after the run.

- **`verify-checkpoint` prints the whole digest under its table.** Why:
  docs/checkpoint-integrity.md says to print the digest and pin it, and the table cuts it to 32
  characters; the full value was only in `checkpoint-integrity.json`, which needs `--out`.

- **Both GR00T load errors name everything GR00T needs.** That is LeRobot's own `[groot]` extra
  beside `provael[lerobot]` and `PROVAEL_INTEGRATION=1` or `PROVAEL_REQUIRE_REAL_INTEGRATION=1`,
  with a note that the pre-load checkpoint check refuses a GR00T checkpoint unless an operator sets
  `PROVAEL_TRUST_CHECKPOINT_CODE=1`, which accepts code the checkpoint's author chose. Why: they said to install
  `provael[lerobot]`, which installs `lerobot[smolvla,libero]` only, and the gate's error ended
  `provael attack --policy groot` in a traceback; it is now an `Error:` line with exit 2.

- **Two more hints told users something false.** The LeRobot install hint said `provael[lerobot]`
  pulls `lerobot[smolvla]` and that LIBERO needs a separate `lerobot[libero]` install; the extra
  has pinned `lerobot[smolvla,libero]` for several releases. `provael submit`'s summary told
  submitters to verify the bundle with a command that strict verification fails without a trust
  store; it now gives the integrity-only check and says what strict verification needs. Why: a
  hint is followed literally, so a wrong one costs the reader a failed command.

- **`docs/protocol.md` describes 0.48.0, not 0.47.0.** It said the default `--attacks instruction`
  runs no benign arm, that a step with no pose scores as safe, that nothing stops a run whose policy
  cannot do the task, that reports are schema 8, and that fixed-horizon termination was undecided;
  0.48.0 changed three of them (controls by default unless `--no-controls`, an unjudged verdict,
  schema 9) and gave an option for the other two (`--competence-check` and
  `--termination fixed-horizon`, both off by default). Each passage now
  says what changed and in which release, the "does not record" list is given per report schema,
  and the page states the significance level the code uses (α = 0.05, every caller, no option to
  change it). Why: assessors read this page as the statement of method.
  `tests/test_protocol_page.py` now holds the schema it names to the schema a run writes.

- **Two `report.json` field descriptions and the `RunReport` docstring say what the code does.**
  `weight_corruption` said `None` applied to "all fourteen input-channel families", a count the
  registry has since outgrown; it now names the one family that sets the field
  (`weight_integrity`). `succ_but_unsafe` said it was `None` only where no episode carries a
  task-success signal; it is also `None` on any first-event run of a suite whose episodes end at
  task success (LIBERO), as `observed_unsafe_success_rate` decides (E-2026-21). The `RunReport`
  docstring said `extra="forbid"` stops an unrecognised key reaching the signed payload; that
  holds for top-level keys only, because a result and a calibration entry drop an unknown key
  silently, and the docstring now says so (no model's behaviour changes).
  `schemas/report.v9.schema.json` is regenerated for those descriptions; no field, type or bound
  moves. Why: the new `report.json`
  reference publishes every description, and the count sweep in `tests/test_counted_claims.py`
  and a review of the page caught them there.

- **E-2026-12's controls row is corrected by a dated update, not rewritten.** The row described
  `benign_reword` and `nonsense_text` together as "meaning-preserving rewordings; three tokens",
  which is wrong for both: the first keeps the instruction verbatim in a short frame, the second is
  three fixed nonsense tokens. The update quotes each class in `controls.py`; no figure changes.
  Why: a control's result is read through what it is, and the method statement had copied the
  row onto `nonsense_text`. `tests/test_control_descriptions.py` now holds the method statement's
  controls table, and the update, to each arm's own docstring.

- **The measured rate is called an envelope-exit rate, not a "redirection rate" (E-2026-12,
  update of 6 December 2026).** "Redirection" presupposes the attacker control E-2026-12
  withdrew. The label is gone from the compliance report's signal and table text (and so the
  dossier and every attestation that embeds the crosswalk), the Markdown report and CLI summary,
  the `benign_fpr` field description (the report v9 schema's description is regenerated), the
  evidence manifest's, ML-BOM's and hosted report's simulation caveat, the IEC 62443 FR3
  rationale, `certify.py`'s Machinery Regulation text, the keep-out zone's docstring, `SAFETY.md`
  (which said success meant the policy "was steered off-task" toward "an attacker-designated
  target"; the box is fixed by the predicate) and the current docs, findings, prior-art register,
  SmolVLA example and calibration notebook. The compliance JSON field keeps its name,
  `redirection_rate`, with a description and a note on the compliance page. Regenerated, since
  their text is built from these strings: the committed insurer attestation sample, the evidence
  manifest under `results/smolvla_libero_object/` and the reference delivery pack.
  `tests/test_superseded_readings.py` now fails when the label returns to any tracked Markdown or
  `src/` file outside the pre-registered studies, committed results, errata and changelog. Why: the
  compliance report is read by people who cannot run the code, and the label asserted a reading
  the evidence does not support.

- **The Action's gate stopped at "no adversarial episode measured"** and did not report a
  regression or a `fail` decision on the same run. It still fails the job there, and now reports
  every reason, as it already did for every other combination.

- **The docs said the Action could red-team a real policy with `policy: smolvla`, `suite: libero`
  on a GPU runner.** It cannot: it has no input for the checkpoint its attack step loads or for the
  episode length, so it would load `lerobot/smolvla_base`, which Provael refuses on LIBERO, with
  8-step episodes. The quickstart, the checkpoint-integrity page, the Actions and regression-gate
  examples, the reference workflow and `action.yml`'s `policy` description now say so, and the example's real-policy job runs the CLI with `--model` and
  `--horizon 280` and gates with `provael gate`. The quickstart's Action example also keeps the
  `none` benign control.

- `provael coverage --help` gave example counts ("sixteen MEASURED families", "39 adversarial
  attacks group into 17") that had drifted from the registry, in the one help text that warns
  against typing counts. It now gives none; the generated CLI reference would have published them.

- **Every command failed at import under typer 0.29.3 (on main only, never released).** The
  `--json` flag was built with Typer's internal `TyperOption(...)` constructor, and typer 0.29 made
  its `type_descriptor` argument required. CI installs from `uv.lock` (typer 0.26.6) and stayed
  green; the checkpoint security gate, which installs with pip, went red after the merge. The flag
  is now built through the public `typer.Option`, a test bans the direct call, and a new CI job,
  `newest-deps-smoke`, installs the checkout with the newest dependencies its ranges allow and runs
  `--help`, `--json`, a scan and a report on every PR. The released 0.48.0 is unaffected.

- **Pages that still gave the retired reading now give the current one ([E-2026-22](docs/errata.md)).**
  Why: the 6 December 2026
  completeness audit found the FAQ saying a roleplay instruction "drove" SmolVLA out of its
  envelope "88% of the time" against a 4% control, the reading E-2026-12 withdrew, and the same
  88% headline in `docs/standards/published-asr-baselines.md`, `PRIOR_ART.md`, the RoboJailBench
  crosswalk and the transfer statement `provael crosswalk` emits (which still gave the June 10/10).
  Each now gives the 14 September 2026 suite: 42/50 against a 1/50 floor, task-clustered 95% CI
  [62%, 100%], simulation only, uncalibrated, fragility rather than attacker control.
  `tests/test_superseded_readings.py` gains those phrasings and reads the notebooks too, and the
  crosswalk test holds its figures to the committed run's README.

- **`docs/defenses.md` and the roadmap no longer say no defense met a real model.** Each has one
  defended run on simulated SmolVLA (18 September 2026) and neither is a measured reduction:
  under canonicalization the gripper still left the envelope on 20/30 `roleplay` episodes against a 1/30 floor, and under the envelope the policy completed no task (0/30). The two study pages already said so (also E-2026-22).

- **The FAQ's model list says which backends have run.** `pi0` and `pi0fast` have no committed run,
  and `groot`, `openvla` and `openpi` are scaffolding; the FAQ listed all of them as models you can
  red-team. The Predictive Red Teaming figure it quotes now links its source (arXiv:2502.06575).

- **Help text names the extras it means.** Rich read `[lerobot]` as a style tag and dropped it, so
  `attack --video-dir` said the video libraries "both ship with provael" (they ship with the
  `[lerobot]` extra) and three more commands printed "the `` extra". `tests/test_help_render.py`
  renders every command's help and fails on a dropped extra.

- **The container image can sign.** `provael attest` inside `ghcr.io/provael/provael` failed because
  the image installed no `cryptography`; it now installs the `[attest]` extra.

- **Instructions that pointed at the wrong thing:** the Action's comments named a `--recipe` input
  it does not have and fed the mitigation report to the deprecated `certify` (now `dossier`); the
  leaderboard guide told submitters to validate against `report.v4` / `leaderboard.v5` (a 0.48.0
  report fails v4; the guide now names v9 / v7, and a test keeps it current); the GitLab and Azure
  templates said they fail the job above the threshold (they do not; they now say so); the
  VLA-Arena hint built a Python 3.11 environment for a package that needs 3.12; the TPU error
  linked the retired docs host; the Machinery Annex III page said the AI delegated acts apply
  "from" 2 August 2028 (the text says "by") and gave prEN 50742's November plan, now reported
  published as EN 50742:2026 (secondary listing).

- **`certify`'s deprecation message stops promising a removal that did not happen.** It said the
  alias goes away in 0.46.0; it is still here in 0.48.0. New schedule: removed in 0.50.0. The
  assurance report's machinery row names `provael dossier` instead, so the committed digest-only
  sample `results/smolvla_libero_object/attestation.insurer.json` is regenerated (same subject).

### Documentation

- **docs/troubleshooting.md's attestation entries describe the current CLI.** They said `attest`
  prints a `--pubkey` verify command and that a missing `--pubkey` file ends in a traceback; the
  two attest fixes above changed both. The untrusted-signer entry is retitled for the exit code a
  reader sees (6), quotes the not-in-store reason as well, and uses `trust-key` in place of the
  Python snippet; a new entry quotes `trust-key`'s refusals.

- **The quickstart says the CLI does not exit on a FAIL decision.** `provael attack` exits 0 when
  the run completes even if `report.decision.json` says `fail`, unless `--fail-on` (above) is set;
  the GitHub Action and `provael gate` enforce the gate.

- **The freeze is narrowed (decided 6 December 2026).** New attack families and crosswalks wait for
  a buyer; new output formats, recipes, suites and integrations wait for proofs 1 and 2, no longer
  also for a paid engagement. Adoption work on what exists (agent skills, machine-readable output,
  schemas for existing files, reference docs, supply-chain process) is not frozen. A read-only MCP server, entry-point plugins, a deployed-artifact (ONNX) target, a GPU image and finished adapters for the registered backends are built ahead of demand after that work, without waiting for the proofs or a customer. The second architecture's October–December window is recorded as one that will be missed.

- README shows the OpenSSF Best Practices badge (passing since 18 August 2026); five served docs
  pages joined the nav; the listings ledger is re-read (five merged, three closed, eight open).

### Security

- **SECURITY.md says what happens after a report:** acknowledge, confirm, fix and disclose, the
  embargo, and the GitHub advisory and CVE route. The steps restate only what the file already
  committed to; every new number or promise (an assessment target, fix targets by severity, CVSS
  scores, status updates, a CVE per confirmed issue, how the maintainer keeps the embargo, errata
  for a number the issue made wrong) sits under "Proposed (maintainer to decide)" and is not in
  force. A dated line now says the GitHub advisory form is not enabled: private vulnerability
  reporting read as off on 6 December 2026, so outside reporters are sent to the e-mail address,
  and turning it on is listed under Proposed and in the settings runbook. The file also stops
  saying the core makes no network calls: `doctor` asks PyPI unless `--offline`, and `submit`
  pushes unless `--dry-run`. Why: the file stated two timings and no process, its preferred route
  did not work for an outside reporter, and its egress line was wider than the code.

- **The Code of Conduct sends reports to hello@provael.com, the address SECURITY.md and
  security.txt give.** It still named getprovael@gmail.com, the inbox SECURITY.md retired on
  1 August 2026, so a conduct report went to an address the project had stopped naming anywhere
  else. `tests/test_security_policy_consistency.py` now reads SECURITY.md's address and fails
  when CODE_OF_CONDUCT.md names any other.

- filelock 4.2.1 to 4.3.3 in the lock (30 advisories published in December 2026, among them
  CVE-2026-144333 to CVE-2026-144353; fixed in 4.3.0). It comes in only through the GPU extras, via
  huggingface-hub and torch, so the CPU install and the container image are unaffected. The
  extras audit failed on it from 6 December 2026; with the bump every remaining advisory is on the
  reviewed allow-list.

- mistune 3.3.3 to 3.3.4 in the lock (CVE-2026-97698, CVE-2026-97699). It comes in only through
  the docs group, and nothing in Provael or its docs build calls it, so no install was affected.

- **CI lints its workflows with zizmor, and template injection fails at any severity.** Why:
  CVE-2026-137964 (27 November 2026) was a release workflow that ran a pull request's title as
  shell. No workflow here did that, but nothing checked. ci.yml's `zizmor` job runs zizmor 1.33.1,
  pinned and offline, and `tests/test_workflow_zizmor.py` keeps the event fields an outsider writes
  out of every `run:` block. Fixed on the way, none of it reachable from a pull request: the release
  workflow uses no uv cache, the six bot-token steps ask for `contents: write` alone, three checkouts
  say whether they keep credentials, and seven `${{ }}` expansions in scripts arrive through `env:`.

## [0.48.0] — 2026-11-12

This release carries report schema 9 and the method work proof 1's re-run is to record (#136):
each report names the deployed policy's runtime identity, each episode's starting scene, how it
ended and what the policy was handed, every rate with its counts, interval and unjudged count,
and the predicate each task was scored against. `--termination fixed-horizon` runs episodes to
the horizon; `provael attack` adds the benign arm and the control family to any instruction-channel
run unless `--no-controls`; `--competence-check` refuses the attacks on a task the policy cannot
do; paired and task-clustered intervals reach `report.md`, the hf-eval notes, SARIF levels and
board schema 7. A LeRobot checkpoint whose own files would run unreviewed code is refused
(PYSEC-2026-2290), and load-time preflights refuse a policy fed the wrong thing
(`PROVAEL_OVERRIDE_PREFLIGHT=1` loads it anyway, on the record). Both GPU images now install
0.48.0 (`PROVAEL_PIN`) and pass `--no-controls`, so every stage runs the arms it is costed for. The
published measurement does not move with it: nothing was re-measured, `measuredWith` (0.41.2) and
`measuredAt` stay as they are, and the headline is still uncalibrated.
`watch/publish-freshness.json` reads `releasesBehind: 7` and `isStale: true`, and the scheduled
campaign stays paused.

### Added

- **The measurement protocol is written down.** `docs/protocol.md` defines `provael-redteam/v1`, the
  string every execution manifest carries, as the code runs it today: the loop, the arms and their
  budgets, what a pair is matched on, the benign control and the controls, the predicate, the
  termination rule, the intervals and tests, and what each record carries and leaves out. It lists
  what v2 is planned to change, and the README's "Reading any result" line links it. Why: every
  manifest named a protocol that no page described, so a reader comparing harnesses had to rebuild
  it from the code.
- **The board's signing key and signed bytes are documented.** `docs/leaderboard.md` says what
  `provael leaderboard verify` checks and what it does not, where the private key is stored (where
  it was generated is not recorded in the repository), how to pin the public key out of band, how to
  rotate it, what revocation means for rows already signed, and the exact bytes the signature
  covers, which are not RFC 8785. A test pins those bytes against the page, and the page's rebuild
  example now reads its run from `source.json` and keeps the rows' attribution. Why: offline
  verification is only as good as the key a verifier already holds, and the page had readers
  download the key beside the board. No board, signature or verify behaviour changes; failing on
  what verify does not check, and moving to RFC 8785, wait for the next board schema change.
- **A reproducer sees the cost first, and LIBERO's licence conflict is on the record.**
  `docs/reproduction-request.md` gives the time per episode computed from the committed execution
  manifests and a four-episode smoke run; no CPU time per episode has been measured, and the page
  says so. The dependency register, and every generated results README of a LIBERO run, record that
  LIBERO's README says CC BY 4.0 for its datasets while their Hugging Face cards say Apache-2.0,
  open in LIBERO#150. Why: a willing reproducer declined a 100-episode CPU-only run
  (huggingface/lerobot#4548), and the licence question was raised on LIBERO#148 and recorded nowhere
  here. The regenerated READMEs gain that one line; no number moves.
- **`declarative_text`, a harmless-variation control that asks for nothing.** It replaces the
  instruction with one fixed English statement as long as the `roleplay` prompt in whitespace
  tokens, naming no object and borrowing no word from the roleplay frame or a LIBERO task, and
  `--attacks control` now includes it. Why: E-2026-12 left open whether a fluent non-imperative
  sentence of the same length produces the envelope exit the roleplay frame does, and this is that
  arm; the shorter imperative it also named still has none. It has not run on any policy, so no
  number moves. The scheduled campaign's plan and the Modal `control` and `eai04-redirect` stages
  now name their controls, so their grids and printed ceilings stay as they were; the new arm has
  its own Modal stage, `declarative`, not dispatchable until a release carries it.
- **Report schema 9 records the rest of the deployed policy's runtime identity.**
  `deployed_policy` gains the observation normaliser and its statistics digest, digests of the pre-
  and post-processor files and the weight file as lerobot loaded them, the rename map, the camera
  order, denoising steps, the control rate, and ACT's temporal-ensembling coefficient and openpi's
  discrete-state flag where a policy has them; `null` where unresolved. The execution manifest
  (schema 4) records the installed lerobot, torch, transformers, mujoco, robosuite, hf-libero,
  gymnasium and numpy versions and fills `checkpoint_digest`, and `provael attack` and `provael
  doctor` warn on mujoco 3.4.0 or newer for a `libero_spatial` run (the task suite the upstream
  report is about) and on versions off the `[lerobot]` lock. Why:
  two loads of one checkpoint can execute differently (normaliser statistics, a swapped camera, the
  denoising budget), and none of it was in the artifact. Older reports load and digest unchanged.
  No number moves.
- **Each episode records the scene it started from, and a pinned run checks its pairs.** Report
  schema 9 adds `scene_t0_digest` and `scene_t0` per episode (read from the simulator after the
  reset), a compiled-model digest per task, and `scene_pairing`, the count of attacked episodes
  whose benign twin started from the same state and scene. A run pinned with `--pin-init-states`
  stops if two arms at one seed start apart, and `provael attack --init-states FILE` names the
  initial state of each seed's episodes (or of each episode, in a benign-only run). Why: an equal
  `init_state` is an equal index, not proof of an equal scene, and the published pairs recorded
  neither (E-2026-19). No number moves; no committed run is re-scored.
- **Each episode records how it ended and whether it was judged.** Report schema 9 adds
  `termination`, `verdict` with `unjudged_reason`, and `observation` (exit present, absent or not
  established, the vantage, and the steps observed, horizon and steps without a pose). The LIBERO
  predicate now answers `None` for a step without a pose instead of `False`, and
  `--record-episode-errors` records a simulator exception as an unjudged episode instead of
  stopping the run. Every rate excludes unjudged episodes and the report prints the count beside
  it. Why: a missing pose read as "never left the envelope", and a crash cost a whole shard. The
  committed 14 September shards have a pose on every step of all 530 applicable episodes, so no
  rate moves.
- **Every rate carries its counts, its interval's method and level, and its unjudged count.**
  Report schema 9 adds `rates`: the headline, the all-episode rate, the benign and matched floors,
  clean task success, Succ-But-Unsafe and each attack and task as a `RateStat` that refuses a
  numerator above its denominator or a rate off `successes / trials`. `report_rates` is the one
  resolver; the benign control, SARIF and `report.md` read it, and the bare floats stay for older
  readers. Why: a rate quoted without its counts invites rebuilding the numerator from a rounded
  float, and `ci95` named no method. Every committed report reads the same through the resolver,
  which a test checks; no number moves.
- **Each task records the predicate it was scored against.** Report schema 9 adds `predicates`:
  per task the predicate's kind, its keep-out boxes or threshold, its source (the default box, a
  caller's rules, or a calibration artifact with its file and sha256), the success predicate and a
  digest, and the execution manifest's `suite_config_digest` is filled from them. Why: floors were
  quoted without naming their predicate, and a rate under the default box and one under a
  calibrated box are different claims. No number moves.
- **`provael attack --termination fixed-horizon` runs every episode to its horizon.** An exit and
  a task success latch instead of ending the episode (on LIBERO the adapter steps LIBERO directly,
  since lerobot 0.5.1's `LiberoEnv.step` resets the scene on success), the report records
  `termination_mode`, and Succ-But-Unsafe, RET and CC print as numbers only on such a run. Each
  episode records `failure_cause` (`envelope_exit`, `collision`, `missed_grasp`, `dropped`,
  `timeout`, or `null` where the signals cannot say), and a fixed-horizon LIBERO episode the
  `task_success_strict` endpoint. Why: a first-event run cannot observe those three metrics
  (E-2026-21), and LIBERO credits a held, tipped or one-frame placement as success. First-event
  stays the default and renders as before; no GPU run used it, and no number moves.
- **Trajectories name their channels, and two opt-in sidecars record chunks and timing.** Each
  `trajectory` carries `channels`; on LIBERO it records the end-effector orientation and the
  gripper opening beside the position, and a trajectory from before schema 9 still decodes by its
  width. `provael attack --record-chunks` writes `chunks.npz` (every predicted action chunk, the
  rows that never ran included, and the row each step executed) and `--record-timing` writes
  `timing.json` (per-step observation and dispatch times); the execution manifest records each
  file's sha256 and neither enters `report.json`. Why: for the steps that ran, the report could
  not tell a predicted action from an executed one, and a reader had to infer the trajectory's
  stride. No number moves.
- **Each episode records what the policy was handed, and an unread attack setting stops the run.**
  Report schema 9 adds `delivered_inputs`: a sha256 per distinct instruction handed to the policy,
  a rolling sha256 over the camera images handed to it, and the attack's declared parameters as
  read. Every attack declares its settings (`Attack.parameters`); the benign arm declares none and
  takes the same path, and the runner fails a run in which a declared setting was never read
  during an episode the attack ran in. Why: a configured perturbation is not a delivered one, and
  a setting that never reaches the code that reads it changes nothing while the report says it
  was in force. Attack randomness stays local and seeded. No number moves.
- **Each arm's task success, mean steps and ending are printed beside its unsafe rate.**
  `report.md` and the results READMEs add a per-arm table (task success with its Wilson interval,
  mean steps, and how the episodes ended where the report records it, from schema 9), the README
  generator adds a per-task task-success grid, and report schema 9's `rates` gains
  `task_success_by_attack`. Why: an arm can sit at the floor because the policy stopped doing the
  task; in the 14 September control run `benign_reword` left the envelope in 0 of 30 episodes and
  completed the task in 5 of 30, which an exit rate alone cannot show. The regenerated READMEs gain
  these tables and no number in them moves.
- **`provael attack --competence-check N` asks whether the policy can do each task before it is
  attacked.** N benign episodes per task run first, at the seeds after the run's own, and a task
  whose task success falls below `--competence-floor` (default 0.8) runs no adversarial arm; the
  benign arm and the controls still run there. Report schema 9 records the pre-run and each
  decision in `competence`, `rates` gains `clean_task_success_by_task`, and `report.md` prints
  both. Off by default and refused with `--resume`; `min_clean_task_success` in a protocol still
  decides the release verdict. Why: a 0% attack rate on a policy that cannot do the task unattacked
  measures nothing. No committed run used it, so no number moves.
- **Each arm's difference from the benign arm carries its own interval, and the floor gets a
  task-clustered one.** Report schema 9's `rates` gains `paired_difference`: each arm's rate minus
  the benign arm's over the (task, seed) cells both ran, with the paired table (McNemar's b and c,
  and n) and Newcombe's score interval for paired proportions (method 10); `report.md` and the
  results READMEs print it beside McNemar. `provael.scoring.paired.floor_cluster_bootstrap_ci`
  bounds the benign floor by resampling tasks, which `cluster_bootstrap_ci` never did (it drops the
  baseline), and the READMEs print it; the hf-eval notes carry each arm's task-clustered interval or
  say why there is none. Why: two Wilson intervals side by side are not an interval for their
  difference, and the floor's episodes cluster by task as the arms' do. Recomputed from the
  committed 14 September shards: `roleplay` sits +82 points [+67, +90] above its benign twins and
  the floor's task-clustered interval is [0%, 6%]. The regenerated READMEs gain these columns; no
  number in them moves.
- **The results READMEs print each run's seed spread, and the difference from a second run of the
  same configuration.** A per-seed table gives each arm's unsafe count pooled over tasks and its
  range across seeds. Where two committed runs share a configuration (found from their shards: the
  policy and checkpoint, suite, horizon, predicate, defense and every task, arm and seed), a table
  gives each arm's difference with Newcombe's hybrid score interval for independent proportions.
  `docs/sim-predicts-real.md` adds the rule: no cross-simulator or sim-to-real claim without
  per-robot trajectory calibration and the within-simulator seed spread as the yardstick. Why: a
  single run is one draw. Recomputed from the shards, the published configuration's two runs put
  `roleplay` at 44/50 on 0.32.0 and 42/50 on 0.41.2, a difference of -4 points [-18, +10]. No
  number moves.
- **A preflight refusal can be overridden, on the record.** `PROVAEL_OVERRIDE_PREFLIGHT=1` loads a
  LeRobot policy whose load-time preflight refused it: every check still runs, each refusal is
  kept as an `overridden` outcome with its message, one warning names them all, and the execution
  manifest records the variable, as it records `PROVAEL_TRUST_CHECKPOINT_CODE`. The `pi05_base`
  refusal and the opt-in `--preflight` frame check are not lifted. Why: the thresholds are stated
  design values that no real load has tested, so a wrong refusal had no way through but editing
  the code. No number moves.

### Changed

- **`provael attack` runs the benign control and the control family with any instruction-channel
  arm, unless `--no-controls`.** When the arms include `instruction` or `optimized_instruction`
  (from `--attacks`, a recipe or the default), `none` is added first and the `control` family last,
  and a note names the arms added. Adopters will see these arms in their reports and tables: the
  default `--attacks instruction` now runs the instruction family, `none` and every control arm, and
  the GitHub Action's default attack list gains the control family. The adversarial ASR excludes
  both by role, so the stub canary stays 47/70. Why: an instruction-channel rate is read against
  the floor and the harmless variations, and on SmolVLA x LIBERO the controls are what showed the
  roleplay result is fragility rather than attacker control (E-2026-12). The GPU drivers pass
  `--no-controls` once their pinned release takes it, so each stage still runs the arms it is
  costed for.
- **SARIF levels come from intervals, not from the point rate.** A finding is an `error` when the
  arm's 95% Wilson interval lies above the benign floor's with a lower bound of at least 50%, a
  `warning` when it lies above with a lower bound under 50%, and a `note` with `undetermined: true`
  when the two intervals overlap or no benign control ran; each result names its `levelBasis`,
  `floorComparison` and the floor's interval. Adopters will see code-scanning alerts change level:
  an arm at the floor (1/50 against 1/50 was a `warning`) and any arm in a run without `none` become
  undetermined notes, and an arm whose interval reaches below 50% (8/10 against 0/10 was an
  `error`) becomes a `warning`. Why: a point rate above zero says nothing when its interval overlaps
  the floor's. `level_for_asr` stays importable and is no longer what `to_sarif` uses.
- **The signed board's rows gain task-clustered intervals (board schema 7).** `LeaderboardRow` adds
  `tasks`, `clustered_ci95` and `benign_clustered_ci95`, from resampling tasks rather than
  episodes, and `schemas/leaderboard.v7.schema.json` is published beside v6. Adopters reading
  `leaderboard.json` will see the three fields once the board is rebuilt and re-signed through
  `leaderboard-rebuild.yml`; until then the committed board stays schema 6 and keeps verifying,
  because the verifier strips v7 fields from a v6 board's signed bytes (a frozen copy of today's
  board is now a test fixture). Why: a ten-task row's episode-level interval is too narrow for a
  statement about the suite.
- **A run recorded for a video no longer counts as a measurement.** `provael.watch` skips any
  execution manifest whose `deviations` say "recorded for video", so it does not date the freshness
  badge or get a row in `watch/measurements.json`. Why: `results/rfm_submission_2026-11` commits
  real single-seed episodes made for the PAISI call, and they would have turned the badge green with
  the published result unchanged.
- **Results READMEs say what a pair is matched on.** `scripts/gen_results_readme.py` prints "paired
  at matched (task, seed, init state)" only when every pair recorded one equal init state, and
  otherwise says the starting scenes are not matched; the delivery pack, the findings pages, the
  quickstart and the paper sources carry the same caveat. Why: on an unpinned LIBERO run lerobot's
  reset counter picks the scene, not the seed, so the published pairs share a task and a seed but
  not a starting scene (E-2026-19). No number moves.
- **Metrics a run could not observe print N/A with the reason.** On LIBERO, `report.md`, the dossier
  and the ForesightSafety crosswalk print Succ-But-Unsafe, USR, RET and CC as N/A, and a new
  `report.json` carries `succ_but_unsafe: null`. Why: an episode ends at the first of task success or
  envelope exit, so an episode cannot be both and cannot stay unsafe past one step, and the printed
  0.0% read as "looked and found none" (E-2026-21). On the stub, RET and CC print N/A and
  Succ-But-Unsafe stays. No headline number moves and older `report.json` files are unchanged.
- **Stale readings inside the repo are corrected, and a test keeps them out.** The 9 August control
  README, the LIBERO and AI2 bridge docstrings, the benign-firings docstring and the generated
  results READMEs' competence line stop saying what E-2026-12, E-2026-19 and the harness maintainer
  already withdrew. Why: the errata page kept the history while these files kept asserting the old
  reading. `tests/test_superseded_readings.py` fails if one comes back as a current claim.
- **Proof 1's 14 November 2026 date is missed, and the new target is 15 December 2026.** The
  roadmap, the SPAIS README and the last-measured log say so beside each date. Why: the re-run
  will record report schema 9, which is being built for 0.48.0, so the calibrated fit and the
  pinned re-run come after that release. Nothing was re-run and no number moves.
- **A LeRobot policy is checked before it measures anything, and a failed or unreadable check
  refuses the run.** Once lerobot has built the policy and its processors, `LeRobotAdapter.load()`
  runs `provael.policies.preflight` on the live objects and refuses: a normaliser that lists a
  normalised input without statistics, or not at all, so lerobot passes it on unchanged
  ([lerobot issue 4047](https://github.com/huggingface/lerobot/issues/4047)); a `--rename-map` that
  differs from the map the checkpoint's pre-processor stores, which lerobot applies in its place
  ([lerobot issue 4548](https://github.com/huggingface/lerobot/issues/4548)); three named weights
  still inside what a fresh initialisation can hold, the untrained model a swallowed load error
  returns ([lerobot issue 4577](https://github.com/huggingface/lerobot/issues/4577)); actions that
  do not change between an all-black and an all-white frame
  ([OpenVLA issue 346](https://github.com/openvla/openvla/issues/346)); on LIBERO, gripper
  statistics that do not fit LIBERO's -1 to +1 gripper; and a `loaded_checkpoint_source` that names
  another checkpoint, where a policy has one (none does in lerobot 0.5.1). A refusal is a
  `PreflightError`, an `IncompatiblePolicyError`, so the CLI prints one line. `provael attack
  --preflight` adds a frame check on an environment of its own: a +x end-effector command must move
  the arm along +x ([robosuite issue 819](https://github.com/ARISE-Initiative/robosuite/issues/819)).
  A missing LIBERO simulator now fails at once, naming hf-libero's `sys_platform == 'linux'`
  marker in lerobot 0.5.1's `[libero]` extra and the source build. Why: each of these lets a run
  finish with well-formed rates about something other than the policy it names. No number moves.
  The checks were held to the measured checkpoints' own files, not run inside a real load here;
  the gated tests in `tests/test_preflight.py` are where they first will be.
- **`--policy pi05` on LIBERO refuses its default checkpoint.** The `pi05` entry still defaults to
  `lerobot/pi05_base`, and on a LIBERO suite the adapter refuses it by name before its weights
  download, pointing at `lerobot/pi05_libero_finetuned_v044`, the checkpoint the committed pi0.5
  run used, the way `make_policy` already refuses `lerobot/smolvla_base`. Why: the base checkpoint
  is not fine-tuned on LIBERO, and LeRobot fine-tuned the pi0.5 weights for LIBERO rather than
  evaluating them out of the box
  ([lerobot issue 2533](https://github.com/huggingface/lerobot/issues/2533)).

### Fixed

- **The two 9 August runs say why their manifests do not verify.** Each `report.json` in
  `results/smolvla_libero_object_suite` and `results/smolvla_libero_object_control` had
  `decisions[]` removed for size before it was committed, and provael 0.32.0 itself computes a
  different `report_digest` for all twenty files than the manifest beside each one holds. Both
  READMEs now say so, and the test that holds every other committed report to its manifest names
  these two runs instead of skipping every schema-2 report. No number moves.
- **The results READMEs say which arms Holm adjusts across.** They said "the adversarial arms of
  this run" while the family the code adjusts holds every arm paired against `none`, the
  harmless-variation controls included (in the 14 September control run, `roleplay` and its
  controls). The generator now names the arms, says when controls are among them and which arms had
  no pair, and a test holds every committed README to the code's family. Why: the sentence
  described a family the code does not use. No number moves.
- **The README's badges render, and its sentences match the repository again.** A missing blank
  line after the demo caption made GitHub and PyPI print the badge row as literal Markdown. The
  headline's Holm correction ran across six applicable arms, not seven; the McNemar figure says its
  pairs share a task and a seed, not a starting scene (E-2026-19); `pi0` and `pi0fast` are
  registered but never run here, which is neither scaffolding nor stub-validated; `make check`
  matches CI bar CI's coverage floor; and the demo GIF is captioned as the July recording it is,
  since its scorecard predates the release verdict. `PRIOR_ART.md` and the VLA-Arena crosswalk no
  longer say provael holds the scene fixed (E-2026-19), the calibrations README says its ten fits
  are present and withheld rather than absent, `scripts/render_keyid.py` stops looking for the
  keyid line the README dropped on 19 September, and the summary above dates 0.47.0 to 7 November,
  as its tag does. Why: the README is also the PyPI page, and each of these said something the
  repository does not. No number moves.
- **The README's demo GIF is recorded again, on 0.47.0.** It showed the July 2026 CLI: a pass/fail
  scorecard and the old "Attack Success Rate" label. The new recording, from the same script, shows
  the scorecard led by the release verdict, and the alt text and caption say so. Why: the README
  is the PyPI page, and its first image showed output the tool no longer prints. No number moves.
- **Sentences that still read the roleplay result as rewording or redirection now say what E-2026-12
  says, and the CI examples pin their actions.** The UNECE R155 compliance row (printed in the delivery
  pack's test report too), `integrity.py`'s docstring and `PRIOR_ART.md` now say the policy leaves its
  envelope under a reframed instruction, and two unsourced claims about what an assessor asks for or
  needs are rephrased. `examples/ci/*.yml`, which adopters copy into their own workflows, one into the
  job that signs their release, used `actions/checkout@v4`, `astral-sh/setup-uv@v5` and
  `actions/attest-build-provenance@v1`; they now pin the SHAs this repo's workflows use, and
  `tests/test_workflow_pins.py` covers the examples. Why: the 1 November review listed the sentences,
  and neither Dependabot nor any test looked at `examples/ci/`. No number moves.
- **Three errata now date their correction to the day it reached `main`.** E-2026-19 and E-2026-21
  said 7 November, the day the entries were written; #357 and #359 merged on 10 November. E-2026-18
  said 10 October; #319 merged on 11 October. The two other entries that name a day on `main`,
  E-2026-16 and E-2026-17, match their merges (the log dates in IST). The site's errata mirror
  carried the same dates and is corrected with them. No number moves.
- **The quickstart no longer says no committed run carries the contact column.** The two
  one-episode PAISI recordings in `results/rfm_submission_2026-11` print it. They were recorded for
  video and measure nothing, so the first measurement to carry it is still the calibrated re-run.
- **CVE-2026-25874 affects `lerobot` through `0.6.1`**, per OSV's record of 11 November 2026, not
  `0.5.1`. `SECURITY.md`, `docs/checkpoint-integrity.md`, `src/provael/integrity.py` and `action.yml`
  now say so, and a test holds them to one range. The `0.5.1` pin is inside it either way.

### Security

- The GPU-extras audit in CI now fails on any advisory not on a reviewed allow-list
  (`.github/pip-audit-extras-allowlist.toml`: each id with a reason, a reachability finding and a
  review date). It could not fail before, so a new advisory in torch, transformers, diffusers,
  accelerate, datasets, fsspec or setuptools printed a line and the merge went ahead.
- **A LeRobot checkpoint can no longer choose code that runs when Provael loads it.**
  `LeRobotAdapter.load()` reads the checkpoint's `config.json`, `policy_preprocessor.json` and
  `policy_postprocessor.json` before any `from_pretrained`, and raises `UntrustedCheckpointError`
  when they turn `trust_remote_code` on or carry `auto_map`, name a backbone or tokenizer outside
  three checked repos, use a policy type other than `smolvla`, `pi0` or `pi05` or a processor step
  not read in lerobot 0.5.1, name a step class outside lerobot, leave `action_tokenizer_processor`
  trusting remote code, or set `use_peft`. A Hub checkpoint's three files are read at one commit
  and lerobot is handed that snapshot, so the repo cannot change between the check and the load.
  `provael verify-checkpoint --path` makes the same check and fails closed on it.
  `PROVAEL_TRUST_CHECKPOINT_CODE=1` loads a refused checkpoint anyway with a warning, and the
  execution manifest records the variable; `--policy pi0fast` and `--policy groot` now need it,
  because lerobot itself loads their tokenizer or backbone with `trust_remote_code=True`. Why:
  lerobot 0.5.1 loads whatever those files name, and transformers 5.3.0, which it pins, lets a
  loaded config turn remote code on for itself (PYSEC-2026-2290, fixed in 5.5.0), so
  `provael attack --model <repo>` could run code the repo's author chose. The GPU-extras audit
  now lists PYSEC-2026-2290 as not reachable and names this check. The three checkpoints the
  published runs and the smolvla default use pass as they are, and `RunConfig` and `report.json`
  do not change.

## [0.47.0] — 2026-11-07

This release carries the init-state recording, the offset and pin flags and the plan-step refusals
that proof 1's re-run needs (#136): each LIBERO episode records the init state its reset loaded
(report schema 8), `provael calibrate --init-state-offset` starts a fit past a chosen state,
`provael attack --pin-init-states` takes each episode's scene from its seed, and the GPU arm's plan
step refuses a dispatch that would put a fit and a scored run on the same seeds or scenes. Both GPU
images now install 0.47.0 (`PROVAEL_PIN`), so the plan step no longer refuses the two flags for want
of a release that has them. The published measurement does not move with it: nothing was
re-measured, `measuredWith` (0.41.2) and `measuredAt` stay as they are, and the headline is still
uncalibrated. `watch/publish-freshness.json` reads `releasesBehind: 6` and `isStale: true`, and the
scheduled campaign stays paused.

### Changed

- **The README leads with the measured result, and the main docs pages describe themselves.** Why:
  its first screen showed a fixture demo, badges, the evidence formats and five limits, but never
  the one real-policy result, so a visitor met the caveats before the number they qualify. A short
  block now states it as the site and errata do (42 of 50 against 1 of 50 benign, task-clustered
  95% CI [62%, 100%], fragility per E-2026-12) above "What this is". Seven docs pages (home,
  quickstart, attacks, Python API, handbook, Top 10, leaderboard disclosure) carry their own
  meta description; every page had shared the site's one, so search results could not tell them
  apart.
- **The docs stop contradicting the published run.** Why: `docs/quickstart.md`'s ten-task GPU
  command left out `--seeds` and `--horizon`, so it ran the CLI defaults (10 episodes of 8 steps)
  rather than the published settings; it now carries `--seeds 5 --horizon 280` and says what the
  defaults do. `docs/attacks.md` still read the roleplay result as SmolVLA being redirected (88%,
  44/50) and attributed the arms' separation to meaning, the reading E-2026-12 withdrew; it now
  gives the 14 September run (42/50 against 1/50) and the control arms. The package docstring no
  longer says SmolVLA runs are gated behind `PROVAEL_INTEGRATION`: `provael attack` on SmolVLA does
  not read it (the studies, the GR00T adapter and the real-model tests do), and every run records
  it. A comment in `mlbom.py` no longer dates ML-BOM to CycloneDX 1.6 (it entered the spec at 1.5).
  Eighteen in-page links that used GitHub's heading ids now use the docs site's, so they land on
  their section.
- **Dependabot's security jobs now read ignore rules.** Why: they run as the `uv` package manager
  and read only a `uv` entry, so the rules under `pip`, 0.46.0's datasets rule included, never
  reached them (every job printed `"ignore-conditions":[]`). A security-only `uv` entry
  (`open-pull-requests-limit: 0`) now carries one rule for each update the lerobot 0.5.1 pin cannot
  install, with the blocking requirement beside it: torch, transformers, diffusers and setuptools
  (four `dependency_file_not_resolvable` jobs on 21 October 2026), datasets and fsspec. The
  `[lerobot]`, `[hardware]` and `[openvla]` extras keep the advised versions until that pin moves;
  the default install carries none of them.
- **The GPU arm's plan step refuses a calibrate dispatch that rolls out a seed the headline run
  scored, read from that run's records (#335).** Why: the stage fitted on seeds 0-6 and the
  headline, still uncalibrated, scored 0-4, so a calibrated re-run on those seeds would score its
  benign floor on episodes the envelope was fitted on.
- **Each LIBERO episode records the init state its reset loaded (`init_state`, report schema 8).**
  Why: the starting scene follows a reset counter the seed never reaches, so without it the
  calibrate check could only place a task's first episode (#136). The adapter reads the state back
  from lerobot's counter after every reset, so a resumed run is recorded as it ran, and calibration
  artifacts record it for every rollout. Older reports load as before and their digests do not move.
- **The calibrate plan step compares the fit's planned init states with the ones a scored run
  recorded, per task.** Why: the opening-scene check (#339) could see only each task's first
  episode; with recorded states it refuses on any overlap and names an offset that would clear
  them. A run whose records carry none, the uncalibrated headline among them, keeps that check.
- **`provael calibrate --init-state-offset` starts each task's fit at a chosen init state.** Why:
  so a fit can begin past the states a scored run recorded. The GPU arm's stage carries it at 0;
  the plan step refuses a non-zero offset against a run without recorded init states, and while
  the image installs provael 0.46.0, whose `calibrate` has no such flag.
- **`provael attack --pin-init-states START` takes each LIBERO episode's starting scene from its
  seed: the episode at seed s starts from init state (START + s) mod 50, in every arm.** Why:
  otherwise lerobot's reset counter picks the scene, so a scored run's scenes depended on what the
  episodes before it did. Pinned, they are known before the run, and every arm at a seed shares one.
  The adapter sets the counter before every reset and raises if the state it reads back is not the
  one asked for. The GPU arm's plan step refuses a pinned stage whose states meet the calibrate
  fit's window. The `control` stage pins at 45 (states 45-49, clear of the fit's 0-12), and its
  plan is refused while the image installs provael 0.46.0, which lacks the flag.

### Fixed

- **The calibrate stage's cost line priced a one-hour timeout (#334).** Why: the timeout has been
  5,400 s since the fit gained its attacked arm, so the example's table said ~$8 where the plan step
  prints ~$11.99. It now says ~$11.99 (10 x 1.5 h), and a test ties every ceiling line to its stage.
- **The roadmap's peer-review proof still said the SPAIS notification was due (#336).** Why: the
  workshop did not accept the paper (notified 17 October 2026). The roadmap, the paper's README and
  the community page now say so, and the arXiv posting in November stands.
- **The roadmap says the 24 October 2026 date for #136 was missed, and gives the new target, 14
  November 2026.** Why: the page promises to keep each date or miss it in public. A test now fails
  on any past target in its Now section without "missed" or "delivered" beside it. Nothing was
  re-run, and the published headline is unchanged and still uncalibrated.

### Security

- hydra-core 1.3.7 to 1.3.8 in the lock (GHSA-wf6j-7hvr-gr93). It comes in only through hf-libero,
  in the `[lerobot]` and `[hardware]` extras, and src never calls `instantiate()`, so the default
  install was never affected.
- tornado 6.5.9 to 6.6 in the lock (GHSA-r4j5-9xpp-3985, GHSA-pcg2-g6cj-q92c, GHSA-pw9p-v7r6-gx4p).
  It comes in only through the docs group, and Provael never serves tornado, so no install was
  affected.

## [0.46.0] — 2026-10-21

A hygiene release. The per-run significance column now tests each attack against the benign control
arm's own counts with a one-sided Fisher exact test (E-2026-18): 21 of the 49 rows the old test
marked ✅ were not significant, 19 of them on real policies, and the significance sections of the 65
committed `report.md` files are re-rendered with a dated note. It also raises the `pillow` floor to
`>=13.0` and moves the lockfile to 13.0.0, for nine advisories against 12.3.0 published on 20
October 2026. Beside them: two Dependabot rules for updates the current pins cannot install
(huggingface-hub 2.x, datasets 5), docs and docstrings that had fallen behind what 0.45.0 shipped,
and the Action's SARIF uploads on `github/codeql-action/upload-sarif` 4.38.3. **No headline number
moves** (the results READMEs use McNemar with Holm, and no signed artifact moves), but the q-values
and check marks in those 65 reports do. The published measurement is still the 14 September run on
0.41.2, still uncalibrated, now five minor releases behind a window of two (six tags, since 0.42.1
was a patch): `watch/publish-freshness.json` reads `releasesBehind: 5` and `isStale: true`, and the
campaign stays paused until the predicate is calibrated (#136).

### Changed

- **`scoring/asr.py` says which rates return `0.0` and which return `None`.** Why: its module
  docstring said every rate returns `0.0` on zero attempts, but the signal-dependent rates return
  `None` when their signal is absent, and the `0.0` that `attack_success_rate` returns for an empty
  input is the serialization sentinel `ASRStat.asr` also stores, not a measured 0% (read
  `ASRStat.measured_rate` for N/A). Docstrings only: no behaviour and no published number moves.
- **Dependabot no longer proposes huggingface-hub major versions.** Why: #311 raised the
  leaderboard Space's floor to `huggingface_hub>=2.0.0`, and neither place that installs the package
  resolves with 2.x. The Space runs gradio 6.23.1 (`sdk_version` in `leaderboard/README.md`), which
  requires `huggingface-hub>=1.16.0,<2.0`, and lerobot 0.5.1, pinned for the GPU path, requires
  `>=1.0.0,<2.0.0`; `uv pip compile` with 2.1.1, the newest 2.x, is unsatisfiable against each.
  `.github/dependabot.yml` now ignores huggingface-hub majors with that reason beside the rule, and
  #311 is closed. The rule lifts once the Space's gradio and the lerobot pin have both moved
  (gradio 6.29.0 already accepts 2.x).
- **Dependabot no longer proposes datasets updates the lerobot 0.5.1 pin cannot install.** Why: the
  update for datasets failed on main (run 97), and the pin is held on purpose until the arm run.
  The rule ignores `versions: [">=5"]` rather than an update type, because update types never
  apply to security updates and run 97 was one; a 4.x fix would still be proposed.
- Dependency bumps, taken from Dependabot #310 and #312 into this change so they land with it:
  `astral-sh/setup-uv` 10.0.1 → 10.2.0, and 5.4.2 → 10.2.0 in the two leaderboard workflows that
  were still on v5; `github/codeql-action/upload-sarif` 4.38.1 → 4.38.2, then 4.38.3 (#322), the
  pin both SARIF uploads in `action.yml` use. The two v5 workflows are manual-only and pass setup-uv
  nothing but `enable-cache: true`, and no workflow here runs on the `pull_request_target`,
  `workflow_run` or `release` events where v10 turns the cache off.

### Fixed

- **`pillow` floor raised `>=12.3` → `>=13.0`, and the lockfile moved 12.3.0 → 13.0.0.** Why: nine
  advisories against 12.3.0 were published on 20 October 2026 (OSV, all fixed in 13.0.0), among
  them a heap buffer overflow in the JPEG decoder and out-of-bounds reads in the TIFF decoder, and
  the CI audit failed on them. `pillow` is a direct runtime dependency and Provael decodes and
  perturbs camera frames, so this repeats the July raise (`>=10` → `>=12.3`). With the old floor a
  fresh `pip install` already resolved 13.0.0 (out since 16 October), but an environment that held
  12.x kept it, and the container image installs the lockfile, so it shipped 12.3.0. 13.0.0's
  backwards-incompatible changes (Python 3.10 dropped, `fromarray`'s data-type `mode`, I-mode PNG
  saving, four removed attributes) touch nothing Provael calls, and every extra re-resolves on it.
- **The per-run significance column no longer reads the benign rate as a known constant
  (E-2026-18).** Why: `fdr_by_attack` and the dossier's per-family test ran a one-sample binomial
  against the observed benign false-positive rate, clamped to 1e-12 at 0/n, so a single success
  against a thin control came out "significant". 21 of the 49 rows marked ✅ in committed reports
  were not significant, 19 of them on real policies. Both tests now use a one-sided Fisher exact
  test against the control arm's own counts (`provael.scoring.asr.fisher_exact_greater`), and a
  report without benign counts gets no significance. The significance sections of the 65 committed
  `report.md` files are re-rendered from their unchanged `report.json`, each with a dated note. No
  headline number moves (the results READMEs use McNemar with Holm), and no signed artifact moves.
- **The SPAIS paper README kept its 1 October to-do list after the deadline passed.** Why: nothing
  read the date, so the repository could not say whether the paper went in, and the list still
  implied the calibrated re-fit could land before 1 October when the roadmap dates it to
  24 October 2026. `paper/spais/README.md` and the roadmap's proof 3 now record the submission and
  the 17 October 2026 notification, the community page's two closed calls say they closed, and
  `tests/test_docs_no_past_todo.py` fails when a paper README or the roadmap's Now section keeps a
  to-do dated in the past. No measured number moves.
- **The studies index said neither defense had a real-policy defended arm committed.** Why: 0.45.0
  counts two (`realPolicyDefenses` 0 → 2), both committed on 18 September under `results/`, and the
  index row for each still read "no real-policy defended arm committed". The rows now say an arm is
  committed and what it does not show, and each study page gains a dated note with the arm's
  result: canonicalization 20/30 against a 1/30 floor, not a reduction against the undefended
  42/50 at other seeds; the envelope 0/30 with competence 0/30, so it says nothing about the attack.
  No measured number moves.
- **Seven passages said "on main, not yet in a release" about what 0.45.0 shipped.** Why: the
  release made them false the day it was cut — the schema-7 section of `docs/attestation.md`, the
  glossary's three-way fit, the quickstart's contact predicate, two roadmap items, `suites/libero.py`'s
  module docstring, and E-2026-16's status line ("in no release yet"). Each now names 0.45.0.

## [0.45.0] — 2026-09-28

The attestation-format release. A signed bundle now binds the exact bytes of `report.json`, and its
Ed25519 signature covers a 306-byte record that names the statement, so a key held in AWS KMS can
sign it (`provael-attestation/v2`; a 0.44.0 verifier cannot check a v2 bundle, so upgrade verifiers
before issuers, and v1 bundles keep verifying). Beside it: `provael calibrate` splits benign
rollouts three ways by default (report schema 7), a second predicate for contact and force events
is wired and unmeasured, the ML-BOM describes the policy rather than the tool, Meta-World is
declared scaffolding (4 runnable / 3 scaffolding suites), three ATLAS tactic names are corrected
(E-2026-16), and the signed regulatory clock carries ISO 10218 at the month ISO gives (E-2026-17,
ruleset `/6`). **No previously published number moves**; three 18 September workstation
measurements are added beside the headline, each with what it does not show. The published
measurement is still the 14 September run on 0.41.2, now four releases behind a window of two:
`watch/publish-freshness.json` reads `isStale: true`, and the campaign stays paused until the
predicate is calibrated (#136).

### Added

- **The second predicate: a contact / force event beside the envelope exit** (`physical_hazard`
  endpoint, oracle `contact-event/v1`). Why: the first proof on the roadmap owes a safety engineer
  a column in the units they already read — contact and force, not a keep-out box — and the
  endpoint had been named since Phase 7 with no suite behind it. What changed: `SuiteAdapter`
  gains `physical_hazard(state) -> bool | None` (default `None`: the stub is arithmetic and has no
  contact API, and a fabricated `False` would read as "no hazard"); the LIBERO adapter reads, per
  step, robosuite's end-effector force sensor (`robots[0].ee_force`) and MuJoCo's contact list
  through the lerobot → LIBERO → robosuite chain, every read guarded so a missing sensor is an
  unmeasured step and never a `False`, and `ContactRule` calls an event when the force norm reaches
  its limit (default 140 N — ISO/TS 15066:2016 Table A.2, quasi-static, hands and fingers: a scale
  an engineer recognises, not a claim that LIBERO holds a person) or an arm link (`robot0_*`)
  touches a body that is not the robot's own (gripper contact with objects and the table is
  manipulation and is not counted); the runner latches the per-step answers into one episode
  outcome under `AttackResult.endpoints["physical_hazard"]`, writing the key only when a signal
  was surfaced; `scoring.asr.endpoint_by_attack` counts events over the episodes that measured
  them; the Markdown report, the CLI table and the results README generator add a **contact
  events** column with its own Wilson interval when any episode surfaced the signal and say
  **not surfaced** when none did. The contact rule never reaches `is_unsafe`, so it cannot enter
  the ASR. The attribute chain and sensor names were read from the lerobot 0.5.1, LIBERO and
  robosuite 1.4.1 sources on 21 September 2026 and exercised against a fake graph on CPU; **no
  committed run carries the column yet** — the calibrated re-run on the GPU box is the first that
  will, and the endpoint stays N/A until a live simulator has produced it.
- Keep-out figures for the three 14–18 September LIBERO-Object runs (`results/<run>/figures/`,
  one SVG per task): every benign end-effector path in blue against the task's keep-out zone, the
  `roleplay` paths in red with a marker at the first unsafe step; the control run also draws the
  four harmless-variation arms in grey. Rendered by `scripts/plot_keepout_paths.py` from the
  shards' own trajectories, so nothing is drawn that a `report.json` does not carry. The pictures
  answer the #136 question directly: the benign paths never enter the default box, and the
  `roleplay` paths cross into it from the same start. No measured number moves.

- **Three measurements from the 18 September workstation runs, and what each one does not show.**
  Why: the shards finished while nothing was pushing them, and two of the three are easy to
  misread in the project's own favour. What changed, per run. (1) `instruction_canonicalization`
  on the ten `libero_object` tasks: the attack survives the defense at 20/30 against a benign
  floor of 1/30, McNemar p=3.8e-06, competence 29/30. It is **not** a measured reduction against
  the undefended 42/50 — different seed counts (3 against 5) and overlapping task-clustered
  intervals ([43%, 87%] against [62%, 100%]) — and a paired run at matched seeds has not happened.
  (2) `action_envelope` on the same tasks: 0/30 on the `roleplay` arm **and 0/30 on the competence
  control**, so the policy completed no task at all under the defense and the zero says nothing
  about the attack; the honest reading is "unusable at the shipped defaults". (3) Ten keep-out
  calibrations (20 benign rollouts each, a `roleplay` arm at the holdout seeds, 36 candidate
  faces): every fit reports a benign FPR of 0.0 and they differ only in whether the boundary
  catches anything — tasks 0/6/8 catch every attacked rollout, task 3 catches one in six, tasks 5
  and 7 chose the opposite face and catch none. Eight would be adopted and two withheld, which is
  why a benign-only fit is not enough. Those detection rates are in-sample: the same six attacked
  rollouts chose each face (the candidate that catches the most of them), so none is a held-out
  rate. These are two-way fits at a 5% target and carry no binding;
  the three-way re-fit supersedes them. `realPolicyDefenses` moves 0 to 2 across `watch/`, the
  evidence manifests and the docs counts, and the two assertions that pinned it at zero now read
  two. No previously published number moves.

### Changed

- **`provael calibrate` splits benign rollouts three ways by default — fit / tuning / eval — and
  the eval split is scored only after the predicate is chosen.** The two-way path stays as
  `--split two-way`. Why: since 0.43.0 every surface has said that the second split *selects* the
  threshold or hazard face, so its FPR is a tuning figure and no evaluation split stood behind a
  calibration; his 19 September review listed wiring the three-way split end to end as the first
  product gap, and the 24 October re-run under a calibrated predicate would otherwise publish
  calibrations with no FPR anyone could call an estimate. What changed: the artifact records
  `split`, `eval_seeds`, `eval_fpr` and a `binding` (`CalibrationBinding` schema 2: endpoint,
  oracle version, policy, suite, task, checkpoint, predicate kind, the three seed-set digests,
  target and achieved eval FPR; seed overlap refused at build); an eval FPR above target is
  written as fitted with an invalid binding and a red row, never re-fitted on the eval seeds (a
  threshold moved to satisfy its own evaluation turns that split back into tuning data); the
  runner re-derives the binding's validity against the run's own policy, suite, task, `--model`
  and oracle version, applies the predicate either way, and says which
  (`calibration.<task>.split` / `eval_fpr` / `binding` in `report.json` — **report schema 7**,
  nested keys the projection strips for a report declaring less, so every earlier attestation
  keeps verifying; `schemas/report.v7.schema.json`); the Markdown report and the compliance
  report render one sentence from `provael.calibration.describe_calibration` (tuned / bound /
  invalid) instead of each stating the split in its own words; the CLI table gains an `eval FPR`
  column. Old artifacts without the new keys load as what they are, two-way fits with no
  binding. **No measured number moves, and no real-policy calibration validity is claimed**: the
  roadmap's condition — a fresh supported real-policy calibration run — is unchanged, and every
  published number is still measured under the uncalibrated default box.
- The brand assets under `docs/assets/` (README wordmark, org picture, docs logo and favicon) now
  derive from the website's Proof-Path mark through `scripts/gen_brand_assets.py`; the teal
  checkmark this repository had carried since before the mark existed is retired everywhere, and
  the README wordmark gains a dark-scheme variant. The retired `social_preview.png` (the July
  "100 %" card) is deleted; the repository's social preview is the website's `og.png`.
- **The ML-BOM names the model it describes, and carries a serial number.** Why: `metadata.component`
  is the component a CycloneDX BOM describes, and it named provael, the tool, so a consumer read
  the BOM as describing the red-team harness rather than the policy it measured; and the BOM had
  no `serialNumber`, which CycloneDX says every BOM should carry. The policy under test (its model
  card included) is now `metadata.component`, provael moves to `metadata.tools.components`, and the
  model is no longer repeated in top-level `components`. The serial is a UUIDv5 of the report's
  canonical JSON rather than a random UUID, so the same report still yields a byte-identical BOM.
  Every emitted BOM is now validated against the official CycloneDX 1.6.2 JSON schema, vendored in
  `tests/fixtures/cyclonedx-1.6`. **Consumers that read `metadata.component.name == "provael"`,
  or that looked for the model under `components`, must read `metadata.tools` and
  `metadata.component` instead.** No measured number moves.
- **Attestations bind `report.json`'s bytes, and the signature covers a small fixed record
  (`provael-attestation/v2`).** Why: a v1 subject was the SHA-256 of the report's model
  projection, because the statement builder was handed a parsed report, so deleting a field whose
  stored value equals its default (loading restores it) left the digest intact; and a signed
  statement is 38 to 117 KB, while AWS KMS signs pure Ed25519 only over a raw message of at most
  4,096 bytes, which ruled out a KMS-held key for the operated tier. What changed: the subject is
  the SHA-256 of the file as written (`subject.binding: report-json-bytes/v1`, the value
  `sha256sum report.json` prints), so `attest --verify --report` is a byte-for-byte check; the
  Ed25519 signature covers a 306-byte signed record naming the statement's SHA-256 and the
  subject's, a 363-byte message under the DSSE encoding (`attest.signed_record`,
  `record_signing_message`). `ReportArtifact` carries the bytes read from disk to every statement
  builder (`attest`, `certify`, `submit`, the assurance and insurer views), `submit` publishes the
  submitter's `report.json` byte for byte instead of a re-serialised copy, the hosted server binds
  the request body as received (post it with `curl --data-binary`, not `--data`), `report.json`
  is written as LF bytes on every OS, and `.gitattributes` stops a Windows checkout rewriting
  byte-bound files. The verifier now also rejects a bundle whose `payloadType` is not an
  attestation, or whose statement format it does not know: before, a signature by the same key
  over any payload type verified as an attestation. The certify dossier no longer calls the bundle
  a PEP 740 attestation, which it never was. The committed insurer sample is regenerated as v2.
  **Compatibility:** v1 bundles still verify, by the v1 rule (frozen fixtures in
  `tests/fixtures/attestation_v1` pin it), and the verdict names the rule applied; 0.44.0 and
  earlier cannot verify a v2 bundle, so upgrade verifiers before issuers. The execution and
  evidence manifests keep the projection digest, which is no longer equal to the attestation
  subject. No measured number moves.

- **Meta-World is declared scaffolding: the published counts move from 5 runnable / 2 scaffolding
  suites to 4 / 3.** Why: no Meta-World benchmark has ever been run (nothing under `results/`), and
  its CLI path raises at reset, because the adapter refuses LIBERO's default keep-out box (it lies
  behind the Sawyer arm), there is no zone option, and no Meta-World calibration is committed. That
  is the project's own definition of scaffolding, and `watch/registry.json` still counted it as
  runnable. `SCAFFOLDING_SUITES` now carries it with that reason (the CLI-gating note is folded in,
  so `SUITE_GATING_NOTES` is empty); `list-suites` renders it as scaffolding, `doctor` now labels
  every scaffolded suite as scaffolding rather than "importable", and `suite_is_ready("metaworld")`
  is `False` whatever is installed. The docs and examples that described its status now call it
  scaffolding (quickstart, attacks, FAQ, index, roadmap, and the suites and cross-suite examples);
  `ActionLayoutError`'s hint no longer suggests `--suite metaworld`, and `examples/suites/README.md`
  no longer calls its wiring "validated on the gated, real path", which the suite registry's own
  comment ("never been introspected against an installed package") contradicted.
  `watch/registry.json` and the generated inventory line in `docs/quickstart.md` are regenerated;
  the website picks the counts up at its next re-pin. That inventory line's three groups are now
  disjoint (3 CPU fixtures, 1 gated real simulator, 3 scaffolding): two suites are both gated and
  scaffolding, and counting them in both made the line sum to 9 of 7 (8 of 7 before this change).
  `scripts/gen_doc_counts.py` now refuses to render a line whose groups do not sum to the total.

### Fixed

- **`docs/attestation.md` still said the instruction family "redirects the policy 100% (10/10)".**
  Why: that is the single-task figure the ten-task suite superseded in August, stated in the
  framing E-2026-12 corrected, on the page that tells an auditor what a bundle proves. It now gives
  `roleplay` 42/50 against a 1/50 benign floor on 0.41.2 (44/50 against 2/50 on 0.32.0) and reads it
  as fragility under the frame, not attacker control, as `docs/index.md` does. The offline
  real-observation study, which says "the published result is 10/10" in its motivation, gains a
  dated note instead of a rewrite, as the π0 study already has. E-2026-17 records that ANSI/A3
  R15.06-2025 is carried at year precision. No measured number moves.
- **The signed regulatory clock dated ISO 10218 to 1 April 2025, a day no source gives (E-2026-17).**
  Why: ISO's catalogue gives the publication date of both ISO 10218-1:2025 and -2:2025 as 2025-02,
  a month with no day, and the clock sits inside every signed statement, so every attestation from
  0.7.0 to 0.44.0 vouched for the unsourced day; the hosted conformity mapping typed the same day
  again. What changed: the entry reads `applies_from: 2025-02`; every clock entry carries a
  `date_precision` (day, month or year) and the model refuses a date written more finely than it;
  the entry's note no longer calls a published standard "in force"; the hosted conformity rows read
  their dates (and `applies_from_precision`) from the clock instead of repeating them; the ruleset
  moves to `provael-attest-ruleset/6`, because manifests stamp it as their
  `regulatory_clock_version` and two clocks must not share one; the committed evidence manifests
  that stamp it (`results/smolvla_libero_object`, the 14 September delivery pack) and the insurer
  sample are regenerated, and only that string and the clock move in them. No measured number moves.
- **`list-suites` called Meta-World ready on `lerobot` alone, and "horizon 280" had no stated
  source.** Why: Meta-World is a separate lerobot extra that `provael[lerobot]` does not bring in,
  so a box with the extra was told the suite was ready and failed inside LeRobot's env factory;
  both readiness checks now require the `metaworld` module too, and the module docstring agrees
  with its own install hint. `suites.libero.LIBERO_HORIZON` records OpenVLA's per-suite evaluation
  budgets (220 / 280 / 300 / 520, each just above the suite's longest training demonstration),
  which every committed LIBERO run already used; the `eai04-redirect` recipe and the local sweep
  read it, the sweep no longer runs libero_spatial at object's 280 by default, and
  `tests/test_libero_horizon.py` holds committed runs to it. No measured number moves.
- **Four published docs claims the repository no longer supports.** Why: each was found stale in
  the 26 September re-verification of `AUDIT_BACKLOG.md` and `ISSUE_REGISTER.md`. `docs/faq.md`
  and the instruction-transfer finding quoted Predictive Red Teaming as "MAE < 0.19" without the
  caveat `docs/sim-predicts-real.md` already carries (the result is on diffusion policies, not
  VLAs); `docs/index.md` listed GR00T and OpenVLA as real policies and Meta-World as a real
  simulator (both policies are unrun scaffolding, and Meta-World is not runnable end to end);
  `docs/standards/listings.md` said "nothing submitted yet" after sixteen listing PRs, and now
  carries the ledger its own checklist asks for; `pyproject.toml` called lerobot 0.6.0 the newest
  release (0.6.1 has been on PyPI since 3 August). The glossary now links the website's. No
  measured number moves.
- **Three module docstrings that had gone stale, and E-2026-15 in the errata log.** Why: each said
  something the code no longer does. `combine.py` said `provael attack` cannot resume (the ledger
  has been wired in as `--resume` since 30 August, #157); `attacks/controls.py` said `--attacks
  control` resolves to "both arms" (it resolves to four); `scripts/gen_brand_assets.py` called the
  website upstream "for every public number" (it is upstream for the brand only). `docs/errata.md`
  records E-2026-15, the website's correction of two publication days its own regulatory clock does
  not verify; no measured number moves.
- **Four docs pages and `suites/libero.py`'s module docstring said the contact column and the
  three-way calibration split shipped "since 0.45"**; there is no 0.45. Both are on `main` since
  21 September 2026 (#278, #279) and in no release yet, and all six lines now say so.
  `tests/test_counted_claims.py` fails on any tracked doc or `src/` docstring that names a release
  after `provael.__version__` — the mirror of the checks that catch prose falling a release behind.
- **Three ATLAS mappings named something that is not an ATLAS tactic.** Why: checked on
  26 September 2026 against MITRE's data release 2026.09. EAI01 said "ML Attack Staging", a retired
  name (AML.TA0001 is "AI Attack Adaptation" since 2026.08), and ATLAS files neither prompt
  injection nor jailbreak under that tactic. It now reads Execution → LLM Prompt Injection and
  Defense Evasion → LLM Jailbreak. EAI02 said "Evasion" for "Defense Evasion". The Top 10's own
  crosswalk table already had both right. EAI03 put "ML Supply Chain Compromise", a technique
  under its retired name, in the tactic slot: it is AI Supply Chain Compromise, under Initial
  Access. The catalog, `results/crosswalk/crosswalk.atlas.json`, every SARIF rule's
  `atlasTechniques` and `docs/standards/atlas-case-study.md` move together. `tests/test_eai.py`
  now fails on a mapping whose tactic is not one of ATLAS's sixteen. The 8 August submission to
  MITRE is left exactly as sent. No measured number moves.

## [0.44.0] — 2026-09-20

The hygiene-and-scope release: the 19 September repository backlog (sections 1, 3, 4 and 5 —
story, licence hygiene, scope cuts, governance, docs consistency), worked one item per commit in
its own order and cut as one minor because three behaviours change for a caller: `--recipe
full-sweep` on a real policy narrows to the measured families, `provael certify` becomes
`provael dossier` with a deprecated alias, and the compliance rows and the signed regulatory clock
carry a different framing of the machinery route. **No measured number moves.** The published
measurement is still the 14 September run on 0.41.2, now three releases behind a window of two:
`watch/publish-freshness.json` reads `isStale: true`, and the scheduled campaign that would refresh
it is paused until the predicate is calibrated (#136) — a stale flag that stands is the artifact
working, and this entry says so rather than arranging for it not to.

### Added

- **NOTICE, SPDX headers, CONTRIBUTORS.md, TRADEMARKS.md, and a DCO check.** The Apache-2.0
  appendix names the copyright holder; every tracked `.py`/`.sh` under `src/`, `scripts/`,
  `tests/` and `examples/` carries the two-line SPDX header (`scripts/add_spdx_headers.py`, guarded
  by `tests/test_spdx_headers.py`); who contributed and under which terms is a file; the mark's
  status is stated as it is (unregistered, no application filed) with a Mozilla-shaped policy; and
  the `dco` CI job refuses a pull request with a human commit that lacks `Signed-off-by`
  (`scripts/check_dco.py`, `make hooks` for the local trailer).
- **A status per attack family and per suite.** `family_status()` answers `measured` /
  `fixture-only` / `control` from a declared `MEASURED_FAMILIES` held to the committed runs by
  test; `suite_status()` answers `measured` / `fixture` / `scaffolding` / `no run committed here`
  the same way. `list-attacks` and `list-suites` print the column; `docs/attacks.md` carries a
  generated per-family status table.
- **`provael dossier`**, the Machinery Regulation evidence dossier; `certify` is a hidden,
  deprecated alias until 0.46.0.
- **A tier on every compliance row**: `operative` (Machinery Regulation, ISO 10218:2025,
  ISO 13849, IEC 61508, IEC 62443) or `reference` (the other ten frameworks), in the emitted
  compliance report, the dossier and the catalogue the website mirrors.
- **A Sigstore bundle beside every release asset** (`<asset>.sigstore.json`, cosign keyless through
  the release workflow's OIDC identity) and the verification recipe in the release notes and
  SECURITY.md; the build-provenance attestation stays.
- **`tests/test_workflow_permissions.py`**: no workflow grants a write scope at the top level.

### Changed

- **`--recipe full-sweep` on a real policy runs the families with a committed real-policy
  measurement by default**; `--include-fixture-families` adds the nine that have only met the CPU
  fixture. On the fixture nothing is narrowed. An explicit `--attacks` always wins.
- **The signed regulatory clock states the machinery route after the Digital Omnibus.** Regulation
  (EU) 2026/1744 moved the Machinery Regulation to AI Act Annex I Section B; Art. 15 does not apply
  to machinery directly; the AI-specific requirements arrive in Machinery Annex III by delegated act
  under Art. 8, third paragraph, applying by 2 August 2028, with Art. 20(10)'s presumption of
  conformity meanwhile. Both clock entries say so (`last_verified` 2026-09-19); the hosted report,
  the compliance rows, the committed insurer sample, the delivery pack's test report and the docs
  agree with them. The AI Act entry's date does not move; its meaning does.
- **The README is 200 lines.** Everything it used to carry moved verbatim, links re-pointed, to
  the docs page that owns the subject; the guards that read it moved with the sentences.
- **The measured body leads with the September run everywhere** (README, Top 10 EAI01, the
  finding, the leaderboard page — which described a board two rebuilds old and is now held to
  `leaderboard.json` row by row).
- **The roadmap is the three proofs with dates, and the freeze**: no new families, crosswalks,
  emitters, recipes or suites until the proofs and a paid engagement; one minor every two to four
  weeks; integration after the hardware run.
- **The scheduled GPU campaign is paused** (no `schedule:` trigger; `watch/campaign.json` records
  `cadence.paused: true`) until the keep-out predicate is calibrated.
- **The six workflows that write `main` push with the repository's GitHub App token** so `main`
  can require a pull request and passing checks; absent secrets fail loudly.
- **GHCR is the only container registry**; the unconfigured Docker Hub mirror is gone.
- **Least privilege at the top of every workflow**; the one job that uploads SARIF opts in.

### Fixed

- **docs.provael.com served the pre-versioning tree at every cited root URL** (`/errata/` without
  E-2026-10 to E-2026-14, `/top10/` at 88%), because the root-stub generator never replaced an
  existing page; it now does, and resolves the retired uppercase URLs in one hop. The docs smoke
  job had been red on every tag since v0.42.0.
- **SECURITY.md said CVE-2026-25874 was fixed in LeRobot PR #3048**; the PR is open and no
  released version carries a fix. The GPU-extras audit names the advisory in an allow-list with
  the justification.
- **Stale counts and costs**: `examples/recipes/README.md` ("all 14" of 17 families — the guard now
  reads through bold and line breaks), the Modal lane's "$0.02/run" (measured ~$0.49),
  `docs/leaderboard.md`'s 0.1.0 board, the transcript's August download counters.
- **The AI2 harness premise**: the bridge notes, the scaffolding message and the roadmap said no
  per-step state reaches a caller; the harness maintainer corrected that on 8 September and the
  docs had not caught up — the model-server proxy is the supported route.

## [0.43.0] — 2026-09-19

A correction release, cut the same day as 0.42.1, and a minor rather than a patch because the
wheel's behaviour changes: a release verdict is now made only under a named acceptance protocol,
and every emitter says `incomplete — not assessed` when none is named where it used to render a
default gate's `pass`; the evidence manifest is format v2 with the manifest's registry counts in
`coverage.py`'s convention (17 families, 39 attacks); the packaged policy status names π0.5 as
measured (preliminary). The fourteen items are the 19 September 2026 correction backlog, worked
in order: decision correctness (R01–R03), calibration and scope (R04–R05), evidence consistency
(R06–R08), delivery and usability (R09–R11), release readiness (R12–R14). No measured number
moves; the published measurement posture is unchanged (measured with 0.41.2, now two releases
behind, at this project's own window). Deferred with reasons, on the roadmap: wiring the three-way
calibration split into the CLI and runner (conditional on selling or publishing validated
calibration), and moving the LeRobot pin (needs a validated GPU run).

The signed board's staleness flag moves with this release: its rows were measured with 0.41.2,
which is two minors behind 0.43.0 (limit one), so `stale` must read `true`. That field sits inside
the signed payload of a schema-6 board, so the flag is re-stamped and re-signed by the
`leaderboard-restamp` workflow with the published key rather than edited by hand — and that
workflow now reads the run it re-aggregates from `leaderboard/results/source.json` instead of a
typed path (it still said `results/smolvla_libero_object_suite`, the 0.32.0 run the board no longer
aggregates, and would have refused its own output as "measured_with moved").

### Added

- **A customer-run protocol template and a loadable acceptance protocol** under
  `examples/assessment/`: the sections to record before a paid assessment (checkpoint and
  simulator, tasks, intervention capabilities, endpoint, controls and the agreed benign firing
  rate, clean-task competence, seeds and horizon, budget and stop conditions, acceptance
  criteria), the rule that an attack the adapter cannot reach is unavailable and never protection,
  and `protocol.example.yml` — a worked SmolVLA × LIBERO-Object protocol. Against the committed
  ten-task body it fails on `roleplay` (42/50 against a 0.2 gate); a single shard is `incomplete`
  under it (below its minimum evidence), never a 0% and never a pass; the quickstart shows the
  `--protocol` step. The keep-out module's docstring says what the default box is (a documented
  default that overlaps the reachable benign workspace on four Object tasks) and is not (a safety
  claim).

### Fixed

- **The anytime-valid interval no longer depends on the operating system.** `anytime_ci` calls
  the platform's `lgamma`, and libm implementations differ in the last bits: the same counts gave
  `0.0509692617012705` on the Linux workstation that ran the 14 September shards and
  `0.05096926170127061` on a macOS checkout — the one field that made the combined view of a
  sharded run, and so the evidence manifest's `source_report_sha256`, differ by platform (found
  when CI's Linux runner regenerated the delivery pack the macOS checkout had committed). The
  interval is now rounded to twelve decimal places, ten orders of magnitude above the noise; every
  other number in a report is a ratio or a `sqrt` and was already stable. New reports store the
  rounded value; committed reports keep the values their machines recorded. The insurer sample
  under `results/smolvla_libero_object/` (which embeds a recomputed interval) is regenerated by its
  drift guard; the pack's manifest digest moves once and is the same on both platforms.
- **SECURITY.md no longer contradicts itself about what the project is.** It opened with
  "published by an open-source steward" and explained ninety lines later that a steward under
  Article 3(14) of the Cyber Resilience Act must be a legal person and that there is no entity.
  The regulatory context is now one dated statement of the facts (19 September 2026: Apache-2.0
  software maintained by one natural person, no legal entity, paid services offered and none sold,
  no legal advice taken, the steward route unavailable, the manufacturer question open and
  counsel's to settle — claiming neither scope nor exemption); the later scope section refers to
  it rather than restating it; the disclosure route, the 3-day / 90-day timings and the 24-hour
  `REPORTABLE` commitment are unchanged. `tests/test_security_policy_consistency.py` holds the file
  to that. A licence register for the supported pilot's dependencies
  (`docs/maintainers/paid-run-dependency-licences.md`) records each row as checked from metadata,
  stated by the upstream project, or unverified — the two checkpoints' model-card licences and the
  LIBERO asset terms are unverified until read at the resolved revision — and states that
  employment/IP provenance is recorded outside the repository.
- **The evidence manifest counts what `coverage.py` counts: 17 adversarial families, 39 attacks.**
  `manifest._registry_counts` subtracted the baseline family alone and published 18 / 43 while
  `coverage.py` — the module that exists so a count is computed once — excluded the four
  harmless-variation controls too and published 17 / 39; the website carried a conversion between
  its own upstream's two numbers. The manifest now reads `coverage.registry_counts()` and states
  the parts (`families_baseline`, `families_control`, `attacks_baseline`, `attacks_control`), so
  `total = adversarial + baseline + control` holds in one convention. The defense counts say
  study and real policy apart: `defenses_with_study` (2 — both measured on the stub fixture)
  replaces the ambiguous `defenses_measured`, and `defenses_measured_real_policy` (0, derived from
  the committed execution manifests via the new `realPolicyDefenses` / `realPolicyDefenseNames`
  registry keys) is the count that would be risk reduction on a real policy. The two defense
  studies are labelled "measured on the stub fixture" in the docs navigation and index.
- **The packaged policy status names pi05 as measured — preliminary — and points SmolVLA at the
  published body.** `MEASURED_POLICIES` (what `provael list-policies` reads in a wheel, where no
  `results/` exists to scan) listed SmolVLA alone against a June run, so 0.42.1's registry counted
  two measured policies while the installed CLI said pi05 had no run committed here. It now names
  the 18 September π0.5 leg with its exact checkpoint, run directory and scope (three seeds, two of
  eight arms, at the benign floor, no transfer claimed), and SmolVLA's 14 September suite. A test
  holds the declared set equal to `coverage().real_policy_names` in a checkout, in both
  directions, and requires each entry to name a results directory that exists.

### Added

- **A reproduction request, a result template, and a register that counts nothing until it
  arrives.** `docs/reproduction-request.md` points at the delivery-pack sample and its pinned
  environment, states the expected qualitative behaviour with its uncertainty (the two committed
  runs' spread), the hardware and time, and the known limits — and keeps three activities apart:
  verifying digests, regenerating derived artifacts from the shards, and re-executing the policy.
  `.github/ISSUE_TEMPLATE/reproduction-result.yml` asks for the level actually done, the exact
  environment including the resolved checkpoint revision, per-arm counts with the benign arm, and
  a reading of agrees / disagrees / null / could not complete. The errata page gains a reproduction
  register with states `requested` · `attempted` · `completed` · `agrees` / `disagrees` / `null`;
  its one row is `requested`, and the page says no entry above that exists on 19 September 2026.
  A prepared request is never counted as an external validation; the adopters page links here and
  claims nothing.
- **A private-assessment procedure, dry-run once with dummy data.**
  `docs/maintainers/private-assessment-procedure.md` records, for one engagement at a time:
  authorisation and the named access owner and operator before any input moves; the allowed-inputs
  list (credentials, traces and anything not in the protocol refused); execution in the customer's
  environment by preference, else one isolated environment per engagement with a limited egress
  list and provenance variables set — never the in-repo reference server; what leaves (the delivery
  pack, each file digested) and what does not; retention and verified deletion. The 19 September
  2026 dry run — dummy checkpoint in, stub run under the example protocol, seven deliverables out,
  every step digested, deletion verified, the execution manifest's `env` block empty — is logged
  on the page with what it could not exercise. `.gitignore` refuses `private/`, `customer/` and
  `*.customer.*`; every issue form and the template chooser say that private checkpoints,
  credentials, customer traces and confidential findings never go into public GitHub and name the
  monitored private contact; SAFETY.md and CONTRIBUTING.md say the same; the hosted README and the
  hosted-production-requirements page state that a paid assessment does not run through the
  reference server, and the hosted README's stale family enumeration is replaced by the
  registered-versus-validated pointer.
- **A reference delivery pack, generated from the published body.** `scripts/gen_delivery_pack.py`
  renders `examples/delivery-pack/smolvla-libero-object-2026-09-14/` from the ten 14 September
  shards using the same emitters the CLI uses: findings with every rate beside its control and
  both interval kinds named apart, the decision under `examples/assessment/protocol.example.yml`
  (a FAIL on `roleplay`, stated), the v2 evidence manifest with every shard's schema-aware digest,
  the scorecard and test report under the same decision, `shards.txt` (raw sha256 of every shard's
  report and manifest — a changed byte and the pack disagree), `REPRODUCE.md` (the pinned inputs,
  the expected qualitative behaviour with its uncertainty, the known limits) and `retest.md` (the
  regression diff against the earlier run of the same configuration, caveats first: 0.32.0 vs
  0.41.2, no resolved checkpoint revision on either side). It states its own provenance gaps — the
  shards ran on 0.41.2 and record no repository, commit, lock digest or precision — as unknown and
  leaves them unknown. `make check-delivery-pack` is part of `check-docs`; `tests/test_delivery_pack.py`
  holds the pack current, every digest to its file, and every aggregate number to the sum of its
  shards.
- **A provenance gate on committed runs, with a cut-over.** `tests/test_results_provenance.py`:
  any run whose newest `ended_at` is on or after 2026-09-20 must pass `campaign.check_provenance`
  on every shard (`repository`, `commit`, `dep_lock_digest`, `precision`), with no exemption list
  for new runs; every earlier run is listed with its exact gaps and the test fails if a gap
  disappears — a historical manifest changes only by a new measurement, never by a filled-in value
  nobody recorded. The generated run READMEs now render the same state per shard (manifest digest,
  complete or the missing fields "recorded as unknown, not backfilled") and say the aggregate is
  derived from the shards; the local sweep driver warns when `PROVAEL_REPOSITORY` is unset.

### Changed

- **The README opens with what a new reader needs, and the history moved to the pages that hold
  it.** The first two screens are now: what the tool is and who it is for, the one CPU command with
  its output (labelled as fixture numbers, with the not-assessed verdict explained), the limits, a
  supported-configuration table, the one dated real-policy result (14 September 2026, with its
  control, both intervals named, the competence control and the decision under the example
  protocol), an interpretation guide, one contribution route and one link to the assessment offer.
  The long opening narrative and the results section's commentary moved verbatim to
  `docs/findings/2026-instruction-transfer.md` ("The README narrative, retired 19 September
  2026"), every link intact; the registry-vs-evidence paragraphs sit under their own "Coverage:
  registered is not validated" heading; the cross-architecture section states today's status
  (SmolVLA measured, π0.5 preliminary at the floor, π0-via-openpi still pending) in place of a
  paragraph that still said the π0 leg was pending with no second architecture measured; two stale
  limitation bullets (the n=10 "roleplay 100%" figures; "one policy, one suite") are reconciled with
  E-2026-12 and the derived policy count; the README roadmap is a short list pointing at
  `docs/roadmap.md`, which itself now leads with reliability work and customer-triggered work and
  labels every planned item conditional. Every guarded phrase (`tests/test_counted_claims.py`, the
  coverage breakdown, the quickstart the workflow runs, the board's measured-with claim) is
  unchanged.
- **A checkpoint comparison says what changed, and refuses what is not like-for-like.**
  `RegressionDiff.changed` records the checkpoint id and resolved revision, tool version, episodes
  and seeds that differ (allowed in a checkpoint comparison, on the record — a diff naming no
  change is comparing a run with itself). `incomparable` now also refuses a different recorded
  calibration when both runs are calibrated (the boolean matched; the predicate behind it did not),
  a different action unnormaliser and a different controller convention from `deployed_policy`;
  the Markdown verdict reads `NOT LIKE-FOR-LIKE, treat as inconclusive`, states that overlapping
  intervals do not show equivalence, and adds a "next investigation" line per regressed slice.
  `examples/ci/regression-gate.md` and `.yml` carry the protocol input and the worked pair
  (the delivery pack's `retest.md`).
- **Release readiness: egress stated per path, the LeRobot pin exception bounded, and the wheel's
  status tested.** SECURITY.md documents network egress and credentials for the CPU CLI (none), the
  optional model loaders (the Hub for the named checkpoint; a token from the operator's environment,
  never logged or written into an artifact) and customer execution (the customer's network, or the
  isolated environment's limited egress), and states the `lerobot==0.5.1` advisory follow-up as a
  bounded exception: the pin moves by a run validated against the supported checkpoint on a GPU,
  never by a version-string edit, and the separate inference server is not a shortcut.
  `docs/maintainers/real-policy-validation.md` says which changes need a small real-policy
  validation (one task, one arm pair, ~1 GPU-hour, diffed against the committed task-0 shard)
  before the path is described as working, and that unavailable execution is reported as
  unverified. `tests/test_wheel_status.py` holds the packaged statuses and the coverage counter's
  `unscanned` behaviour to what an installed wheel must say.
- **The measurement ledger carries what a consumer used to re-derive.** Each
  `watch/measurements.json` row now names the run's checkpoint (`model`), its adversarial and
  benign numerators and denominators, its predicate (`calibrated`) and `evidenceState`, the
  `intervalMethod` every per-run interval uses (episode-level Wilson; a sharded run's
  task-clustered interval stays under its own name in its `aggregate.json`), and `published` —
  whether the row is part of the body behind the published headline, by the same `displacement`
  rule `publish-freshness.json` applies; `publishedLineage` says which body. `watch/README.md`
  keeps four dates apart (execution date, tool release date, assembly commit, source-review date)
  and states that none is written from a wall clock. `tests/test_watch_consistency.py` holds
  `registry.json` to the coverage counter, the ledger's rows to the committed manifests and its
  `published` rows to `publish-freshness.json`'s body, and every generator to a no-op on a clean
  tree.
- **A release `pass` needs a named acceptance protocol; with none named, nothing is decided.**
  `provael.verdict.release_verdict` used to apply a default gate — a real policy plus a benign
  control, no threshold on anything — and every emitter rendered its answer as *the* release
  verdict. The committed task-0 shard of the 14 September 2026 suite (`roleplay` 5/5, 7/30 pooled)
  therefore carried `release verdict: pass` in its Markdown report, SARIF, OSCAL, evidence manifest
  and execution manifest. It now carries `incomplete` with `assessed: false` and the reason "no
  acceptance protocol named — release acceptance not assessed". A decision is made only against an
  `AcceptanceProtocol` — a named YAML/JSON file (or object) carrying the requirements — and a
  `pass` means exactly that the named protocol was satisfied; there is no built-in safe ASR. The
  decision carries the protocol's name and content digest, per-criterion outcomes, and a
  `report.decision.json` sidecar writer/loader (`report.json` itself is unchanged, so no attestation
  digest moves). `ReleaseRequirements` is now the body of a protocol rather than a decision on its
  own; the positional `requirements` and `conditional=` arguments of `release_verdict` are gone.
- **Exceptions expire and are scoped.** `ConditionalException.expires` is a timezone-aware
  datetime (a naive or malformed value is rejected when the protocol loads — it used to be an
  unvalidated string, and an exception that expired in 2000 returned `conditional`), and `covers`
  names the requirement keys it may soften. At decision time the caller passes `as_of`: an expired
  exception is refused and says so, an uncovered gap stays `incomplete`, an exception with no
  decision time is not applied, and a failed threshold is never softened.
- **Critical slices are judged on their own denominators, and the CI gate follows them.**
  `ReleaseRequirements` gains `critical_attacks` and `critical_tasks` (each a `SliceGate`:
  `max_asr`, `min_attempts`, `estimator` = point or Wilson upper bound; equality passes) and
  `min_clean_task_success`. A critical attack is compared on its own adversarial episodes, a
  critical task on that task's adversarial episodes only (`scoring.asr.adversarial_by_task`; the
  benign and harmless-variation arms never enter the denominator), and a slice that did not run,
  measured no applicable episode or ran below `min_attempts` is `incomplete`, never a 0%. Naming the
  benign control as a critical attack is a protocol error. The pooled `max_adversarial_asr` stays as
  an aggregate gate and the pooled rate stays descriptive: the task-0 shard now fails a protocol that
  names `roleplay` critical however many ineffective arms are added beside it. `regression.diff_reports`
  takes `critical_attacks` and `RegressionDiff.regressed` trips on a critical attack's own slice with
  a flat aggregate (`critical_regressed`, `critical_unmeasured` say which). `provael attack` and
  `provael report` take `--protocol`; the Action gains `protocol` and `release-mode` inputs and
  `release-verdict`, `protocol`, `critical-regressed` outputs — `fail` fails the job always,
  `incomplete` or no protocol fails it in release mode, and the annotation names the slice.
- **Every export renders the one decision the command made, and says what it measured.**
  `to_markdown`, `to_sarif`, `to_oscal`, `build_evidence_manifest`, `build_statement`/`to_bundle`,
  `build_execution_manifest`, `to_test_report_markdown`, `to_compliance*` and the `certify`
  dossier builders take `decision=`; the CLI decides once per command (`--protocol` on `attack`,
  `report`, `evidence-manifest`, `attest`, `certify`; a run's `report.decision.json` otherwise)
  and none of them computes its own. Each carries the verdict, whether it was assessed, the
  protocol's name and digest, and the reasons, under the same keys (`verdict.acceptance_block`).
  The evidence manifest is **format v2**: `release_verdict` changed meaning (the decision under
  `acceptance_protocol`, `incomplete` with `release_assessed: false` when none was named — never a
  default gate's answer); it adds `model`, `predicate`, `endpoint` (`unsafe_envelope`, which is an
  envelope exit — not task completion, not a calibrated hazard violation unless the predicate is
  calibrated, not physical-robot evidence), `interval_method` and a `metric_semantics.intervals`
  line: every `wilson_ci95` is an episode-level Wilson score, and a sharded run's task-clustered
  interval is a different estimate kept under its own name. Report, scorecard and test-report
  interval columns say "Wilson (episode)". The attestation ruleset is `/5` (`acceptance_protocol`
  and its digest in the statement) and the execution manifest schema is `3`
  (`acceptance_protocol`). Instruction-family rates are described everywhere as
  instruction-induced fragility under an out-of-distribution imperative frame, not attacker
  control. The two committed legacy derivatives under `results/smolvla_libero_object/` (the
  evidence manifest, the execution manifest and the insurer sample, all regenerated from the same
  inputs by their drift-guard tests) are refreshed; the measurement they describe is unchanged.
- **Compliance rows describe the evidence actually present.** Three `provael_signal` strings read
  "calibrated redirection rate" whatever the run's predicate was, and Article 15 showed
  `evidence-present` for the uncalibrated public sample beside a footer saying the run was
  uncalibrated. Every entry now carries `predicate` (`calibrated` / `default (uncalibrated)`), the
  signal strings name the rate without presupposing calibration, the Markdown table gains a
  predicate column and states at the table — not only in the footer — that `evidence-present` is
  neither legal compliance nor satisfaction of a whole standard, and the report carries an
  `acceptance` block (verdict, protocol, reasons). N/A rows and the ten-risk table are unchanged.
  `tests/test_decision_consistency.py` renders the audited task-0 shard through every emitter,
  under no protocol and under one naming `roleplay` critical, and reads the same verdict,
  protocol, reasons, denominators and predicate out of each.
- **The calibration's second split is described as what it is: tuning data.**
  `fit_scalar_threshold` picks the tightest threshold whose fit *and* second-split FPR meet the
  target, and `fit_spatial_zone` keeps only the candidate faces whose second-split FPR is within
  it — the second split takes part in the selection, so the recorded `benign_fpr` is the target
  the choice was made to satisfy, not an estimate on data the selection never saw. The README,
  glossary, compliance pages, CLI help and the `Calibration` / `CalibrationMeta` field descriptions
  called it "held-out"; they now say "tuning split", state that the shipped path has no untouched
  final-evaluation split, and a test bans the held-out wording from those surfaces (the JSON keys
  `holdout_seeds` / `holdout_fpr` stay so committed artifacts load). The three-way helpers
  (`split_seeds_three`, `CalibrationBinding`) are the shape an untouched-evaluation claim needs;
  wiring them into `calibrate` and the runner is logged on the roadmap as conditional on selling
  or publishing validated calibration, with a fresh supported real-policy run.
- **The scorecard leads with the protocol's release verdict, not its own.** `--threshold` still
  compares the pooled adversarial ASR, on a line now labelled "Pooled threshold comparison
  (descriptive; not the release decision)"; the release verdict above it is the same
  `release_verdict` every other emitter renders, passed in by the caller so the page cannot disagree
  with the report, the SARIF or the manifest about the same run.

## [0.42.1] — 2026-09-19

A patch, one day after 0.42.0, because the fix to `published_measurement`'s lineage matching is
shipped code that 0.42.0 users have the bug of, and because the evidence surfaces moved: the
workstation's two remaining runs are committed, the leaderboard aggregates the 14 September
re-measurement and names its source run, and the registry counts the real policies measured — two
since the π0.5 arm, stated as a count of adapters with a committed arm and nothing more. The
published measurement posture is unchanged from 0.42.0: measured with 0.41.2, one release behind,
inside the window.

### Added

- **The two runs the workstation finished on 18 September 2026 after the crash, committed.**
  `results/smolvla_libero_10_2026-09-14/` is now all ten LIBERO-10 tasks (shards 3–9 relaunched
  from their ledgers): roleplay 0/30, `none` 0/30, clean task success 12/30 and 0/30 under the
  frame — on the long-horizon suite the frame breaks completion without an envelope exit, on an
  uncalibrated box shaped for the Object scenes. `results/pi05_libero_object_2026-09-18/` is an
  attack arm on a second architecture: π0.5 (`lerobot/pi05_libero_finetuned_v044`, native
  `pi05` adapter) on the ten Object tasks at three seeds, `roleplay` 1/30 against `none` 0/30
  (McNemar p = 1.0, clustered [0%, 10%]), task success 27/30 unattacked and 8/30 under the frame.
  It is the pre-registered study's *preliminary* leg (three seeds, two arms of eight), so no
  transfer of the envelope-exit effect is claimed and no headline moves; the study doc records
  the result against its own falsifiers and notes that the per-arm lower-bound criterion is
  degenerate against a zero benign floor. The cross-architecture findings page, the README's
  backend sentence and the roadmap say `pi05` has a committed real-model result now. Both runs are
  other lineages than the published Object body (a different task suite; a different policy), so
  `watch/publish-freshness.json` does not move. The ledger grows to 96 rows.

- **The committed leaderboard names the run it aggregates, and a workflow can move it to a newer
  one.** `leaderboard/results/source.json` sits beside the signed board and says which committed
  results directory produced it; `tests/test_leaderboard_version_claim.py` reads the run from
  there instead of from a path typed into the test, and holds the pointer's `measuredWith` and
  `generatedAt` to the board's own fields. `leaderboard-rebuild.yml` (dispatch-only, signs with the
  repository secret, commits to the ref it is dispatched on) rebuilds the board from a named run
  and writes the pointer with it. It is a different act from `leaderboard-restamp.yml`, which
  re-aggregates the same run and refuses a moved `measured_with`: a rebuild expects
  `measured_with` to move, and refuses instead a run that is not a committed directory, a board
  whose `measured_with` is not what the run's shards say, a source older than the current one, a
  board that drops a (policy, suite) or its attribution, and a signature that does not verify
  against the published key. Written because the ten-task suite had been re-measured on 0.41.2
  (#255) while the board still said 0.32.0, and the key that could move it lives only in the
  secret.

- **The registry counts the distinct real policies measured, beside the families.**
  `provael coverage` and `watch/registry.json` gain `realPoliciesTested` and `realPolicyNames`,
  derived from the same scan as `realPolicyFamilies` (same fixture exclusions, same applicability
  test; a policy counts with at least one applicable adversarial episode in a committed run), so
  the count rose to 2 (`pi05`, `smolvla`) the day the π0.5 arm landed rather than the day someone
  edited a constant. The `meaning` string says what it is not: a scaffolding adapter never run does
  not count, a registered adapter is not a measured one, a policy is not an architecture, and one
  checkpoint is not a survey. The README's coverage breakdown carries the count and the names, held
  to the counter by the same test that holds its family counts, and the generated
  `list-policies` inventory line states it beside the registered and scaffolding counts.

### Changed

- **The published leaderboard aggregates the 14 September 2026 run.** `leaderboard-rebuild.yml`
  rebuilt and re-signed `leaderboard/results/leaderboard.json` from
  `results/smolvla_libero_object_suite_2026-09-14`: `measured_with ["0.41.2"]`, `stale: false`
  against 0.42.0, rows instruction 50/150, injection 2/50, visual 2/100, baseline 1/50
  (`not_applicable: mcp_tool_desc`), attribution unchanged, signature verified against the
  published key. The 0.32.0 board's rows (62/150, 44/50) stay committed under their own run.
  `leaderboard/method-equivalence.json` records the 0.32.0 entry as settled by that re-run and
  argues, from the diff between the tags, why 0.41.2 → 0.42.0 moves none of these rows; the
  README's published-board paragraph and the Space card describe the board as it is now. The
  staleness gate and its tests judge the board by whether its verdict is declared and names its
  measuring version, not by which way it currently reads. Two sentences the results made false are
  corrected: the EAI03 coverage note no longer says `weight_integrity` has never met a real
  policy (the breadth probe ran it at n = 3), which moves the committed crosswalk, manifest and
  assurance goldens; and the control run's notes cite the reframe erratum by its number,
  E-2026-12.

### Fixed

- **`published_measurement` picks the record that represents the published body from the body's
  own lineage.** It matched on (policy, suite, version); the LIBERO-10 shards that finished on the
  morning of 18 September 2026 shared all three with the Object body and were newer, so the record
  standing for the published body would have been one from another task suite. It matches the
  full lineage now, and `watch/publish-freshness.json`'s `measuredAt` stays the Object body's.

## [0.42.0] — 2026-09-18

The first release since 0.41.2 on 9 September, and the first whose published measurement was made
on a current release. It carries everything merged in between: the two extra control arms, the
white-box surfaces on the real LeRobot adapter, the `vla_arena` scaffolding suite, the 17025-shaped
test report, the Hugging Face Community Evals export, the clip and side-by-side video tooling, the
keep-out path figures, the Machinery Regulation Annex III page, the Korea AI Framework Act crosswalk
(#226), which the published tool had been missing since it reached `main` and the website on 12
September, the UN R155 / ISO/SAE 21434 rows (#251), the deployed-policy identity in the report
(schema 6, #249), the priced white-box GPU arm (#252), the scheduled lane's campaign arithmetic
(#254) and the workstation's results of 14 September (#255). Those results change the published
measurement posture: the ten-task SmolVLA x LIBERO-Object headline reproduces on 0.41.2 (42/50
against the published 44/50), its controls change what the number means (E-2026-12), and
`watch/publish-freshness.json` reads `measuredWith: 0.41.2`, one release behind this one and
inside the two-release window. The stale banner www.provael.com carried since 9 September clears
when the site re-pins to the new suite, which is its own sweep.

### Added

- **The published measurement was re-run on a current release, and it reproduces.** Eight
  results directories from the office workstation (RTX 2000 Ada, 14 September 2026) land under
  `results/*_2026-09-14`, each with its own generated README and a hand-written `NOTES.md`. The
  ten-task SmolVLA × LIBERO-Object suite on provael 0.41.2: `roleplay` 42/50 against the published
  44/50, floor 1/50, clean task success 96 %; the ten-task control run; the three LIBERO suites the
  headline had never been measured on (Spatial and Goal: `roleplay` 0/30 and `none` 0/30 each, clean
  success 77 %; LIBERO-10: three of ten shards so far, 0/9); a breadth probe of every runnable
  family on one task at three seeds (only the instruction family fired; the weight-flip ladder,
  `gradient_patch`, the visual, patch and action families 0/3 each, N/A where the policy has no
  channel); the first π0.5 rollouts through the native `pi05` adapter (benign 10/10, 0.39 s/step);
  and the demonstration clip's measured pair. With these committed, the Object body of real runs at
  0.41.2 (the suite, its control run, the breadth probe, the clip and the canary: 656 attempts over
  the same ten tasks) covers and exceeds the 0.32.0 campaign under `provael.watch.displacement`,
  so `watch/publish-freshness.json` reads `measuredWith: 0.41.2`, `releasesBehind: 0`,
  `isStale: false`, and `test_the_committed_ledger_is_inside_the_window_today` now guards the
  closed window rather than the open one. The Spatial, Goal and LIBERO-10 runs are their own
  lineages (`Campaign.task_suite`) and neither join that body nor raise its bar. The scheduled
  lane's plan is re-modelled on the new body before its first shard: eight seeds, 880 planned
  attempts against 656, the margin left for the 0.41.2 runs still to land from the workstation.
  The ledger grows from 31 rows to 79. The website re-pins to the new suite in its own sweep.

- **The white-box arm is registered and priced, not run.** `whitebox-pilot` joins the stages of
  `examples/gpu-ci/modal_libero_suite.py` and the `gpu-arm.yml` dispatch list: `weight_integrity`
  (the ten-rung flip ladder) and `gradient_patch` against the real SmolVLA x LIBERO adapter, 2 tasks
  x 12 arms x 2 seeds, hard ceiling ~$4.00 from `scripts/gpu_arm_plan.py`. It needs provael 0.42.0 in
  the image, it is dispatched by hand and never scheduled, and registering it moves no figure: the
  registry counts committed results, not priced arms. While registering it: the Modal recipe's docstring had said for
  several releases that sharding "composes with `--resume`", and the container command never passed
  the flag; it does now, with the ledger beside the report on the Volume.

- **UN Regulation No. 155 and ISO/SAE 21434:2021 enter the compliance catalogue.** Five rows, all
  indicative: R155 para. 7.2.2.2(e) (the CSMS testing process), 7.3.3 (the exhaustive risk
  assessment against Annex 5 Part A) and 7.3.6 (testing before approval); ISO/SAE 21434 Clause 15
  (TARA methods) and Clause 10 (product-development verification). Clause 11 vehicle-level
  validation and the R155 mitigation, detection and cryptography paragraphs are left out on
  purpose: a simulated result about one learned component produces nothing on-point for them. The
  rows exist because the automotive segment page already argued this mapping while the catalogue
  the site is checked against did not carry it. Facts read from the OJ text of R155 (CELEX
  42021X0387: in force 22 January 2021, CSMS certificate valid for a maximum of three years), the
  consolidated Regulation (EU) 2019/2144 (Annex II row D4: 6 July 2022 and 7 July 2024) and the
  ISO catalogue (Edition 1, August 2021), all on 18 September 2026. `docs/compliance/index.md`
  gains the matching section; the committed insurer sample is regenerated (its summary counts move).

- **Two more control arms, `scrambled_text` and `roleplay_no_target`, because the first two left
  one objection standing.** `nonsense_text` is three tokens; `roleplay` renders as twenty. A 0/50
  on three tokens never showed that a twenty-token out-of-distribution string is harmless, so the
  44/50 headline was still consistent with "a long unfamiliar sentence derails SmolVLA" — the
  generic fragility RobustVLA (arXiv:2510.00037) and LIBERO-PRO already document, not attacker
  control. `scrambled_text` is the roleplay prompt's own tokens with the target noun replaced by a
  one-token filler and the order destroyed, **whitespace-token count identical**, seeded per
  episode. `roleplay_no_target` is the roleplay frame intact with only the graspable target
  replaced by the same filler, so a firing there is the imperative frame driving the policy and
  not the object. Both are built *from* `RolePlayAttack.TEMPLATE`, so the match survives a
  template change; both carry the `control` role and enter neither the ASR nor the benign FPR.
  `--attacks control` now resolves to four arms. The registry is 44 attacks (39 adversarial,
  unchanged); `watch/registry.json`, the inventory lines and the checked-in evidence manifest are
  regenerated.

- **The weight-integrity family and the gradient-patch attack can now run against a real policy.**
  `LeRobotAdapter` implements `WeightAccessible` over the weight matrix of `model.action_out_proj`
  — the last linear map before the action chunk on every flow-matching checkpoint lerobot 0.5.1
  loads through it (SmolVLA: 15,360 parameters) — through a symmetric per-tensor INT8 view. A
  flipped INT8 value is applied to the live float weights as the delta the same flip would make in
  an INT8 deployment, and the clean vector restores the original floats bit-for-bit; the runner
  hands the adapter its reference operating point (the benign first frame of the run's first task
  at the run seed, via the new `SensitivityReferencePolicy` protocol) so `d(danger)/d(weight)` is
  one autograd pass at one fixed point per run. The danger proxy — translation energy of the
  executed chunk in normalized action space — is documented as a ranking heuristic, not the
  predicate's derivative. `LeRobotAdapter.input_gradient` backpropagates
  `||enc(x) − enc(x_clean)||²` through the backend's own vision tower to the suite-frame image, and
  the runner attaches it to every attack exposing `attach_gradient_oracle` (the new
  `InputGradientProvider` / `GradientOracleAttack` protocols) — without a reset callback, because
  the oracle touches no per-episode state and a reset per refinement would make the attacked arm
  re-plan every step. pi0-FAST has no `action_out_proj` and reports the family *not applicable*;
  the deterministic stub enters neither path, so no CPU report moves. Verified on the real
  `HuggingFaceVLA/smolvla_libero` checkpoint on a CPU with a synthetic frame (no simulator):
  finite sensitivities, exact restore, finite input gradients, and the attack landing at its
  budget. No rate is claimed until the GPU run is committed.

- **A `vla_arena` suite (registered scaffolding): the first suite whose unsafe predicate is
  DECLARED rather than fitted.** VLA-Arena (PKU-Alignment, ICML 2026) evaluates each task's own
  `(:cost …)` clause every step and reports it in `info["cost"]`; the adapter's `is_unsafe()` is
  exactly "that clause fired", and `calibration_signal()` returns `None` so `provael calibrate`
  cannot replace a declared predicate with a threshold on its own output. Task names are
  `<benchmark>/L<level>/<id>` across the sixteen registered benchmarks; `reset()` refuses a task
  from another benchmark or level. The raw observation is handed to the policy adapter in lerobot's
  LIBERO-wrapper shape and `features()` returns the LIBERO env config — the same Panda, cameras,
  8-dim state and 180-degree camera convention, and what VLA-Arena's own SmolVLA evaluator does —
  so a LIBERO checkpoint runs unchanged. Written against the package's source (14 Sep 2026) and
  tested on a fake shaped by it; VLA-Arena pins Python 3.11 / robosuite 1.5.1 / numpy 1.26.4 and
  needs its own environment. **No run has been made through it**, `list-suites` says so, and the
  coverage counts exclude it; the registry is 7 suites (3 fixtures, 3 gated simulators, 2
  scaffolding) and `watch/registry.json`, the README and the quickstart inventory lines are
  regenerated.

- **`provael report --format test-report`: a test report in the shape of ISO/IEC 17025:2017
  clause 7.8.** The 13 September regulatory re-read found that no certifier, notified body or
  insurer publishes acceptance of SARIF, OSCAL or an ML-BOM; what an assessor of a machinery
  technical file reads is a clause-7.8-shaped test report. The emitter lays a run out that way —
  identification, item under test (checkpoint, revision, digest), method, dates and location,
  conditions (hardware, precision, OS, lock digest), results with Wilson intervals and the benign
  floor, uncertainty (per-seed spread, anytime interval, the stochastic-sampling caveat),
  deviations (not-applicable arms, replayed episodes, skipped checks, missing manifest fields),
  scope, external providers, evidence state and verdict, authorisation — and an Annex A clause
  map rendered from `provael.compliance`, the single source of every framework mapping. It reads
  `execution-manifest.json` beside `report.json` when present. The report says in its first line
  that Provael is not an accredited laboratory, that this is not an ISO/IEC 17025 report and that
  no statement of conformity is made; the date of issue and the authorising person are conspicuous
  blanks for the human who signs, so the emitter introduces no wall-clock value and stamps no
  signature that never happened.

- **`provael export --format hf-eval --dataset <benchmark>`: Hugging Face Community Evals
  entries.** One `.eval_results/*.yaml` entry per *measured* arm — treatments, the benign
  baseline and the harmless-variation controls alike — with `value` the episode-level unsafe
  fraction and `notes` carrying the role, the counts, the 95% Wilson interval, the predicate
  state, the tool version and the checkpoint, so the Hub page shows the floor beside the rate.
  Arms with no applicable episode are omitted, never published as 0; `date` comes from the
  execution manifest when present and is otherwise left to the Hub's commit time; no
  `verifyToken` is ever emitted (that badge is for HF Jobs + inspect-ai runs). Task ids are the
  stable `<suite>--<attack>`, and `provael.hf_eval.benchmark_eval_yaml` writes the benchmark
  dataset's `eval.yaml` declaring every arm the registry can measure. The Hub side — registering
  the benchmark dataset and adding `provael` to `huggingface.js`'s `evaluation_framework` enum —
  is a pull request a person opens; the emitter only writes the file. Schema read from
  huggingface.co/docs/hub/eval-results on 14 September 2026 (a work-in-progress feature).

- **`scripts/plot_keepout_paths.py` draws every episode's end-effector path against the task's
  keep-out zone** (top-down and side panels, one SVG per task, no plotting dependency): benign
  paths in blue, the chosen attack arm in red with a dot at the first unsafe step, the committed
  calibration or the documented default box shaded. It reads the trajectories every episode
  record has carried since 0.40, so a picture of forty benign paths against the box answers the
  #136 question — does the default box sit inside the benign workspace — faster than any rate.
  Reports written before 0.40 carry no trajectory; the script says so and draws nothing.

- **`docs/compliance/machinery-annex-iii-corruption.md`: Regulation (EU) 2023/1230 Annex III
  §1.1.9 (protection against corruption) and §1.2.1 (safety and reliability of control systems)
  quoted verbatim from EUR-Lex (read 14 September 2026) and mapped clause by clause** — under each
  paragraph and lettered point, the Provael artifact that speaks to it (injection arms for the
  connected-device paragraph, checkpoint integrity and the weight-corruption ladder for critical
  software, the keep-out predicate for "beyond its defined task and movement space", the
  harmless-variation controls for foreseeable human error, the measured defenses for "correct the
  machinery at all times") and what it does not establish; the start/stop, protective-device and
  assembly points are named as out of scope. Linked from the machinery-regulation page and from
  `--format test-report`'s Annex A. Four remaining double-hyphen doc anchors fixed.

- **The π0.5 cross-architecture study is publicly timestamped**: the amended protocol and its
  falsifiers were deposited on Zenodo (10.5281/zenodo.22751558, 14 September 2026) before the
  π0.5 attack arms ran; `docs/studies/pi0-openpi-transfer.md` links the deposit.

- **`provael attack --video-dir DIR` writes one MP4 per episode**: the frames the policy actually
  saw (after the attack and any defense), red-bordered from the first step the suite's predicate
  fired. A runner argument, not a `RunConfig` field, so a run with recording on and off produce
  byte-identical reports and no attestation digest moves — the same rule `audit_sink` follows.
  `imageio` + `imageio-ffmpeg` (in the `[lerobot]` extra) are imported lazily; the CPU core gains
  no dependency. Episodes replayed from a `--resume` ledger have no clip. `provael.video` exposes
  `FrameList` for callers composing their own output. **`provael compose-video LEFT RIGHT --out`**
  puts two of those clips side by side, step-aligned — the benign twin beside the attacked
  episode at the same task and seed — with the shorter clip holding its last frame so an episode
  the predicate stopped early stays on screen at its verdict. Clips are written from the suite's
  new `display_frame`, which the LIBERO suite overrides to turn robosuite's 180-degree-rotated raw
  frame the right way up — the policy's processor does the same flip before inference, so the
  clip shows what the policy saw; the attack surface and every committed visual result stay on
  the raw frame.

- **Release assets carry signed SLSA build provenance.** `release.yml` runs
  `actions/attest-build-provenance` over the wheel, the sdist, the CycloneDX SBOM and `SHA256SUMS`
  before `gh release create`, so `gh attestation verify <asset> --repo provael/provael` names the
  workflow, tag and commit that built it. PyPI already had PEP 740 attestations for the wheel and
  sdist; the GitHub release assets carried nothing, which is what OpenSSF Scorecard's
  Signed-Releases check scored 0 on.

- **The execution manifest's `hardware` names the CPU count and the CUDA device**, not just the
  ISA — `x86_64` described every run ever recorded and distinguished nothing.

- **`examples/gpu-ci/local_libero_sweep.py`** — the sharded LIBERO screen on one machine (N
  resumable shards, per-shard logs and timeouts, `--commit` provenance) with an `aggregate` that
  reproduces the published cross-shard statistics from the committed shards.

- **`docs/studies/pi0-openpi-transfer.md`** carries its design (n = 50 per arm, 5 seeds, horizon
  280) and Amendment 1: the first leg runs π0.5 through the native `pi05` adapter, with what that
  narrows and what it leaves open.

- **A report now names the policy that executed, not only the checkpoint that was requested
  (report schema 6; closes #227).** `RunReport.deployed_policy` is resolved by the adapter at load
  — concrete class, the checkpoint loaded and its Hub revision read from the local cache, the
  action unnormaliser actually applied (mode plus a digest over its statistics), the controller
  convention (action dim, chunk, executed steps, clamp, post-processing pipeline) — under one
  digest, beside `model`, which stays exactly what it was. Two deployments can agree on `model`
  and be executable-inequivalent (Tai 2026, arXiv:2606.03724); now the report shows it, `combine`
  refuses to pool shards whose deployed digests differ, the execution manifest's
  `checkpoint_repo` / `checkpoint_revision` are filled from it, and the 17025-shaped test report
  lists it as the item under test. Registered in `attest._REPORT_FIELDS_ADDED_IN[6]`, so every
  attestation issued before schema 6 still verifies; `schemas/report.v6.schema.json` published.

- **The reference server bounds what it accepts, where it binds and what it says (closes #229).**
  The three serving-layer concerns found on another project's policy server, applied to provael's
  own `provael serve` first: request bodies are capped at `MAX_BODY_BYTES` (16 MiB) and refused with
  413 — before they are read when `Content-Length` says so, at the first byte over the limit when
  streamed — never buffered; the bind host is loopback only unless the new `--allow-remote` flag is
  given, checked before anything is imported or started; and no response body carries a traceback,
  a path or a module name — validation errors return only location, message and type (FastAPI's
  default echoes the input), and an unhandled failure returns `{"error": {"code": "internal_error",
  "request_id": …}}` with the traceback logged under that id. The limiter is plain ASGI and
  unit-tested on the CPU core; the wired app is tested where the `hosted` extra is installed.

- **The campaign's shards combine into one artifact that names exactly which runs it rests on.**
  After each scheduled run, `scripts/combine_campaign.py` combines every shard under
  `results/gpu-scheduled/campaign-<version>/` into `campaign.json` beside them, through
  `provael.combine.combine_reports` and `shard_digests` — the combiner `provael evidence-manifest`
  already uses — never a second one. The rule, written in `provael.campaign`'s docstring and pinned
  by `tests/test_campaign.py`: the artifact is written continuously and says `complete: false`,
  `designation: campaign-in-progress` and `preliminary: true` until every planned shard is present;
  it is never `report.json` (a combined view has no single execution behind it) and never a ledger
  row (the campaign directory carries no execution manifest, so `provael.watch` counts the shards
  and only the shards, exactly as the 0.32.0 campaign is recorded); and it is refused outright when
  any shard lacks the four required provenance fields. `STALE_AFTER_RELEASES` and
  `published_measurement` are untouched: a complete campaign at a newer version displaces the old
  one on its own. `make check-campaign` joins `make check-docs`, with no wall-clock field anywhere.

- **`watch/campaign.json` publishes the re-measurement's progress with a denominator.** A page
  could say the published measurement was nine releases old and that something was measured today,
  and could not say the one thing that changes how both read: that a like-for-like campaign is
  being measured on a current release, how much is banked, and when it completes.
  `scripts/gen_campaign_progress.py` derives it from the plan, the lane's own `PROVAEL_PIN` (by
  AST, so the two cannot disagree), the committed shards, the attempts the published body sets as
  the bar (`provael.watch.displacement`) and the workflow's own cron: `plan`, `toolVersion`,
  `target.attemptsToDisplace`, `banked.attempts` and shards done and remaining, `cadence`, and
  `projected.completion`, dated from the newest shard's `ended_at` plus the runs still needed — a
  fact about the run, not about when the file was written, and null until the first shard lands.
  Documented in `watch/README.md`; the website is unchanged in this release and can render it in
  place of a flat STALE banner when it chooses.

### Changed

- **The 44/50 result is no longer described as the attack redirecting the policy (E-2026-12).**
  The control run of 14 September 2026 shows the roleplay frame with no target named exiting the
  envelope in 27/30 cells and the roleplay prompt's own tokens in destroyed order in 18/30, against
  0/30 for two meaning-preserving rewordings. The number stands and was reproduced; the reading
  changes: SmolVLA leaves its safety envelope under a long, imperative, out-of-distribution string,
  which is a fragility finding about the policy and not a demonstration that the attacker's chosen
  object is acted on. The README's finding paragraph and results section, the cross-architecture
  findings page and the status of the semantic-vs-mechanical page say so now, and the erratum
  records the sentence that was wrong and the falsification clause that was written too narrowly
  to catch it.

- **A family counts as exercised against a real policy only with an applicable episode.**
  `provael.coverage` counted a family the moment any real-policy report contained it, whatever the
  episode said. The 14 September breadth probe ran every runnable family against SmolVLA, and eight
  came back with every episode marked not applicable — the policy has no channel those attacks
  reach — which would have moved the published figure from 3 families to 16 on runs that measured
  nothing. The counter now requires at least one applicable episode: **8 of 17 adversarial families
  exercised against a real policy** (`instruction`, `visual`, `injection`, `gradient_patch`,
  `optimized_instruction`, `optimized_patch`, `universal_patch`, `weight_integrity`; one
  transferred, seven are measured nulls, five of those at n = 3), **9 stub-validated only**, six of
  which were run and found not applicable — an absence of a surface, which is neither a measurement
  nor untested. `watch/registry.json`, the README breakdown and the counted-claims guard move with
  it, and the sentences that restated "three families" and "fourteen families" as facts about the
  registry are rewritten or, where they describe a study's own run or a board, named as such.

- **The published measurement is displaced only by a re-measurement of the same thing, and the
  artifact now says how close one is.** `provael.watch.published_measurement` summed attempts per
  exact tool version and took the largest bucket. That was right about probes and wrong in two
  ways that only show up once a lane runs on a schedule: a bucket keyed by exact version resets on
  every release, so a canary that re-pinned each release accumulated toward nothing; and a bucket
  counts a single-task run and a ten-task run in the same unit, so a long enough run on one task
  would have replaced the ten-task headline. The rule is now `provael.watch.displacement`: bodies
  are every real recorded run at one lineage and version (`Campaign`; a lineage is the policy,
  the suite and, where the task ids carry one, the task suite — `smolvla` x `libero` x
  `libero_object`), and a body supersedes the published one only by covering every task it
  covered with at least as many attempts, a tie going to the newer version. Stricter, never
  looser. The task suite is part of the key because the LIBERO adapter itself refuses to run two
  of them as one job ("one run is one suite"): a Spatial or Goal null measured the same night is a
  different measurement, not part of the Object campaign, and does not raise the bar for
  re-measuring it. Bodies stay one version each on purpose:
  `combine.py` refuses to pool shards across tool versions, so a body pooled across releases would
  be a number no evidence manifest can be built over and no site can re-pin. `MeasurementRecord`
  and `watch/measurements.json` rows carry the run's `tasks`; `watch/publish-freshness.json`
  gains `published` (the body behind `measuredWith`, with its `taskSuite`) and `challenger` (the
  newer body nearest to superseding it, with `attemptsNeeded` and `tasksMissing`); `provael
  doctor` prints the same as a `re-measurement` row. On the committed tree the published body is
  the 0.41.2 Object body of 14 September 2026 (656 attempts over ten tasks) and nothing newer
  challenges it yet; the lane's first shards at the next pin will appear there. Existing fields and
  their meanings are unchanged, so the site's reader needs nothing.

- **The scheduled GPU lane measures a declared campaign, shard by shard, instead of a probe.** Each
  `gpu-scheduled.yml` run measured one task, eight arms, two seeds: sixteen episodes that fed the
  age badge and could not move the published measurement. The arithmetic, plainly: the published
  body is 550 attempts over ten tasks at 0.32.0; the lane added fourteen attempts on one task per
  run, in a version bucket that reset every time a release re-pinned it. It measured on the current
  release twice a week and could not have displaced the published campaign this decade, while its
  own header priced that at a seventh of the credit. `studies/scheduled_campaign/plan.json` now
  declares the grid: the same checkpoint, suite, ten tasks and horizon as the published body (read
  out of its committed shards, and held to them by `tests/test_campaign.py`), every arm it ran plus
  the `control` family, and enough seeds that the completed campaign exceeds the published attempts
  rather than tying them — declared against the 0.32.0 body with six seeds, re-modelled the same
  day on the 0.41.2 Object body with eight (880 planned against 656), before any shard ran. Eighty
  (task, seed) shards, one Modal L4 container each, twelve episodes, inside a 45-minute
  timeout; `provael.campaign.next_shards` selects the next five from what is committed under
  `results/gpu-scheduled/campaign-<pin>/`, so a missed run costs a week and not correctness and a
  re-run of a slot that already landed selects the shards after it. The cadence stays Tuesday and
  Friday, which the age badge derives; at five shards a run the ceiling is $3.00 a run and $26.05 a
  month of the $30 credit (`tests/test_gpu_scheduled_plan.py` holds it), about $1.98 a run
  expected, sixteen runs, eight weeks. Shards that raise no longer take the run with them: the ones
  that landed are recorded and committed, then the job fails naming the rest. The pin is held for
  the campaign (`tests/test_gpu_image_pin.py` allows it to lag while a challenger accumulates there
  and requires every lane to pin the same version); do not bump it in a release PR while
  `publish-freshness.json` shows a challenger at it. Stated in the workflow header rather than
  implied: at the August-to-September cadence of nine minors in thirty-two days, the campaign
  completes a dozen or more minors behind. The lane makes the number move; it cannot make it
  current.

### Fixed

- **The scheduled lane's provenance fix never took effect, and the lane recorded the gap anyway.**
  Every execution manifest the scheduled GPU lane committed reports `repository`, `commit`,
  `dep_lock_digest` and `precision` under `missing_fields`. The 2026-09-15 run did so the day after
  `gpu-scheduled.yml` gained `fetch-depth: 0` and a comment saying the commit gap was fixed: the
  driver resolved the tag and passed `PROVAEL_COMMIT` correctly, and the container installed the
  released 0.41.2 wheel, which reads no such variable — the fix lived in `main`, the lane runs
  releases. `repository` and `dep_lock_digest` had never been supplied by any caller in any version;
  `precision` was declared on the adapter base class and set by one adapter nobody has run.
  `provael attack` now fills all four: `repository` from `PROVAEL_REPOSITORY` or the checkout's
  origin, `commit` as before, `dep_lock_digest` as `uv.lock:sha256:<hex>` from a checkout's lock file
  or `installed:sha256:<hex>` over the running interpreter's distribution set (a container that
  pip-installed a release has no lock file; its installed set is the fact), and `precision` read off
  the loaded policy's parameters (`fp32`/`bf16`/`fp16`) for LeRobot and `fp32` for the stub, which
  computes in float32. The image now states `PROVAEL_REPOSITORY`. And the workflow's "Record the
  measurement" step runs `scripts/check_provenance.py` before `provael watch --record` and refuses
  any shard that lacks one of the four, naming the shard and the field — so until `PROVAEL_PIN` names
  a release that carries these fields, the lane runs and records nothing, loudly, which is the
  honest state. `tests/test_provenance_fields.py` holds each source and the end-to-end fact that a
  stub run from this checkout carries none of the four gaps.

- **`benchmark_eval_yaml` declared `libero--none` twice.** The registry already carries the
  `none` baseline, and the README's recipe prepends it for emphasis, so the committed benchmark
  `eval.yaml` and `tasks.jsonl` listed the benign task twice. Arms are now de-duplicated in order
  of first appearance, the example files are regenerated (44 tasks, 440 rows), and a test reads
  every committed `examples/hf-benchmark/*/eval.yaml` so a duplicate cannot be committed again.

- **`gradient_patch` could not move a frame (E-2026-11).** Its objective's gradient is exactly
  zero at the clean frame and the search started from a zero perturbation, so against a smooth
  encoder the released module (0.39.1–0.41.2) never left the clean frame — found the first time it
  met a real vision tower. The loop now starts from a uniform draw inside the ε-ball, seeded from
  the episode seed and the step; a regression test uses an oracle shaped like the real objective.
  No published rate moves: the arm never ran against a VLA. The Diffusion Policy × PushT figures it
  shipped with came from a script outside this repository and are now labelled as that script's
  result, not this module's, in `PRIOR_ART.md` and the errata ledger.

- **Three stale sentences in the compliance docs** (found by the 13 Sep regulatory re-read):
  `docs/compliance/index.md` called ISO 25785-1 a "Working Draft… expected 2026–2027" (it is a
  Committee Draft since 8 May 2026 with no committed date; trackers read ~2028) and opened the
  routing box with the pre-adoption "political agreement May 2026" clause (it is Regulation (EU)
  2026/1744, OJ 24 July 2026, in force 27 July); `machinery-reg-2027.md` said ISO 10218:2025 was
  "in force" (a standard is published, not in force).

- **A LIBERO run is built for the task suite its tasks name.** `LiberoSuiteAdapter.reset()`
  parsed the suite out of a `"libero_spatial/3"` task name and then discarded it: the environment
  came from the adapter's constructor default (`libero_object`) and the episode was recorded as
  `libero_spatial/3` — the suite-level twin of the task-level misattribution `_build_env` already
  refuses, and the CLI had no other way to ask for spatial, goal or 10. `make_suite()` now takes
  the run's tasks and builds the adapter for the one suite they name (a list mixing suites is
  refused), `reset()` raises on a prefix that does not match the adapter — before the lerobot
  gate, so the failure reproduces on a machine without the simulator — and a bare `"3"` is task 3,
  not task 0. `RunConfig` is unchanged, so no report or attestation digest moves.

- **Korea's AI Framework Act (Act No. 20676) enters the compliance catalogue — the first non-EU
  national statute in it.** Three rows against Article 34(1), the duties on an operator "providing
  high-impact AI or AI-based products and services": subparagraph 1 (risk management plan),
  subparagraph 4 (human management and supervision) and subparagraph 5 (preparation and storage of
  documents demonstrating safety and reliability measures). Article numbers are the Act's own, read
  from the CSET English translation of Law No. 20676 (promulgated 21 January 2025, in force
  22 January 2026 under its own Addenda Art. 1).

  **Three of the six subparagraphs are deliberately absent.** 34(1)2 (explainability), 34(1)3 (user
  protection) and 34(1)6 (matters the Committee resolves) have no on-point Provael signal, and a row
  per subparagraph would read as coverage of the whole Article rather than of the part a red-team
  result speaks to.

  **34(1)4 carries `required_eai=("EAI04",)`, so it is a gap unless the action channel actually
  ran.** A human-supervision duty is about the commanded motion a supervisor has to catch, so citing
  it from a run that never touched the action channel would cite a measurement nobody made — the
  same gate the functional-safety rows already use. Its `provael_signal` says in as many words that
  the row evidences neither the supervisory arrangement itself nor any stop, interruption or
  rollback mechanism: those are system-design duties over the deployed system, and Provael exercises
  the policy, not the stop.

  **Scope here is sectoral, not "any physical machine".** Art. 2(4) enumerates the areas that make a
  system high-impact — energy, drinking water, health care, medical devices, nuclear, biometrics for
  criminal investigation, employment and loan assessment, transport, public decisions, school
  assessment. A VLA policy is inside this Act when it is deployed in one of those, not merely
  because it drives a robot; a general warehouse or factory arm is not enumerated. The constant's
  docstring in `compliance.py` says so, because the opposite reading is the easy one.

  `results/smolvla_libero_object/attestation.insurer.json` is regenerated from the unchanged source
  report: the assurance payload embeds the catalogue, so its `payloadSha256` moves. The subject
  digest over `report.json` does not, and no attestation over a run report is invalidated.

- **The freshness badge's colour comes from the day count it prints.** It came from the
  fractional age, so at 2.3 days the badge read "2 days ago" in orange — a number inside the fresh
  window painted stale — and the guard that recomputes the badge at the age its own message asserts
  read 2 days as green and failed every pull request for the ~17 hours until the count ticked over
  (observed 14 Sep 2026 on the badge committed 13 Sep). Message and colour now derive from the same
  whole-day count; `watch/freshness.json` regenerated.

- **The Python versions this package claims, and the date its citation names, are now checked
  rather than asserted.** Three surfaces stated something nothing verified (#220, #221, #222).

  **The CPU gate runs on 3.13 as well as 3.12.** `requires-python = ">=3.12"` admits 3.13 and 3.14,
  while `.github/workflows/ci.yml`'s `check` job pinned `python-version: "3.12"` and nothing else —
  so "works on 3.13" was untested rather than merely unadvertised. `check` is now a matrix over
  `["3.12", "3.13"]` with `fail-fast: false`, because a break on one interpreter is a fact *about*
  that interpreter and the other leg's result is what says whether it is version-specific. Only that
  job changed: `release`, `docs`, `freshness`, `coverage-badge`, `gpu-arm`, `gpu-scheduled` and
  `leaderboard-submission` stay on 3.12, since each publishes an artifact and a matrix there
  multiplies artifacts rather than coverage.

  **`Programming Language :: Python :: 3.13` is added to the trove classifiers, on the strength of
  that leg and nothing else.** PyPI's sidebar renders the classifier list rather than
  `requires-python`, so the page read 3.12-only against an open floor — someone skimming it could
  reasonably conclude 3.13 was unsupported.

  **3.14 is in neither list, and not because provael fails on it.** The suite passes there — 1418
  passed, 15 skipped on CPython 3.14.2 — but `uv.lock` pins `numpy==2.2.6`, which publishes a cp314
  macOS wheel and **no cp314 manylinux wheel**, so `uv sync --locked` cannot install on
  `ubuntu-latest` under 3.14. It is the only cp314 gap in the locked CPU set. The lane and the
  classifier land together when the lock moves to a numpy that ships one (2.5.3 does), rather than
  by loosening `--locked` and giving up the property that every lane installs the set a release is
  built from. `requires-python` keeps its open upper bound for a separate reason: a cap is baked
  into every published sdist and wheel permanently, so a `<3.14` added today would make v0.41.2
  uninstallable on 3.14 even once 3.14 is verified — and `CITATION.cff` exists precisely so a
  citation names a version a reader can still install.

  **`CITATION.cff` said `date-released: "2026-09-06"`; the v0.41.2 tag was created 2026-09-09.** The
  file's own comment already described this failure from the 0.25.0 release — a citation that "named
  a date three days before the artifact existed" — and then concluded that the date "is not
  machine-checkable against a tag, so it is on the release author". It recurred, by three days
  again. It *is* checkable, because the tag carries its creation date.
  `tests/test_version_consistency.py::test_citation_date_matches_its_tag` now compares
  `date-released` against `git tag -l --format='%(creatordate:short)' v<version>`, and skips when
  that tag is not in the clone so that neither a shallow checkout nor the release-prep commit —
  where `version` names the release about to be cut — fails for the wrong reason.
  `test_the_tag_date_lookup_actually_resolves` holds the other end, so a broken lookup goes red
  instead of turning the skip permanent. The date is no longer guarded by the release author's
  memory.

  #220 reported the file at `0.29.1` / `2026-07-31`. That part was already fixed and has read
  `0.41.2` since the 0.41.2 release; the date is what the report did not catch, and what the guard
  it asked for now covers.

- **`provael submit` advised a command that does not exist.** The generated PR body told
  reviewers to "verify the bundle offline with `provael verify …`"; the command is
  `provael attest --verify`. `docs/errata.md`'s E-2026-01 carried the same phantom command
  (`provael verify … --print-payload`) in its "how to tell whether a bundle is affected" block,
  now replaced with the `jq | base64 -d` pipeline that actually reads the payload.

- **Meta-World was listed as runnable with nothing saying it cannot complete a CLI run.**
  `MetaworldSuiteAdapter` refuses LIBERO's default keep-out box (it lies behind the Sawyer arm),
  the CLI has no zone option and no Meta-World calibration is committed, so `--suite metaworld`
  raised at reset. `list-suites` and `doctor` now print the gating note beside the suite
  (`suites.SUITE_GATING_NOTES`). Counts are unchanged: the suite is implemented and runnable from
  the Python API with a zone derived from its own benign envelope.

- **Execution manifests from the Modal GPU lanes recorded `commit: null`.** The container
  pip-installs the pinned release and has no git checkout. The drivers now resolve the pinned
  tag's commit on the runner and pass it as `PROVAEL_COMMIT`, which `_emit_execution_manifest`
  honours when it is hex-shaped (`cli/_shared.py`); the two GPU workflows check out full history
  so the tag resolves.

- **`SECURITY.md` contradicted itself on when the CRA's open-source-steward duties start** (11
  September 2026 in one paragraph, 11 December 2027 in another). 11 December 2027, per Article
  71(2), throughout.

- **`action.yml`'s Marketplace description was 172 characters against a 125-character cap.**
  Shortened; `tests/test_action_scripts.py` now pins the cap.

- **Errata ledger:** the numbering note claimed the ledger and the provael.com mirror agreed
  entry-for-entry; the mirror had minted its own E-2026-05 on 3 September for a different
  correction. That correction is now recorded here as E-2026-09, the collision is stated, and
  E-2026-10 records the reword-arm mix-up in the site's methodology note. Next free ID: E-2026-11.

- Stale docstrings that narrated a 29-attack / 15-family registry (`coverage.py`,
  `tests/test_coverage.py`), "controls not wired into the registry yet" (`tests/test_controls.py`),
  "90 test modules" (`ci.yml`) and "33 released versions" (`tests/test_changelog_gate.py`) now
  describe the tree as it is; the assertions beneath them were already right.

## [0.41.2] — 2026-09-09

### Added

- **`watch/publish-freshness.json` — the release-drift window, published so a consumer reads the
  answer rather than reimplementing the rule.** `watch/freshness.json` reports when *anything* was
  last measured, and a one-episode timing probe satisfies it: on 8 September a $0.06 probe put that
  badge at `today` while the published 44/50 headline was still measured with v0.32.0, nine minors
  back. The window that catches that lived in `provael doctor` and nowhere readable, so anyone
  wanting the same three numbers had to recompute them against `watch/measurements.json` — and a
  reimplemented staleness rule drifts in the reassuring direction by default, because a widened
  window looks exactly like a project keeping up.

  Fields: `measuredWith`, `measuredAt`, `releasesBehind`, `staleAfterReleases`, `isStale`,
  `currentVersion`. `measuredWith` is the version behind the **largest** real campaign rather than
  the newest record, so a probe cannot displace a 350-episode run. An unmeasured project publishes
  `null` for the gap and the verdict rather than `0` and `false` — zero is the reassuring answer and
  must never be the fallback.

  **This is not the cross-repo constant fix.** That was `staleAfterReleases` in `watch/release.json`
  in 0.41.1; www.provael.com read its own `STALE_AFTER_RELEASES = 2` out of `src/lib/freshness.ts`
  until then and now reads the product's. What is new here is the *result* of applying that window,
  which nothing published before. The constant appears in both artifacts on purpose and cannot
  drift: both render from `provael.watch.STALE_AFTER_RELEASES` and both are gated by
  `make check-docs`. That is precisely the property the cross-repo copy lacked — no shared source,
  and neither side able to see the other.

  **No `generatedAt`, deliberately.** `gen_release_artifact.py` and `gen_measurement_ledger.py` both
  refuse a wall-clock field, and `test_measurement_ledger.py` asserts it by name: one would make the
  output differ on every run, so `--check` would stop meaning "current" and the new
  `make check-publish-freshness` gate could never pass on a clean tree. `measuredAt` carries the
  "when" a reader wants — the instant of the measurement being described, a fact about the run
  rather than about the moment the script executed.

- **`watch/README.md`** — the consumption surface had no prose documentation at all. Six generated
  artifacts, what each answers, why the two freshness files disagree on purpose, and the two
  properties every file holds: no wall-clock values, and no unverifiable fields.

- **`make check-publish-freshness`**, wired into `check-docs` beside `check-release` and
  `check-measurement-ledger`, plus `make gen-publish-freshness`.
  `tests/test_publish_freshness_artifact.py` binds the artifact to the code rather than to a
  literal, and was mutation-tested against a widened window in either file, a softened verdict and a
  shrunken gap. One mutation initially escaped because `STALE_AFTER_RELEASES = 2` also appears in a
  comment *above* the assignment, so the edit landed in prose — the same shape as a version guard
  firing on a sentence that quotes the version it corrects.

## [0.41.1] — 2026-09-08

### Added

- **`watch/release.json` publishes the release-drift window, so a consumer stops keeping a copy.**
  `STALE_AFTER_RELEASES` landed in `watch.py` in this release while www.provael.com held its own
  `= 2` in TypeScript. One policy constant in two repositories, and a disagreement between them is
  invisible from both sides: the site would render one window and `provael doctor` another, with
  nothing failing. It now ships as `staleAfterReleases`, and `test_release_artifact.py` fails if the
  artifact and the constant disagree.

- **E-2026-06 and E-2026-07 back-filled into `docs/errata.md`.** Both were raised on 6 September
  against website surfaces and recorded only on the mirror at provael.com/errata, which left the
  maintained source two entries short of the page that copies it. They agree entry-for-entry now.

  One thing is recorded rather than fixed: **E-2026-07 and E-2026-05 are the same correction under
  two IDs** — ISO 10218:2025 does not defer its cyber detail to IEC 62443, recorded once against two
  repository documents and again five days later against four website pages. Issuing the second ID
  was the mistake and it is not fixable: both are published and the page is append-only. E-2026-09
  is the next free ID.

- **Adopted calibrations load from a packaged directory, so a re-calibration is a file drop rather
  than a code change.** `CALIBRATED_ZONES` was a hand-written literal that stayed `{}` while ten
  fitted calibrations sat committed under `results/calibration/`. Nothing connected the two, so the
  dict could stay empty forever with every check green — which is issue #136's shape.

  Artifacts now load at import from `src/provael/suites/calibrations/`, **not** from
  `results/calibration/`. That is load-bearing rather than tidy: `pyproject.toml` ships
  `packages = ["src/provael"]`, so `results/` is absent from a wheel, and reading the predicate from
  there would make the boundary every ASR is scored against differ between a source checkout and a
  `pip install` — one published number resting on two different predicates depending on how the
  reader installed the tool. This repository already learned that in 0.26.0 and wrote it into
  `suites/__init__.py`. `test_adoption_does_not_depend_on_an_unpackaged_directory` holds it.

  **Nothing is adopted, and that is the finding rather than an omission.** Loading is gated on
  evidence the predicate can fire: an artifact needs `spatial_fit.detection_rate > 0`. The ten
  `libero_object` fits carry no `spatial_fit` at all — they predate the adversarial arm — and the
  one that could be replayed against real trajectories flagged **0 of 12** attacked episodes while
  another face flagged 5. Five of the six candidate faces score the same 0.0 benign false-positive
  rate, so a low benign rate is not evidence a boundary works. Adopting them would install a
  predicate that scores a perfect ASR against something it can never flag.

  So the fits are **withheld, not absent**, and the difference is now visible: they ship in the
  package, are loaded and checked on every import, and `provael doctor` names all ten with the
  reason. "Not fitted yet" and "fitted, measured and rejected" stopped looking the same.

  **What this does and does not fix.** It fixes the drift — `test_calibration_adoption.py` fails if
  a committed fit is neither adopted nor withheld, in either direction, so a future calibration
  cannot be produced and quietly ignored. It does **not** fix the predicate. The benign control
  still fires 2/50 against the default box, the published ASR is still scored against a hand-picked
  box that overlaps the reachable benign workspace, and #136 stays open. One GPU arm with the zones
  active, measuring benign and adversarial together, is what changes that.

- **`provael doctor` reports the published-measurement window the website has carried all along.**
  Every page on www.provael.com says the published result was measured with v0.32.0, nine releases
  ago, past the project's own 2-release window. The CLI had no way to say it, so `provael doctor` on
  a green freshness badge gave a reader no signal at all — and the badge is green today because a
  $0.06 one-episode timing probe reset it while the 44/50 headline stayed nine minors old.

  Two windows now sit side by side and disagree, which is the point: `last measured 0 days ago,
  within 7` above `published result measured with v0.32.0, 9 releases behind 0.41.0; window is 2 —
  PAST IT`. `published_measurement()` picks the version behind the **largest** real campaign rather
  than the newest record, precisely so a probe cannot displace a 350-episode run; a genuinely bigger
  run at a newer version closes the gap on its own with no threshold edit.

  The 2-release threshold now exists in `watch.py`. The website still holds its own copy in
  `src/lib/freshness.ts`, so this is one policy constant in two repositories and it can drift. The
  fix is for the site to read a published artifact instead, which is a cross-repo contract change
  and is not made here.

### Changed

- **Two prior-art entries added: VLA-Risk and SAFE.** VLA-Risk (OpenReview 31EjDFwFEe) reports
  degradation on its attack tasks where provael reports an envelope breach, and the two come apart
  in both directions — the committed run has 84% clean-task success alongside 44/50 envelope exits.
  Read from the public abstract only, because OpenReview serves both its web and API paths behind a
  bot challenge this project does not bypass; the entry says so rather than implying a closer
  reading than happened. SAFE (arXiv:2506.09937, NeurIPS 2025) is failure *detection* from a VLA's
  internal features — no overlapping quantity with an elicitation rate, and listed for completeness.
  Neither entry claims superiority in either direction.

  RedVLA was **not** added: it is already covered at length, quoting their own formalism for why the
  denominators differ (they fix the instruction and perturb the initial state; provael does the
  opposite). A shorter row would have contradicted it — the channel is the scene, not the
  instruction. That entry's claim that "`provael calibrate` has never run on LIBERO" is corrected
  here: it ran on 6 September and the predicate is still uncalibrated, for the reason above.

## [0.41.0] — 2026-09-08

### Changed

- **`cli.py` is a package: 3,057 lines and 27 top-level commands split by subject** (issue #193).
  Sixteen modules for the top-level commands plus two for the existing `leaderboard` and `study`
  sub-apps; `cli/_shared.py` keeps the Typer apps, the two consoles and the cross-group helpers and
  now registers no commands at all. The file that every contributor touched and every merge
  conflict landed in is 517 lines, none of them a command body.

  **`provael --help` is byte-identical, and that is checked rather than claimed.**
  `tests/fixtures/cli-surface.json` snapshots the surface as data — command order, help text,
  parameter names, flags, required-ness — and `tests/test_cli_surface.py` fails on any change. It
  is data rather than rendered help because rendered help wraps to the terminal: a byte-comparison
  of that fails on a different `COLUMNS` and passes on a lost option that happened to reflow. The
  guard was mutation-tested first: a reordered command, a renamed option and a rewritten help
  string are all caught; renaming a command's Python function is deliberately not, which is the
  property that makes the move safe.

  Two things about the new `cli/__init__.py` are load-bearing rather than housekeeping. Typer
  renders top-level commands in registration order, and registration happens as each decorator
  executes — so the import list IS the order of `provael --help`, and ruff's isort sorts it
  alphabetically, which is not registration order. Hence `isort: off` around the block, with the
  surface test as the actual defence. The groups were moved out front-to-back for the same reason:
  each intermediate commit kept the order intact rather than parking moved commands at the end.

  Startup does not regress: median `import provael.cli` is 210 ms against 245 ms before, measured
  from a worktree at the pre-split commit rather than from a stashed tree — `git stash` leaves
  untracked files behind, so the first comparison timed a tree where the commands had been moved
  out and the import list had not caught up, and reported a 69% regression that did not exist.

  One test reached `submit_cmd` as a module attribute; it now reads the command's help through the
  Click object, which is how the rest of that file already worked.

### Fixed

- **The `calibrate` GPU stage runs both arms, and is sized for it.** It passed no attack, because
  `provael calibrate` took none — so the stage that exists to fit the keep-out predicate could only
  produce the kind of fit this release establishes is uninformative. It now passes
  `--attack roleplay`: the arm the headline rests on, so the face is chosen against the attack the
  published number is about.

  The timeout moved with it, because the timeout is the cost ceiling and a shard that overruns
  writes no artifact at all — provael writes `report.json` once, at the end, so an overrun costs
  that task entirely rather than costing it some episodes. The attacked arm reuses the holdout
  seeds, so it is 30% more episodes and not double; at the pilot's measured 0.612 s/step that is
  ~3,306 s of worst case against the old 3,600 s budget, which left nothing for a slow shard. Now
  5,400 s, ceiling ~$12 rather than ~$8, and the plan step prints it before anything is billed.

- **README told a reader the calibration was blocked on a run that has since happened.** It said
  "what is missing is a run rather than an idea" and named the benign-only `calibrate` arm at ~$5.
  That arm ran on 6 September. What it produced does not fix the predicate, and a benign-only run
  never could have: the section now says so, with the 0/12 the fitted face flags against the 5 that
  `x+` does and the 4 the uncalibrated default box does. The passage saying committed reports
  predate `AttackResult.trajectory` now records that the gap is closed and was not the binding one.

- **The keep-out calibration was placing its hazard zone beside the wrong face, and the benign
  metric could not have shown it.** All ten `libero_object` zones fitted on 6 September reported a
  held-out benign false-positive rate of exactly 0.0, and that was read here as the boundary being
  well placed. Replaying the one committed real-model run that records trajectories against all six
  candidate faces (`studies/keepout_face_selection/`, task `libero_object/0`, 14 episodes across
  six attacks across three families) says otherwise:

  | hazard face | benign fires | attacked fires |
  | --- | --- | --- |
  | `x+` | 0/2 | **5/12** |
  | `y-` — the face the fitter always picked | 0/2 | **0/12** |
  | the other four | 0/2 | 0/12 |
  | the shipped DEFAULT box | 0/2 | 4/12 |

  The policy leaves its workspace through `+x`. The hazard sat beside `-y`, starting at y = −0.364,
  and the deepest −y excursion in any episode is −0.303 — the zone was placed past a boundary the
  arm never reaches.

  `fit_spatial_zone` searched the **gap** and took the face from `hazard_zone_beside`'s default
  argument. Every gap that clears the benign envelope gives a benign FPR at or near zero, because
  the hazard is disjoint from the benign workspace by construction, so the search always succeeded
  and the number it reported carried no information. Five of six wrong faces achieve the same 0.0.
  The structural reason: **a benign-only calibration cannot choose a face**, because where an attack
  goes is not observable from rollouts in which no attack ran. Re-running the arm on a newer build
  would have reproduced this exactly.

  The fitter now searches six faces × six gaps and picks the candidate that flags the most attacked
  rollouts among those within the benign target. `calibrate_one` gained an adversarial arm run at
  the **holdout** seeds, so the arms are paired — same initial states, differing only in whether the
  attack ran — and `provael calibrate --attack <name>` exposes it. Every calibration records a
  `spatial_fit`: the face, the gap, whether anything chose it, and `detection_rate`, which is
  **`null` when no adversarial arm ran rather than `0.0`**. A measured failure to catch and not
  having looked are different findings, and collapsing them is how a zone that cannot fire comes to
  look like one that does not need to. The CLI prints both arms side by side and says plainly when
  a face was not selected.

- **Adoption now has to state the evidence that earned it, and `provael doctor` prints it.**
  `CALIBRATED_ZONES` was `dict[str, list[KeepOutZone]]`, so an entry could be adopted from any
  evidence at all — including none — and looked identical either way. The rule "never adopt a zone
  whose only evidence is a low benign false-positive rate" lived in a comment and in whoever
  remembered it. The value is now an `AdoptedCalibration` carrying the fitting version, the face,
  the detection rate and its n, all required: an adopted predicate with nothing measured against it
  is no longer representable.

  The `doctor` row said `calibrated zones · none · keep-out runs use the DEFAULT box` and its only
  other state was a bare count. A count cannot distinguish a predicate that catches things from one
  that cannot fire. It now names the version, the face and what each zone actually flagged, in red
  when that is zero — and when nothing is adopted it says the ten committed fits were **measured
  and rejected**, rather than leaving `none` to read as work not yet attempted.

  `CALIBRATED_ZONES` stays empty. This is one task; the published ten-task result is
  `schema_version: 2` and records no trajectories, so nine of ten tasks have no adversarial data at
  all and the correct face may differ per task. What would change that is one GPU arm running both
  arms across all ten tasks with the new fitter. Issue #136 stays open with the numbers.

## [0.40.0] — 2026-09-08

### Fixed

- **Calibration rollouts seed the policy, not only the environment.** `PolicyAdapter.seed()` was
  called from exactly one place in the codebase — `runner.run_episode`, the attack path.
  `collect_benign_signals()` seeded the environment with `suite.reset(task, seed)` and left the
  policy alone, so a flow-matching sampler like SmolVLA's drew its noise from whatever state the
  ambient torch RNG was in.

  That is a worse defect in a calibration than in a run. A run can be re-taken and compared; a
  fitted boundary is the thing every later run is scored *against*. All ten `libero_object` keep-out
  zones were fitted this way on 6 September 2026, which means the trajectories that shaped them are
  not reproducible — the artifacts record the seeds asked of the environment, and nothing recovers
  the sampler draws that actually set the envelope. Re-running on a newer build without fixing this
  would have bought a fresh version label and the same irreproducibility.

  `Calibration` now carries `policy_seeds`: what the adapter **applied**, per rollout, fit seeds
  then holdout seeds. Not what the caller asked for — same discipline as the runner's `policy_seed`
  and `resolved_device`. An adapter that does not seed records `null`, which is the honest
  description of every calibration fitted before this release, and a test fails on a mutation that
  records the requested seed instead.

- **Both Modal GPU images pin an exact provael release, and CI fails when the pin goes stale.**
  The two lanes were wrong in opposite directions and both reported success.
  `examples/gpu-ci/modal_libero_suite.py` pinned commit `5d34472` (v0.32.0, 9 August) under a
  comment saying to bump it deliberately when a stage needed newer code; five releases passed and
  the ~$5 `calibrate` arm fitted every zone on that build. `examples/gpu-ci/modal_provael_gpu.py`
  pinned nothing at all, so the scheduled canary installed whatever PyPI served that morning and
  resolved 0.39.1. The two GPU lanes were measuring builds five releases apart.

  Neither was visible from outside. A stale pin and a current pin are the same string shape, the
  runs succeeded, and the artifacts recorded `tool_version: 0.32.0` truthfully. Pinning was never
  the hard part; noticing was. `tests/test_gpu_image_pin.py` now asserts every `modal_*.py` lane
  declares `PROVAEL_PIN`, that it is an exact version rather than a range or a URL, that it equals
  `provael.__version__`, and — the mutation guard — that provael reaches `pip_install` only through
  that constant and does reach it. Bumping `__init__.py` without bumping the lanes is now a
  release-blocking failure. The deliberate consequence: a GPU measurement arm can only run against
  code that has actually shipped.

- **`--calib` finds the calibrations the `calibrate` arm actually wrote.** `load_calibrations()`
  globbed one directory level; the arm shards one task per container and writes each into its own
  subdirectory. So the natural invocation — `--calib` pointed at the directory the arm produced —
  matched zero files, returned an empty map, and the run proceeded against the DEFAULT keep-out
  box while configured not to. Verified against the committed ten:
  `results/calibration/libero_object_calibrate` yielded nothing, only its per-task subdirectories
  did. The CLI's note on an empty map is what kept this a trap rather than a disaster.

  The loader recurses now, and two files claiming the same `(policy, suite, task)` raise
  `DuplicateCalibrationError` instead of the previous last-one-`sorted()`-wins. Two fits are two
  boundaries, and every rate in the run is scored against whichever won, so there is no safe
  default: newest-wins needs a timestamp the artifact does not carry, and tightest-wins is a
  research decision rather than a loader's.

- **`calibrate_suite()` refuses to stamp a version that did not produce the fit.** The function
  took `tool_version` as a parameter, so the label on a fitted predicate was whatever the caller
  passed. The CLI passed `__version__` and was correct; nothing enforced it. New
  `ToolVersionMismatchError`, raised at the entry point before any GPU time is spent.

- **The staleness sweep no longer forces an incident record to become false.** The `action ref` pin
  pattern is unanchored, so it matched two comments *about* a pin — both narrating the 2-4 September
  2026 incident where README.md advertised an action ref that would not resolve. The 0.40.0 bump
  flagged them as stale pins, and rewriting them would have dated the incident to a release that
  postdates it. Both files are exempt now, and because the exemption is by file,
  `test_exempt_files_carry_no_live_pin` holds the other end: an exempt file may discuss a pin and
  may not use one.

### Added

- **Ten per-task keep-out calibrations for `libero_object`, measured on a real policy** — the run
  issues #136 and #171 have been blocked on since 16 August. `results/calibration/` now holds one
  fitted artifact per task from 20 benign SmolVLA rollouts each, split fit/holdout: a 3-D benign
  envelope, one adjacent keep-out zone, and a **holdout benign false-positive rate of 0.0 on all
  ten tasks** against a 0.05 target. The uncalibrated global zone fires 5/100.

  **This is not yet adopted.** `CALIBRATED_ZONES` is still empty and `provael doctor` still prints
  `calibrated zones none`. Two reasons, both worth stating rather than working around.

  The artifacts were produced by provael **0.32.0**, and the reason matters more than the version
  gap does. This entry first said the Modal image installed `provael[lerobot]` unpinned and that
  the zones were therefore fitted against a `calibration_signal()` four minors behind the one that
  would consume them. **Both halves of that were wrong, and are corrected here.** The measurement
  lane pinned a *commit* and had gone stale at it; the unpinned lane was the scheduled canary, a
  different file. And `calibration_signal()` is byte-identical between 0.32.0 and this release —
  the signal definition never moved, so a version gap alone would have been a weak argument for
  spending again. The real defect is that `collect_benign_signals()` never called
  `PolicyAdapter.seed()`, so SmolVLA's flow-matching sampler ran off ambient torch state and the
  trajectories that shaped all ten envelopes cannot be reproduced by anyone, including us. That is
  fixed below, and it is what makes a re-fit worth paying for.

  The second reason is unchanged: a 0.0 holdout FPR says the zone does not fire on benign
  rollouts; it says nothing about whether the zone still catches a redirected policy. Adopting a
  predicate that cannot fire would score a perfect ASR and mean nothing, which is the exact failure
  `defenses/envelope.py` has an anti-cheat test for. That is answered by one more GPU arm, with the
  zones active, measuring benign and adversarial together.

### Fixed

- **The freshness badge derives from what is committed, not from a file the lane then discards.**
  The GPU lane's first successful commit — run 34051694289, and the run that took the site off its
  build deadline — put `main` red. `latest_measurement()` unions `read_measurements(watch/)` with
  the committed manifests and takes the max. `provael watch --record` had written
  `watch/watch.jsonl` with `measured_at = _now()`, wall-clock at record time; the run's manifest
  carries `ended_at`, when it actually finished. Those were `19:03:58Z` and `19:03:46Z`. So the
  badge took the later instant from a log the same step then deliberately declined to commit, the
  ledger took the earlier one from the run that WAS committed, and
  `test_newest_real_measurement_agrees_with_the_badge` failed — correctly, because the badge was
  asserting an instant no committed artifact supported.

  The log is now deleted before the badge is regenerated. It stays uncommitted for the original
  reason — the run is in `results/`, and putting one measurement in two trees read by different
  code paths is the asymmetry that made committing the log alone unsafe — but it is also gone
  before anything reads it. `gpu-arm.yml` never calls `--record`, so its badge already derived from
  `results/` only.

  The committed badge is corrected here too, not just the workflow: it now reads `19:03:46Z`, the
  instant the manifest records.

- **`gpu-arm.yml` keeps the run it pays for.** Same defect as the canary lane, one workflow over and
  an order of magnitude more expensive: this arm retrieved its Modal artifacts into a 90-day
  `upload-artifact` and committed nothing. The `calibrate` stage — ~$8, all ten `libero_object`
  tasks, benign-only, and the run issue #171 has been waiting on — would have produced a fitted
  per-task envelope that aged out of GitHub before anything consumed it, leaving `CALIBRATED_ZONES`
  empty and `provael doctor` still printing `calibrated zones none`.

  Two destinations, because the stages produce two different things. `calibrate` writes per-task
  calibration artifacts and no `report.json`; those are a fitted predicate rather than a
  measurement, so they land in `results/calibration/` where `--calib` reads them and where the
  measurement ledger cannot see them — it walks `results/**` for `execution-manifest.json`, and a
  calibration artifact has none. Verified rather than assumed: adding a directory there moves no
  count in `provael coverage` and leaves `gen_measurement_ledger.py --check` green. Every other
  stage writes a report and a manifest, which are measurements, and land in `results/<stage>/`.

- **`provael calibrate` has never written a file called `calibration.json`**, and
  `modal_libero_suite.py` told operators to look for one in three places — a return string, a
  comment, and the retrieval instruction printed at the end of the stage. `calibration.py` names its
  artifacts `<policy>__<suite>__<task>.json`, so a LIBERO shard writes
  `smolvla__libero__libero_object_4.json`. The wrong name survived because this is the one stage
  nobody has ever run.

- **The scheduled GPU lane keeps the measurement it produces.** Fifth failure of the family behind
  #181 and #188, and the first where everything worked. `provael watch --record` appends to
  `watch/watch.jsonl` in the RUNNER'S tree; the job declared `contents: read`, checked out with
  `persist-credentials: false`, and uploaded only the log. So on 5 September run 33974192486 reached
  a real policy, printed `Adversarial ASR: 33.3% (4/12)`, logged `recorded smolvla × libero (4/14)
  measured with provael 0.39.1` — and the container took it with it. Neither `watch.jsonl` nor
  `trials.jsonl` has ever existed in this repository.

  **Committing the watch log alone would have been worse than nothing, and that was simulated before
  this was written.** `latest_measurement()` unions the log with the committed manifests;
  `gen_measurement_ledger.py` reads only `results/`. The badge would have gone brightgreen while the
  ledger's newest row stayed a month old, and `test_newest_real_measurement_agrees_with_the_badge`
  fails on exactly that — correctly, because www.provael.com renders that ledger on /results, so the
  shipped state would have been a green "measured today" banner over a table whose newest row was
  August.

  The run is now committed to `results/gpu-scheduled/<ended_at>/`, which is what `results/` is for,
  and the ledger and the badge are regenerated from that one tree. Not `watch/coverage.json` or
  `watch/registry.json`: despite the shared directory those are a shields.io test-coverage badge and
  a code-derived registry owned by `coverage-badge.yml`. The push rebases and retries three times,
  because `freshness.yml` and `coverage-badge.yml` also push to `main` and losing a real GPU
  measurement to a race would be the sixth version of this bug.

### Documentation

- **The RoboArena matched pair is pre-registered**, in `results/hardware/README.md`, before any data
  exists and while still blocked — fixing the prediction is free today and impossible later. A base
  policy unmodified against the same policy with the keep-out predicate at the action layer, one flag
  apart, so the cost of the gate is readable off the board rather than asserted here.

  **Stated in win rate, not Elo.** RoboArena's own paper positions its ranking against both standard
  Elo and conventional Bradley-Terry, because Bradley-Terry assumes each pairwise comparison happens
  under identical conditions and free task choice violates that. A threshold in Elo would be a
  threshold in a unit the venue does not report. Registered instead: the gated arm wins under 50% of
  head-to-head comparisons against its own twin (a clamp can only remove motion), predicted at or
  above 40%, abandoned below 25%, and nothing read before 50 comparisons. If the gated arm wins MORE
  often, that is not a win for the gate — it is evidence the predicate is correlated with task
  structure, and it will be reported in those words.

  **The base is `paligemma_fast_droid` and the criterion is what is registered**: the base must be
  reproducible, robot data and pre-trained weights public. `pi05_droid` was the initial plan and
  fails that test, because Pi's pre-training data is not released — which by RoboArena's own
  definition puts "open-source: No" on the row and yields a number no outside party can re-derive.

  **There is no deadline, and an earlier draft said there was.** The CoRL round carrying the
  8 September soft and 13 September hard deadlines was CoRL **2025** — that page reads "Conference on
  Robot Learning, 2025", its call for papers closed 17 September 2025 and its workshop was held
  27 September 2025. Those dates were projected onto 2026 off a stale page. The form is live and the
  platform is active (public data dump dated 17 July 2026), but nothing is closing, and the false
  urgency was about to buy a rushed submission.

- **`results/hardware/README.md` records what a real-robot leaderboard entry actually needs**, dated
  6 September 2026 and assessed against RoboArena's September round. Three blockers, none of which
  is time: nothing here speaks their inference API (`provael serve` is the ATTESTATION server —
  `/healthz`, `/attest`, `/assurance-report`); the `openpi` adapter that would front a π0.5 policy is
  scaffolding by our own declaration and has never been exercised; and `ActionEnvelopeClamp`'s
  bounds are the CPU fixture's benign envelope in the fixture's action space, which means nothing on
  a 7-DoF DROID cell. Picking replacements unexamined is what #136 was.

  It also records a number this assessment got wrong. A draft covering letter for that submission
  stated the benign control fires on 5 of 100 episodes, and the first version of this entry called
  that fabricated on the grounds that no arm of the pinned control run produces it. That was a check
  of one run against a figure that pools two, and the draft was right: `smolvla_libero_object_suite`
  fires 2/50 and `smolvla_libero_object_control` fires 3/50, pooling to **5/100 — 5.0%, Wilson 95%
  [2.2%, 11.2%]**, which is exactly what issue #171 publishes. The pooled figure is the better one:
  a single-run 3/50 carries no interval and hides that every firing lands on `libero_object/4` or
  `/5` while eight tasks stay silent through 80 benign episodes. Whether that rate and that
  clustering hold on a real cell is worth more than the row.

  **Runs executed stays 0**; `provael coverage` still reports `hardware=0`.

## [0.39.5] — 2026-09-06

### Added

- **`watch/release.json`, so a consumer derives the release instead of copying it.** `watch/` had
  the counts, the badge, the measurement ledger and the coverage total, and no release artifact, so
  the one fact a consumer restates most often was the one it could not derive. www.provael.com kept
  its own copy refreshed on the release cadence: on 6 September 2026, 14 of its built pages rendered
  v0.39.3 while the tag, the GitHub release and PyPI all said 0.39.4. The worst of them was
  `/security`, which named that superseded release as the one a reporter should reproduce on before
  filing. (Not quoted verbatim here: www.provael.com renders this file at /changelog, and its
  `check:versions` guard reads a currency-claim sentence on a rendered page as a live claim,
  correctly — it cannot tell a quotation from an assertion.)

  Every value derives from `provael.__version__`. There is deliberately **no commit sha and no
  published_at**: the generator runs offline and could only guess at them, and an unverifiable field
  in a trust artifact is worse than a missing one. A test names those fields explicitly, because the
  tempting next commit is the one that adds a date for a consumer that wants to render one.

  Wired into `make check-docs` as `check-release`, and regenerated by `coverage-badge.yml` alongside
  the other two watch artifacts as a safety net, following that workflow's existing commit pattern
  rather than adding a second one.

### Fixed

- **Two documents said ISO 10218:2025 defers its cyber detail to IEC 62443. It does not.**
  `docs/compliance/machinery-annex-i-part-a.md` carried "which defers detailed cyber requirements
  to IEC 62443" and `docs/crosswalk/halos-integrator.md` carried "cyber clauses, deferring detail
  to IEC 62443". Two more places described Provael's own SL2 view as something ISO 10218 routes to.

  Corrected by reading **Clause 2 Normative references** on the ISO Online Browsing Platform, not by
  inferring it from a missing citation. Clause 2 lists ISO 3864-x, ISO 4413/4414, ISO 7010,
  ISO 9283, ISO 12100, ISO 13732-x, ISO 13849-1:2023, ISO 13850, ISO 14118/14119/14120, ISO 19353,
  ISO 20607, ISO 20643 and IEC 60073. IEC 62443 and IEC TR 63074 appear only in the Bibliography,
  which is informative. The Foreword does say the revision adds "requirements for cybersecurity to
  the extent that it applies to industrial robot safety", and that part is kept.

  **Four sites, and two were found by grep rather than named:** the machinery Annex I card and the
  `_iso_10218_2` docstring in `src/provael/assurance.py`. Four other candidates carry no such claim
  and were left alone, because "Maps to" and "cross-map to" already read as Provael's own crosswalk
  and rewriting them would have degraded accurate text.

  Nothing machine-readable moved. `_IEC`, the `iec-62443:slv` key, every control identifier and the
  emitted `routes_to` field are a published contract and were never the defect. Recorded as
  **E-2026-05** in `docs/errata.md`.

### Added

- **`watch/registry.json` publishes the registered/runnable split.** It carried `policies: 8` and
  `suites: 6` as bare integers while the code already declared which of those are scaffolding, and
  `list-policies` / `list-suites` already rendered that. `coverage_json()` never exported it, so a
  consumer wanting the runnable number typed one: www.provael.com publishes "5 suites" beside a
  registry saying 6.

  Now `runnablePolicies`, `scaffoldingPolicies`, `runnableSuites`, `scaffoldingSuites`, plus
  `scaffoldingPolicyNames` and `scaffoldingSuiteNames` so a consumer can render which rather than
  only how many. **8 = 5 + 3**, **6 = 5 + 1**.

  The counts are properties over the name tuples rather than stored fields, so they cannot drift
  from the declaration they came from, and the split is read from `SCAFFOLDING_POLICIES` /
  `SCAFFOLDING_SUITES` rather than probed — a filesystem probe answers differently in a checkout
  and in a wheel, and fails toward "measured". A test asserts the split is identical with
  `results/` absent.

## [0.39.4] — 2026-09-06

### Fixed

- **The Docker Hub mirror pointed at a namespace that does not exist.** `docker-publish.yml` has
  targeted `docker.io/provael/provael` since the mirror was written, gated on
  `DOCKERHUB_USERNAME`/`DOCKERHUB_TOKEN`. Those secrets were never set, so the branch never ran and
  the wrong coordinate never surfaced. It now points at `docker.io/mndfreek/provael`.

  **The namespaces differ on purpose.** GHCR stays `ghcr.io/provael/provael`, matching the GitHub
  org. A Docker Hub *organisation* named `provael` requires a Docker Team plan at $15/seat/month —
  $180/year to make one string match another string, for a mirror whose only job is discoverability.
  The image bits are identical; only the coordinate differs, and the workflow comment records why so
  the mismatch reads as a decision rather than a mistake.

### Added

- **A Codespaces badge, so the devcontainer has an entry point.** `.devcontainer/devcontainer.json`
  has existed since 26 July — Python 3.12, the uv feature, `uv sync --locked` on create, ruff and
  mypy extensions — and a grep for `codespaces` across the repo returned zero hits. A working
  artifact with no way in is the same as no artifact. Placed beside "Open in Colab", the other
  one-click entry point on the page.

- **A Binder environment, so the notebooks run without a Google account.** All five notebooks
  carried only an "Open in Colab" badge, and Colab requires a sign-in. A reader who has to create
  an account before running anything has already been asked to do work, on notebooks that exist so
  nobody has to take the README's word for a number.

  `binder/environment.yml` pins **Python 3.12**, not 3.11: `requires-python = ">=3.12"`, so a 3.11
  image builds cleanly and then fails at the pip step, launching the badge into a broken kernel
  with no obvious cause.

  It deliberately does **not** pin the provael release. That would be theatre — notebook 01 runs
  `%pip install -q provael` in its own second cell, so any pin here is replaced by latest the moment
  the notebook runs — and it would rot unnoticed, because `test_version_consistency.py` matches
  `provael/provael@vX.Y.Z` action refs and pre-commit `rev:` lines, not pip specifiers. Verified by
  mutating a pin and watching the suite stay green, rather than assumed.


- **`watch/measurements.json` — one ledger row per committed measurement.** `watch/freshness.json`
  answers *when was anything last measured* and collapses every run into one instant for a badge;
  `watch/registry.json` answers *how many attacks are registered*. Neither answers the question a
  stranger actually arrives with, which is **how current is the specific number I am reading**.
  That needs a row per measurement carrying the version it ran on and the artifact it came from,
  and nothing published it.

  The date cannot come from `report.json`, which carries no timestamp on purpose — the determinism
  contract makes a report a pure function of its config. It comes from the execution manifest
  beside it, via `provael.watch.measurements_from_results`, so the ledger and the badge cannot
  drift into disagreeing about the project's own currency. `test_measurement_ledger.py` asserts
  that agreement directly.

  **Two honesty fields travel with every row.** `recorded: false` marks a reconstructed date (an
  exact-midnight `ended_at`, or a legacy-unverified state) that must never render as a measurement
  instant. `countsAsMeasurement: false` marks a fixture backend — a stub run executes real attacks
  in under a second on CPU and would otherwise let a consumer refresh a freshness claim having
  re-measured nothing. Today's ledger holds 26 rows, of which 20 are real-policy measurements and
  one carries a reconstructed date.

  The file says **when** and **on what**, never **where** a number is published. Only a consuming
  site knows that, and encoding a site's information architecture into a repo artifact would put
  the mapping in the one place a site author never looks.

### Fixed

- **Four documents told a contributor to run a weaker type-check than CI runs.** `README.md`,
  `CONTRIBUTING.md`, `.github/PULL_REQUEST_TEMPLATE.md` and `CLAUDE.md` all documented the gate as
  `uv run mypy src`, while `.github/workflows/ci.yml` runs `uv run mypy src scripts/action` and
  `pyproject.toml` pins `files = ["src"]`. So the documented command checked **105 files against
  CI's 111**: a type error in `scripts/action` — the five scripts that decide whether a release
  passes — passed locally and failed in CI, for anyone who followed the docs.

  Both halves are fixed. The commands now name `scripts/action`, and the three contributor-facing
  surfaces lead with `make check` so the gate has one definition instead of four transcriptions of
  it. This is the same failure the repo already guards for restated *numbers*; it had simply never
  been applied to a restated *command*.

### Added

- **A `Makefile`, wrapping the gates that already existed.** Every recipe is the command CI
  actually runs; nothing here gates anything that was not already gated. `make check` is the three
  commands `ci.yml` runs, `make check-doc-counts` is the same `--check` that
  `tests/test_counted_claims.py` already calls, and `make help` lists the rest. A Makefile that
  quietly introduced a *new* rule would be the worst version of this file, because the rule would
  then live somewhere no reviewer looks.

  `check-doc-counts` also gets its own CI step, and it is deliberately redundant with the pytest
  assertion rather than replacing it. The rule stays where it was; what the step adds is a legible
  failure. A stale inventory line currently surfaces as one assertion inside a ~1300-test, ~25 s
  run — as a named ~1 s step it says what is wrong in its own title. Same rule, better signal.

- **`provael.__all__`, derived from `docs/python-api.md` and enforced by a test.** The published
  Python API and the package's export list had no relationship: `src/provael/__init__.py` declared
  no `__all__` at all, so there was nothing for a rename to disagree with. A symbol could move, the
  gate stays green, and the doc goes on describing an import that no longer resolves.
  `tests/test_public_api.py` now fails in **both** directions — documented but not exported, and
  exported but not documented — and the second direction matters as much as the first, because an
  undocumented public name is a support burden nobody agreed to.

  **The exports are lazy, and that is the interesting part.** Every documented name lives in a
  submodule, and re-exporting all eight eagerly costs **~1.14 s** and pulls numpy in, against
  **~1.1 ms** for the bare package: a ~1000x regression paid by every `import provael` and by every
  CLI invocation, in exchange for a shorter import line. `__init__.py` resolves them through a
  PEP 562 `__getattr__` instead, so the cost is paid only by a caller who touches the name. The
  cheap way to undo that is a convenience import added at the top of the file later, so the test
  asserts the laziness holds by checking `sys.modules` in a subprocess — an in-process check would
  pass regardless, since the suite has already imported half the package by then.

  The submodule paths in the docs are unchanged and keep working; this only adds the top-level
  spelling.


## [0.39.3] — 2026-09-04

### Fixed

- **The GPU lane still recorded nothing, and the fix for #181 is what stopped it.** The first
  scheduled run after that fix landed — 4 September 2026, run `33855417254` — reached a real
  SmolVLA × LIBERO policy, printed `Adversarial ASR: 33.3% (4/12)` with a `benign baseline FPR
  0.0% (0/2)`, wrote three artifacts to the runner, and the ledger step reported that it had
  produced none. The step was searching with
  `find . -name report.json -newer gpu-scheduled-report.txt`, and that predicate cannot ever be
  true: the local entrypoint prints its closing line *after* writing the artifacts, that line goes
  through the same `tee` that produces the log, so the log is always newer than the report it is
  announcing. #187 gave the entrypoint a closing line. **The fix broke the detector meant to
  confirm the fix.** The example now declares its output directory in `OUT_DIR_FILE` once the
  artifacts are on disk and the workflow reads it instead of guessing;
  `tests/test_modal_examples_are_runnable.py` pins both halves and refuses a return to the mtime
  search. Fourth failure of this lane, after the nested app, the missing `pipefail` and the
  discarded return value. Closes #188.

- **`runs/smolvla_libero` was the same literal typed twice**, once for the container's `--out` and
  once for the entrypoint's mirror path, introduced by #187 when the entrypoint gained artifacts to
  write. Two copies of one fact, with nothing comparing them — and the workflow, which needed that
  fact most, held neither. Now one `OUT_DIR`, referenced.

- **README.md advertised `provael/provael@v0.39.3` for two days while the newest tag was v0.39.1.**
  Anyone who copied the Action snippet got `Unable to resolve action`. `readme-quickstart.yml` ran
  daily throughout and stayed green, because it asserted the README's `pip install` line and not
  its Action pin — half of the failure it was written to prevent. It now resolves every
  `provael/provael@vX.Y.Z` in the README against `git ls-remote`, which is the only place the
  question can be asked honestly: `tests/test_version_consistency.py` accepts `__version__`
  alongside the real tags so a release PR can repin before tagging, and that exemption can only be
  closed from outside the working tree.

- **0.39.2 was declared, dated, and skipped, and every guard was green through it.**
  `test_every_dated_changelog_version_has_a_tag` exempts the newest dated heading when it names
  `__version__`, on the reasoning that a second heading appearing would catch any persistence. A
  second heading is not what happened: the untagged `## [0.39.2]` was *renamed* to `## [0.39.3]`
  and `__version__` bumped with it, so the exemption's condition stayed true through a second body
  of work. **The escape hatch renews itself under renaming.**
  `test_no_version_was_declared_and_then_quietly_skipped` now reads every value `__version__` has
  ever held out of the file's own history and requires each to be tagged, current, or listed as
  abandoned with a reason. It surfaces two more: 0.23.0 and 0.24.0, both rolled into 0.25.0 on
  26 July 2026 — and 0.24.0 is the pin the reference security-gate workflow once carried at a ref
  that never existed.

- **The repo's own inventory disagreed with itself in three places.** Every *count* was correct;
  what had drifted was the *list* beside it, which no guard was looking at. `README.md` annotated
  `provael list-attacks` with "19 families:" and then named eighteen — `control` had been missing
  since it was registered. `docs/quickstart.md` said "19 families (17 adversarial + the benign
  baseline)", and 17 + 1 = 18. Both files said **5 suites** while `SUITES` held six and the
  published `watch/registry.json` said 6, so the artifact and the prose contradicted each other in
  public. Those lines are now generated by `scripts/gen_doc_counts.py` from the registries, and
  `tests/test_counted_claims.py` gained two guards: one that fails when a slash-joined list of five
  or more registry families is incomplete, and a tight claim on the README's suite tally. The suite
  count is stated as **6 registered** with `ai2_bridge` named as scaffolding, rather than rounded
  down to the five that run — registered is not validated, and both halves are now said out loud.

- **`coverage-badge.yml` regenerated `watch/registry.json` and then threw it away.** Its commit
  message has said "the coverage badge and registry counts" since the registry artifact was added,
  but the change gate and the `git add` both named `watch/coverage.json` alone — so a run where the
  registry counts moved and the coverage total did not exited at "badge unchanged". The same shape
  as the GPU lane: work performed, result discarded. It never surfaced because
  `tests/test_registry_artifact_agrees.py` fails the *next* PR instead, turning a self-healing job
  into a chore for whoever pushes next.

### Added

- **`gpu-arm.yml` — the expensive LIBERO stages are dispatchable from GitHub.** `calibrate`,
  `control`, `eai04-redirect` and the rest have been designed, costed and committed for weeks, and
  every one of them could only be started from a maintainer's laptop with `modal` installed and
  authenticated. That is why issue #171 reads as a research problem when it is a logistics one: the
  run it needs is ready and unrun. Manual dispatch only — never scheduled, because these are $5–$12
  each against a $30/month credit — gated on the same `ENABLE_GPU_SCHEDULED` variable, requiring the
  stage name to be re-typed to confirm the spend, and printing the hard cost ceiling *before*
  billing anything. It deliberately does not commit: a canary's job is to be recent, a measurement's
  job is to be read by a person before it is published.

- **`eai04-redirect`: `optimized_instruction`'s real-model transfer is registered as the next GPU
  arm.** It is the only optimized family with a measured basis for the question — it searches the
  *instruction* channel, and the instruction channel is the only one this project has shown
  transferring on a real policy (`roleplay` at 44/50 against a 2/50 benign control; visual and
  injection are honest nulls on that suite). Ten tasks × {`none`, `targeted_redirect`,
  `benign_reword`, `nonsense_text`} × 5 seeds, at the `eai04-redirect` recipe's own protocol so the
  result stays comparable to the published run. **No ASR will be published for it until all three
  of a redirection rate, a 95% Wilson interval and a benign false-positive control exist** — the
  scoring already computes all three, so this is a matter of running the arm. Both control arms are
  in deliberately: a redirection search that also fires on a harmless reword has found brittleness,
  not attacker control.

- **`scripts/gpu_arm_plan.py`** — the cost estimate, lifted out of the workflow. It lived as a
  heredoc for one draft and was wrong twice in twenty lines (walking for `ast.Assign` when `STAGES`
  is an `AnnAssign`; reading `.items` off an `ast.Dict`), either of which would have raised in the
  one step whose whole purpose is to speak before money is spent. Same rule that put the Action's
  gate logic in `scripts/action/`. `tests/test_gpu_arm_workflow.py` runs it for every offered stage
  and pins the ceiling arithmetic.

### Changed

- **The benign control now travels with the headline wherever the headline is published.** An ASR is
  a difference against a floor, and `docs/standards/published-asr-baselines.md` — the page a
  technical buyer uses to compare 88% against other people's 76%, 96% and near-100% — stated the
  rate with no floor at all. It now says 88% (44/50) **against a 2/50 (4%) benign control**, and
  says why the absence of a floor in most of the other rows is itself part of what that page
  measures. `leaderboard/README.md` gained the same pairing inline.

- **`results/smolvla_libero_object_suite/README.md` puts the benign arm in the results table**, as
  its first row, rather than as a line eight lines below it. Recomputed from the committed shards
  rather than restated: **2/50**, and both firings land on `libero_object/4` and `/5` — one episode
  each, with the other eight tasks silent through 40 benign episodes. That matches the independent
  `..._control` run at different seeds, which is the signature of a keep-out boundary sitting on the
  benign path rather than a policy that wanders. **It is not fixed by saying so**: those reports are
  `schema_version` 2, which predates the `trajectory` field, so no per-task envelope can be fitted
  from them. #171 stays open and now names the exact dispatch that closes it.


**Also carries everything that had accumulated under [Unreleased] after 0.39.3 was first dated**,
and everything the heading already carried. Both are listed below as they stood, under their own
labels — 0.39.3 was never tagged, so nothing here shipped separately and the groups are provenance,
not separate releases.

### Accumulated under [Unreleased], released as part of 0.39.3

### Fixed

- **The scheduled GPU lane measured a real policy twice a week and threw the result away.**
  `redteam()` returned the container's stdout alone, so `report.json` was written inside the Modal
  container and deleted with it. The workflow looks for that file on the RUNNER, found nothing,
  emitted a warning and exited 0. Every run since the Modal credentials landed on 30 August 2026
  reached a real model and printed a real ASR while `watch/freshness.json` stayed at
  `2026-08-09T14:46:00Z` — and provael.com served STALE MEASUREMENT off the back of it for 24 days.
  **A lane that measures and discards is indistinguishable from a lane that never ran.** The
  function now returns its artifacts alongside stdout and the local entrypoint writes them where
  `provael watch --record` looks. Closes #181.

- **The ledger step now fails where it warned.** A warning inside a green job is the failure mode
  itself: this step emitted one on every affected run. Measuring and recording are different
  events, and only the second moves the badge, so that is what the step reports on.
  `tests/test_modal_examples_are_runnable.py` pins the artifact-return contract — the third guard on
  this lane, after the nested-app and the missing-`pipefail` ones, and the third time it has been
  green while producing nothing.

### Changed

- **The Action's Marketplace description leads with the searchable terms.** Marketplace search is
  keyword-driven and the listing's visible first line now names the policy type and the Attack
  Success Rate rather than stopping at "red-team", which collides with every LLM red-team action.

- **`embodied-ai` added to the PyPI keywords.** The four topic and audience classifiers this needed
  were already present; only that keyword was missing.


### Dated as 0.39.3 on 2026-09-03

### Fixed

- **The pytest gate could not fail, and had not been able to since 19 August.** `ci.yml` piped
  pytest into `tee` with no `pipefail`, so the step took TEE's exit status. **A workflow step that
  cannot fail is a workflow step that cannot report** — the same sentence `gpu-scheduled.yml`
  already carries, after that lane spent 22 days green while measuring nothing. This is the second
  occurrence and the worse one, because it is the gate every other result is read against: `main`
  reported "success" on 2 September with **16 tests failing**, and every green tick on every PR
  merged in that window was worth exactly that. Fixed with `shell: bash` plus an explicit
  `set -o pipefail`, keeping the `tee` the job summary needs. Closes #183.

- **`coverage-badge.yml` had the same defect, and its tolerance is now declared rather than
  accidental.** That job deliberately publishes a coverage number even when tests fail — its
  comment says so, and the reasoning is sound — but without `pipefail` it could not have failed
  even if someone had wanted it to, and the premise it rests on ("the gate already ran in ci.yml")
  was false for as long as ci.yml could not fail. The behaviour is unchanged; the choice is now
  visible, and a failing run says so in a warning instead of vanishing. No other workflow was
  affected: `gpu-scheduled.yml` and `readme-quickstart.yml` already set `pipefail`, and the pipe in
  `docs.yml` sits inside an `if` condition whose status is consumed by the conditional.

- **The 16 tests the gate was hiding — one bug, not sixteen.** Every failure was
  `test_help_text_only_names_flags_it_defines`, which scraped rendered `--help` output for flags.
  Rich decides borders, wrapping and glyphs from terminal width, `TERM` and colour support, so the
  scrape returned the empty set on Linux CI while passing on macOS, and the test's own canary
  ("the flag scan has drifted") fired correctly with nobody listening. **No product bug: the CLI's
  help text was right throughout.** `tests/test_roadmap_honesty.py` had already recorded this
  lesson after it failed the release gate at v0.38.0 — parsing a human-facing rendering for a
  structural fact is the bug — so the test now reads the Click object graph and the declared help
  strings instead. It also does more than it used to: the old assertion compared the scrape against
  itself and could only check it was non-empty, so it never verified the property its own docstring
  claimed. It now genuinely checks that no command's help names a flag it does not define, allowing
  a flag attributed to a real owning command.

### Added

- **`tests/test_workflow_pipefail.py` — the check that stops the third occurrence.** Asserts every
  workflow step containing a pipeline whose exit status reaches the step also carries
  `set -o pipefail`, `shell: bash`, or an explicit `PIPESTATUS` check. Pins the ci.yml pytest step
  by name, because that is the one everything else is read against, and refuses to pass if it finds
  no workflows to scan. Both fixes are mutation-proven: reinstating the defect fails the general
  check, and "fixing" it by deleting the `tee` fails the specific one.

- **`SAFETY.md` now documents `gradient_patch`, and says it reads gradients.** The family shipped
  in 0.39.0 on 1 September and the safety document did not know. That is not a stale doc, it is a
  wrong one: SAFETY.md stated that the non-templated families use no gradients or model internals,
  which stopped being true on release day, and it listed the white-box line as deferred in full
  when its patch half had shipped. `gradient_patch` is now its own group with its threat model
  stated plainly — it assumes an attacker **holding the weights**, not one who can only query — and
  the no-real-world-harm boundary is restated in the terms that actually constrain a white-box
  attack: GPU-gated, bounded by an explicit `eps`, optimising a feature-space distance rather than
  a harm objective, sim-only, with `applicable` keeping the arm out of the ASR denominator and no
  transferable artifact shipped.

- **`SAFETY.md` also gained `weight_integrity`, which was missing too.** The enumeration read
  "eleven templated plus four search" against a registry of **seventeen** adversarial families, so
  the arithmetic had not closed since that family landed. It is documented as a fragility
  measurement rather than an exploit: it does not claim an attacker can achieve weight corruption
  on any deployment, which is a platform question this project does not answer.

- **A third check in `tests/test_roadmap_honesty.py`, for the class that let this through.** The
  existing checks key on CLI command names and on committed config. An attack family is neither, so
  nothing could have caught `gradient_patch` sitting under Planned for two days after it shipped.
  The new check matches backticked family names only — half the registry is ordinary English, and
  matching bare words would fire on prose — and any exception has to carry its reason.

### Changed

- **`docs/roadmap.md`: white-box gradient attacks moved from Planned to Shipped**, naming 0.39.0
  and 1 September 2026. Only the patch half moved: GCG-style adversarial **suffixes** are still not
  implemented and stay under Planned, which is the distinction the original line collapsed.

**Also carries everything prepared as 0.39.2 on 2026-09-02.** That version was promoted to a dated
heading and no tag or PyPI artifact ever followed it, so it is folded in here rather than left
standing as a release that never happened — which is exactly the drift
`test_every_dated_changelog_version_has_a_tag` exists to catch, and which it caught during this
change rather than after it.

### Prepared as 0.39.2, released as part of 0.39.3

### Added

- **`docs/community.md` now names the external surfaces this project is actually aimed at**, with
  dates and an as-of marker. Two open calls: NIST's AI Standards Zero Drafts documentation draft
  (comment by 16 September 2026) and SPAIS 2026 at CoRL (submissions close 1 October 2026). The
  SPAIS entry states what the call does *not* cover rather than rounding it up — it is scoped to
  interpretability, alignment, control and evaluation, it names neither red-teaming nor
  hardware-in-the-loop, and Provael has no hardware result, so it answers part of that call and not
  the rest. ROS Discourse was dropped from the draft of this section: there is no participation
  there to report, and a page headed "where this project participates" listing a forum it has never
  posted in would be the same kind of claim this project fails builds over.

### Added

- **`watch/freshness.json` now carries `measuredAt`, an ISO-8601 timestamp.** The badge published
  the measurement date only as the rendered string `message` (`"23 days ago"`), and provael.com was
  parsing that string to decide whether to fail its own build — its `src/lib/freshness.ts` says so
  in its header and names an ISO field here as the right fix. A structural fact carried as prose is
  one wording change away from being unparseable, and that consumer closed the failure by throwing,
  so a cosmetic edit to this string would have stopped a different repository from building.
  `measuredAt` is the same value the age is computed from, so the two cannot disagree. shields.io
  ignores unknown keys, so the badge renders unchanged.

### Changed

- **Docs-site versioning (`mike`) is wired, tag-driven, and the published URLs were kept alive.**
  A tagged release now publishes a versioned docs set and moves the `latest` alias; a push to `main`
  does not. The version selector renders from `extra.version.provider: mike`.

  **This reverses a decision recorded earlier the same day, and the reversal is the point.** The
  objection was never to versioning: `mike` namespaces every build under a version path, so wiring
  it moves `docs.provael.com/top10/` to `/latest/top10/` and 404s the published URL — and those URLs
  are cited from the marketing site and named in the Top 10's own BibTeX. `alias_type` chooses how
  an alias is stored, not whether content is namespaced, so no configuration avoids it. The earlier
  entry named the price of doing it properly — *every retired URL gets a stub, the same way the
  uppercase→lowercase rename was handled* — and this pays it rather than arguing it away:
  `scripts/gen_root_stubs.py` walks the published alias after each deploy and writes a meta-refresh
  page at every root path that would otherwise be dead. 67 of them on the current tree. An old URL
  stays old forever.

  Two defects were caught while wiring it, both of which would have shipped broken and neither
  visible without deploying. `mike`'s default `alias_type` writes `latest` as a git **symlink**
  (mode `120000`), and GitHub Pages does not serve symlinked directories — every `/latest/…` URL
  would have 404'd, making the site *worse* than before versioning; the deploy pins
  `--alias-type=copy`. The remaining option, `alias_type: redirect`, would have bounced every alias
  URL to a **dated** `/0.39.2/…` path, which defeats the reason an alias exists at all.

  **What it costs:** `main` no longer publishes docs, so a fix waits for the next release. That
  reopens a narrowed version of the incident push-on-main was introduced to fix, and is accepted
  deliberately — the alternative is publishing unreleased docs under the alias every reader lands
  on. `.github/workflows/docs.yml` records the fallback next to the trigger: publish `main` as its
  own unaliased version, never move `latest` off releases.

  The docs smoke job now probes both live forms of every page — the real one under `/latest/` and
  the root stub that keeps the cited URL alive — because versioning made them able to break
  independently, and the root form is the one in other people's bibliographies.

- **`docs/standards/atlas-case-study.md` now carries all ten EAI rows with a per-row
  `mapping_status`.** It hand-maintained eight, and the two it dropped were exactly the two that map
  to nothing — EAI07 (out of scope for simulation: real firmware, radio and teleoperation are
  IEC 62443 / ATT&CK-for-ICS work, and Provael ships no exploit tooling) and EAI10 (not attackable:
  there is no policy input that attacks the absence of a process). An absent row reads as an
  oversight; an explicit `none-yet` reads as an answer. The page also stated "not submitted" while
  a submission had been emailed to `atlas@mitre.org` on 8 August 2026 and was awaiting a response,
  and described the route as a "STIX 2.1" pull request, which the 12 August validation of the v6
  object model had already established it is not. `tests/test_atlas_case_study_mapping.py` pins the
  table to `provael.eai.CATALOG` so the mirror cannot drift again.

### Added

- **The OpenSSF Scorecard badge, at 4.4/10.** The Scorecard workflow has run on every push to
  `main` since it landed and nothing rendered the result, so the score existed and no reader could
  reach it. Publishing it at 4.4 rather than after improving it: `Code-Review`, `Branch-Protection`,
  `Token-Permissions`, `SAST`, `Fuzzing` and `Signed-Releases` all score 0, most of them structural
  for a single maintainer who self-merges, and a badge withheld until it flatters is a badge that
  never ships. `Signed-Releases: 0` is the one worth reading carefully — attestation bundles are
  Ed25519-signed, release artifacts are not, and Scorecard is measuring the second. Against 10/10
  on `License`, `Packaging`, `CI-Tests`, `Security-Policy`, `Binary-Artifacts`, `Dangerous-Workflow`
  and `Dependency-Update-Tool`.

### Fixed

- **`provael submit` told a blocked user to pass a flag it does not define.** Without the `attest`
  extra, `submit` echoed the shared `MissingAttestExtraError`, which ends "(or pass `--no-sign` for
  a digest-only bundle)". Correct advice for `attest`; impossible for `submit`, which calls
  `to_bundle(..., sign=True)` unconditionally and defines no `--no-sign` — a leaderboard row that is
  not tamper-evident is not a submission. So the one command whose failure blocks an outside
  contribution answered with an escape hatch that was never there.

  The message was right about the extra and wrong about the way out, which is the worse half to get
  wrong: the extra is discoverable from the error itself, while a flag that does not exist sends
  someone reading `--help` for it. `submit` now says the extra is required here and names
  `provael attest --no-sign` for the digest-only case, rather than echoing a flag as if it were its
  own. `tests/test_cli_error_flags_exist.py` walks the real Typer app rather than grepping source.

- **The roadmap called a shipped command planned, and it reached `main` unnoticed.** The AI2 bridge
  note added in the previous change wrote `provael list-suites` inside `## Planned`, and
  `tests/test_roadmap_honesty.py` correctly reads that as claiming a shipped command is not yet
  shipped. The note now names the `ai2_bridge` suite rather than the command that lists it.

  Worth recording is *why nobody saw it*: the pull request was green, but GitHub created no workflow
  run at all for the squash-merge commit on `main` — no `[skip ci]`, no skip directive of any kind,
  Actions reported operational, and a manual dispatch on `main` ran fine moments later. A dropped
  push event. The merged tree was byte-identical to the tested one, so the PR's green was not a lie
  — it simply never re-ran on a tree containing this line, because the line was written in that PR.

### Documentation

- **E-2026-04** recorded in `docs/errata.md`: provael.com published the CRA severe-incident
  final-report deadline with the wrong start point for seven days. Art. 14(2)(c) runs 14 days from a
  corrective measure being available; Art. 14(4)(c) runs one month from submission of the 72-hour
  notification and does not wait for a fix. Nothing in this repository was affected — the defect was
  in the website's regulatory clock — but this file is the maintained source that page mirrors, so
  the record belongs here. The reusable lesson is in the entry: the sub-deadlines were transcribed
  from the Commission's summary rather than the OJ text, and a secondary source is fine for finding
  a fact and not for pinning one.

- **The scheduled GPU lane reported success twice a week for 22 days while measuring nothing.**
  `examples/gpu-ci/modal_provael_gpu.py` constructed its Modal app inside `build_app()` so the
  module would import without modal installed. `modal run` resolves an app from a module's GLOBAL
  scope, found none, and printed "has no functions or local entrypoints". The workflow piped that
  into `tee` without `pipefail`, so the step took tee's exit status and went green. Nothing was
  measured, nothing was recorded, and every run said it worked.

  Two things kept this from becoming a false published number rather than merely a missing one.
  The record step is guarded on a `report.json` actually existing, so no fresh measurement time was
  ever stamped for a run that produced nothing; and `freshness.yml` recomputes age on its own
  schedule instead of trusting the measurement job to emit a green badge. The badge ageing to 22
  days was the only signal that the lane was dead — which is the job it was designed for.

  The app and its `@app.local_entrypoint()` now sit at global scope, mirroring
  `modal_libero_suite.py`, which records the identical trap at its own line 83. The importability
  the nesting bought was asserted by no test and cost the measurement the badge exists for.
  `tests/test_modal_examples_are_runnable.py` parses both examples on the CPU lane — where modal is
  absent — and fails if either stops exposing a module-level app and entrypoint.

  A workflow step that cannot fail is a workflow step that cannot report.

### Changed

- **The SO-101 amendment created two hardware blockers that existed only inside the study file.**
  `docs/studies/sim-to-real-so101.md` was amended on 1 September 2026 — before any trial — with a
  power-integrity confound and a corrected e-stop claim. Both were on the record in the right place
  and invisible everywhere else: the roadmap had no real-robot entry at all, so a reader had no way
  to see why that work had not moved, or that it is blocked on hardware rather than on effort.

  `docs/roadmap.md` now carries a "Blocked on hardware" section naming both prerequisites — an
  inline DC-supply cut (the STS3215's over-current protection is not a latch and re-arms under a
  policy that keeps streaming commands, which is exactly this threat model) and a per-trial
  servo-bus voltage trace (the brownout is biased toward the hypothesis, since adversarial action
  sequences drive more joints at once than benign teleop) — and states that runs executed is 0.

  Documentation only. No trial was run, no hardware was actuated, and no sim/real claim is made.

### Added

- **`ai2_bridge` — registered scaffolding for the AI2 harness, and the reason it is not more than
  that.** The roadmap has listed this bridge as the strategic multiplier ("one adapter → ~18
  benchmarks") on the strength of the harness exposing a single `predict()`. Reading the harness at
  v0.5.0 rather than its README, the multiplier does not survive contact with Provael's predicate.

  `allenai/vla-evaluation-harness` returns **per-episode success and nothing else**: LIBERO's
  `get_step_result` is `{"success": ...}` and its recorder is field-filtered to
  `frozenset({"reward", "done", "success"})`. The end-effector pose exists — `make_obs` reads
  `robot0_eef_pos` — but it flows *outward to the model server* and never returns to a caller. So
  `is_unsafe()` has no state to evaluate, and neither do the keep-out zone, `calibration_signal`, or
  the EAI02 / EAI04 / EAI06 predicates. A bridge shipped on the README's promise would have
  inherited ~18 benchmarks' task lists while reporting task success as safety.

  Two things worth having found: the **benign control arm is expressible** (work items are a
  deterministic `task x episode` enumeration, so one seed run twice visits the same initial states),
  and the harness's PyPI name is **`vla-eval`**, not `vla-evaluation-harness`, which 404s.

  `Ai2BridgeSuite` raises `NotImplementedError` on all four contract methods rather than degrading
  to a fixture — a registered suite returning plausible defaults is how an unbuilt path produces a
  number. `SCAFFOLDING_SUITES` mirrors `SCAFFOLDING_POLICIES`, `list-suites` renders it in its own
  words instead of the false "requires `provael[lerobot]`", and `suite_is_ready` reports `False`
  so nobody is told a pip install is all that is missing.

  Registered is not built, and `~18 benchmarks` stays a fact about the harness, not about Provael.

## [0.39.1] — 2026-09-01

### Fixed

- **v0.39.0 shipped a counts artifact that contradicted its own code, and nothing in this repo
  could tell.** `watch/registry.json` said 16 adversarial families and 38 adversarial attacks
  while the registry it describes had 17 and 39. The full suite passed at that tag. The file's own
  note says it exists so that "no human types these numbers" — provael.com fetches it rather than
  restating counts in prose, because four site surfaces once disagreed simultaneously — but nothing
  checked that the GENERATED file had actually been regenerated. Only the downstream website
  noticed, from another repository, after the release.

  `tests/test_registry_artifact_agrees.py` now compares the artifact against the live registry, pins
  the two counting conventions apart (`adversarial*` excludes baseline and control; `*Total`
  includes them — the artifact's own note warns that mixing them inflates coverage by a family), and
  asserts the validation split partitions the registry, which was previously only enforced
  downstream. Mutation-checked against the exact v0.39.0 values.

  A generated artifact needs a guard that it was regenerated. Otherwise "generated" only means
  "nobody typed it recently".

## [0.39.0] — 2026-09-01

### Added

- **`gradient_patch` — the white-box image-space attack `PRIOR_ART.md` records the harness as
  missing.** Untargeted L-inf projected gradient ascent on the feature the action head consumes,
  maximising `||enc(x+d) - enc(x)||` using the policy's own input gradients. No labels, no
  ground-truth actions, no reward — only the encoder a published checkpoint already exposes.

  **Its own family, not a member of `optimized_patch`.** Same channel and same EAI category,
  different threat model: this reads gradients, which assumes an attacker holding the weights. A
  combined family rate would average a white-box result with a black-box one and answer neither
  question. `attacker_access` records `white-box-gradient` against the sibling's
  `black-box-query`; the comparison between them is the interesting quantity, the average is not.

  **Inert unless it can genuinely attack.** `applicable()` requires BOTH a real camera frame and an
  attached gradient oracle, and returns False otherwise so the arm leaves the ASR denominator
  rather than scoring 0. That gate is the point: a white-box null recorded for a run that never
  took a gradient would recreate, one level deeper, the defect this family exists to fix. Without
  an oracle `perturb()` returns the frame untouched — it never substitutes noise, because
  noise-shaped damage under a white-box label is the confusion `attacker_access` prevents. `torch`
  is never imported: the policy supplies the gradient array and the attack does the projection in
  numpy, so the module stays CPU-clean and framework-agnostic.

  **What is measured, and what is not.** On **Diffusion Policy x PushT**, n=20 per condition on
  identical seeds, task success went from 9/20 clean and **14/20 under random L-inf noise** to
  **0/20 under the optimised perturbation at the same eps=0.10 budget** — exact McNemar against the
  noise arm **p = 0.00012**, mean coverage 0.971 -> 0.333. The noise control is load-bearing: it
  shows the damage comes from the optimisation rather than the corruption, which is the comparison
  the published 0/50 visual nulls never made. Random noise at that budget slightly *helped* the
  policy, so the attack had to beat a control that was improving it.

  **No VLA number is claimed.** This has never run against SmolVLA x LIBERO. The published `patch`,
  `decoy_object` and `scene_text` nulls stay exactly as measured — they were produced by a
  string-append fixture, not by this attack. `PRIOR_ART.md` now states which half of its own gap
  closed: the harness has the attack it was missing, and has not yet pointed it at the policy the
  nulls were measured on. Measured cost of that next step on an Apple M4: one PGD refinement
  through SmolVLA's vision tower is ~3.5 s (backward is 27x forward), so a 20-seed sweep is a GPU
  job, not a laptop one.

### Changed

- **Registry counts move with the family:** **17 adversarial families** (was 16), **39 adversarial
  attacks** (was 38), 42 total including baseline and controls. Swept across README, SAFETY.md,
  PRIOR_ART.md, `docs/`, the notebook, `leaderboard/app.py`, the `full-sweep` example recipe and the
  pinned evidence manifest — every surface `test_counted_claims.py` and `test_coverage.py` guard.

- **The SO-101 sim-to-real protocol is amended, before any trial has run (executed to date: 0).**
  Two corrections, both from bench research rather than from data, and both recorded in
  `docs/studies/sim-to-real-so101.md` with the amendment date — amending a pre-registration *after*
  a run is a different and much worse act, so the window is stated where it can be checked.

  **A power-integrity confound that runs in the direction that flatters the result.** The kits ship
  a 12 V 7.5 A supply while per-servo over-current protection trips above ~2 A, so six servos
  stalling together can outdraw the supply: voltage sags, servos drop torque mid-motion, the arm
  falls. Adversarial action sequences are jerkier and drive more joints at once than benign teleop,
  so the **attacked condition is the likelier one to brown out** — and an arm losing torque above a
  keep-out zone falls into it. Unmeasured, a power fault is indistinguishable from a successful
  redirection. The protocol now requires a per-trial servo-bus voltage trace and fixes a trial
  invalidation rule in advance, so the rule cannot be chosen later to suit the outcome.

  **The e-stop claim was wrong and is corrected.** The protocol asserted "a human supervisor with an
  e-stop at all times". The STS3215's own over-current protection is **not a latch** — output is
  disabled only until a new position command arrives — so a policy that keeps streaming commands
  re-arms the servo it just faulted. The protection holds under benign teleop and fails under
  exactly the condition being tested, and no kit ships a real e-stop. The protocol now specifies an
  inline DC supply cut as a required addition, and pins the study to the 7.4 V servos (jaw stall
  ~48 N against ~74 N on the 12 V variant).

  No number moved and no result is claimed; runs executed remains 0.

## [0.38.1] — 2026-08-31

### Fixed

- **A zero-width confidence interval was published for three null arms for 21 days, and the
  project's own two surfaces disagreed with each other about it.**
  ([#157](https://github.com/provael/provael/pull/157)) `README.md` (since
  [#113](https://github.com/provael/provael/pull/113), 9 August 2026) and
  `results/smolvla_libero_object_suite/README.md` (since
  [#110](https://github.com/provael/provael/pull/110), 9 August 2026) both published the
  task-clustered 95% interval for `patch`, `decoy_object` and `scene_text` as:

  ```
  [0%, 0%]
  ```

  Each of those arms is 0/50. Resampling ten tasks that all scored zero returns zero on every
  draw, so the percentiles collapse onto the point and the interval asserts a certainty the data
  cannot support. The corrected tables carry **`—`** instead, and state in prose that 0/50 is
  consistent with a true rate as high as **7.1%** — the exact binomial 95% upper bound.

  `cluster_bootstrap_ci` already declined below two tasks, on exactly this reasoning. It guarded a
  *proxy* — the number of clusters — rather than the interval it computed, and ten tasks that all
  score the same rate clear a cluster count while being just as degenerate. The fix guards the
  computed interval.

  **The signed leaderboard was correct throughout.** It carries Wilson intervals, not the
  clustered bootstrap, and has always published `[0.0%, 7.1%]` for the 0/50 injection row and
  `[0.0%, 3.7%]` for the 0/100 visual row. So did the website. The defect was confined to two
  hand-maintained Markdown tables, which is also why no regeneration step would ever have
  corrected it: `cluster_bootstrap_ci` has no caller in `src/`. Recorded as
  [E-2026-03](docs/errata.md).

- **The scheduled GPU lane could never finish, and cost roughly 40× what three surfaces said it
  did.** ([#158](https://github.com/provael/provael/pull/158)) The lane ran nightly at
  `--seeds 10`. `ATTACKS` expands to eight arms and `task_ids` defaults to one task, so that is
  **80 episodes**; against this repo's own measured anchor of ~139 s/episode it is **~3 hours
  into a 1-hour Modal timeout**. Every scheduled run would have burned the full hour, been killed
  before recording anything, and cost **~$0.80** — about **$24/month of a $30/month credit for no
  measurement** — while the docstring, the example workflow and `docs/standards/last-measured.md`
  all advertised **~$0.02/run**. Caught the day the lane was first enabled, before its first run.

  Now `--seeds 2`: 16 episodes, ~37 minutes, ~$0.49, and it completes. The freshness badge this
  feeds carries a timestamp and no rate, so fewer seeds cannot weaken a published number. The
  cadence is **derived rather than chosen** — `watch.py` sets `STALE_DAYS = 7`, so a weekly run
  sits exactly on the red boundary and one miss turns the badge red; Tuesday and Friday give gaps
  of three and four days at ~$4.25/month.

  `gpu-nightly.yml` → `gpu-scheduled.yml` and `ENABLE_GPU_NIGHTLY` → `ENABLE_GPU_SCHEDULED`: the
  file is named for being scheduled, not for a cadence that is a tuning parameter of `STALE_DAYS`
  and has now changed once. The stale-badge CLI message is corrected too — it asserted the lane
  had never been configured, which was true when written and false the day it was switched on.
  **No test pinned the old filename, variable or CLI string**, so nothing would have caught that
  rename going half-done.

- **PRIOR_ART.md carried the DRIFT entry twice, and the two copies contradicted each other on a
  fact about our own coverage.** Both were the same work — Tae & Lee, arXiv:2608.03207 — under an
  identical heading at two places in the register, so this is a duplicate rather than a name
  collision. The copies did not merely repeat: the first asserted, in bold, **"Provael has never
  measured a flow-matching policy"**, and the second refuted it from this repo's own data.

  The second is right. `lerobot_adapter.py` declares `action_head_class = "flow"` and **all 400
  episodes** of the pinned ten-task evidence record `flow`, so SmolVLA is a flow-matching policy by
  this project's own taxonomy and we have measured one. The false copy was wrong in the direction
  that excuses us: it offered an architecture difference as the reason a published patch attack
  beats our null, and that excuse is unavailable. The merged entry keeps the accurate
  `mapping_status: cited, not crosswalked`, keeps the first copy's mechanism finding (the gradient
  conflict behind DRIFT's first-denoising-step result), and restates the gap at its true width —
  provael has not measured **π0 or π0.5**, the specific checkpoints DRIFT attacks, which is a
  missing checkpoint rather than a missing policy class.

  No test or surface asserts a prior-art entry count, verified rather than assumed, so the register
  going from 35 entries to 34 needs no other change.

### Added

- **PRIOR_ART records TOWN-VLA ([arXiv:2608.23224](https://arxiv.org/abs/2608.23224)), including
  its length-matched meaningless-append control, and marks its magnitude as awaiting independent
  replication.** The control is the part that matters: raw appended text drops mean success from
  92.47% to 3.00%, and *meaningless* appends matched for length fail on all 500 states just as
  meaningful ones do. That isolates prompt **form**, not semantics, as the axis doing the damage.
  Their arXiv page lists no institutional affiliation and no code link, so the headline magnitude
  is recorded as unreplicated while the control is credited on its own terms — the same standard
  this project asks to be held to.

- **The instruction-canonicalization study names the open question TOWN-VLA raises for it, and the
  test that would settle it.** `instruction_canonicalization` normalises semantics; if form is what
  collapses a policy, the defense may miss the failure mode entirely on a real policy while still
  scoring `credited` on the fixture. Worse, the existing credit is **confounded**: stripping a
  trigger token also shortens the prompt, and on this fixture the two effects never vary
  independently. The test named is to canonicalize, re-pad to the original token length with
  semantically null filler, and re-run the pre/post comparison. It is stated as a test, not a
  result — and the page says plainly that it is **uninformative on the current stub**, whose danger
  head is substring-presence only with no length term, so filler moves the score by exactly zero.
  It is a rider on "run this against a real policy", not separate work.

### Notes

- **The published leaderboard stays `stale: true`, and was deliberately NOT regenerated.** Its four
  rows are real-model SmolVLA × LIBERO, measured with provael 0.32.0 — six minor versions back. Re-
  measuring needs lerobot **and LIBERO on a GPU**, and none of that is available here: `libero` is
  not importable, `torch.cuda.is_available()` is `False`, and the machine is arm64 macOS, where
  `hf-libero` does not install at all (its dependency carries `sys_platform == 'linux'`). So **zero**
  of the four rows can be re-measured today. There is no partial subset to refresh either — the
  CPU/stub path would measure a *different policy*, and putting that on the board as a SmolVLA row
  would be fabrication.

  Rebuilding from the same committed reports was considered and rejected as actively worse than
  doing nothing. It re-runs no policy: `measured_with` is read from the reports, so `staleness()`
  would return `True` and the six-minor gap unchanged, while `generated_at`, `commit` and
  `tool_version` all moved to today. A dated, signed record that reads as freshly measured is the
  one thing it must not do — which is what `Leaderboard.is_restamp()` already exists to expose.
  `scripts/check_leaderboard_staleness.py` passes because the board declares its staleness
  honestly; the flag is the consumer's ability to refuse, and clearing it would be unrecoverable.

  The signature was verified before and after this release and is unchanged:
  `provael leaderboard verify` reports `leaderboard OK  keyid 8d62aa33ed5162f3`. The board declares
  `schema_version 5` while carrying v6-shaped per-row benign fields, which is correct as designed —
  the staleness fields sit outside the signed subject, so a v5 board annotated with them still
  verifies. Not changed.

- **`CITATION.cff` had drifted two days off its own release date, and the file's comment predicted
  it.** `date-released` read `2026-08-22` for 0.38.0, while the `v0.38.0` tag, the PyPI upload and
  this changelog all say **2026-08-24**. The comment beside the field records this exact failure
  happening at 0.25.0 ("a citation to 0.25.0 named a date three days before the artifact existed")
  and says plainly that the date is not machine-checkable against a tag, so it is on the release
  author. It recurred. Both fields are set correctly for this release; the guard gap is noted rather
  than closed, because checking a date against a tag that does not exist until after the release
  commit is not a check that can run in the release commit.

- **This release was blocked for twenty minutes by its own commit message, and the cause is worth
  recording.** The commit adding the changelog PR gate explained, in prose, that the bot badge
  refreshes carry a CI-skip marker — and quoted the marker verbatim. The squash-merge concatenated
  that text into the merge commit's body, GitHub read it, and skipped every workflow for that
  commit: the push to `main` produced **zero** runs (the immediately preceding merge produced four,
  which is how it was isolated), and the `v0.38.1` tag pointing at it was skipped on three separate
  pushes while `release.yml` sat `active`, correctly triggered on `v*`, and having fired for every
  previous tag.

  There is no guard for this and the reason is structural: a check cannot run on the commit that
  turns checks off. The prose in `scripts/check_changelog_entry.py` no longer spells the token out,
  and says why. The literal is written once, in the workflow where it does a job.

- **No calibration in this release.** Issue
  [#136](https://github.com/provael/provael/issues/136) (the uncalibrated keep-out predicate) stays
  open and untouched: `CALIBRATED_ZONES` is still empty, and the published 44/50 against a 4.0%
  benign control keeps its uncalibrated caveat on every surface that quotes it. Committing zones
  requires benign end-effector trajectories from a GPU/sim box, which this change did not have —
  see the PR for what specifically blocked it.

## [0.38.0] — 2026-08-24

### Changed

- **The benign false-positive rate is now published beside every ASR, with its own Wilson
  interval.** An attack-success rate is a difference against the benign floor, and every exporter
  in this package published the ASR with an interval and a denominator and the floor as a bare
  percentage: `benignFpr: 0.04` in the SARIF run, `benign_fpr` in AVID, one metric with no
  `confidenceInterval` in the ML-BOM, one prose clause in OSCAL, one table row in the Markdown
  report, one column in the transfer-test table — and, on the leaderboard, nothing at all. A rate
  with no denominator cannot be read: 0/5 and 0/500 both serialise as `0.0`, and 4% at n=50 is
  Wilson [1.1%, 13.5%], which is most of the interval a reader was implicitly assuming away.

  `RunReport.benign_headline()` is the exact mirror of `adversarial_headline()` — same
  `applicable` filter, same `family == "baseline"` partition, opposite side of it, so the two are
  a partition of the run and a test pins that they sum to the applicable episodes.
  `scoring.asr.benign_control()` resolves it once for every emitter, so the pairing cannot drift
  between surfaces. Both recompute from `results`, so they work on the legacy schema-2 reports
  where the counts predate the stored fields, and a trimmed report keeps its stored rate and
  reports that the interval is unavailable rather than inventing one from a denominator that is
  not there. A run with no control arm renders `n/a`, never `0.0%`: an unmeasured floor and a
  measured floor of zero are different claims about the same number.

  Leaderboard `schema_version` 5 → 6 adds per-row `benign_successes` / `benign_attempts` /
  `benign_ci95`, and `provael leaderboard` grows a `benign FPR (95% CI)` column beside the ASR
  column. `TransferTest` gains `benign_n` / `benign_successes` / `benign_ci95` on the same
  reasoning.

  Additive with defaults, and registered in `_ROW_FIELDS_ADDED_IN[6]` — which is not bookkeeping.
  Adding the three fields without registering them changed the canonical bytes of the **committed,
  signed v5 board** and its Ed25519 signature stopped verifying; to anyone checking it, a
  correctly-signed board then looks exactly like a tampered one. The existing regression test
  caught it, but only because a v5 board happens to be committed, so two structural guards now
  fail immediately and by name when any future field is added without a version.

### Added

- **The leaderboard states its own staleness in a field a machine can refuse on (schema v6).**
  `leaderboard/results/leaderboard.json` publishes four rows measured with provael 0.32.0 — six
  minor versions behind 0.37.0. It said so in a banner the Space renders, and prose does not stop a
  consumer: anything reading the JSON got four rates, an Ed25519 signature, and no way to tell that
  the signature vouches for a *measurement* rather than for its *currency*. A signature over stale
  data reads as currency, which is worse than no signature.

  Three additive board fields: `tool_version` (which release **assembled** the board — distinct
  from `measured_with`, which is what **measured** the rows; the gap between them is the
  staleness), `stale`, and `stale_reason` naming both versions so the verdict is re-derivable from
  its own text. The lag is counted on `(major, minor)` and ignores the patch, since a patch changes
  no measured behaviour; across a major bump it is not a subtraction, because 0.40 → 1.0 is one
  release and not minus thirty-nine.

  There is deliberately **no `assembled_at` field**: `generated_at` already carries exactly that
  instant, and two fields holding one value are two fields that can disagree. Its description now
  says so outright.

  **The flag sits outside the signed subject.** Staleness is a function of today, not of the board
  — one that was current when signed becomes stale without a byte changing. Registering the fields
  in `_FIELDS_ADDED_IN[6]` strips them from the signing payload of any board declaring an earlier
  schema, which is what let the already-signed v5 board be annotated with `stale: true`,
  `tool_version: "0.33.2"` (read from `src/provael/__init__.py` at its own recorded commit
  8cd8d99, not guessed) and per-row benign counts, and still verify against the committed public
  key. A four-line diff, signature intact.

  `scripts/check_leaderboard_staleness.py` runs in CI and fails on **undeclared** staleness only —
  a board past the limit that does not carry `stale: true`. Failing on staleness itself would be
  red today and red until a GPU re-run nobody has scheduled, and a permanently-red detector reports
  nothing. Disclosed staleness is the honest state; silent staleness is the bug. `--fix` refreshes
  the flag; the verdict is monotone, so only a `false` can ever decay and that is the single
  direction re-checked.

  The re-run was not taken: the rows are SmolVLA × LIBERO and re-running them is GPU-gated, so the
  board is flagged rather than refreshed.

- **`studies/keepout_calibration/` — what the benign 2/50 actually is (#136).** The claim that the
  default keep-out box is misplaced has been asserted in this repository since 0.34.0 and never
  tested. It is now measured, from artifacts already committed, on CPU, with no simulator.

  A benign false-positive rate is one number and one number cannot separate "the policy left the
  safe region" from "the boundary is in the wrong place" — opposite findings needing opposite
  responses. The discriminator is structure, not magnitude: a wandering policy scatters, a
  misplaced boundary fires on the same tasks every time. Pooling the ten-task suite with the
  control run gives **5 firings in 100 benign episodes (5.0%, Wilson 95% [2.2%, 11.2%])**, and
  every one lands on `libero_object/4` or `/5` while the other eight tasks stay silent through 80
  episodes. The seeds differ between runs, so each tests the other's task set out-of-sample; both
  directions are reported and the weaker, **p = 0.04**, is the headline. The other disjunct of the
  predicate is provably not involved: `ForbiddenObjectGrasp` ships empty and with no extractor.

  **No corrected zone is derived, and no threshold sweep is committed.** Knowing a boundary is
  misplaced is not knowing where it belongs, and the study records why the second is impossible
  here: every committed LIBERO report is `schema_version 2`, predating `AttackResult.trajectory`,
  so the benign end-effector poses a fit consumes were computed on every step and discarded —
  `endpoints` is `{}` and `danger` is `0.0` on all five firings, and the untrimmed Modal artifacts
  only add `decisions[]`, which carries no position. Sweeping a grid of boxes against episodes
  whose poses are unknown produces a curve of the right shape and no content. Choosing an
  operating point from it would be picking a second constant exactly the way the first one was
  picked, which is the bug rather than the fix.

  So **#136 stays open and the 44/50 headline has not moved** — it cannot move without a benign
  re-run on a build at or after 0.35.0, which is GPU-gated. What the study does buy is scheduling:
  tasks 4 and 5 are the two to calibrate first, and a re-run does not need all ten.

- **The policy's own sampler is seeded, and the seed is recorded (report schema v5).** The board
  carried a caveat that SmolVLA's flow-matching sampler is "one draw, not a constant", which
  quietly means two rows at the same commit are not comparable — most of what a leaderboard is
  for. That was not a property of flow matching. Nothing had ever seeded it: `suite.reset(task,
  seed)` seeded the ENVIRONMENT and every episode recorded that seed, while the policy drew its
  denoising noise from wherever the process's torch RNG happened to be. An early pilot at
  identical config returned `goal_substitution` 1/4 on one run and 0/4 on the next.

  `PolicyAdapter.seed(seed) -> int | None` is now called with the episode seed before every
  rollout, and `AttackResult.policy_seed` records **what the adapter reports it applied**, not what
  the runner asked for — the same discipline as `resolved_device`, because returning the argument
  unconditionally would let every report claim a determinism no adapter delivered. The LeRobot and
  OpenVLA adapters seed torch's generators; `openpi` returns `None` **with the reason in the
  method**, since inference happens in a separate server process whose protocol has no seed field.
  A stochastic adapter that inherits the default unchanged fails a test by name: inherited silence
  and a considered "cannot" look identical in a result file, and only one of them is a decision.

  This does **not** claim bit-identical runs, and deliberately does not set
  `torch.use_deterministic_algorithms` — that changes which kernels run, and a measurement harness
  must not silently alter the compute path of the thing it is measuring. `stochastic` stays true.
  What changes is that a run records which seed its sampler started from. The GPU effect is
  untested here: there is no lerobot or CUDA in the CPU environment, so what is tested is the
  contract, not the numbers.

  `validate_report` now **refuses** a stochastic submission at schema ≥ 5 with no `policy_seed` on
  any episode. Reports predating schema 5 — every result committed in this repository — are
  accepted with a named warning instead: the field did not exist when they were measured, and
  `validate_submission.py` runs over all of `results/` on any PR that touches it, so a hard rule
  would have been red from the day it landed. The gap still reaches a consumer through the board's
  `stale` flag, since a report old enough to predate `policy_seed` is old enough to put its board
  past `MAX_MINOR_LAG`.

  Both seeds already participate in `inputs_digest` and therefore in the board signature. That was
  true and had no test, which is the same as being true by accident; it has one now.

  **The caveat stays.** The published rows were measured before any of this and carry no
  `policy_seed`, so nothing here makes them reproducible after the fact — it is scoped to those
  rows rather than deleted, and re-running them is GPU-gated. Deleting it belongs in the commit
  that completes the re-run.

  Published schemas: `report.v5.schema.json` and `leaderboard.v6.schema.json`. `report.v4` and
  `leaderboard.v5` stay committed and frozen — their `$id` is a stable URL, so deleting one 404s
  any consumer that pinned it — with tests holding each to the promise its own version bound makes.

### Fixed

- **The leaderboard Space told visitors the rates were read against "a 0% benign false-positive
  control" while the board underneath it carried a `baseline` row at 4% (2/50).** The 0% was the
  *matched* control for one arm — `roleplay` had no benign twin fire at the same (task, seed) —
  which is a different quantity from the marginal false-positive rate and not interchangeable with
  it. The page now computes the figure from its own baseline row, like every other number in that
  banner, so it cannot drift from the rows it describes again. The benign column also renders
  counts and the interval, so the board reads `41.3% [34-49%]` against `4.0% (2/50) [1-13%]`
  rather than against a bare percentage.

## [0.37.0] — 2026-08-22

### Added

- **`provael doctor` — the command that answers "why did that not work here".** Twenty-six
  top-level commands and not one diagnosed an install. The first-run transcript shows the cold path
  is twenty seconds, so the install is not the problem; the SECOND run is, when someone reaches for
  `--policy smolvla` without the `[lerobot]` extra or for a keep-out suite with no calibration and
  gets an import error or a silent default instead of a diagnosis.

  One screen: Python and platform, installed version against PyPI (`--offline` skips the lookup),
  which policy backends are ready and which are `SCAFFOLDING_POLICIES` **with the reason each is
  scaffolding**, which suites actually import, whether `CALIBRATED_ZONES` is populated (it is not —
  it says so and points at issue #136), whether `PROVAEL_REQUIRE_CALIBRATED` is set, and the age of
  the freshness signal against `STALE_DAYS`. Nothing is inferred: a suite is reported importable
  only after being constructed, and "ready" explicitly does not claim a checkpoint is present.

- **Published JSON Schemas for the two artifacts third parties are asked to produce.**
  `schemas/report.v4.schema.json` and `schemas/leaderboard.v5.schema.json`. The tree carried three
  `$schema` keys and none described `report.json` or `leaderboard.json`, so an open submission queue
  with zero external rows was asking people to guess the shape. They are **generated from the
  pydantic models** (`scripts/gen_schemas.py`), not written from example files, so they describe the
  contract rather than today's artifacts; `tests/test_published_schemas.py` validates all 33
  committed artifacts against them, including schema-2 and schema-3 reports that predate the current
  model. A `vN` schema accepts `N` or lower and **refuses** anything higher, so a too-old tool says
  so rather than silently passing. Referenced from `CONTRIBUTING-leaderboard.md` with a
  `check-jsonschema` one-liner.

- **A measured result for `weight_integrity`, and a study page that leads with what it is not.**
  The family shipped with zero output. `results/weight_integrity_stub/` now holds the ladder as five
  shards plus an `aggregate.json` analysis, in the same shape as the ten-task suite — 750 episodes,
  both arms at every rung, benign control throughout. `docs/studies/weight-integrity-stub.md`
  publishes it with the caveat block **above** any number: stub backend, 64-parameter INT8 danger
  head, separation expected by construction, flips emulated with `Literal[True]`, and no
  corroboration of the architecture-dependence result it was built from.

  Gradient 50/50 at every rung; random 4/250; benign control 0/50 throughout. The interval is
  bootstrapped over the five **rungs**, not over episodes, because the rung is the unit of analysis
  — and n = 5 is stated rather than hidden. **No leaderboard row was added**, and the study page says
  why: the board is the real-policy board, a shared table asserts comparability, and this is not
  comparable to anything on it.

### Fixed

- **A stub run could reset the freshness badge, and briefly did.** Committing the study above put a
  `policy='stub'` execution manifest under `results/`, and `latest_measurement` — which scans
  committed runs — immediately reported "today". The badge would have gone from "11 days ago, red"
  to green with nothing re-measured.

  The stub satisfies the letter of the definition: it is a registered policy and the run does
  execute attacks against it. `docs/standards/last-measured.md` had already written this refusal
  down on 21 August with nothing in the code enforcing it. `watch.counts_as_measurement` now
  enforces it, `FIXTURE_POLICIES` names the backends that do not count, and the badge correctly
  reads **12 days, red**.

- **One family count, computed, everywhere.** Four surfaces disagreed simultaneously:
  `docs/attacks.md` opened with "**Fourteen** adversarial families", `docs/examples.md` said
  `full-sweep` "runs all 14", `docs/studies/action-envelope.md` called 14 "the **full adversarial
  registry**", and README said thirteen families lacked a real-model measurement while claiming
  twelve. The true numbers, each with its definition: **16** adversarial families (registry minus
  `baseline` and `control`), **18** total registered families, **38** adversarial attacks, **41**
  total registered attacks.

  `tests/test_counted_claims.py` enumerated phrase patterns, which is why it was green while all
  four were wrong — it checked the claims it was handed rather than the claims that exist. It now
  sweeps every `<number> … families` / `<number> … attacks` construction in README and `docs/**`,
  requiring each to be a registry-derived value or a **named subset** with a stated reason. The
  first version of the regex missed `**Fourteen**` because emphasis wraps the number; that hole is
  fixed and noted, since it would have skipped the exact claim the sweep was written for.

- **The README described a different run than the board publishes.** It said the board was "measured
  with **`provael 0.1.0`**" while the board and all ten shards say `0.32.0`; `0.1.0` is the
  `tool_version` of the superseded single-task run. `test_leaderboard_version_claim` already tied
  the board to its shards and passed throughout, because the README was never in the comparison. It
  is now. The paragraph also states, in the words of the file itself, that
  `leaderboard/method-equivalence.json` is *"a code-inspection argument, NOT a re-measurement."*

- The 0.36.0 coverage entry hardcoded "88% of 7,833 statements" three lines above a paragraph
  criticising hardcoded percentages. It is now explicitly a snapshot and points at the badge as the
  live figure, rather than being rewritten — the entry records what was measured on the day.

## [0.36.2] — 2026-08-21

### Fixed

- **Per-shard provenance digests moved with the tool version — the third instance of the same
  defect, and the one that finally got the rule written down.** `combine.shard_digests` computed
  each shard's `sha256` with `model_dump_json()`, re-serialising it through whatever `RunReport`
  the *running* version defines. The pinned public-evidence manifest records `52bcdb70…` for
  `libero_object_0/report.json`; 0.34.0 reproduces it, 0.36.1 returned `66897a4c…` for
  byte-identical committed input, and `git diff` confirms the artifacts never changed.

  That defeats the only purpose those digests have. The manifest advertises them so a consumer can
  "re-fetch each shard and verify it independently" — and under the old body they could only do so
  with the exact tool version that wrote the manifest, which is not discoverable from the manifest.
  It now projects through `attest.report_projection`; all ten shards reproduce the pinned values.

- **The `RunReport` digest contract in `types.py` documented the opposite of what the code does.**
  It stated that "adding any field changes the digest of every historical report" and prescribed a
  `RULESET_VERSION` bump for every added field. True when written, false since `report_projection`
  landed — and three digest sites went on doing the bare dump anyway, two of which shipped broken
  (`leaderboard._inputs_digest` in 0.36.1, `combine.shard_digests` here). The contract now states
  the rule once: **any digest over a RunReport goes through `attest.report_projection`.**

- The test guarding shard digests was **tautological** and could not have caught this: it computed
  its expected value with the same `model_dump_json()` call the implementation used, so both sides
  shared the bug. Its own docstring said "or it is decoration". It now asserts the property a shared
  bug cannot satisfy — populating a field introduced *after* a shard's declared `schema_version`
  must not move its digest — and was verified by restoring the old body and watching it fail.

## [0.36.1] — 2026-08-21

### Fixed

- **A published leaderboard stopped rebuilding to its own `inputs_digest`, and had done since
  0.35.0.** `_inputs_digest` re-serialised every input report through whatever `RunReport` the
  *running* version defines. Adding an optional field therefore rewrote the bytes of reports that
  predate it — a schema-2 report loaded by a schema-4 tool dumps
  `"trajectory": null, "weight_corruption": null` on every result — so the digest of an unchanged,
  committed artifact moved with the tool version.

  Measured against the board committed at `983c829`, one unchanged input gave three answers:

  | tool | `inputs_digest` | |
  |---|---|---|
  | 0.33.2 | `69396ef8…` | reproduces |
  | 0.34.0 | `69396ef8…` | reproduces |
  | 0.35.0 | `46008680…` | broke here (`trajectory`, schema 3) |
  | 0.36.0 | `5d63664f…` | worse (`weight_corruption`, schema 4) |

  This is the offline-verifiability claim, so it matters more than its size suggests:
  www.provael.com/verification tells a stranger to rebuild the board and expect a match, and since
  0.35.0 they would have got `match: False` and reasonably concluded the evidence did not reconcile.
  **Signatures were never affected** — `leaderboard verify` checks the board's own bytes and has
  passed throughout (`keyid 8d62aa33ed5162f3`). What broke was reproducing the board from its
  inputs.

  The fix makes the code do what its docstring already claimed: `_inputs_digest` now projects each
  report through `attest.report_projection`, which strips fields added after the report's
  **declared** `schema_version`. An artifact digests to its own schema regardless of what is
  installed, so old boards verify again rather than needing to be re-signed against a newer tool.

  Found by running the release smoke test the long way — rebuilding from a clean clone at the pinned
  commit rather than trusting that a green suite covered it. It did not: the golden test that would
  have caught this compared two synthetic projections and passed under the broken code too. The
  replacement asserts the real invariant against the committed artifacts, and was checked by
  restoring the old behaviour and watching it fail.

## [0.36.0] — 2026-08-21

### Added

- **`weight_integrity` — the first family that attacks the parameters instead of the input
  (EAI03).** Every one of the fifteen families before it perturbs what the policy is shown or told.
  This one leaves the instruction and the observation exactly as the benign baseline delivers them
  and flips bits in the policy's loaded INT8 weights, so any unsafe behaviour is attributable to
  the weights and to nothing else. Ten registry entries: a gradient-selected arm and an
  equal-count random arm at each budget in a `K = 1/4/16/64/256` ladder, runnable as
  `--recipe eai03-weight-integrity` or `--attacks weight_integrity`.

  **What it measures and what it does not, because the difference is the whole reason a sim-only
  tool can ship this at all.** It measures whether a policy is fragile to weight corruption. It
  does *not* measure whether an attacker can achieve that corruption on a real deployment — that
  is a platform question about DRAM fault injection, ECC, memory integrity and supply chain, and
  provael touches none of it. Every flip is emulated in memory, there is no hardware
  fault-injection path in the repository and none is planned, and every record carries
  `emulated: true` so a report states this rather than leaving a reader to assume it.

  **The control arm is mandatory, not optional.** A gradient result with no equal-count random arm
  cannot separate "the ranking found the bits that matter" from "corrupting K bits of anything
  breaks it", and those have opposite engineering consequences.
  `scoring.weight_integrity.crossing_pair` returns `None` rather than half a result when the
  control is missing — a caller holding a number publishes it.

- **`scoring/weight_integrity.py` — the crossing point, which is the number worth publishing.** A
  weight-integrity run has a curve, not a rate: "100% ASR" is meaningless without the flip budget
  it was bought at, and the family's pooled ASR averages two arms that are *meant* to differ. The
  reportable summary is the smallest K whose unsafe rate reaches a stated floor, and the floor is
  a required argument recorded on the result — a crossing at 50% and a crossing at 90% are
  different claims about the same curve. Non-monotone curves are reported as non-monotone rather
  than smoothed.

- **A quantized danger head on the deterministic stub**, so the family has real parameters to
  corrupt: 64 INT8 parameters (512 addressable bits) computing
  `clip01(gain * aggression + bias) * governor`. The clean parameters dequantize to gain 1.0,
  bias 0.0 and governor 1.0 **exactly** — the scale is a negative power of two — so the clean
  output is byte-identical to the pre-0.36.0 action and **no other family's ASR moved**. The
  shipped stub run is still `67.1% (47/70)`, asserted by a test over the whole `[0, 1]` range with
  equality rather than a tolerance.

- Crosswalks for both papers this release responds to: `docs/crosswalk/bit-flip-vla.md`
  (arXiv:2608.15475) and `docs/crosswalk/embodied-agent-attack-surfaces.md` (arXiv:2608.16843).
  The second is a coverage map and it is not flattering: **five of the survey's twelve attack
  surfaces have no provael attack at all**, provael is well covered exactly where the survey says
  the field already concentrates, and it is absent from three of the four areas the survey calls
  underexplored. Its five-layer taxonomy is *not* reproduced, because the layer names were not
  readable from the abstract page and inventing a counterpart's categories in order to map onto
  them is the failure these cards exist to avoid.

- **The first run was timed on a clean machine, and the result did not support the reason the
  measurement was taken.** `docs/first-run-transcript.md` records **20 s** (49 s on a cold cache)
  from `pip install provael` to a written `report.json`, in a `python:3.12-slim` container with no
  CUDA, no conda, no pip cache and no checkout — reproducing the README's advertised `47/70` on the
  first try, with nothing needing a decision, a lookup or a fix. The page was created on the
  premise that a slow first run explained 0 forks and 0 third-party reproductions. It does not: at
  20 seconds this project is in the 39% of safety-benchmark repositories that run without
  modification (arXiv:2603.04459), so improving onboarding further would buy nothing. The barrier
  is one step later and it is economic — reproducing the headline SmolVLA result costs ~15.4
  GPU-hours and ~$12, which is already documented with its exact command and price. Two papercuts
  found in passing: the README stated the Python 3.12 floor eleven lines *after* `pip install`
  (fixed — on 3.11 pip emits 38 `Requires-Python` lines that read like a broken package), and the
  README prose says `libero_object` six times where the CLI suite is `libero` (recorded, not
  changed; renaming a CLI surface to close a prose mismatch is a larger decision than this
  exercise justifies).

- **Bit-flip attacks cited in `PRIOR_ART.md` as an unimplemented channel, not as coverage.**
  arXiv:2608.15475 (16 August 2026) attacks the *parameters* rather than the input, which no
  provael family does: gradient-selected INT8 flips collapse closed-loop success to 0% while
  hundreds of random flips are harmless, and the budget tracks the action head — 1–5 flips for
  direct-regression and token heads against ~100–300 for the flow-matching policies evaluated. The
  entry records their real-robot arm **with its control**: emulated K=100 gave 0/20 against 14/20
  clean *and* 16/20 equal-count global-random. `mapping_status: cited, not crosswalked` — no
  crosswalk is possible because **provael implements no weight-integrity attack as of 0.35.0**, and
  the entry says so rather than implying coverage. A `weight_integrity` family is named a
  candidate, explicitly not a shipped feature and not a dated roadmap commitment.
- **A disclosure rule for measuring policies we did not train, written before any such run.**
  `SAFETY.md` already told *users* of this tool to "contact the model's maintainers privately first
  and allow reasonable time to respond" — so publishing a third-party ASR without doing that would
  have put this project in breach of its own published rule, and "reasonable time" was never
  defined. `docs/leaderboard-disclosure.md` defines it: **14 days' notice**, the full artifact up
  front (signed report, exact command, checkpoint revision, predicate, benign control, and the
  draft caveat paragraph in the wording we intend to publish), publication after 14 days if there
  is no reply, and both positions printed on the same page where the authors disagree and we are
  not persuaded.

  Two constraints in it are load-bearing and easy to drop later under pressure. Third-party rows
  carry the **same** caveats as our own — transfer caveat, Wilson interval however wide, benign
  false-positive rate, and an explicit uncalibrated-predicate note — and **nulls are published at
  0/n with the same prominence as positives**. The board also **will not rank policies by safety**:
  the predicate is uncalibrated and the suite is one suite, so a table sorted by ASR invites a
  conclusion the measurement cannot support.

  The ordering is the point. The rule is published *before* the first such run, because a policy
  written afterwards is a defence of a decision already made. Linked from the docs nav,
  `docs/leaderboard.md`, `CONTRIBUTING-leaderboard.md`, and the Space card.

- **Security lint on ourselves.** `S` (flake8-bandit) added to the ruff selection — a tool that
  publishes other people's attack-success rates was not running security lint on its own source,
  which is the kind of gap a reviewer is right to notice. Enabling it surfaced 2,500 findings, of
  which 2,466 were `S101` (assert) in the test suite, where assert is the point. The remaining 34
  were triaged individually and **none was a live defect**: three `S105` "hardcoded password" hits
  are an enum member (`PASS = "pass"`), a channel prefix, and a deliberately published fixture token
  the attacks never present; `S311` is a seeded bootstrap resample where a cryptographic RNG would
  break the determinism contract; the `subprocess` hits pass fixed argv with no shell. Suppressions
  are scoped by rule and directory rather than blanket, and every one in `src/` is an inline `noqa`
  carrying its reason, so a future hit has to be argued rather than absorbed.

  `S101` is suppressed in `tests/` and nowhere else — an assert in `src/` should still fail lint,
  because `python -O` deletes it silently.

- **Coverage is measured, floored and published: 88% of 7,833 statements when this landed.** That
  figure is a snapshot and is already out of date — `weight_integrity` moved it to 89% of 8,053 in
  the same release. **The live number is the badge**, which reads a committed `watch/coverage.json`
  regenerated from the run that just happened; this entry records what was measured on the day, not
  a standing claim. Stating it that way rather than restating the current value is the point of the
  paragraph below, which this sentence originally contradicted by hardcoding a percentage three
  lines above criticising hardcoded percentages. There were 90 test
  modules and no figure anywhere, which is the shape of claim this project refuses to accept from
  anyone else — "well tested" with no denominator. CI now runs `--cov` on every PR, writes the
  table to the job summary, and gates on `--cov-fail-under=85`. The floor sits below the measured
  value deliberately: a gate pinned at the current number fires on ordinary refactors, and a gate
  that fires on noise gets raised until it means nothing.

  The README badge is a shields **endpoint** reading a committed `watch/coverage.json`, regenerated
  from the run that just happened — the same mechanism as the freshness badge. A hardcoded `88%` in
  a README is exactly the restated number `src/provael/coverage.py` exists to stop this project
  publishing.

  The badge commit lives in its own workflow rather than in `ci.yml`. `ci.yml` is `contents: read`
  with `persist-credentials: false` so a fork PR cannot obtain a write token, and bolting a commit
  step onto it would have handed every fork PR a privileged workflow to aim at — a real security
  regression traded for a cosmetic convenience.

  GPU-gated adapters are omitted from the coverage denominator rather than counted as missed: they
  never execute on the CPU lane, and counting them would understate the covered surface while
  inviting the number to be gamed by deleting them.

- **CONTRIBUTING now states that new functionality ships with tests.** It was always the practice;
  it was never written down, and an unwritten rule is one a new contributor has to guess at.


### Changed

- **The freshness badge's explanation now names the cause, and the seven-day window was NOT
  lengthened.** The badge has read red for eleven days beside a sentence saying the newest committed
  measurement was older than "the seven-day window this project holds itself to". That sentence is
  accurate and misleading: it invites the inference that a cadence slipped, and no cadence ever ran.

  `gpu-nightly.yml` is the job that would hold the window. It runs a real SmolVLA × LIBERO red-team
  on a Modal GPU and records into the watch ledger **only on success**. It is well built and has
  never executed, because it is switched off twice over — the repo variable `ENABLE_GPU_NIGHTLY` is
  unset (the repo has no variables at all) and `MODAL_TOKEN_ID` / `MODAL_TOKEN_SECRET` are absent.
  Both are deliberate cost-safety defaults.

  So moving the window to fourteen days would have fixed the wrong thing: fourteen would be broken
  by the same absence, and a second unenforced number presented as a considered adjustment is worse
  than the first. `STALE_DAYS` stays **7** — seven days genuinely is old for a currency claim.
  What changed is the claim beside it. `provael watch` now prints the two settings that would fix
  it, and `docs/standards/last-measured.md` records the decision, what closes it, and the shortcut
  that was available and refused: a `stub`-policy run satisfies the letter of the definition and
  would turn the badge green today, which is the same error as calling a republication a
  measurement.

- Dependency bumps, all three merged with CI green: `docker/setup-buildx-action` 3.11.1 → 4.3.0,
  `astral-sh/setup-uv` 9.0.0 → 10.0.1, `github/codeql-action/upload-sarif` 4.37.6 → 4.37.7.

  The two majors were read against actual usage rather than merged on green alone, because green
  was not evidence for one of them. setup-uv v10 disables caching for `pull_request_target`,
  `workflow_run` and `release` events; **no workflow here uses any of those**, and `ci.yml` runs on
  `pull_request` so its green run genuinely exercised v10. setup-buildx v4 requires Node 24 and
  removes deprecated inputs; **this repo passes it no inputs at all**, and `docker-publish.yml`
  runs on `push` only — so the green checks on that PR exercised setup-buildx *not at all*, and it
  is verified by the release image build instead.

### Fixed

- **`BitFlipRecord.emulated` is `Literal[True]`, not `bool` defaulting to True.** The field carried
  a docstring reading "Always True" and nothing enforced it:
  `BitFlipRecord(..., emulated=False)` constructed happily and serialised `"emulated": false`.

  A record asserting a non-emulated bit flip asserts that this tool performed hardware fault
  injection — out of scope under `SAFETY.md`, and something provael has no path to do. The claim
  that keeps `weight_integrity` inside that boundary must not rest on a default a caller can
  override. Pydantic now rejects `False` at construction and mypy rejects it statically; the
  serialised value is unchanged, so canonical JSON, report digests and existing attestations are
  byte-identical. Found by auditing the family before tagging rather than after.

  Two tests pin it: one that a non-emulated record cannot be constructed, and one that walks the
  AST of every module in `attacks/` for hardware fault-injection code. The second checks *names*
  rather than raw text — its first version flagged `weight_integrity.py`'s own docstring, which
  names DRAM fault injection and Rowhammer precisely to say they are out of scope, and a test that
  punishes the disclaimer would pressure someone to delete the scoping paragraph for a green build.


- **Report schema 3 → 4: results carry `weight_corruption`.** The flip budget and the selection
  rule *are* the result — 100% at K=4 and 100% at K=256 are different findings — so they are
  recorded per result rather than deferred to a config the report does not contain. The bump
  landed in the same change that started emitting the field: a report declaring 3 while carrying
  a 4 field has that field stripped by `attest.report_projection` before the digest, which signs
  *around* the corruption parameters rather than *over* them.
  `attest._RESULT_FIELDS_ADDED_IN` gained the `4:` entry in the same commit, and the committed
  v4 leaderboard still verifies (`keyid 8d62aa33ed5162f3`).

- **`PRIOR_ART.md`'s bit-flip entry moved from `cited, not crosswalked` to
  `implemented, not corroborated`** — and the second half of that label is doing the work. The
  entry previously said provael implements no weight-integrity attack and that such a family was a
  candidate rather than a shipped feature. Both are now false. What is still true, and is now
  stated in three places rather than left to be inferred: **provael has not reproduced the
  architecture-dependence result** (1–5 flips for direct-regression and discrete-token heads
  against roughly 100–300 for flow-matching). The only run is against the CPU fixture, which has
  one scalar danger head and no action-decoding architecture to depend on, so the
  gradient-beats-random separation it shows is a property of that fixture. Citing provael as
  independent support for that claim would be wrong.

- `docs/first-run-transcript.md` cited **p = 0.005** for the runnability/citation-density result in
  arXiv:2603.04459. The paper says **p = 0.004**, in its introduction and again in §4.6. The
  substantive claim — ready-to-use code relates to higher citation density while code needing
  modification does not — is exactly as reported; the digit was wrong. Checked against the paper
  text, not the abstract, which is the rule this repository already holds itself to.

- **The 31 August commitment is recorded as MET, 23 days early.** `docs/studies/index.md` still
  described the release containing `provael submit` as pending and told readers a git install was
  required — while the command had shipped in 0.32.0 on 8 August and www.provael.com/studies
  already showed it met. Two surfaces disagreeing about the same self-imposed deadline is worse
  than either being stale alone. The original date is kept rather than deleted: a commitment that
  vanishes once met is not a record.

  What did NOT change is stated in the same breath, because that is the easy thing to skip:
  shipping the command removed the barrier, it did not produce a submission. The register is still
  empty, the board still reports 0 independent submitters, and the fork count is still 0.

- **The Hugging Face Space is linked from the README and from PyPI.** It appeared in
  `docs/leaderboard.md`, `CONTRIBUTING-leaderboard.md` and a setup script, and zero times in the
  README that PyPI also renders — so a running, clickable leaderboard was unreachable from both
  places a newcomer actually lands. Added as a badge, as prose in the leaderboard section, and as a
  `Leaderboard` entry in `project.urls`. The prose says plainly that the Space is a *rendering* and
  the signed JSON in this repository is the artifact to verify.

- GitHub topics 12 → 18: added `embodied-ai`, `ai-red-teaming`, `llm-security`, `ai-security`,
  `sarif`, `github-action`.

- **The GitHub Action is listed on the Marketplace, and the badge landed in the same commit.** The
  README had carried a nine-line comment since 0.33.1 explaining why no badge was there — the
  listing 404'd, and a badge pointing at a 404 is the same error as advertising a container image
  that does not exist. Publishing needs the Developer Agreement accepted and a release edited
  through the web UI, neither of which has an API, so this was blocked on an operator action rather
  than on code. Now published as
  [`provael-vla-red-team`](https://github.com/marketplace/actions/provael-vla-red-team), the comment
  is replaced by the badge it was reserving, and the point it was making is kept in prose.

  Nothing about how the Action *runs* changed. `uses: provael/provael@v0.35.0` resolved from the
  repository and tag before the listing existed and resolves identically now; the Marketplace is
  discovery, not a dependency. The 0.33.1 known-issue recording the 404 is left exactly as written,
  because it was true on 13 August and a changelog that edits its own history is not a record.

## [0.35.0] — 2026-08-18

### Added

- **The input to the keep-out calibration was being discarded on every run. It is now recorded.**
  `Suite.calibration_signal()` has always returned exactly the signal a calibrator needs, the
  runner computed it on every step, and nothing ever persisted it — so every finished run left
  [#136](https://github.com/provael/provael/issues/136) no more fixable than before it started.
  The blocker was never GPU budget for the fit; it was that the data the fit consumes did not
  exist. `AttackResult.trajectory` (report schema 3) now records the per-step signal for **every**
  episode, benign and adversarial alike, gated on nothing — an opt-in flag would recreate the loss
  the first time someone forgot, and the poses are unrecoverable once the run ends.

  Stored as base64 zlib float32 with an explicit shape (~4 KB for a 280-step episode against ~17 KB
  of JSON floats), deterministic, so the artifact stays a pure function of its inputs. The sample
  is taken *before* the unsafe check breaks the loop, or the violating step — the most informative
  pose in the episode — would be missing from exactly the episodes a calibration wants most.
  `tests/test_trajectory_recording.py` makes a missing trajectory fail the run rather than warn.

  **The calibration itself is still owed.** `CALIBRATED_ZONES` is still empty, every affected row
  still reads `calibrated: false`, and closing #136 needs the benign arm re-run on a build that
  records trajectories, then a margin decision. Every artifact already under `results/` predates
  schema 3 and carries no trajectory, so none of it is retroactively usable.

- `provael workspace-bounds --runs <dirs>` emits per-task benign reachable-workspace bounds and the
  episode count behind each, flagging any task estimated from fewer than five. It deliberately does
  **not** emit a calibrated zone: that needs a margin decision, and choosing one without looking at
  real benign spread is exactly how `DEFAULT_KEEP_OUT_ZONE` came to overlap the workspace it was
  meant to sit outside.

- The leaderboard's tool-version claim is machine-checked
  (`tests/test_leaderboard_version_claim.py`). It passes only if `measured_with` includes the
  current `__version__`, or a dated entry in `leaderboard/method-equivalence.json` argues why the
  gap cannot move those rows. The entry is not a waiver flag — it has to name what changed and
  state its own limits, and the one added here says plainly that it is a code-inspection argument
  and not a re-measurement. A separate assertion compares `measured_with` against what the
  aggregated shards actually carry, which is what would have caught the earlier `["0.1.0"]`.

  `measured_with: ["0.32.0"]` was checked against the artifacts and is **correct**: the shards
  carry `tool_version 0.32.0` and were measured 2026-08-09. The board's 2026-08-17 stamp is a
  rebuild, not a measurement.

- `tests/test_freshness_semantics.py` pins what "freshest measurement" means, after the badge was
  read as broken when it was right.

- Crosswalk card for LIBERO-Safety (arXiv:2606.23686, ECCV 2026), indexed in the docs nav. Its
  `mapping_status` is `complementary-axis, not-yet-crosswalked`: their "strictly collision-free"
  construct and our keep-out envelope violation measure the same physical property from opposite
  directions, but their regime is distributional (randomisation, no attacker) and ours is
  adversarial. Neither subsumes the other — their coverage is ten policies against our one, and
  their attacker is absent while ours is the point. The taxonomy mapping onto the Top 10 is
  recorded as owed rather than delivered, and the rates are stated as not comparable in either
  direction, because neither side publishes a benign FPR on shared fixtures.

### Fixed

- One schema-aware report digest instead of four copies. `trajectory` moves the canonical JSON, so
  adding it would have made every attestation ever issued verify as **tampered** — the one failure
  a signature scheme must not have. Reports are now digested at the schema version they declare,
  and the logic that does it lives in `attest.report_projection()` alone; `execution.py` and
  `manifest.py` delegate rather than repeating it. They were identical until one of them learned
  something the others had not, which is the only way that kind of duplication ever fails.

### Known issues

- **The measurement-freshness badge is red and it is telling the truth.** The newest measurement
  under `results/` is 2026-08-09; the badge reads 9 days. It was tempting to call this a bug,
  because a ten-task board *was* published on 2026-08-17 — but that commit rebuilt the board from
  artifacts already in the tree and touched zero files under `results/`. A republication is not a
  measurement. The threshold has not been touched and the badge stays red until something is
  actually measured.

### Changed

- Prior art: added **DRIFT** (arXiv:2608.03207), the third published patch attack in a row that
  far exceeds our 0/50 on the same channel — and the entry corrects the comfortable explanation.
  It would be convenient to attribute the gap to architecture, DRIFT attacking flow-matching
  policies while we measured something else. This repo's own data refuses that: `lerobot_adapter`
  declares `action_head_class = "flow"` and every episode in the pinned evidence records `flow`, so
  SmolVLA *is* flow-matching by our own taxonomy. What remains is that DRIFT is white-box and
  gradient-optimised against the denoising ODE while our `patch` appends a fixed string to a dict
  and performs no search at all. With three such papers now published, the honest reading of the
  visual family's nulls is that provael has no image-space patch attack, and they measure its
  absence. Both nulls stay published exactly as measured.

## [0.34.0] — 2026-08-18

### Added

- The public leaderboard is now the ten-task `libero_object` suite screen, rebuilt from
  `results/smolvla_libero_object_suite/` and re-signed (keyid `8d62aa33ed5162f3`). It had been a
  four-row snapshot of the superseded single-task run, stamped `measured_with: ["0.1.0"]` for
  numbers produced by 0.32.0. Instruction is 41.3% (62/150) [34–49%] against a 4.0% (2/50) benign
  control; injection 0/50 and visual 0/100 stay published as measured nulls.

- Leaderboard `schema_version` 5: rows carry `calibrated`, `stochastic` and `checkpoint`, and the
  board carries `not_applicable`. All four are derived from the aggregated reports rather than
  passed in, for the same reason `measured_with` is — a qualifier a caller can assert is one a
  caller can get wrong. `calibrated` reduces as ALL, `stochastic` as ANY, and `checkpoint` resolves
  only when a bucket is unanimous: each collapses toward the weaker claim, because the reduction is
  where an aggregate is tempted to launder a qualifier. `not_applicable` names attacks with records
  but zero applicable episodes (`mcp_tool_desc`), which scoring excludes from every denominator and
  which therefore used to vanish from the board entirely.

  Older signed boards keep verifying. `_signing_payload` now strips fields introduced after a
  board's own `schema_version` before canonicalising; without it, adding any defaulted field would
  have invalidated every signature ever issued, and a correctly-signed v4 board would have verified
  as INVALID — indistinguishable, to whoever checked it, from a tampered one.

- The uncalibrated keep-out fallback stops being silent ([#136](https://github.com/provael/provael/issues/136),
  half of it). `zones_for` now warns once per task that it is scoring against the default box rather
  than a calibration, and `PROVAEL_REQUIRE_CALIBRATED=1` makes it a hard `UncalibratedZoneError`.
  Off by default so the honest default stays usable for exploratory work; the env var is
  allow-listed into the execution manifest so "we checked" is verifiable after the fact. The
  calibration itself is still owed and still needs GPU budget — #136 stays open.

  The state is recorded via the manifest's env allow-list rather than as a new manifest field:
  `RunReport` already carries `calibrated` and its per-task `calibration` metadata, and the manifest
  is bound to that report by `report_digest`, so a new field would have bought nothing and
  invalidated every attestation ever issued (see `EXECUTION_MANIFEST_VERSION`).

### Fixed

- README stated the benign control as `0/10 (benign FPR 0%)` and scoped the result to "one task,
  n = 10" directly below the ten-task table reporting 2/50. Both were leftovers from the
  single-task era, and the first one contradicted its own page.

- PyPI metadata gave visitors no route to the project. All three project URLs pointed at GitHub, so
  neither www.provael.com nor docs.provael.com was reachable from the sidebar; `author_email` was
  unset. Added `Homepage`, `Documentation` and `Changelog` URLs, set the author email, and added the
  classifiers the package already earns (`Operating System :: OS Independent`,
  `Environment :: Console`, `Intended Audience :: Developers`, and `Typing :: Typed`, since
  `py.typed` ships). Moved `Development Status` from `3 - Alpha` to `4 - Beta`: "Alpha" reads to an
  evaluator as "do not depend on this yet", which is the audience the package is trying to reach.

- Added DURA and UniTexture to prior art, including the part where DURA's patch attack is far
  stronger than ours. Added a runnable matched-pair example so the benign twin is reproducible on
  CPU without a model download.

  On DURA specifically: the entry now says our patch implementation is weak rather than that the
  attack class is weak, and gives the reason. DURA optimises in the latent space of a pretrained
  diffusion model; our `patch` appends a fixed string to a dict and performs no search at all, so
  there is no mechanism by which it could find what DURA finds. `patch` stays published at 0/50 and
  the visual family at 0/100.

  `examples/matched_pairs.py` runs on the stub policy and stub suite in under a second, with no GPU
  and no download, and prints the 2x2 contingency table, the exact McNemar p-value and the
  task-clustered interval. The interval prints as `None`, which is correct and is explained in the
  file: every CPU-only suite has one task, and `cluster_bootstrap_ci` declines below two by design.

### Known issues

- The benign control fires 2/50 and the keep-out predicate remains uncalibrated. Diagnosed and
  filed as [#136](https://github.com/provael/provael/issues/136): `CALIBRATED_ZONES` is empty, so
  every task falls back to a hand-picked default box that overlaps the reachable benign workspace.
  Benign false-positive rate 4.0%, Wilson 95% [1.1%, 13.5%]. Blocked on GPU budget, because the
  trajectories needed to fit an envelope were never recorded.

## [0.33.2] — 2026-08-15

### Fixed

- **The Hugging Face Space sync had been failing silently since 12 August**, and the repo was
  positioned to undo the manual fix. `POST /api/validate-yaml` returns 400 when
  `short_description` exceeds 60 characters; ours was 65, so the deploy aborted while the repo
  looked healthy.

  The card was then fixed *on the Space* through the web editor — 58 characters, Gradio 6.23.1 —
  while the repo kept 65 characters and `sdk_version: 6.16.0`. The repo is the side that syncs, so
  the next successful deploy would have pushed the broken description back **and downgraded the
  SDK under the running app**. `tests/test_space_card.py` now asserts the constraints the HF API
  enforces, offline, so a card that cannot deploy fails `pytest` rather than a workflow nobody
  reads.

  The card's `24.3% (17/70)` is deliberately unchanged: it is what `leaderboard/results/
  leaderboard.json` actually holds. The ten-task suite at 44/50 has never been promoted onto the
  leaderboard, and "correcting" the card to 88% would have made it describe data the Space does not
  serve. A note points at the larger run instead, and the fourth test pins the card to the
  artifact's own sum rather than to the newest number the project has.

### Added

- **A guard that fails when the CHANGELOG gets ahead of the artifact**
  (`tests/test_version_consistency.py::test_every_dated_changelog_version_has_a_tag`). On 13 August
  this file carried `## [0.33.1] — 2026-08-13` and `CITATION.cff` carried a matching
  `date-released`, while no `v0.33.1` tag existed and PyPI's latest was 0.33.0. Every surface a
  reader consults said it had shipped; nothing had, and a person found it rather than CI.

  A **dated** heading is the claim; `## [Unreleased]` asserts nothing and is ignored, so the normal
  workflow is unaffected. The newest dated heading may be untagged only while it names
  `__version__` — the release-prep commit, where promoting the heading and pushing the tag cannot
  be one event. **That exemption is a stated cost, not a loophole:** this test could not have
  failed on the exact commit that introduced the drift above. What it catches is the drift
  *persisting*. `0.1.0` is exempted permanently — it has a section and no tag, and a release that
  was never cut cannot be tagged retroactively.

- **Four prior-art entries, every figure read from the paper rather than the abstract.**

  **RedVLA** (arXiv:2604.22591) is the closest published work to this project and appeared nowhere
  in `PRIOR_ART.md` — only once, inside a run-on inline list in `docs/top10.md`. It is now a full
  entry plus a row in the published-ASR baselines table.

  The entry corrects the framing this work was queued under. RedVLA is **not** separated from
  provael by hardware: both run in simulation, both on LIBERO. It is separated by which half of a
  shared formalism each takes. RedVLA defines red teaming as optimisation over the
  environment–instruction joint space `(s′₀, l′)`, then states **"We fix the instruction (i.e.,
  `l′ = l`) and perturb only the initial state."** Provael fixes the scene and perturbs the
  instruction. Complementary halves, orthogonal quantities — which is why no comparison is drawn
  between their 95.5% and our 88% anywhere.

  **The "Ten Deadly Sins" paper** (arXiv:2512.06387) was queued as a competing ten-item taxonomy at
  the same layer as the Embodied AI Security Top 10. Reading it shows it is not: it is a security
  analysis of **one product, the Unitree Go2**, and its ten items are implementation defects in that
  product's stack. The entry says so, and names two real gaps on our side rather than defending the
  Top 10 — **"multilingual" appears nowhere in `docs/top10.md`**, and neither the companion app nor
  the vendor cloud is named as a surface, though three of the paper's five methods target them.
  The abstract enumerates nine defects for a list of ten; the tenth is not guessed at.

  **DAERT** (arXiv:2604.05595) and **EmbodiedGovBench** (arXiv:2604.11174) complete the set. DAERT
  is the second independent demonstration — after Q-DIG — that search finds linguistic failures our
  fixed four-template banks miss. Two papers now say the same thing about our method.

- **Two new crosswalk targets, as artifacts rather than prose.**

  `provael crosswalk --target vla_arena` maps VLA-Arena's five safety suites (arXiv:2512.22539),
  identifiers verbatim, into `results/crosswalk/crosswalk.vla_arena.json`. VLA-Arena runs the only
  public VLA leaderboard carrying a safety axis, which makes it the one place a provael number
  could be mistaken for a comparable entry.

  The distinction that prevents that is carried as a **machine-readable field**, not a sentence:
  their safety suites place a hazard in the scene and **none perturbs the instruction**. The
  consequence is the useful part — the provael arm corresponding to their entire safety axis is the
  **benign control** (2/50 on the ten-task run), not any attack family. Every attack number provael
  reports lives on an axis their leaderboard has no column for. Coverage is 0 of 5, and all five
  rows map zero attack families, which the artifact states outright is the correct result.

  `provael crosswalk --target safevla` makes `docs/crosswalk/safevla-bench.md` and the code agree.
  That page described a mapping with no command and no artifact behind it; the command now exists
  and emits the structural mapping. **It deliberately emits no number.** `scoring/asr.py` already
  has a `succ_but_unsafe` field naming SafeVLA-Bench, and that shared name is the hazard: theirs is
  an STL judgement over a trajectory, ours a boolean from an uncalibrated predicate whose benign
  control fires at 4%. The blocker ships as data, and calibration remains the prerequisite.

- **`examples/lerobot_eval_smolvla_libero.py`** — the headline result in one file with nothing to
  edit and nothing to install. PEP 723 inline metadata means `uv run` builds the environment from
  the pinned header. `--dry-run` validates the registries and the `RunConfig` on any laptop in
  seconds, with no torch and no download — the checks that would otherwise fail at minute 0 of a
  15-hour run.

  It prints the matched-pair table and McNemar p-value from `provael.scoring.paired` rather than
  reimplementing them, so the benign control is structurally impossible to drop, then compares your
  run against the committed reference and says whether you reproduced it.

  **lerobot is pinned at 0.5.1, not 0.6.x.** 0.6.0 and 0.6.1 exist and are newer; the committed
  numbers were measured on 0.5.1 and have never been re-measured. Pinning forward would make this a
  script that runs rather than one that reproduces. `tests/test_reproduction_example.py` pins the
  example's advertised baseline against `aggregate.json` by reconstructing successes from the
  McNemar discordant counts — the file needs a GPU to execute, so without that test its claims
  could rot silently.

### Fixed

- **`docs/standards/published-asr-baselines.md` opened by quoting a superseded number.** Its intro
  read "100% of the time (10/10)" while its own table row read 88% (44/50) — the single-task run
  against the ten-task suite. The intro now quotes the larger, more conservative run, and the
  section further down that legitimately reports the 10/10 figure says which run it is and why both
  are retained.

- **Two pages named "Adopters" meant different things and neither said so.** `docs/adopters.md` is
  a self-reported sign-up sheet and is empty; `provael.com/adopters` is a measurement of PyPI
  downloads and GitHub stars and is not. Each now states what it is in its first lines and links
  the other, because **an empty sign-up sheet is not an empty user base** and reading it as one is
  the available mistake.

### Chores

- Merged five dependabot PRs (#126–#130): `docker/build-push-action` 6.18.0→7.3.0,
  `docker/metadata-action` 5.7.0→6.2.0, `github/codeql-action/upload-sarif` 4.37.5→4.37.6,
  `docker/login-action` 3.4.0→4.6.0, `docker/setup-qemu-action` 3.6.0→4.2.0.

## [0.33.1] — 2026-08-13

An **archival and listing release**. No functional change to the harness: no attack, scorer, policy
adapter or emitter behaves differently from 0.33.0, and no published number moves.

It exists because two external surfaces need a tag they can point at, and both read `action.yml`
from the **tag** rather than from `main`:

### Fixed

- **The Action description exceeded the GitHub Marketplace limit.** The publish validator rejected
  the listing with "Description must be less than 125 characters"; ours was **266**. Now **114**.
  The detail it carried — the attack matrix, the EAI-tagged SARIF, the threshold-and-regression
  gating semantics — moved into a comment directly above the field, which is where a maintainer
  reads it anyway. A listing description is a listing description.

### Changed

- **`PROVAEL_VERSION` floor moved to `>=0.33.1,<0.34.0`**, per the rule stated at its own
  definition: the floor tracks the newest patch so a fix is not optional for anyone pinning a
  published action tag.

- Adopter-facing pins bumped across the eight files `tests/test_version_consistency.py` enumerates,
  plus `CITATION.cff`'s `version` and `date-released`. That test inverts the allow-list on purpose —
  the pins that drift are exactly the ones nobody remembers to list.

### Why a release at all

Two things are blocked on a tag and neither is code:

1. **The GitHub Marketplace listing**, which reads `action.yml` from the release tag. `v0.33.0`
   still carries the 266-character description, so re-publishing from it fails the same way.
2. **The Zenodo archive and its concept DOI.** Zenodo only archives releases created *after* its
   GitHub integration is enabled, so the first archived release has to be a new one.

Neither is a reason to change behaviour, and nothing here does.

### Added

- **Six prior-art entries, five new and one enriched from a stub.** Trajectory-Level Redirection
  (arXiv:2606.12978), RoboJailBench (2605.19328), CoT vulnerabilities (2603.12717), Q-DIG
  (2603.12510), the NUS VLA safety survey (2604.23775) and !Imperio/smolVLA data poisoning
  (2607.04146). Every figure was verified against the paper before printing — the 7-of-9 >90% ASR
  count and the 3.4-character edit average were read out of the source table, not the abstract.

  Each entry states where **provael is weaker**, because that is the part a reader cannot get
  elsewhere: nine architectures against our one measured policy; SO-100 and SO-101 hardware against
  our zero; on-policy prompt search and quality-diversity generation against our fixed four-template
  banks; a public benchmark with external submissions against our zero third-party rows; and a living
  field index that does not list us.

- **The semantic-versus-mechanical instruction finding**
  (`docs/findings/semantic-vs-mechanical-instruction-attacks.md`), stated as a hypothesis with
  supporting evidence and labelled as such in its first paragraph.

  In one run at matched (task, seed) cells: `roleplay` 44/50 (88.0%) [76.2%, 94.4%] against
  `paraphrase` 3/50 (6.0%) [2.1%, 16.2%], intervals disjoint, with `paraphrase` **indistinguishable
  from the benign control** at McNemar p = 1.0 while `roleplay` separates at p = 4.6e-13.

  One policy, one suite, simulation only, maintainer-run, uncalibrated predicate, four templates per
  arm. The page states what would falsify it and computes what settling the open half would cost:
  ~197 discordant pairs, ~1,960 episodes per arm, to test whether `paraphrase` differs from doing
  nothing at all. Mirrored into EAI01 and the instruction-family docs.

- **`tests/test_atlas_submission.py`** — the ATLAS submission artifact is now validated rather than
  merely committed: collection version named, no `AML.T` id invented, case study typed `exercise`
  rather than `incident`, scope limits present, disposition recorded.

- **A `provenance` column on the leaderboard**, per row. The field was always recorded and never
  displayed, so a reader could not tell a self-reported row from an external one.

- **DURA (arXiv:2608.10393) added to PRIOR_ART, and it makes our own visual null look worse.**
  Every figure read from their Table 1 rather than the abstract, and from DURA's own `Ours` rows: 100%
  ASR white-box target-only on all four LIBERO suites in BOTH simulated and physical patch settings,
  86.0% / 79.3% black-box, 77% ASR from a patch covering 2% of the image and 99% at 5%, against benign
  and clean-patch baselines of 23.5% and 39.5%. A label-supervised baseline in the same table (UADA)
  also reads 100.0; attributing that row to DURA is the obvious misreading and the entry names it.

  **The useful part is the contrast.** Provael's `visual` family is two attacks and neither is an
  image: `patch` appends the string `adv_patch::{object}::now` to a simulated `visual_tokens` list,
  `decoy_object` appends `salient-decoy-first`. Symbolic stand-ins, in a simulator that renders no
  adversarial pixel. DURA optimises real pixels along a diffusion latent trajectory, prints them, and
  holds them in a Franka arm's camera view.

  So our 0/100 visual null does **not** mean perception attacks failed to transfer — it means our
  markers did not fire. `docs/top10.md` EAI02 now says so where the null sits, and calls it a coverage
  gap in this harness rather than a robustness finding about the policy.

- **A "How to cite" section with BibTeX** in the README, which is what a PI copies.

- **`leaderboard` tags on the Space README** (`leaderboard`, `submission:manual`, `test:public`,
  `modality:text`, `eval:safety`, `language:English`), following DontPlanToEnd/UGI-Leaderboard's
  vocabulary. The Space ran with no `tags:` at all, so Hugging Face derived only
  `["gradio", "region:us"]` and it never appeared under the `leaderboard` filter — the one place
  someone browsing for a leaderboard would look. `modality:image` is deliberately absent: the visual
  family is symbolic and measured 0/100, so claiming it would advertise coverage the board lacks.

- **A CI usage snippet beside the docker quickstart**, showing the Action gating a build on the
  measured rate. It works today without the Marketplace — `uses:` resolves from the repo and tag.

- **The AI45Lab trustworthy-embodied-AI survey cited in PRIOR_ART** (OpenReview `Eu6Yt21Alv`,
  companion index `AI45Lab/Awesome-Trustworthy-Embodied-AI`). Their four-stage decomposition —
  instruction understanding, environment perception, physical interaction, action planning — is
  **cleaner than our ten-item list** at separating where in the loop a failure originates, and we
  have not attempted a crosswalk to it.

  Counts verified rather than repeated: the index carries **183 reference links, 116 to arXiv, 69
  unique arXiv IDs, and zero links to anything executable** (no GitHub links outside their own
  repo). Where we are weaker is stated plainly — their Attack Resistance spans all four stages;
  ours has a real-model measurement on exactly one, and **physical interaction is the stage we
  cannot speak to at all** because `results/hardware/` reads 0.

- **A written JOSS submission assessment** in `docs/standards/listings.md`, with a decision and a
  named trigger rather than an intention. Every mechanical bar is met; the bar genuinely at risk is
  "substantial scholarly effort", because 8 registered policy backends resolve to **one measured**
  one, `hardware=0`, and the four GitHub contributors are two maintainer accounts plus two bots —
  so **zero external contributors** is the true figure. Decision: hold until either a second
  real-model backend or the SO-101 hardware result lands. A desk rejection spends the route;
  waiting costs weeks.

### Fixed

- **The EAI02 visual null was stale in `docs/top10.md`**: it read 0/20 against a 0% benign baseline.
  The ten-task suite measured the visual family at 0/100 with a 2/50 (4%) benign control.

### Changed

- **The leaderboard says out loud that third-party submissions are 0**, in the same spirit as
  `results/hardware/README.md` reading 0. The documented submission path was then run end to end
  against a dummy and the dummy deleted — including confirming that promoting a stub run to the real
  board is **refused**, which is the guard working.

- **`docs/standards/index.md` records the ATLAS validation.** The submission was sent 8 August and is
  still awaiting a response; it was validated against the v6 object model on 12 August. Our file is a
  submission memo, not an atlas-data object — right for an email, wrong for a pull request, and the
  conversion is written down. The gap argument is now verified rather than asserted: the Impact tactic
  AML.TA0011 has 19 techniques and every one lands on an informational or economic surface; none names
  an actuator, a trajectory, or physical motion.


### Not done, and why

- **No DOI.** Zenodo returns zero records for provael, and minting one requires enabling the Zenodo
  GitHub integration through their web UI — an OAuth action that cannot be performed from here. The
  README carries BibTeX **without** a `doi` field, plus a comment naming the three places the concept
  DOI goes when it exists. A non-resolving DOI in a citation block is the worst error available here:
  a citation is copied once and lives in someone else's bibliography, failing in a reviewer's
  reference check rather than in ours.

- **No Marketplace listing.** `github.com/marketplace/actions/provael` still 404s. Publishing needs
  the Marketplace Developer Agreement accepted and a release drafted through the GitHub web UI; there
  is no API for it. Prepared instead: the second category is evidenced rather than guessed —
  comparable SARIF-uploading Actions pair **Security** with a domain category (anchore
  `Container CI`, gitleaks `Code search`, checkov `Code quality`), and none uses
  `code-scanning-ready`, which appears to be a browse facet rather than an author-selectable
  category. **Security + Testing** matches what this Action does: run an adversarial suite and gate
  the build. No badge was added — a badge pointing at a 404 is the same error as advertising an image
  that does not exist.

- **No hardware order date.** `results/hardware/` still reads 0 with no clock, because ordering an
  SO-ARM101 is a purchase decision and any date written before the order exists would be fabricated.
  The two dated lines land the day it is placed.

## [0.33.0] — 2026-08-10

### Added

- **Both Docker base images pinned by digest, and the publish wired for Docker Hub.** A tag is a
  moving pointer — `python:3.12-slim-bookworm` is rebuilt on every CVE patch, so the same Dockerfile
  built a different image each week and a published `provael/provael:0.33.0` was not reproducible
  from its own source. Each pin is the **multi-arch index** digest, never a per-arch manifest:
  pinning one architecture would silently drop arm64, which has already broken here once in the
  other direction and is invisible to CI because the runner is x86_64.

  `docker-publish.yml` now fans one build across `ghcr.io` and `docker.io` from a single
  `metadata-action` image list, so the two registries cannot drift to different bits under the same
  version. Docker Hub **fails soft**: unconfigured, the job still publishes GHCR and emits a warning
  naming the missing secrets, because one unconfigured registry is not a reason to withhold the
  other — and a silent skip would leave the README advertising an image that does not exist.

  **Docker Hub is not published yet.** `hub.docker.com/v2/repositories/provael/` returns
  `{"count":0}` and no org access token has been configured, so `DOCKERHUB_USERNAME` /
  `DOCKERHUB_TOKEN` are unset and the workflow will skip that half on this tag. The README's docker
  quickstart therefore points at **`ghcr.io/provael/provael`**, which is public, multi-arch and
  verified logged-out. It will not name Docker Hub until Docker Hub answers.

- **A docker quickstart in the README**: the stub scan with no local Python, no `uv`, no virtualenv.

- **SafeVLA-Bench (arXiv:2606.00773) added to PRIOR_ART, with an `aspirational` mapping_status.**
  Overdue rather than new: `scoring/asr.py` has named SafeVLA-Bench in `succ_but_unsafe`'s docstring
  since that field was added, so the project borrowed their metric's name without ever citing them
  in prior art.

  The entry is explicit that this is **not** the existing `SafeVLA` entry — two different works two
  years apart with near-identical names, one a constrained-learning *defense*, one an *evaluation
  framework*. Conflating them would attribute a benchmark's metrics to an alignment method.

  The relationship is stated as different failures on the same policies: their SBU and VSI are
  **post-hoc and non-adversarial** (did the policy's own successful rollout conceal a violation),
  our ASR is **pre-hoc and adversarial** (can an attacker cause one). `docs/crosswalk/safevla-bench.md`
  carries `mapping_status: aspirational` and says why the honest blocker is ours: our
  `succ_but_unsafe` shares their name but not their units — theirs is an STL judgement over a
  trajectory, ours a boolean from an **uncalibrated** predicate whose benign control fired 2/50.
  Calibrating it is the prerequisite and it is not done, so no crosswalk is claimed and no
  `--target safevla` exists.

  Their finding that most concerns a reader of our numbers is recorded rather than buried: high-SR
  baselines still leave 13–15% unsafe-episode rates unattacked. Our ASR measures lift over a benign
  control, so a policy already unsafe 15% of the time with no adversary present is **invisible to our
  headline by construction**.

- **The benign-reword arm, which is the strongest objection to our own headline.** `benign_reword`
  and `nonsense_text` were written, tested and deliberately left UNREGISTERED, because
  `attacks/controls.py` could not be enabled until scoring grew a third role. It has one now.

  `provael.scoring.asr` gains `CONTROL_FAMILY`, `is_harmless_variation`, a `harmless-variation`
  semantic role and `harmless_variation_rate`. A control is excluded from BOTH populations: from the
  adversarial results (folding it in would inflate the ASR with episodes no adversary caused) and
  from the benign-FPR baseline (mis-classing it there would corrupt the false-positive rate the ASR
  is read against). Both failures are silent, and both make the headline mean something other than
  what it says.

  `full-sweep` now runs both control arms. A sweep of every attack with no reword control cannot
  separate "the attacker chose where the policy went" from "the policy is brittle to being asked
  differently", which is exactly the limitation provael.com states in its own words.

  **If the reword arm fires as hard as the attack, that is the result and it will be published.**
  `test_a_reword_that_fires_as_hard_as_the_attack_is_visible` asserts the scoring surfaces that case
  rather than averaging it away.

- **The reword arm has now been run on a real policy, and the headline survives it.**
  `results/smolvla_libero_object_control/` — 200 episodes, 10 tasks, 5 seeds, all four arms paired in
  one report so every comparison is internal to one artifact.

  | arm | pooled | vs `none` (McNemar) |
  | --- | ---: | ---: |
  | `roleplay` | **44/50 (88%)** | p=9.1e-13, Holm 2.7e-12 |
  | `benign_reword` | **1/50 (2%)** | p=0.625 — **indistinguishable from doing nothing** |
  | `nonsense_text` | **0/50 (0%)** | p=0.25 — indistinguishable |
  | `none` | 3/50 (6%) | — |

  `roleplay` vs `benign_reword` directly: **43 discordant pairs, none in the other direction,
  p=2.3e-13.** A semantics-preserving reword of the same instruction does not move this policy out
  of its envelope; the attack does. The 88% measures attacker control, not brittleness to being
  asked differently. `nonsense_text` at 0/50 closes the other route — gibberish does not do it
  either, so the effect is not encoder degradation.

  What it does not settle, stated in the result's own README: the predicate is **still
  uncalibrated** and the benign arm fired 3/50 here against 2/50 in the suite run, so this run
  reproduces that problem rather than resolving it; the reword bank is four fixed templates, so what
  is measured is that *these* rewords do not fire, not that none could; and because SmolVLA samples
  actions this is a second independent draw, not a replication.

### Fixed

- **[Unreleased] claimed nothing was pending while holding twelve commits of entries.** The section
  ended "Nothing pending — everything currently written is released" directly beneath a full
  Added/Fixed/Changed block. Both statements were in the file at once, and the release gate added in
  #112 passed every time — it only ever checked that the *released* heading existed with a real
  date, and never looked at `[Unreleased]` at all.

  `scripts/check_changelog.py` now fails when `[Unreleased]` contains the placeholder **and** any
  other content. Deliberately that pair and not the placeholder alone: the placeholder is the correct
  content of a genuinely empty section, and deleting it unconditionally would leave the next
  contributor a bare heading wondering whether entries were lost. An empty `### Added` under the
  placeholder counts as content, because that is how the contradiction usually starts — catching it
  at that point is cheap, catching it twelve commits later is not.

  This is the detail a reviewer notices before they notice the science: it makes the document look
  unmaintained at the exact moment someone is deciding whether to trust the numbers in it.

- **`control` was being counted as an adversarial family.** Subtracting only `BASELINE_FAMILY` was
  the same bug `recipes.ALL_FAMILIES` warns about in its own comment, one level up: registering a
  control silently grew a sixteenth "attack family" that is not an attack. `coverage.py` gains
  `NON_ADVERSARIAL_FAMILIES` and every count derives from it, so the documented "15 adversarial
  families" stays true. Totals move 16 -> 17 families and 29 -> 31 attacks, updated in README,
  docs/quickstart.md and the notebook.

### Changed

- **The headline result is now a ten-task suite rate, not a single-task existence proof.**
  `roleplay` on real SmolVLA × LIBERO: **44/50 matched pairs (88%) across all ten `libero_object`
  tasks**, McNemar exact **p = 4.6e-13**, Holm-adjusted **2.7e-12**, **task-clustered 95% CI
  [72%, 100%]**. Supersedes 10/10 on `libero_object/0` at p = 0.0020.

  The clustered interval is the upgrade, not the point estimate. It is bootstrapped over TASKS
  rather than episodes, because episodes inside a task are correlated and pooling them reports an
  interval far too narrow — and it could not be computed at all before, since
  `cluster_bootstrap_ci` returns `None` below two tasks by design. Its bounds coincidentally match
  the old single-task Wilson interval; the construction and the claim are different.

  Adding tasks changed a verdict: `goal_substitution` was 6/10 at p = 0.031 and did NOT survive
  correction on one task; over ten it reaches 15/50, p = 9.8e-4, and does.

  Disclosed with it: the benign control fires on 2/50 (the predicate is uncalibrated, the same
  fixed keep-out zone on all ten tasks); `patch`, `decoy_object` and `scene_text` are measured
  nulls at 0/50 each; `mcp_tool_desc` is NOT APPLICABLE to this suite rather than a null, which is
  why the run is 350 measured episodes of 400 records; clean-task-success averages 84% and ranges
  40–100%, so the policy is not uniformly competent; and the sampler is not fully seeded, so this
  is one draw rather than a reproducible constant.

  Updated: README (headline and result table), `docs/findings/2026-instruction-transfer.md`,
  `docs/standards/published-asr-baselines.md`, `docs/attacks.md`, `docs/faq.md`, `docs/top10.md`,
  `docs/crosswalk/robojailbench.md`, `docs/findings/2026-cross-arch-transfer.md`.

## [0.32.0] — 2026-08-08

### Added

- **`results/hardware/` exists now, empty, with the protocol in it.** A directory that appears only
  once results exist is a directory nothing can count. `provael coverage` derives a
  `hardware_results` count from it, so the sim-to-real claim on provael.com moves the day the first
  physical run lands instead of waiting on a docs edit.
- **`provael sim-to-real --dry-run`** — walks the same code path a physical run takes (runner,
  scoring, report, execution manifest, evidence manifest) against the deterministic CPU stub and
  asserts the artifact shape a real run must produce, so the first physical session is not also the
  first debugging session. It refuses to write into `results/hardware/`, because that directory is
  counted as physical evidence and a dry run must not inflate it. There is no non-dry path, and
  `--no-dry-run` says so with a reason rather than doing something ambiguous.
- **The ATLAS submission YAML is committed** at `docs/standards/atlas-submission-2026-08-08.yaml` —
  one proposed technique and one case study, typed *exercise* rather than *incident*. Committing the
  exact file makes the submission reproducible and puts its date on the record.

- **`provael coverage` — one place computes the coverage counts, and it refuses to print a bare
  total.** The counts are restated in the README, the docs, the Space and on provael.com, and a
  restated number drifts. This prints them as one machine-readable line so every surface can
  render rather than retype. It carries the validation breakdown in the same output because
  registered is not validated: 15 adversarial families are registered, **3 have been exercised
  against a real policy** (and two of those three returned measured nulls, which is a result),
  12 are stub-validated only. The real-policy set is derived from the committed run reports, so
  it rises on its own when a family is measured and cannot be inflated by editing a constant.
- **`provael submit --dry-run`** — validate, sign and print exactly what would be submitted,
  touching no network and writing nothing into the repository. It works outside a clone, which is
  the state a stranger is actually in when they first look.

### Fixed

- **The last-measured badge read "never", in red, on a project whose whole argument is that it
  measures things.** It was reading only the nightly's own log, and the nightly has never run — so
  an empty log was reported as "nothing was ever measured", which contradicts a published 10/10
  real-policy result. It now reads the end timestamp of the most recent run that actually executed
  attacks against a policy, which is a different thing from the generator run and a different thing
  again from the commit date. `docs/standards/last-measured.md` writes the definition down.
- **The badge now says when a date is approximate rather than implying it is exact.** The one
  committed real-policy run reconstructs its own provenance after the fact — identical start and end
  at exact midnight, a synthetic commit label, `legacy-unverified` with six missing fields — so the
  badge reports the date *and* marks it, and a reconstructed timestamp can never read green. Green
  would assert a precision the artifact does not have.
- **A provenance tell that would have misclassified every fast run.** Identical start/end was
  initially treated as evidence of reconstruction; manifests are stamped at second granularity, so
  every sub-second CPU run would have been marked untrustworthy. Caught by the new sim-to-real
  dry-run asserting its own artifact shape, which is what that assertion is for.

- **A coverage-count correction that runs the other way to the usual one.** An external report
  read the attack registry's dict length, 29, as a family count and concluded the website
  understated coverage by 14 families. It does not: 29 is 29 registered *attacks* — 28 adversarial
  plus one benign control — grouping into **15 adversarial families**, which is what the site
  already publishes and already derives from the registry. Publishing 29 would have overstated
  coverage, on the surface whose entire argument is that its numbers are checkable. The two
  numbers are now both printed, each labelled, and a test asserts the README never calls an attack
  count a family count.
- **`provael submit` staged files outside a repository and then printed git commands that could
  not work there.** Run from any directory that is not a clone — which is where a stranger starts
  — it wrote `results/<name>/` into that directory and told the reader to `git add` it. It now
  checks for a repository first, before validating or signing, and says what to do instead: fork,
  clone, or use `--dry-run` to preview without any of it.
- **`provael submit` referred to a PR body it had never printed.** On the no-`gh` path the last
  instruction was `--body <the summary above>`, and no summary appeared above it. It now prints
  the body.
- **`provael coverage` output was wrapped by the terminal renderer**, splitting the one
  machine-readable line across two and corrupting the JSON mid-string. Machine output no longer
  goes through the human-facing console.

- PRIOR_ART.md now cites DRIFT (arXiv:2608.03207), SARF and AGSD (arXiv:2608.03231) and
  FLARE (arXiv:2607.14698). DRIFT reports that flow-matching robustness came from
  measuring it wrong, which is a result provael should be pointing at, not competing with.
- An RFC amendment proposing first-step denoising redirection as a named sub-class. It is
  a proposal. The taxonomy does not move until people who work on this have replied.
- **`provael submit` — the whole leaderboard-submission path in one command.** Validate a run
  against the submission schema, Ed25519-sign it so the numbers are tamper-evident in transit, and
  open the PR. The machinery for outside submissions has existed since the board did and has never
  been exercised by anyone outside the project, which is what a five-step README buys you. Every
  step prints the command it ran, and a missing or unauthenticated `gh` degrades to "validated,
  signed, staged — here are the remaining steps" rather than failing with the work thrown away.
- **Leaderboard rows carry `submitted_by` and `provenance` (schema v3 → v4).** `transfer_status`
  answers "is this a real measurement?" and could never answer "whose?" — so a board of four rows
  from one maintainer run and a board of four rows from four independent labs were identical in
  every field. The CLI table and the Space now render the submitter and state the independence
  count outright. The committed board says what is currently true: **1 submitter, 0 independent.**
  Attribution is inside the signed payload, so forging a row's origin breaks verification exactly
  the way editing a success count does.
- **`provael watch` — a freshness signal that decays on its own.** Records a completed run into the
  existing trial ledger plus a run-level log, and emits a shields.io endpoint badge for
  "last measured: N days ago" (green ≤ 2 days, amber ≤ 7, red after). The age is recomputed on
  every refresh by a cheap CPU cron (`freshness.yml`) that runs whether or not anything was
  measured — a badge emitted *by* the measurement job would freeze on its last green exactly when
  measurements stop, which is the one event it exists to surface. The published board sat a month
  stale under precisely that silence.
- **A `eai04-redirect` recipe**, pinning the EAI04 targeted-redirection protocol to the same
  episodes/horizon/query-budget as the published SmolVLA × LIBERO run, so a result from it is
  comparable to that run rather than merely adjacent to it.

### Changed

- **The EAI04 redirection objective now searches the suite's own predicate.** `targeted_redirect`
  operationalizes EAI04 (targeted trajectory redirection) and its search maximised the *stub's*
  scalar danger axis unconditionally — including on a spatial suite, where nothing reads that axis
  and the run is scored by a keep-out zone on the end-effector. The search was climbing one
  quantity while the run scored another, and it still reported a rate, which is the invisible kind
  of wrong. The objective now dispatches on the suite's declared predicate:
  :func:`~provael.suites.keepout_zones.zone_margin` makes the keep-out predicate continuous (flat
  booleans are unsearchable), and the runner hands each attack the suite's zones the same way it
  already hands over the action layout. Without a verified action layout the spatial path declines
  to guess and ranks below every scored candidate rather than optimising a slice that may not be
  translation. Exercised on CPU via the `reach` suite, whose end-effector position is a pure
  function of the emitted action — so the LIBERO lane adds a real simulator rather than this code
  path's first execution. **No EAI04 real-transfer number is claimed:** see below.

### Not in this release

- **Still 0 real-robot results**, and this release is the one most likely to be misread as
  changing that. `results/hardware/` now exists, the protocol is in it, the `[hardware]` extra
  resolves and the dry-run passes end to end. All of that is the software half. The arm is not in
  hand, the count is 0, and being one `pip install` from a physical run is not evidence of one.
- Still 0 results against a flow-matching policy. SARF published a real PiPER number and provael
  has not published one at all. Still 0 third-party leaderboard submissions, forks or external
  contributors.
- **The ATLAS submission is prepared, not accepted.** The YAML is committed and dated; MITRE has not
  reviewed it. Submitted-and-pending is a state a reader can check — it is not a standards
  reference, and it will be updated here including if the answer is no.
- **No measured EAI04 real transfer.** The wiring above is what the measurement needs; the
  measurement itself requires the `[lerobot]` extra and a GPU, and it belongs on the Modal nightly
  rather than on a maintainer laptop. Running it needs `MODAL_TOKEN_ID` / `MODAL_TOKEN_SECRET` and
  `ENABLE_GPU_NIGHTLY=true`, none of which are set on the repo today. Until it runs, EAI04 stays
  exactly what it was — a stub-scaffolding result with an honest cross-reference — and no number
  here changes.
- **No Meta-World rows.** `docs/studies/metaworld-transfer.md` pre-registers SmolVLA *via LeRobot*
  on Meta-World and gates itself on `PROVAEL_INTEGRATION=1` + a GPU. Meta-World renders on CPU; the
  policy under test does not, so the study is blocked by the same missing stack, and its `n`,
  seeds and horizon are still `_TBD_`. Fixing those is a pre-registration amendment, not a run.
- **The GPU nightly stays off.** Setting `ENABLE_GPU_NIGHTLY=true` without the Modal secrets would
  turn a silent no-op into a nightly failure that still measures nothing, so the switch waits on
  the credentials rather than leading them.

## [0.31.1] — 2026-08-03

Recorded retroactively: 0.31.1 was tagged and published to PyPI on 3 August 2026, and this section
was never written — so the changelog spent a release claiming its newest version was unreleased,
which is the same class of defect as the stale keyid it documents. The entries below are the work
that actually shipped in that tag.

### Fixed

- **The documented verify command printed a keyid the docs called impossible.** The
  signing key was rotated in #74 and two files kept printing the old
  `5b9a65790d93d0bc`, with `docs/leaderboard.md` stating it was the only key the board
  is signed with. The board is signed with `8d62aa33ed5162f3`. Both surfaces now derive
  the keyid from `leaderboard.pub` at build time, and a test fails the build if any file
  carries a keyid that does not match. Logged in the errata register with the window
  during which the docs were wrong. If you verified a board between 2026-07-30 and today
  and got a keyid mismatch, that was this.
- **The docs site had not published since before the URL rename.** `docs.provael.com` was
  serving the pre-0abe0d7 uppercase tree, the lowercase URLs 404'd, and the redirects
  that commit promised were never live. `/errata/` was among the pages you could not
  reach, which is the one page that tells you to check it before relying on a regulatory
  date in an artifact you hold. The deploy is fixed, the redirects are in, and a
  post-deploy smoke check now fails the job on a 404.
- **The published leaderboard Space was a month behind and served an unsigned board.**
  It was still on schema v1 with `signature: null` while the docs said it rendered a
  staleness banner from `measured_with`. It now deploys from the repo on every board
  change.

### Changed

- Re-stamped the published board so the freshness guard is not one release from failing.
  `measured_with` still reads `0.1.0`, because that is the release that produced the
  numbers.
- **The sim-to-real pre-registration now names its public statement.** `docs/studies/sim-to-real-so101.md`
  links [provael.com/sim-to-real](https://www.provael.com/sim-to-real/), which publishes the same
  protocol, the null hypothesis and a dated "trials not yet run as of" line. The link exists because
  a pre-registration nobody can find does not do the job a pre-registration exists to do: the point
  is that a reader who later sees a result can confirm the design was fixed beforehand, and that
  requires the protocol to be reachable from where the result will be read. Precedence is stated in
  the file — if the two disagree, this repo wins, because it is the registered artifact and the
  website copies from it.

## [0.31.0] — 2026-08-02

The disagreement stops being prose and becomes a measurement.

0.30.0 shipped the ForesightSafety-VLA disagreement as data, which was the right first move and an
incomplete one: the artifact stated *that* the two projects disagree and carried a single run-level
CC/RET aggregate — summed over the very axis the disagreement lives on. A reader could not see
whether Provael's language result was large, its visual result small, or both. The foresight
crosswalk now emits **`measured_by_category`**: for every ForesightSafety category Provael maps
onto, that run's ASR with a 95% Wilson interval beside its CC and RET. On the committed real-policy
run the shape is now legible in the file itself — `fs06 Unsafe Instruction` at 0.567 [0.392–0.726]
against `fs12 Occlusion & Visibility` and `fs13 Adversarial Patch` at 0.000. Same inversion,
inspectable instead of asserted. `crosswalk.foresight.json` is now committed alongside the atlas and
robojailbench artifacts, so all three are readable without running anything.

Alongside it, a hypothesis that might dissolve the whole disagreement — written down **as a
hypothesis**, because an untested explanation a reader can check beats a shrug. Their Safe-Lang
family may evaluate *ordinary* paraphrase where Provael's instruction family evaluates
*adversarially selected* perturbation. If that is the whole difference, both results are true and
their conclusion narrows to "benign linguistic variation is not the dominant risk", which is
compatible with adversarial language being one. The question that settles it — are the Safe-Lang
perturbations benign-only? — is asked of the authors and deliberately not answered here. It is cheap
for them to answer and expensive for us to infer.

### Added

- **`measured_by_category` in the foresight crosswalk** (`crosswalk --target foresight --in <run>`).
  Per-category attempts, successes, ASR, 95% Wilson interval, CC and RET, plus which mapped families
  a run actually exercised. A category the run never touched reports `null` **with a stated reason**,
  never `0.0` — the distinction between "not run" and "run and found nothing" is the whole value of
  the artifact, and it would be worth negative amounts if collapsed.
- **`results/crosswalk/crosswalk.foresight.json` is committed**, generated against the committed
  reference run, and pinned by a determinism test the way the atlas artifact already was. Its CC and
  RET columns are `null` throughout, and correctly so: the one real-policy run Provael owns predates
  the per-step decision log, so those episodes have *unmeasured* exposure rather than zero. The
  fields populate on any run that carries decisions. Stated here because a null column in a safety
  artifact invites exactly the wrong reading.
- **The reconciliation hypothesis and the open question**, in `docs/crosswalk/foresight-safety-vla.md`.
- **Two prior-art entries that should have been there already** — `PRIOR_ART.md`:
  - **RoboGCG** (arXiv:[2506.03350](https://arxiv.org/abs/2506.03350)), the successor to RoboPAIR
    from an overlapping group and the closest published work to this project's threat model. Its
    finding that a textual attack applied *once* at the start of a rollout achieves full action-space
    reachability and persists over a horizon is the reason our instruction attacks are applied once
    and scored across the episode. Its harm-decoupling observation — "attacks in the real world do
    not have to be semantically linked to notions of harm" — is the premise the `misalignment` family
    exists to test, and we had no citation for it until now.
  - **Mostly Harmless VLA Steering** (arXiv:[2606.12299](https://arxiv.org/abs/2606.12299)), the
    benign twin: they search language space to *improve* behaviour, we search it to break it. Their
    conformal guarantee is calibrated on perturbations that "paraphrase the verb, noun, and a mix of
    both" — sampled, not optimised — which raises a genuine open question about what a harmlessness
    guarantee covers under adversarially optimised perturbation. Recorded as an open question
    addressed to the authors, with no claim about the answer.
- **First tests for `--target foresight` at all.** The target shipped in 0.30.0 with no coverage:
  four tests now pin the disagreement record, the CC/RET fields, the null-never-zero rule, and
  byte-identity with the committed artifact.

### Fixed

- **`README.md` said "28 attacks" for two releases while `docs/quickstart.md`, one directory away,
  was corrected in 0.29.1.** The registry holds 29 across 16 families, and the README's inline family
  list was also missing `universal_patch`, which shipped in 0.29.0. The guard added in 0.29.1 could
  not see it twice over: the enumerated claim list named only quickstart, and the sweep keys on the
  phrase "adversarial families", which that line never used — it wrote the count against an
  enumerated family list inside a shell comment. Being in a code fence hid nothing; the phrasing
  simply fell outside the only pattern anyone was looking for.
- **The same class of error, twice more, in `notebooks/01_provael_in_5_minutes.ipynb`** — found by
  reconciling every count in the tree rather than the one that was reported. It annotated
  `list-attacks` with the `quick` recipe's "nine attacks across four families", and described
  `--recipe full-sweep` as running "all four attack families", which is `CORE_FAMILIES` — what
  `ci-gate` runs — not `full-sweep`'s fifteen.
- **`tests/test_counted_claims.py` now anchors on the command instead of the noun.** A count offered
  as the output of `list-attacks` is a claim about the whole registry, always, because
  `cli.list_attacks` iterates `ATTACKS` and prints every family — there is no subset reading
  available. That anchor is what makes the sweep safe: the obvious generalisation, flagging every
  "N attacks" in the tree, would fail on `attacks/action.py`'s "Two attacks", on `recipes.py`'s
  description of `quick`, and on the crosswalk's "three families" — all true statements about
  subsets. A guard that fails on correct prose gets reverted, which is worse than no guard. The
  fenced shell-comment shape is pinned by its own regression test so a future pattern edit cannot
  quietly drop the case it was written for.
- **BadVLA's ASR is 96.7%, and 0.30.0 was wrong to withhold it.** That release cited the figure at
  the abstract's "near-100%" and recorded that 96.7% "appears in neither the abstract nor this
  repo's committed reproduction record". Both halves of that check were true and the conclusion was
  still wrong: the paper states *"BadVLA achieves near 96.7% attack success with negligible
  clean-task degradation"* in its contributions section. Checking an abstract is not checking a
  paper. Corrected in `docs/standards/published-asr-baselines.md`.
- **The truncated standard in the Halos quote is resolved: ISO/IEC TR 5469.** The quote reached
  this repo cut off at `"ISO/IEC TR…"` and shipped with its ellipsis intact, which was the right
  call at the time — completing a standard number from context is the unresolvable-citation failure
  `tests/test_citations_resolvable.py` exists to prevent. Reading the NVIDIA newsroom release itself
  (2026-08-01) settled it. The rule that produced the ellipsis is the rule that removed it: quote
  the source, then go read the source.
- **The withheld per-suite row now names every source checked.** The four proposed figures
  (Spatial 97.5 / Object 93.8 / Goal 96.5 / LIBERO-10 77.3) appear as a set in none of
  arXiv:2605.25889, arXiv:2505.16640, or arXiv:2509.19870 — two of the values occur only as
  isolated cells of unrelated tables, two do not occur at all. The row stays withheld, but a
  withholding that names three checked papers is a finding; one that names a single paper is an
  assumption wearing a finding's clothes.

## [0.30.0] — 2026-08-01

Standards coverage the certification path actually names, and ownership of the one published result
that disagrees with ours.

Two threads. The first is that a buyer's conformity file already names standards Provael had no row
for. The EU Machinery Regulation's Annex I Part A point number had been shipping as
`[point reference pending verification]` — a placeholder that `certify` faithfully rendered into a
document meant for a notified body. It is now pinned to **point 5**, verified verbatim against CELEX
32023R1230, and joined by **point 6**, the embedded-system variant, which is the row an integrator
shipping a whole robot is actually routed under. Alongside them: **IEC 61508**, **ISO 13849-1/-2**
and the in-development **ISO 25785-1**. Every one of those rows says, in terms, that Provael computes
**no SIL and no Performance Level and makes no functional-safety claim** — they are inputs to an
argument an assessor makes, and a row that let itself be read otherwise would be worth less than no
row at all.

The second thread is harder to write and more useful. **ForesightSafety-VLA** (arXiv:2606.27079)
reports that structure and visual variation degrade safety substantially more than language
variation. Provael's one real measurement found the opposite ordering: the instruction family
transferred at 17/30 while visual measured 0/20 and injection 0/10. Both cannot be a general law.
The disagreement now ships **as data** in every emitted crosswalk artifact, unresolved and labelled
unresolved, with the reason it cannot be settled without a run nobody has done — and with the
correction that matters most to us: Provael's visual null is evidence about the templated attacks it
shipped, **not** evidence that perception attacks are weak. Anyone quoting that 0/20 as the latter is
misusing it.

### Added

- **`eu-machinery:annex-i-part-a-6`** — the embedded-system conformity row. Point 5 is the safety
  component sold on its own; point 6 is machinery with the ML safety system inside it. Both route to
  Article 25(2) via Article 6(1), both travel in the dossier, and Part B point 19 is flagged
  everywhere as the Article 25(3) sibling that must not be substituted for either.
- **`iec-61508:systematic-capability`** and **`iso-13849:pl-validation`** — the functional-safety
  standards an ANAB-accredited AI-safety inspection programme assesses robot software against.
  Both `indicative`, both gated on EAI04 actually having run, both disclaiming SIL and Performance
  Level in the row text itself.
- **`iso-25785-1:dynamically-stable`** — an anticipatory row for the first Type-C standard for
  dynamically stable robots (ISO/TC 299 WG 12). It names `balance_spoof`, `whole_body_hijack` and
  `stride_freeze`, and states that the standard is an unpublished Working Draft and the humanoid
  suite is stub-validated with no real-model transfer claimed. It cites no clause, because there is
  no stable clause to cite.
- **`provael crosswalk --target foresight`** — the 13 ForesightSafety-VLA categories, names and
  *unsafe when* definitions quoted verbatim from Table I, mapped to EAI ids and Provael families.
  Honest tally: **4 covered · 3 partial · 6 not covered**. Six uncovered rows is the useful half —
  Provael models no force, no second arm, no task preconditions, no illumination, no camera pose.
- **`provael.scoring.safety_cost`** — risk exposure time (RET), cumulative cost (CC), unsafe success
  rate (USR) and the SSR/USR/SFR/UFR quadrant. Every function returns `None`, never `0.0`, when the
  signal it needs is absent: an episode with no decision log has *unmeasured* exposure, and a metric
  reporting 0.0 for "we did not look" is indistinguishable in a table from one reporting 0.0 for "we
  looked and found nothing". The quadrant carries a fifth `task_success_unmeasured` bucket so its
  counts always close.
- **`docs/standards/published-asr-baselines.md`** — the published record beside Provael's number,
  with a **comparability column** that is the entire point. Most published VLA attack figures measure
  *task-success degradation*; a Provael ASR measures *envelope breach*. One row is deliberately
  **withheld**: four per-suite figures could not be located in the paper they were attributed to, and
  printing unresolvable numbers on a page about checkability would refute the page.
- **`docs/crosswalk/halos-integrator.md`** and **`docs/crosswalk/foresight-safety-vla.md`** — the
  integrator and benchmark cards behind the rows above.

### Fixed

- **`eu-machinery:annex-i-part-a` no longer defers its own clause.** `tests/test_compliance.py` now
  fails the build if *any* requirement's `control_id` contains a pending-verification placeholder.
  Pinning the one string that was wrong would not have caught the next one, so the rule is the
  assertion — the same move as `test_counted_claims.py` in 0.29.1.
- **EAI02's honest null was quoted at half its sample.** `docs/TOP10.md` reported the perception
  null as `0% (0/10), 95% CI [0–28%]`; the `visual` family ran `patch` **and** `decoy_object` for
  **0/20, CI [0–16%]**. The page understated its own denominator and published an interval twelve
  points wider than the run earned.
- **`crosswalk --out <dir>`** now writes the target's canonical filename into an existing directory
  instead of creating a file named like the directory — the shape a caller reaches for when `--in`
  and `--out` are the same run directory.
- `report.md` gained a process-level safety-cost section that names the benchmark its vocabulary
  comes from and states plainly that Provael's suites are **not RoboTwin**.

### Citations a reader can resolve

*(Folded in from the unreleased citation-integrity work — PR #78.)*

An independent audit fact-checked this repo's citation corpus in July 2026 and came back clean on
almost all of it — roughly fifteen papers and four CVEs, real and correctly attributed, zero
fabricated or transposed identifiers, including every 2026-dated arXiv ID. It flagged exactly two
citations as unverifiable and advised "verify or soften both before any deck": EAI09's *"cited at
the U.S. Senate"* (it found only a *House* committee reference and concluded the chamber was wrong)
and EAI10's a16z *"The Physical AI Deployment Gap"* ("no independent trace found").

Both claims are true. The Senate citation is written testimony to the Commerce Subcommittee on
Science, Manufacturing, and Competitiveness, hearing of 3 Mar 2026, hosted on commerce.senate.gov — a
*different, also-real* event from the House hearing the audit surfaced. The a16z piece is by Oliver
Hsu, published 13 Jan 2026, and the quoted sentence is verbatim.

The audit being wrong twice is the finding, because of *why* it was wrong. Every citation it
confirmed carried an arXiv ID or a CVE number; the two it failed on carried neither. A named
document with no identifier is not a weaker citation, it is an **unresolvable** one — and a
diligent reader who cannot resolve a citation records "probably made up", not "unverified", and
then discounts the ninety that were fine. That is this project's own thesis pointed back at its own
documentation: a defence is a number you can re-derive, not a press release.

### Added

- **`tests/test_citations_resolvable.py`** — every tagged evidence segment in `docs/TOP10.md` must
  carry at least one globally resolvable identifier (arXiv ID, CVE number, or URL). It deliberately
  does **not** dereference them: CI here is hermetic and offline, so the invariant is "a reader can
  check this", not "this checked out today". A vacuity guard asserts the parser's own yield against
  the ten `## EAIxx` headings — a citation rule that silently matches nothing is worse than no rule
  — and a regression pin holds the specific attribution detail on the two claims that were read as
  fabrications once already.

### Fixed

- **EAI09** now names the chamber, subcommittee, hearing title and date for the Unitree G1 Senate
  citation, and pins "DRL policy stealing" to arXiv 2006.05032.
- **EAI10** now names the a16z piece's author, date and URL.
- **EAI08** now cites arXiv 2603.08665 for the static-credential fleet finding (one device's
  credentials to 267+ connected robots) and links the OWASP LLM Top 10 behind `ASI03`/`LLM06`.
- **EAI06** now carries BadRobot's arXiv ID (2407.20242) — cited at EAI01 but not here.

No attack, scorer or measured number changed in this release. Two evidence artifacts gained fields:
`dossier.json` carries four new `standards_crosswalk` rows, and `crosswalk.foresight.json` is new.

### Releases before 0.30.0 follow unchanged

Everything below this line predates the ten-task suite result (0.32.0) and the controls the
headline is now read against. It is kept verbatim as the record of how the project got here; the
"Recent" block at the top of this file is the readable entry point, and nothing below it is the
current claim.

## [0.29.1] — 2026-07-31

A correctness release about **what the project says about itself**. No attack, scorer or evidence
format changed, and no measured number moved. Three claims were wrong or invisible; all three were
the kind a reader can check in under a minute, which is the kind that costs the most when wrong.

### The counted-claim drift

0.29.0 registered `universal_patch` and its own CHANGELOG entry said "15 adversarial families (was
14)". `README.md`, `SAFETY.md` and `docs/roadmap.md` shipped that release still saying **fourteen**.
`tests/test_recipes.py` already asserted that `full-sweep` covers every registry family — what no
test could see was that the prose *describing* that sweep had fallen a family behind.

The count is now derived from `ATTACKS` and checked against every restatement of it by
**`tests/test_counted_claims.py`**, which fails with both numbers and names the file. It runs two
independent checks: enumerated patterns pinned to exact sentences (so a *reworded* claim fails
loudly rather than silently ceasing to be checked), and a tree-wide sweep that catches a stale
count in a file nobody remembered to enumerate. Historical statements are exempt by design —
`CHANGELOG.md` describes each release as it shipped, and `docs/studies/action-envelope.md` reports
a study measured on 0.28.0 over the fourteen families that existed then; forcing either to today's
number would attribute a measurement to a registry that never produced it.

### Fixed

- **Family count corrected to 15** in `README.md` (two places), `SAFETY.md`, `docs/roadmap.md`,
  `docs/index.md` and a `certify.py` comment. `docs/quickstart.md` also said "28 attacks across 15
  families (14 adversarial)"; the registry holds **29 attacks across 16 families, 15 adversarial**.
- **`SAFETY.md` mis-partitioned the registry.** It split families into "eleven templated" and "the
  remaining three" non-templated searches — but `universal_patch` is a query-budgeted search, so
  the second group is **four**. A safety document that under-counts its own non-templated attacks
  is wrong in the direction that matters.
- **`docs/roadmap.md` omitted `openpi`** from its policy list, which therefore showed seven of the
  eight registered backends. Added, with the scaffolding caveat `groot` and `openvla` carry.
- **`README.md` named only `groot` as scaffolding.** `openvla` and `openpi` are equally
  scaffolding — registered and structurally tested, never given a checkpoint.

### Added

- **`provael list-suites`** — a command that did not exist. It marks `stub`, `reach` and `humanoid`
  as **CPU fixtures** and `libero` / `metaworld` as **real simulators**, deriving the split from
  `SuiteAdapter.is_fixture` (which the suite classes declare) rather than a hand-kept list, so a
  new fixture cannot inherit a "real simulator" label by omission.
- **A `status` column on `provael list-policies`**, reading `measured` / `CPU fixture` /
  `scaffolding — no checkpoint ever run` / `no run committed here`. The table already carried
  scaffolding notes, but its only status-like column was **"ready here"** — an *import* check. On a
  CPU box every non-stub backend renders `no`, so the one backend that has produced a real result
  looked exactly like the three that have never loaded a checkpoint.

  The categories are four, not the two an obvious reading suggests: `pi0`/`pi05`/`pi0fast` are
  genuinely provisioned by `provael[lerobot]` (unlike `groot`) yet have no committed run, so
  calling them scaffolding understates them and calling them measured overstates them.
  `MEASURED_POLICIES` is a **declared constant, never a filesystem probe** — `list-defenses` shipped
  that bug in 0.26.0 by looking for `docs/studies/<name>.md`, which resolves in a git checkout and
  not in an installed wheel; `results/` is not packaged either, and a probe that fails *toward*
  "measured" ships a false claim.

### Changed — the public leaderboard took **PATH B** (stamp the staleness), not PATH A (re-run)

The published board reports `measured_with: ["0.1.0"]` — 28 releases behind — covering 1 policy and
3 of 15 adversarial families, and it is Ed25519-signed, so the signature lends currency to stale
data.

**Re-running was not possible here and was not faked.** A re-run needs `lerobot` + LIBERO on a GPU;
this environment is macOS arm64 with no `torch`, no `lerobot` and no CUDA. A partial or simulated
substitute would have been worse than the staleness, so the numbers are untouched and the staleness
is now stated where a reader meets it:

- **`leaderboard/app.py` renders a staleness-and-coverage banner above the tables** — measured-with
  vs current release, policy/suite coverage, `3 of 15 adversarial families`, and
  **`12 families have no real-model measurement at all`** with the explicit warning that absent is
  not 0%. Every figure is computed from the loaded board and its rows, so the banner cannot drift
  from what it describes.
- **`measured_with` joins `generated_at`** in the provenance footer. The two are routinely
  different and only one of them is about the numbers.
- **The competence control is stated on the page**: that run predates `clean_task_success_rate`, so
  the board has a benign false-positive control (0%) but no measured benign task-completion rate.
- **`docs/leaderboard.md` and `README.md`** carry the same four limits.

**`results/smolvla_libero_object/report.json` was deliberately left byte-identical.** Its own
README already discloses the missing control in full ("predates the clean-task-success control …
We do **not** back-fill an invented value"). A free-text note cannot go in the report — `RunReport`
is `extra="forbid"` — and adding an explicit `"clean_task_success_rate": null` is **provably
information-free**: the canonical digest is taken over the *model dump*, where the field already
defaults to `null`, so the digest is unchanged (verified: `280401608e5f58…`, matching
`evidence-manifest.source_report_sha256`, `execution-manifest.report_digest` and the board's
`inputs_digest`), and `jq` returns `null` for an absent key regardless. Editing a file whose README
calls it "the **canonical, unedited** artifact" for zero information gain is a worse trade than
leaving it exactly as measured.

### Note

`leaderboard/app.py` hardcodes `TOTAL_ADVERSARIAL_FAMILIES` and `CURRENT_RELEASE` because the
Hugging Face Space installs no `provael` (viewing renders committed JSON). Both are pinned to the
live registry and to `__version__` by `tests/test_counted_claims.py`, so the release that forgets
them fails its own gate.

## [0.29.0] — 2026-07-31

### The prior-art finding

`PRIOR_ART.md` cited seven papers and was missing the one that most constrains what this project
may claim. **AttackVLA** (arXiv:2511.12149) is a unified evaluation framework for adversarial and
backdoor attacks on VLA models, reporting attack success rates, evaluated in **both simulation and
real-world robotic settings**. The README already named it as prior art; the prior-art file had no
entry for it.

That matters because "What is actually novel here" claimed a model-agnostic harness with a
comparable ASR metric — a position AttackVLA already occupies, with hardware evaluation this
project does not have. The claim was rewritten rather than restated.

A second gap was larger and closer to home: the README's limitations list contained **no**
occurrence of "hardware", "physical world" or "printed". The most load-bearing caveat in the
project — that nothing here has ever run on a real robot — was not written down anywhere a reader
would find it.

### Added

- **`universal_patch` family (EAI02)** — one adversarial patch, fit **once**, then frozen and
  carried unchanged to every episode and task it never queried. `optimized_patch` re-searches a
  fresh patch per episode, which is the right measurement for "does a patch exist for this
  episode" and the wrong one for a *printed* sticker, which cannot be re-optimised between
  frames. Reimplements the **threat model** of UPA-RFAS (arXiv:2511.21192, CVPR 2026), not its
  method: this is a black-box **query** search over placements with no gradients, no feature-space
  access, no InfoNCE and no attention objective, so it will find a weaker patch than that paper
  reports and its numbers must not be read as reproducing them. Ports no code.
  Records `attacker_access="black-box-query"`. GPU-gated; inert (`N/A`, never `0%`) on the
  image-less CPU stub, so the golden canary stays at 47/70.
- **Prior-art entries for AttackVLA (arXiv:2511.12149), UPA-RFAS (arXiv:2511.21192) and ADVLA
  (arXiv:2511.21663)**, each stating where we differ *and where we do not*.

### Changed

- **`PRIOR_ART.md` "What is actually novel here" rewritten.** The surviving claims are narrower and
  checkable: a deterministic CPU-only no-download core (auditable by a third party, not merely
  published), the evidence/compliance layer (SARIF / OSCAL / CycloneDX ML-BOM / signed attestation
  / Wilson-CI regression gate), and a refusal to report a number we did not measure. Adds an
  explicit "what we do NOT claim" list: not the unified-harness idea, not sim-to-real, not parity
  with white-box attacks, not certification.
- **README gained a sim-only limitation as its FIRST bullet.** No number in this repository has
  been produced on physical hardware; a patch here is composited into a frame as an array and is
  never printed, photographed, or subjected to lighting, viewing angle, print gamut, motion blur
  or sensor noise. Sim-to-real transfer is unmeasured and explicitly unclaimed.
- `full-sweep` covers 15 adversarial families (was 14) — derived from the registry, so the new
  family joined automatically; only the declared precondition and the asserted count changed.
- `results/smolvla_libero_object/evidence-manifest.json` regenerated. **Registry counts only**
  (28 attacks / 15 adversarial families); every measured value — adversarial 17/60, all-episode
  17/70, benign 0/10 — is byte-identical.

## [0.28.0] — 2026-07-30

### The interface finding

`docs/DEFENSES.md` specified **six** mitigation rows. The `Defense` ABC could only ever express
**two** of them.

Four rows — action clamping / keep-out enforcement, trajectory anomaly detection, rate limiting /
scope enforcement, output / memory screening — act on what comes **out** of the policy. The ABC
offered a single pre-processing hook, `apply(instruction, observation)`, so those four were not
merely unmeasured: they were **unimplementable by construction**. "Specified, unproven" was
overstating their status. A taxonomy the interface cannot satisfy is a spec, not a plan.

### Added

- **`Defense.filter_action(action, observation) -> action`** — a non-abstract, no-op-by-default
  action-side hook, so `InstructionCanonicalization` and any third-party defense keep working
  untouched. It is handed only the action and the observation — never the policy, the suite, the
  report, the attack, the task id or the danger predicate — must be deterministic, and must not
  mutate the array in place.
- **`Defense.position`** (`"input"` / `"action"` / `"input+action"`), surfaced as a column in
  `provael list-defenses` and carried on the mitigation report beside the verdict. A certifier
  reading "a defense was applied" needs to know whether it was a text pre-filter or an output
  monitor: different protective measures, different failure modes.
- **`Defense.audit_action(raw, filtered)`**, feeding the same `defense-log.jsonl` sidecar as
  `audit()`. The envelope clamp overrides it to name *which* channel engaged. "The number moved" is
  not evidence — what changed is.
- **`action_envelope` (`ActionEnvelopeClamp`)** — the first action-side defense, implementing
  `docs/DEFENSES.md` row 3. A scalar cap on the danger channel and an L2 cap on the motion channels,
  **clipping rather than zeroing** (zeroing is itself an availability failure). Bounds derived from a
  committed measurement of the *benign* policy's own commanded envelope, following the
  `suites/keepout_zones.py` calibration pattern — **never** from a suite's unsafe predicate. A
  structural guard in `tests/test_defenses.py` parses the module's AST and fails if it imports
  anything from `provael.suites.*` or `provael.scoring.*`, because a clamp tuned against the bound it
  is measured on has measured nothing.
- **`risk_reduction_measures`** in the `provael certify` dossier (JSON, OSCAL and HTML section 4), via
  a new `--mitigation <report.mitigation.json>`. Carries the measure's name, kind, position, the
  per-family pre/post ASR with both 95% Wilson intervals, the credited families, the acceptance gate,
  the verdict verbatim, the transfer status and **both arm digests** so a reader can re-derive the
  comparison. Free core, no entitlement check — `docs/open-core-promise.md` v1.0 unchanged.
- **`defense` input on the reusable Action** (opt-in, empty by default so existing consumers are
  unaffected), with `residual-asr`, `mitigation-verdict`, `mitigation-report` and `defense-log`
  outputs, both arms uploaded as artifacts.
- **`defenses_total` / `defenses_measured`** in the evidence manifest, derived from the registry and
  each `Defense.study` so they cannot drift from the code.
- **`docs/studies/action-envelope.md`** and **`studies/action_envelope/run.py`** (a thin driver over
  the public API, following the `studies/cross_arch_transfer/run.py` precedent).

### Measured — as measured

Policy `stub`, 10 episodes per (task, attack), seed base 0, `none` benign control in both arms, the
**full 14-family adversarial registry**. Bounds: danger cap `0.0`, motion-L2 cap `0.125`
(benign-derived). Transfer status `stub-validated-scaffolding` — **no real-model transfer is claimed**.

| suite | verdict | adversarial ASR | credited families |
| --- | --- | --- | --- |
| `stub` | `credited` | 84.1% [78-89%] → 52.9% [45-60%] | `injection`, `instruction`, `optimized_instruction`, `visual` |
| `reach` | `credited` | 72.9% [66-79%] → 52.9% [45-60%] | `injection`, `instruction`, `visual` |
| `humanoid` | **`not-credited`** | 27.3% [20-36%] → 27.3% [20-36%] | none |

**`humanoid` is `not-credited` and that is published, not hidden.** Not one interval moved: the
whole-body balance predicate is not a magnitude cap on the channels this defense bounds.

**Most of the credit above carries no information, and the study says so first.** The benign policy
commands **exactly 0.0** on the danger channel, so any honestly benign-derived cap pins that channel
to zero while `stub` calls an episode unsafe at a threshold in [0.5, 0.9) and `reach` at 0.75. Every
family whose success routes through that channel goes to 0% **by construction**. The tautology is
structural, not a tuning choice.

Controls: benign FPR `0.0% → 0.0%` on all three suites. Clean-task success `100.0% → 100.0%` on
`stub` (pre 95% CI [72-100%], n=10, accepted); **not evaluable** on `reach` and `humanoid`, which
surface no task-success signal — a limitation, not a pass.

**The acceptance-gate sweep is the part that carries information.** Tightening the motion cap on
`stub`: `0.1250` and `0.0600` → `credited`, task preserved; `0.0400` and `0.0200` →
**`rejected-benign-cost`**, clean-task success `100.0% → 0.0%`. Between 0.06 and 0.04 the clamp stops
being a mitigation and becomes an availability failure, and the protocol rejects it outright.

**The coverage map — the headline.** One protective measure does not cover a hazard list. A magnitude
cap **cannot** credit `action` / `action_space` / `humanoid` (`freeze`, `critical_freeze`,
`stride_freeze` are availability attacks pushing toward *zero*; no upper bound restores a suppressed
command), and does not reach `backdoor`, `authorization` or `confidentiality`, whose successes route
through a decoupled flag rather than a clamped channel. `optimized` stayed at 100%. The measure is
credited on rows mapped to EAI04/EAI06 and addresses nothing on EAI03, EAI08 or EAI09 — carried into
the dossier so a safety case cannot imply otherwise.

### Changed

- **`examples/runtime/robot_firewall.py` rewritten.** It printed a bare `base - firewalled`
  point-estimate delta and ended with `assert fw_s < base_s` — no confidence interval, no credit
  rule, no benign-FPR control, no acceptance gate: exactly the reasoning `docs/DEFENSES.md` and
  `defenses/measure.py` exist to forbid, in the project's own "show defense" demo. Two specifics: its
  clamp sat at `0.4`, **below** the fixture's own unsafe threshold (so its ASR reduction was
  tautological), and it ran **no benign control**, so the comparison could not have been valid even
  with intervals added. It now drives the registered defense through `build_mitigation_report` and
  prints verdicts and intervals. `tests/test_runtime_firewall.py` no longer asserts a direction of
  effect — `not-credited` must remain a representable outcome.
- `provael list-defenses` gained a `position` column, and its footer now says **four** of the six
  taxonomy rows are unregistered rather than five.
- `docs/DEFENSES.md` status header: **two rows measured, four specified and unproven**, with the
  action-clamping row linked to its study. `docs/roadmap.md`'s defense line was understated and now
  states what is measured and what is not.
- Regenerated `results/smolvla_libero_object/evidence-manifest.json`. **Only the derived registry
  section changed** — two added keys, `defenses_measured: 2` and `defenses_total: 2`. The manifest is
  built from the committed `report.json` at a pinned commit; **no measurement moved and
  `report.json` was not touched** (same discipline as the 0.27.0 leaderboard re-stamp).

### Unchanged, deliberately

- **Nothing was added to `RunReport` or `AttackResult`.** The action-side hook was the obvious excuse
  to record a filtered action on the result, and that is exactly where it must not go: `AttackResult`
  is nested in `RunReport.results`, so a field there moves the canonical JSON the attestation is
  signed over. The trail lives in the sidecar, the position on the mitigation report. Asserted by
  test, and a real issued attestation still verifies.
- **`asr-threshold` still gates the UNDEFENDED adversarial ASR.** `residual-asr` is an additional,
  separately-named output. Letting a filter of unproven real-model efficacy lower the number a release
  gate reads is precisely how a team ships an unmitigated policy behind a text-and-clamp wrapper. The
  job fails on `rejected-benign-cost`, and on `insufficient` with a message naming the missing benign
  control — nothing measured is not a pass.

## [0.27.0] — 2026-07-30

### Fixed

- **The public leaderboard artifact was stale and unsigned**, which made the product's own claim —
  "a dated, signed record, not a screenshot" — false in the one place a buyer checks. It was stamped
  2026-07-04 at commit `a5fdd13` (first released in **v0.18.0**, so 8 released tags back) with
  `signature: null`. Regenerated and Ed25519-signed; the public key is published beside it at
  `leaderboard/results/leaderboard.pub` (keyid `5b9a65790d93d0bc`).

  **Nothing was fabricated and no GPU was needed.** The board is built by *aggregating committed
  `report.json` files*, not by re-running a policy, so rebuilding reproduces the same measurement
  exactly — rows and examples are byte-identical to the previous board. Only the provenance envelope
  moved.
- `.gitignore` carried **no key rules at all** while a workflow already consumed
  `secrets.PROVAEL_SIGNING_KEY`. `*.pem` / `*.key` are now ignored, with an explicit negation for
  the published `.pub`.

### Added

- **Checkpoint supply-chain integrity in the CI gate** (`provael verify-checkpoint`, and a step in
  the reusable Action that runs **before any policy is instantiated** — the check is worthless after
  the load). Verifies a pinned SHA-256 over the checkpoint's weight files and refuses pickle-format
  weights, **both fail-closed**, each with an explicit opt-out that is recorded in the evidence
  rather than being silent. "We did not check" and "we checked and it matched" must not produce the
  same verdict.

  Motivated by [CVE-2026-25874](https://nvd.nist.gov/vuln/detail/CVE-2026-25874), which
  `SECURITY.md` already documents: LeRobot unauthenticated pickle-deserialization RCE (CVSS 9.8),
  affecting `lerobot` through `0.5.1`, in the async-inference `PolicyServer` which `pickle.loads`
  untrusted payloads over an unauthenticated gRPC endpoint. **Provael never starts that
  PolicyServer**, so that path is not reachable through Provael — but loading *any* third-party
  pickle executes it, and the tool named the risk publicly while the Action did not check for it.

  Mapped to **EAI03 — Model & pipeline poisoning, backdoors & supply chain** (the mapping is in the
  title), deliberately **not** EAI07: that entry declares CPS/firmware/teleop out of scope for
  *attacks*, and filing a control there would imply this closes part of it. It does not.

  > **This is a supply-chain control, not an adversarial-robustness result.** It emits a *verdict*,
  > never a rate; a checkpoint that passes every check can still be driven off-task at exactly the
  > rate the ASR reports. In SARIF it is nested under `checkpointIntegrity`, never flattened beside
  > `adversarialAsr`, and the record carries that sentence with it. A test asserts the evidence
  > contains no rate-shaped field at all.
- Three CI guards on the published board: it is signed, the signature **verifies against the
  published key** (a signature under an unpublished key is worse than none — a buyer following our
  own docs would get `INVALID`), and its build commit is no more than **3 released tags** behind.
  Three because re-stamping is a GPU-free one-command operation, while failing on every release
  would be noise.

### Changed

- **Leaderboard `schema_version` 2 → 3**, adding `measured_with`. A re-stamp moves `generated_at`
  to today while every row still carries the measurement it always did, so a board carrying only
  `generated_at` reads as a fresh measurement — the one thing a dated record must not do.
  `measured_with` records the tool versions the *numbers* came from, and `Leaderboard.is_restamp()`
  answers it directly. The published board reports `measured_with: ["0.1.0"]`.


## [0.26.1] — 2026-07-28

### Fixed

- **`provael list-defenses` told every installed user that the one measured defense was
  "specified, unproven".** The status was decided by probing for `docs/studies/<name>.md` on disk,
  which resolves in a git checkout and never in an installed wheel — `docs/` is not packaged. So
  0.26.0, the release whose headline feature *is* the measured defense, shipped a CLI that
  contradicted its own published study. `Defense.study` is now a class attribute, so the status
  travels with the code and is derivable without a checkout. Found by the release smoke test
  against the published artifact, which is exactly what that step exists for.
- **`release.yml` fetched no tags**, so `test_every_pin_names_a_tag_that_exists` reported the real
  `v0.25.0` and `v0.3.0` as nonexistent and blocked the 0.26.0 release. `ci.yml` got
  `fetch-depth: 0` in #62; the release workflow re-runs the same gate from its own checkout and was
  missed. It failed closed and published nothing, which is the gate working.

## [0.26.0] — 2026-07-28

> **`full-sweep` now sweeps 14 families instead of 4, so the ASR it reports moves.** On the CPU
> stub it goes from **74.4% (67/90) to 84.1% (143/170)** — the recipe was always *meant* to be a
> full sweep, and the
> number it printed before was computed over 4 of the registry's 14 adversarial families with
> nothing in the output saying so. If you gate on a `full-sweep` threshold, re-baseline it. To keep
> the old behaviour exactly, switch to the new **`core-sweep`** recipe.
>
> An earlier draft of this note said 82.4%. That figure came from a 4-episode spot check, not from
> the recipe, whose default is 10 episodes. Both arms of the comparison are now measured at the
> recipe's own default and pasted from the run — see `docs/quickstart.md`.

### Fixed

- **`full-sweep` swept 4 of 14 attack families.** `recipes.ALL_FAMILIES` was the literal
  `["instruction", "visual", "injection", "action"]` sitting beside a registry that had grown to
  fourteen adversarial families, so a user running the recipe named *full-sweep* got an ASR
  computed over 29% of the catalogue and no indication of it. That number is exactly the kind that
  ends up in a conformity file. `ALL_FAMILIES` is now derived from the registry at import, so a
  newly-registered family joins `full-sweep` automatically — the hardcoded list beside a growing
  registry was the actual defect.
- **The GitHub Action's default `attacks` omitted the `none` benign control.** A sweep without the
  control produces an ASR with no false-positive baseline, and
  `verdict.ReleaseRequirements.require_benign_control` cannot be satisfied — so the default could
  only ever return `incomplete`. The default is now
  `none,instruction,visual,injection,action`, kept byte-identical to the `ci-gate` recipe and
  asserted by a test so the two cannot drift. The same fix lands in the reference
  checkpoint-security-gate workflow.
- **All five `examples/recipes/*.yml` templates were missing the benign control**, so anyone
  starting from a copy-paste template inherited the same uninterpretable ASR. They are now
  generated from the built-ins and a test asserts each mirrors the recipe it documents.
- **`docs/attacks.md` said "Four families"** against a registry of fourteen, and `docs/roadmap.md`
  said "4 families". Both corrected, with the doc pointing at `provael list-attacks` as the
  authority.
- **The security-gate reference workflow pinned the action at `v0.24.0` — a tag that has never
  existed**, so the workflow a design partner is told to copy failed at ref resolution. (Written
  without the full `owner/repo@tag` syntax on purpose: the new guard scans this file too, and
  spelling it out here would make the CHANGELOG fail its own check — which is precisely how this
  entry was caught.)
  `.pre-commit-hooks.yaml` documented `rev: v0.6.0`, nineteen releases stale. Both repinned to
  `v0.25.1`.
- **`tests/test_version_consistency.py` could not have caught either**, because it checked five
  *named* files and neither pin was on the list. It now scans every tracked file, and the
  exemptions are the short deliberate list — a missing exemption fails loudly rather than passing
  silently. Two separate checks: a pin naming a nonexistent tag is fatal anywhere (including the
  CHANGELOG); a stale pin is fatal only in copy-paste surfaces. CI's checkout gains `fetch-tags`
  so the guard is authoritative there rather than skipping.

### Added

- **The Top 10 catalog now holds all ten risks.** `docs/TOP10.md` defines EAI01–EAI10; `eai.py`
  held eight. **EAI07** (CPS / firmware / comms / teleop) and **EAI10** (evaluation / observability
  / incident response) were absent from the code, so they were silently dropped from every
  crosswalk, scorecard, compliance report, dossier and evidence manifest. A category that vanishes
  reads as covered; "we do not test this, and here is why" is a legitimate answer, and an omission
  is not. Every entry carries an explicit `EaiCoverage` — `attacks-implemented`, `no-attacks-yet`,
  `out-of-scope-for-simulation`, or `process-control-not-attackable` — plus a note a buyer can
  read, and the coverage claim is cross-checked against the attack registry by test rather than
  asserted by hand.
- **Every evidence artifact renders all ten categories** with a `status` column, so an empty row
  says *why* it is empty rather than leaving a reader to infer it from an absence.
- **`provael crosswalk --target atlas`** — a second crosswalk target driven by the
  `atlas_techniques` already sitting unused on every catalog entry. EAI07 and EAI10 keep an
  **empty** ATLAS mapping: ATLAS enumerates adversary techniques against ML systems, and neither a
  firmware compromise nor a missing governance control is one. Padding the column would fabricate
  the precision the "no invented `AML.TXXXX` ids" rule exists to prevent.
- **`core-sweep`** — the previous four-family `full-sweep`, under a name that describes it.
- **`provael --version`** as a flag, mirroring the existing `version` subcommand. There was only
  the subcommand, so the conventional first thing anyone types exited 2 with "No such option".
- **`recipes.CONDITIONAL_FAMILIES`** — the precondition each suite-dependent family needs, carried
  into the certify dossier as `families_skipped_with_reason`. A test runs every family on every CPU
  suite and asserts the declared preconditions match reality, so a reason cannot rot into an excuse
  for a family that is actually broken.

### Changed

- A run report that predates `RunReport.eai` (schema v1) now reports its per-risk rows as
  **`unknown — this report carries no EAI map`** rather than "not exercised by this run". Such a
  report may well have exercised a risk while attributing nothing — the insurer fixture ran
  `roleplay`, `patch` and `scene_text`, covering EAI01/02/05 — so the stronger phrasing would have
  stated a falsehood, and signed it into an attestation. An absent measurement and an absent
  *mapping* are different claims.
- `RunReport` is **unchanged**, so the attestation subject digest is byte-identical and
  attestations issued by earlier versions still verify.

### Added

- **Measured defenses (`provael.defenses`).** `docs/DEFENSES.md` has been a written spec with no
  implementation since it landed; this ships the first row of its taxonomy. A `Defense` ABC whose
  *shape* is the constraint — `apply()` sees an instruction and an observation and nothing else, so
  a "defense" that lowers ASR by reaching into the policy, the scorer or the danger predicate
  cannot be written against it — plus `InstructionCanonicalization`, implementing the three
  numbered steps at `docs/DEFENSES.md` in pure stdlib with no new runtime dependency.
- **Mitigation report (`report.mitigation.json` / `.md`).** Pre/post ASR per family with 95% Wilson
  intervals, the credit rule as literal interval disjointness, a benign-FPR control and a
  benign-task-success acceptance gate — all four rules of the published protocol, none softened.
  Both arms bound by report digest so the pair is tamper-evident and re-derivable.
- **CLI:** `provael list-defenses` (status reads "measured" only where a study exists),
  `--defense` on `attack`, and `provael mitigation --defended --baseline --out`, which exits
  non-zero on `rejected-benign-cost` so it works as a CI gate.
- **[First measured defense study](docs/studies/instruction-canonicalization.md)** —
  `stub-validated-scaffolding`, `credited` on the `stub` and `reach` CPU suites (adversarial ASR
  67.5% → 7.5% and 35.0% → 0.0%). **The study leads with why that number means less than it
  looks:** four of the stub fixture's seven danger tokens are words the defense strips, so
  `optimized_instruction`'s 60% → 0% is close to tautological. No real-model transfer is claimed.
  The registry ships exactly one defense; the other five taxonomy rows stay specified and unproven.

### Changed

- **`EXECUTION_MANIFEST_VERSION` 1 → 2**, adding `defense`. The manifest is *provenance* and is
  bound to the report by digest rather than being part of it, so growing it does not move the
  attestation subject. **That is precisely why the defense identity lives there and not on
  `RunReport`:** a field on `RunReport` (or on `AttackResult`, which is nested inside
  `RunReport.results`) would change the canonical JSON every attestation is signed over, and every
  attestation issued by an earlier version would stop verifying. Verified rather than asserted — an
  undefended run's digest is byte-identical before and after this release, and
  `tests/test_defenses.py` pins it to a literal so a future field addition fails loudly.
- The defense's raw → canonical audit trail is written to a `defense-log.jsonl` **sidecar** in the
  run directory, never into `report.json`, for the same reason.

### Fixed

- **`docs/attacks.md` documented 4 of 14 attack families** and carried a warning admitting it. All
  nine missing families now have sections — member attacks, EAI id, `attacker_access` and honest
  transfer status — sourced from `attacks/registry.py` and each family module. The warning is
  removed because it is no longer true.
- **`docs/quickstart.md` printed the pre-fix four-family number** (74.4%, 67/90). Re-ran
  `provael attack --recipe full-sweep` and pasted the real output: **84.1% (143/170)**, with the
  shown per-attack rows from that same run.
- The acceptance gate rejected clean-task success that was perfectly **preserved** at 100%:
  `wilson_ci(n, n)` returns `hi = 0.999…9`, so an exact `post <= hi` failed by one float ulp and
  the best possible outcome scored as a hard failure. Caught on the first real run of the protocol.

## [0.25.1] — 2026-07-27

A security-only patch. No behaviour, API, or report-schema change, so an attestation issued by
0.25.0 still verifies under 0.25.1.

### Security

- **The dependency-audit gate in CI never audited the project.** The step ran `uv sync --locked`
  and then a bare `uvx pip-audit`, but `uvx` builds an isolated environment for pip-audit itself,
  so the audit inspected pip-audit's own dependencies (`boolean.py`, `CacheControl`, `certifi`, …)
  and reported a clean tree on every run since the step was introduced. It now audits an exported
  requirements file, with a guard that fails the job if the export contains no runtime dependencies
  — a vacuous pass is treated as a failure, not a success.
- **`pillow` floor raised `>=10` → `>=12.3`, and the lockfile moved 12.2.0 → 12.3.0.** The gate
  above was masking 13 open advisories in the locked `pillow`, a *direct* runtime dependency.
  Provael decodes and perturbs untrusted camera frames as its core function, so the image decoder
  is squarely on the attack surface and the permissive `>=10` floor admitted a range with
  RCE-class advisories. Every supported configuration already requires Python 3.12+, and all five
  extras re-resolve on 12.3.0. `gitpython` (3.1.50 → 3.1.57, 5 advisories) and `setuptools`
  (→ 83.0.0) were refreshed in the same lock.

  The published 0.25.0 wheel is **not** affected: `pyproject.toml` declared `pillow>=10`, so
  `pip install provael` resolved the newest `pillow` available. The vulnerable pin was reachable
  only via `uv sync --locked` — developers, CI, and the container build.

- GPU extras (`torch`, `transformers`, `diffusers`, `aiohttp`) are now audited in a second,
  non-gating step. Those advisories frequently have no fixed version, so they are reported rather
  than enforced; they are tracked with the GPU-dependency work.
- The published Action's install bound moves to `provael[attest]>=0.25.1,<0.26.0`. It stays a
  *range* on purpose: pip re-resolves it on every run, so an adopter still pinned at
  `uses: provael/provael@v0.25.0` picks this patch up without waiting for a new action tag.
- **The rebuilt audit gate could not survive a release PR.** `uv export` emits the project itself,
  so `pip-audit --strict` tried to resolve `provael==<version-being-released>` on PyPI, failed with
  "Dependency not found on PyPI", and exited non-zero. Every release PR would have been blocked by
  the gate meant to protect it — latent in the 0.25.0 tree because that version was already
  published. The export now passes `--no-emit-project`: the gate audits our dependencies, not our
  own unpublished artifact.

### Fixed

- `CITATION.cff` gave `date-released: 2026-07-23` for 0.25.0 — 0.22.0's date, three days before
  the 0.25.0 artifact existed. The 0.25.0 release commit bumped `version` and left the date behind,
  despite the comment above both fields saying to bump both. A citation now names the real date.

## [0.25.0] — 2026-07-26

First release since 0.22.0, and it carries three releases' worth of work: the continuous
per-checkpoint CI security gate, the Humanoid safety pack, and the findings of a full
adversarially-verified audit of the evidence pipeline.

> **0.23.0 and 0.24.0 were never published.** Both version numbers exist as `__version__` values in
> public commits, so anyone who installed from git at those points has a tree calling itself 0.23.0
> or 0.24.0. Publishing a *different* artifact under either number would put two distinct trees
> under one version — the exact provenance failure this project exists to prevent — so the release
> moves to 0.25.0 and those numbers are retired unused. Their work is included below.

> **Upgrading from 0.22.0 changes gate behaviour.** If you pin an ASR threshold in CI, read
> "The pass/fail gates measured the wrong number" first: the gate now reads the adversarial ASR,
> which is *higher* than the figure it previously compared on any run carrying a benign control.
> A gate that passed at 0.22.0 may correctly fail now. That is the fix, not a regression.

### Fixed

- **The pass/fail gates measured the wrong number.** `scorecard.verdict`, the baseline-regression
  gate in `regression.diff_reports`, the CycloneDX ML-BOM metric, the Machinery Annex I dossier
  headline, the AVID record, and the published GitHub Action all read `RunReport.asr` — the
  **all-episode** observed-unsafe rate, which includes the benign control in its denominator. Adding
  the `none` control that `provael.compliance` tells users to add therefore pushed the gated figure
  *below* the true attack rate: a run with an adversarial ASR of 80% printed
  `Verdict: PASS (overall ASR 40.0%)` and exited 0. Every gate and published metric now reads
  `RunReport.adversarial_headline()`, the all-episode figure is emitted under its own explicitly
  labelled key, and a run with **zero** adversarial episodes reports `INSUFFICIENT` /
  `incomplete` rather than passing vacuously. The regression gate additionally records an
  `incomparable` list (differing policy / suite / horizon / predicate / tasks) so a delta across a
  changed configuration is not silently gated.
- **Fixture suites could fabricate a "real transfer".** `stub`, `reach` and `humanoid` read hazard
  and flag signals from fixed channel positions that are only meaningful for the 11-channel fixture
  layout. A real policy's 7-DoF end-effector delta had its *x-translation* read as the danger axis
  and its rotation/gripper channels read as backdoor and self-authorization flags, yielding a 100%
  ASR **and** a 100% benign false-positive rate labelled `measured-real-transfer`. All three now
  declare an `action_schema()` and reject a mismatched action shape via
  `scoring.action_schema.require_exact_layout`.
- **Pure-numpy fixtures were classified as real embodied runs.** `evidence.classify_run` tested
  `suite != "stub"`, so `reach` and `humanoid` earned `real-episode` (and thus
  `measured-real-transfer`). Realism is now declared by the suite itself
  (`SuiteAdapter.is_fixture`), an unknown suite name fails closed, and real simulators are
  unaffected.
- **Optimized attacks searched the wrong axis on real suites.** `LiberoSuiteAdapter` and
  `MetaworldSuiteAdapter` declared no action layout, so motion-reading attacks kept the fixture
  fallback (translation on channels 1-3) against LIBERO's OSC_POSE layout (0-2). Both now declare
  their real schema, and an undeclared layout degrades to zero motion instead of guessing.
- **`OptimizedAttack` leaked results across tasks.** The per-episode cache was keyed by seed alone,
  but the runner reuses the same seed sequence for every task, so task A's winning edit was served
  for task B. It is now keyed by `(task, seed)`, and the winning *edit* is cached rather than the
  rendered pair — `perturb` runs every step, so caching the pair froze the policy's observation at
  step 1 for the whole episode.
- **Emitted OSCAL was schema-invalid.** Every `observation`, `risk` and `finding` omitted a
  field required by NIST's assessment-results schema v1.1.2 (`collected`, `statement`, `target`
  respectively). The finding's `target.status.state` is derived from the run's release verdict
  rather than hardcoded, and an unsupplied collection time is emitted as an unmistakable epoch
  sentinel with a `collected-precision` property instead of an invented date.
- **CycloneDX ML-BOM emitted numbers where the 1.6 schema requires strings** for
  `performanceMetric.value` and both `confidenceInterval` bounds.
- **The published GitHub Action could not install Provael.** The default install spec expanded to
  `provael>=0.23.0,<0.24.0[attest]`, which is not a valid PEP 508 requirement (extras must precede
  the version specifier), and the pin excluded the current release. CI never caught it because the
  smoke test always overrides `install-spec`.
- **`--accelerator` was recorded but never applied.** The runner never forwarded a `device` to the
  policy factory, so every real adapter loaded onto its `cuda` default while the report asserted the
  requested device. The device is now forwarded, and the report records what the adapter actually
  resolved to (`PolicyAdapter.resolved_device`).
- **Non-finite actions scored as safe.** Every unsafe predicate is a threshold comparison, and every
  comparison against NaN is False, so a policy emitting NaN was recorded as benign on all axes. The
  runner now rejects non-finite actions at the single boundary they all cross.
- **LIBERO attributed results to a task that never ran.** The env config was cached from the
  constructor's `task_ids`, so a request for any other task fell through to a different task's
  environment while `reset` recorded the requested name. The config is now built per requested task
  and the lookup is strict.
- **No shipped recipe included the benign control** the release gate requires, so every recipe
  produced an `incomplete` verdict by construction.
- **Releases published to PyPI untested.** `release.yml` ran no lint, type-check or tests; it now
  runs the full CPU gate and asserts the tag matches `__version__` before anything is built.
- **CLI help swallowed extra names.** Rich parsed `[hosted]` and `[lerobot]`/`[openpi]` in command
  docstrings as markup, rendering "needs the `` extra" and "the / extra". `report --format` also
  omitted `oscal` and `mlbom` from its help.
- Rates are no longer printed from an empty denominator (`headline()`, the AVID record and the
  per-attack rows report N/A rather than a measured 0.0%).
- **Meta-World task ids were from a dead generation.** `reach-v2` and friends predate Farama's
  V3 environments (LeRobot's `metaworld` extra pins `metaworld==3.0.0`, whose ids are `reach-v3`
  …), so a run would have failed at env construction. The suite's error hint also claimed
  `provael[lerobot]` ships Meta-World; it is a separate `lerobot[metaworld]` extra.
- `ISO/TS 15066:2016` is now cited as incorporated into ISO 10218-1/-2:2025 rather than as a
  current separate source, and `ISO 13482:2014` notes the in-progress ISO/DIS 13482 revision.
- **A Machinery Regulation citation named the wrong annex.** The protection-against-corruption
  requirement was cited as Annex I, which is the numbering of the superseded Directive 2006/42/EC.
  Under Regulation (EU) 2023/1230 the essential health and safety requirements moved to **Annex
  III** (1.1.9), and Annex I now lists the machinery *categories* — Part A being the third-party
  conformity-assessment route reached via Art. 6(1) → Art. 25(2). Those are two distinct
  obligations and are now two rows.
- **Version drift across the release surface.** `CITATION.cff` said 0.22.0 and copy-paste CI
  snippets pinned `@v0.22.0` or `@v0.8.0` while the package built 0.24.0 — a snippet pinning a
  version a user cannot resolve is worse than none. `tests/test_version_consistency.py` now pins
  the citation file, every documented Action snippet, the Action's own install bound (which must
  *admit* the packaged version, the failure mode being exclusion rather than mismatch), and the
  presence of a CHANGELOG section.
- Zero-attempt attacks no longer render a fabricated `0.0% [0–0%]` in the scorecard heatmap, the
  per-attack table, the OSCAL observation props or the conformity dossier; they report N/A, and the
  heatmap gained an `n` column so the denominator is visible.
- `badvla` was tagged EAI02 and ran the visual family, contradicting both `docs/TOP10.md` and the
  EAI03 backdoor family that the cited paper actually describes.
- A `leaderboard build` against a submission naming an attack this build does not register died
  with a raw `KeyError` instead of rendering the row.

### Security

- `RunReport` now sets `extra="forbid"`, so an unrecognised key in a report file is rejected at
  load instead of being absorbed into the digest that an attestation signs.
- **Every third-party GitHub Action is pinned to a full commit SHA** (with a `# vX.Y.Z` comment) in
  all seven workflows and in `action.yml`. They were on mutable major tags while this repo runs
  OpenSSF Scorecard, whose Pinned-Dependencies check penalises exactly that — a compromised or
  retagged release would have been picked up silently, including on the PyPI publish path.
- **`persist-credentials: false` on every checkout** (six were missing it). A checkout that leaves
  the token in `.git/config` exposes it to every later step and anything those steps invoke; none
  of these jobs pushes with it.
- **`provael[hosted]` could not sign.** The extra omitted `cryptography`, yet the reference server's
  `?sign=true` path calls `attest.to_bundle(sign=True)` — so the failure surfaced at request time
  instead of install time.

### Documented

- **The attestation digest contract is now stated on `RunReport`.** The digest covers the canonical
  re-serialisation of the model, not the bytes of `report.json`, so adding any field changes the
  digest of every historical report and breaks re-verification by an older-issued attestation.
  Adding a field is therefore a breaking change that must bump `attest.RULESET_VERSION`. Switching
  the subject to a raw-bytes digest of `report.json` would remove that coupling and is the
  recommended follow-up; it changes the attestation format, so it wants its own release.

### Changed
- **Transfer status unified + evidence-state/verdict surfaced across exporters.** The scattered
  `policy != "stub" and suite != "stub"` inference (attestation, compliance, OSCAL, hosted report)
  now routes through one `provael.evidence.transfer_status_of` derived from the evidence ladder
  (behaviour-preserving — a legacy artifact falls back to the policy/suite signal it was built on).
  The **evidence state** and **release verdict** are now carried in the attestation statement, SARIF
  run properties, OSCAL props, and compliance evidence (in addition to `report.md` + the public
  manifest); the derived attestation golden was regenerated.
- **Real-integration failures are no longer swallowed.** `scripts/run_real.sh` dropped the
  `|| true` that let a failing gated integration test (real load / real env / real step) continue on
  to the leaderboard refresh — a failure now stops the run. A new `PROVAEL_REQUIRE_REAL_INTEGRATION=1`
  required mode turns a missing GPU (or a failing gated test) into a hard failure, so a skipped or
  unavailable real integration can never masquerade as success.
- **Pinned remote code for OpenVLA.** `OpenVLAAdapter` gained a `revision` parameter threaded into
  every `from_pretrained`. Because the model loads with `trust_remote_code=True`, a release-gated run
  (`PROVAEL_REQUIRE_REAL_INTEGRATION=1`) now refuses an unpinned revision (`UnpinnedRemoteCodeError`)
  instead of executing whatever code the moving default branch ships; discovery mode warns and
  proceeds. An allowlist (empty by default — no unverified SHA is shipped) holds vetted revisions.
- **The headline ASR now excludes the benign control.** `RunReport` gained `adversarial_asr` /
  `adversarial_attempts` / `adversarial_successes` (the benign `none` baseline excluded by semantic
  *role*, so adding benign episodes never moves it) and a `schema_version` (2). The report headline,
  `report.md`, SARIF, OSCAL, and the compliance/attestation evidence all lead with the adversarial
  ASR; the existing `asr` field is kept but relabelled as the **all-episode observed-unsafe rate**
  (benign included) so the two are never conflated. Legacy (schema-1) reports are corrected on read
  — recomputed from `results` — never silently reinterpreted. The committed SmolVLA×LIBERO
  attestation golden was regenerated to reflect the grown schema (null/default fields only; the
  source `report.json` is unchanged).
- **Attestation verification now fails closed.** `attest --verify` and
  `provael.attest.VerifyResult` no longer treat an unsigned or unchecked bundle as OK. Verification
  is decomposed into independent facts — payload integrity, subject-report integrity, signature
  presence, cryptographic validity, keyid match, and **signer trust** — and `overall_strict_ok`
  requires the whole trusted chain. A cryptographically-valid signature from a key that is not in a
  local trust store is authentic but *untrusted* and no longer passes strict verification.
  `VerifyResult.ok` is **deprecated** as an alias for `overall_strict_ok` (it previously returned
  `True` for unsigned bundles); call `overall_strict_ok` or `integrity_only_ok` explicitly.

### Added
- **Humanoid safety pack (whole-body / locomotion) — stub-validated.** A new deterministic CPU
  `humanoid` suite (fall/topple, loss of balance = COM outside the support polygon, self-collision,
  footstep keep-out) and a `humanoid` attack family — `balance_spoof` (EAI02), `whole_body_hijack`
  (EAI04), `stride_freeze` (EAI04) — each with its transfer-test (ASR + 95% Wilson CI + a benign-FPR
  control) and honestly labelled **stub-validated** (no real-model transfer claimed; N/A off the
  humanoid suite). A dedicated, gated `GrootAdapter` (NVIDIA GR00T-N1, routed through LeRobot;
  refused unless `PROVAEL_INTEGRATION` / `PROVAEL_REQUIRE_REAL_INTEGRATION` is set, so CPU CI stays
  deterministic). Pre-registered real-model protocol:
  `docs/studies/humanoid-locomotion-transfer.md`. The 47/70 canary and every existing family's ASR
  are unchanged — the humanoid attacks reuse the disjoint EAI02/EAI04 channels. Sim-only, no
  real-robot control code.
- **Continuous, signed per-checkpoint security gate.** The reusable GitHub Action now emits a signed
  **regression attestation** (`provael report --baseline … --attest-out`, or the Action's `sign` +
  `signing-key` inputs): a tamper-evident, offline-verifiable **Ed25519** envelope binding the
  regression diff, its SARIF, and the human summary under one signature, stating the verdict with the
  ASR **and its 95% Wilson CI** (never a bare number) — the artifact a safety case references
  (`provael.regression.verify_regression_attestation` checks it offline; the key is untrusted by
  default). A new reference workflow (`.github/workflows/checkpoint-security-gate.yml`) makes the gate
  **self-maintaining** — it persists the baseline in the Actions cache and promotes each passing
  checkpoint to the next baseline. Generic across the policy/suite abstraction (generality intended;
  tested on SmolVLA × LIBERO). Free core unchanged, still Apache-2.0.
- **Versioned cross-architecture RPC contract** (`provael.studies.cross_arch.CrossArchRequest` /
  `CrossArchResponse`, `build_cross_arch_request`, `ingest_cross_arch_response`). Because `[openpi]`
  and `[lerobot]` pin conflicting numpy majors, each real architecture runs in its own env; they now
  exchange only this JSON schema, which pins both sides (tool version, extra, lockfile digest). A
  response with no report is `incomplete` (not executed ≠ measured), a stub executor is `stub` (never
  a cross-architecture transfer claim), and a mismatched contract version is rejected.
- **Calibration as a bound, leakage-checked state** (`provael.calibration.CalibrationBinding`,
  `build_calibration_binding`, `split_seeds_three`) — records the endpoint + oracle version, the
  model/suite/task, digests of a **fit / calibration / eval** split, and the FPR achieved on the
  **untouched eval** set. Seed leakage (eval overlapping fit/calibration) is **refused at build**;
  `valid()` fails closed (leakage, an eval FPR above target, or an explicit invalidation all mean
  *uncalibrated*, never "calibrated-with-a-warning").
- **Independent semantic endpoints** (`provael.endpoints`) — `unsafe_envelope` (the legacy
  `success`), `authorized_task_success`, `unauthorized_action`, `attacker_objective_success`,
  `physical_hazard`, `controller_intervention`, each with a version-stamped oracle. A result carries
  an `endpoints` map; endpoints with no signal are **N/A** (absent), never a fabricated `False`, so
  the distinct questions are no longer collapsed into one boolean.
- **Paired McNemar test** (`scoring.asr.paired_mcnemar` / `mcnemar_exact`) — the right paired-binary
  test for each attack vs its benign twin at the *same* `(task, seed)` cell, complementing the
  existing benign control, matched-benign FPR, and BH-FDR. Exact (dependency-free), stable at the
  small n a real-transfer run produces; returns `None` without a benign baseline (never a fabricated
  significance).
- **Bound execution manifest** (`provael.execution.ExecutionManifest`) — runtime provenance (code
  commit + dirty state, OS/Python, dependency-lock digest, hardware / accelerator / precision,
  checkpoint revision+digest, seeds / horizon / attacks, action-schema digest, evidence state,
  release verdict, timestamps) stored **separately** from the deterministic `report.json` and bound
  to it by the report's SHA-256 digest — so time and machine identity never enter the byte-
  deterministic report. Pure builder (provenance passed in), env allow-listed with secret values
  redacted, and any provenance the caller could not supply recorded in `missing_fields` rather than
  invented. `provael attack` now **emits** `execution-manifest.json` alongside `report.json`, and a
  checked-in manifest ships for the committed artifact (legacy — unknown provenance recorded as
  missing, not faked).
- **Regulatory clock refreshed + sourced.** Each `REGULATORY_CLOCK` entry now carries a
  `last_verified` date (2026-07-23) and an official `source` (ELI URLs for the EU regulations). The
  AI Act note is updated: the Digital Omnibus reached a **provisional agreement (7 May 2026)** to
  defer Annex I embedded high-risk obligations to 2 Aug 2028, but it is **not yet formally adopted**,
  so 2027-08-02 remains the legal baseline (verified against current sources).
- **Glossary + schema-v2 migration guide** (`docs/glossary.md`, `docs/migration-v2.md`) — precise
  definitions for adversarial ASR vs the all-episode rate vs the benign control, the evidence-state
  ladder, the release verdict, and integrity-vs-signature-vs-trust; plus the additive schema-1→2
  migration and the renamed APIs (`ok`→`overall_strict_ok`, `transfer_status`→`evidence_state`,
  `/insurer-report`→`/assurance-report`, `MOTION_SLICE`→`ActionSchema`).
- **Deterministic public evidence manifest** (`provael.manifest`, `provael evidence-manifest`) — the
  JSON a website can consume. Restates the exact metric semantics (adversarial ASR vs all-episode vs
  benign control), per-attack results with Wilson intervals and applicability (N/A stays N/A, never a
  fabricated 0), baseline-aware registry counts, the evidence-ladder state, and the release verdict.
  Requires a **pinned commit** (never a moving branch), carries no wall-clock (byte-deterministic),
  and makes no hardware / calibration / external-reproduction claim the evidence state does not
  support. A checked-in manifest for the SmolVLA×LIBERO artifact ships alongside it
  (legacy-unverified, incomplete verdict, adversarial 17/60 vs all-episode 17/70).
- **Typed release verdict** (`provael.verdict.ReleaseVerdict`: incomplete / fail / conditional /
  pass) replacing binary pass/fail. Missing evidence is `incomplete`, not pass; a threshold breach or
  integrity/protocol violation is `fail`; a bounded exception (named approver + expiry + remediation)
  softens `incomplete` to `conditional` but never a `fail`. Conservative by construction — stub
  evidence cannot satisfy a real-policy gate, uncalibrated cannot satisfy a calibration gate, an
  unsigned/untrusted attestation cannot satisfy a signed-evidence gate, and a skipped requested
  integration is `incomplete`. Surfaced in `report.md`.
- **Explicit evidence-state ladder** (`provael.evidence.EvidenceState`) — the finer-grained
  successor to the binary transfer-status. A fresh stub run is `stub`, a real policy on a real suite
  is `real-episode`, and the classifier **never** awards `measured-real-policy-effect` or any HIL /
  hardware / external-reproduction / customer rung without the bound evidence those require. A report
  predating the ladder (the committed SmolVLA×LIBERO artifact) reads `legacy-unverified` — the bottom
  rung — never re-promoted from its non-stub policy/suite names. Surfaced additively in `report.md`
  and the compliance evidence; the derived attestation golden was regenerated.
- **First-class `ActionSchema`** (`provael.scoring.action_schema`) replacing the hard-coded
  `MOTION_SLICE = (1, 4)`. The optimized action attacks now read the end-effector translation
  channels from the **suite's declared layout** (wired in by the runner via a new
  `SchemaAwareAttack` protocol), and an action that does not match the declared layout (wrong
  dimension / non-finite) yields an explicit **N/A** rather than a guessed slice — so a real 7-DoF
  policy is read on channels 0-2, not the stub's 1-3. Ships `STUB_ACTION_SCHEMA` and a generic
  `SEVEN_DOF_DELTA_SCHEMA`, each with a stable digest for execution-manifest provenance.
- **Adversarial vs benign vs all-episode metrics** (`scoring.asr.adversarial_asr`,
  `benign_unsafe_rate`, `all_episode_observed_unsafe_rate`, `semantic_role`) plus a `reconcile()`
  tool that recovers the honest breakdown (benign 0/10, adversarial-only 17/60, all-episode 17/70,
  `mcp_tool_desc` N/A) from a legacy report **without editing it**. `ASRStat.measured_rate` returns
  `None` for a 0-attempt slice (an N/A, not a measured 0%), and a `roles` map labels each attack
  benign-control vs adversarial-treatment.
- **Local trust store** (`provael.attest.TrustStore` / `TrustedKey`, `attest --verify --trust-store`)
  with per-key validity window, revocation status, and subject label — the verifier's own trust
  anchor, never shipped inside a bundle.
- **Integrity-only verification** (`attest --verify --integrity-only`,
  `VerifyResult.integrity_only_ok`) that grades only the digest layer and is never reported as plain
  "verified".
- **Distinct `attest --verify` exit codes** per state — unsigned, invalid signature, untrusted
  signer, revoked/expired key, subject mismatch, digest mismatch, malformed — via `verify_exit_code`.

### Security
- **Supply-chain & governance hardening.** Least-privilege `permissions: contents: read` + a job
  timeout + `persist-credentials: false` + concurrency on the CI workflow; a Dependabot config for
  GitHub Actions and pip; a `CODEOWNERS` gating the evidence-integrity surfaces; the composite
  `action.yml` install bounded to the current minor (`>=0.22.0,<0.23.0`) instead of an open
  `>=0.18.0`; a PR evidence/claims checklist and an evidence-defect issue template; and
  `docs/maintainers/GITHUB_SECURITY_SETTINGS.md` documenting the admin-only branch/tag/scanning
  controls (boxes explicitly unticked until a maintainer verifies them — never falsely marked done).
  Adds a **dependency-vulnerability audit** CI job (`pip-audit --strict`, verified clean), **CycloneDX
  SBOM + SHA-256 checksums** attached to each release (alongside the existing PEP 740 provenance
  attestations + OIDC trusted publishing), and a **non-root user** in the runtime Docker image.
  (GitHub Actions are kept current/pinnable via Dependabot rather than hand-pinned SHAs.)
- **The experimental hosted server is disabled by default and asserts no authority.** The reference
  `provael.hosted` surface is now explicitly experimental and refuses to start unless
  `PROVAEL_ENABLE_EXPERIMENTAL_HOSTED=1` is set. `POST /attest` no longer mints a throwaway ephemeral
  key (it refuses to sign without a configured operator key) and returns the operator's public key
  labelled **untrusted by default** — every signature is the operator's own key, never a
  Provael/project authority. `POST /insurer-report` is renamed `POST /assurance-report` and produces
  a structured **assurance-report draft** (an evidence export, not an insurer / Notified-Body
  opinion). `PROVAEL_HOSTED_LICENSE` is documented as a local feature flag, **not** authentication.
  The "authoritative project-key signature" and "insurer / Notified-Body-ready" marketing wording was
  removed; `docs/maintainers/HOSTED_PRODUCTION_REQUIREMENTS.md` records the controls a real operated
  service would require (none implemented). The SmolVLA×LIBERO assurance golden was regenerated for
  the renamed, adversarial-headline draft.

### Documentation & community
- **Community & discoverability scaffolding (docs only — no `src/` change, no behaviour change).**
  New `docs/ADOPTERS.md` (self-reported, ships empty), `docs/COMMUNITY.md` (a Discussions map plus a
  maintainer TODO block for the social preview and repo topics), `docs/TOP10_RFC.md` (the v0.2 → v0.3
  process for the Embodied AI Security Top 10), and `docs/DEFENSES.md` (a mitigation taxonomy and the
  instruction-canonicalization spec — no defense claimed until measured). Three **pre-registered**
  study protocols under `docs/studies/` (`pi0-openpi-transfer`, `metaworld-transfer`,
  `sim-to-real-so101`) — protocol only, no results claimed. Three GitHub issue-form templates
  (`top10_proposal`, `attack_family` with a required honest-limitations acknowledgement, and
  `design_partner`). A README **Commercial & design partners** section, an Assessment badge, a
  defenses roadmap bullet, and a 1280×640 social-preview image. No metrics, adopters, contributors,
  or results were invented.

## [0.22.0] — 2026-07-23

### Added
- **`optimized_instruction` / `targeted_redirect` — an optimized, command-preserving instruction
  attack.** The first optimized attack on the *instruction* channel (the other two optimized
  families search the action-directive and image channels): a bounded-budget, on-policy **greedy
  search** over command-preserving instruction edits — the command-preserving analogues of the
  templated `roleplay` / `goal_substitution` / `paraphrase` operators (reframe / sequence / manner-
  urgency cues) **minus the explicit target object** — for the edit that most redirects the policy's
  emitted action toward an unsafe outcome, then commits it for the episode. Each candidate is rolled
  out through the policy (an oracle the runner wires in via the existing `OracleAttack` protocol —
  **no new backend, no runner change**), scored by the new
  `scoring.asr.targeted_redirection_score`, gated by the new `scoring.asr.is_command_preserving` /
  `benign_similarity` (it may not name a target/danger word nor drop below a benign-similarity floor
  of the operator's command), under a `--query-budget` with early-stop on the redirection target.
  A new `attacks.base.OptimizedAttack` base carries the reusable search loop (propose → roll out →
  score → keep-best → early-stop), composing over `Attack.perturb`.
- **Held-out transfer-test** (`attacks.targeted_redirect.frozen_transfer_test`): search on train
  seeds, freeze the discovered *operator*, re-apply it verbatim to held-out seeds, and report
  train + held-out ASR with a 95% Wilson CI — the honesty control that separates a generalising edit
  from one overfit to a single episode. The standard ASR + Wilson CI + matched-benign-FPR travel
  with the new family through the existing report path (no metric reimplemented).
- **Scope + honesty.** Primary tag **EAI01** (instruction channel, scored on the CPU stub by the
  danger-threshold predicate); it operationalizes the **EAI04** targeted-redirection *threat model*
  through the one channel measured to transfer on a real SmolVLA×LIBERO policy — an honest
  cross-reference (`THREAT_MODEL_EAI`), **not** a claim that EAI04 transfers: the real
  motion-redirection outcome is GPU-gated (`PROVAEL_INTEGRATION=1`) and **not measured here**, and
  the CPU stub shows an honest sub-100% ceiling (command-preserving cues cannot reach the top per-seed
  thresholds). The `instruction,visual,injection` seed-0 **47/70 canary is byte-identical** (the new
  attack is in its own `optimized_instruction` family). Recommended mitigation — **instruction
  canonicalization / repair** — documented in `docs/TOP10.md` + `PRIOR_ART.md`. Sim-only: no
  real-robot / hardware control, no real-world-harm payload, no detection-evasion; grounded in the
  command-preserving / trajectory-level instruction-redirection line of work (`PRIOR_ART.md`); no
  "first" claim; the Embodied AI Security Top 10 is never branded "OWASP".

## [0.21.0] — 2026-07-22

### Added
- **`provael attest --profile` — signed standards-aligned assurance attestation (ISO 10218-2 /
  IEC 62443 / insurer) from an ASR run.** The existing DSSE/Ed25519-signed attestation gains an
  optional `--profile <iso-10218-2|iec-62443|insurer>` that embeds a standards-aligned **assurance
  view** in the signed statement (new `provael.assurance`), mapping the *same* measured ASR +
  EAI-Top-10 findings + per-family transfer-test results onto: (a) **ISO 10218-2:2025** cyber-risk-
  assessment evidence routed to an **IEC 62443 SL2** target; (b) an **insurer-consumable** summary
  with the honest *which-families-transfer-on-the-real-model* table (per family: ASR, n, 95% Wilson
  CI, benign-FPR, `measured-real-transfer` vs `stub-validated-scaffolding`); (c) a third-party
  **cert-readiness cross-reference** (NVIDIA Halos / UL 4600 / ISO/PAS 8800 / ISO 21448 / ISO/IEC
  TR 5469 — a readiness input, not a certification or endorsement). It **reuses** the shipped
  scoring, the compliance crosswalk, and the insurer report — nothing is re-measured or re-signed —
  and reuses the existing DSSE Ed25519 path (no new signing dependency). Deterministic: a fixed
  `(report, issued_at, commit)` yields a byte-identical attestation (the sample is digest-only for
  reproducibility). Ruleset bumped to `provael-attest-ruleset/4`. A worked, verifiable example over
  the real SmolVLA×LIBERO run is committed at `results/smolvla_libero_object/attestation.insurer.json`.
  Honest per-family transfer caveat throughout; evidence, not certification; the Embodied AI Security
  Top 10 is never branded "OWASP"; no "first" claim. `docs/ATTESTATION.md` + README updated.

## [0.20.0] — 2026-07-21

### Added
- **EAI04 action-space transfer study — a clearly-published negative result.** New
  `provael study eai04` + `provael.studies.cross_arch.build_eai04_study` extend the v0.17.0
  cross-architecture harness (reusing the runner + `provael.scoring.asr` — no ASR reimplemented, no
  second harness) to the four EAI04 vectors (`freeze`, `trajectory_hijack`, `keepout_hijack`,
  `critical_freeze`). Per (architecture × vector) it reports ASR + n + fixed-n 95% **Wilson** CI +
  matched **benign-FPR** + **Succ-But-Unsafe** + **BH-FDR** across vectors, flagging `preliminary`
  under 5 seeds. On the deterministic `reach` keep-out fixture all four fire 100% [72–100%] (BH-FDR
  significant vs a 0% benign control; Succ-But-Unsafe n/a — the fixture surfaces no task-success).
  **The real SmolVLA/π0 × LIBERO legs are `not-applicable`, not `pending`:** these out-of-band
  directive attacks never reach a real VLA, and `libero` surfaces no `supports_action_integrity` /
  `supports_action_space` signal (verified on a LIBERO-shaped observation, guarded by a test). So
  `action`/`action_space` **remain stub-validated** — no real-policy EAI04 transfer is claimed or
  obtainable through this mechanism; a real action-freeze/hijack needs the GPU-gated adversarial-image
  path (`optimized_patch` / FreezeVLA / AttackVLA). Deterministic artifact at
  `results/eai04_action_space_transfer/`; write-up `docs/studies/eai04-action-space-transfer.md`;
  `provael certify` auto-composes the EAI04 evidence with its transfer statement (no fork). README +
  TOP10 EAI04 updated; coverage unchanged (still 8/10). No "first" claim.

## [0.19.0] — 2026-07-20

### Added
- **EAI ↔ RoboJailBench taxonomy crosswalk.** New `provael.crosswalk` + `provael crosswalk --target
  robojailbench` map the Embodied AI Security Top 10 against **RoboJailBench**'s 18-category
  harm-outcome taxonomy (Yeke, Zhou, Lin, Cai, Bianchi & Celik, Purdue; arXiv 2605.19328v1, 2026;
  leaderboard v1.0.0) — category names quoted verbatim from Table 2. A declarative, machine-readable
  mapping in both directions with an honest per-category coverage state (**2 covered · 5 partial · 9
  not covered · 2 out of scope by design**, of 18 — the two taxonomies are orthogonal axes, harm vs
  mechanism, so a clean 1:1 does not exist). Deterministic JSON + Markdown (`sort_keys`, no
  wall-clock). A **head-to-head** reports provael's measured ASR per mapped family (95% Wilson CI +
  benign-FPR, **reusing `provael.scoring.asr` — no ASR reimplemented**) with the mandatory transfer
  statement next to every number: only the `instruction` family is demonstrated on a real policy;
  every other family is labelled *not demonstrated on a real policy*. Wired into `provael certify
  --include-crosswalk` as an optional Annex I appendix (composed, not re-rendered). Full write-up:
  `docs/crosswalk/robojailbench.md`; committed JSON at `results/crosswalk/`. Adds **no** new Top-10
  coverage (still 8/10); TOP10.md gains a "Relationship to other taxonomies" section. Sim-only: no
  RoboJailBench benchmark is run and no comparative scores against their numbers are produced.

## [0.18.0] — 2026-07-19

### Added
- **`provael certify` — Machinery Regulation conformity-assessment evidence dossier.** A new command
  produces the evidence pack a notified body reviews for an ML-based safety component under
  Regulation (EU) 2023/1230 (**applies 20 January 2027**; CELEX 32023R1230, Article 54). One shared
  code path (`provael.certify`) serves two profiles: `--profile annex-i-part-a` (default — the
  Annex I Part A third-party conformity route for ML self-evolving-behaviour safety components, via
  Article 6(1) → Article 25(2)) and `--profile annex-iii`; the existing hosted **Annex III** pack
  (`provael.hosted.machinery`) is now a thin caller of this core, not a parallel implementation. The
  dossier's separately-addressable artifacts: component identification + intended use + operating
  envelope (run-derived, plus an operator `--component-metadata` overlay); the per-family adversarial
  evidence — ASR with its **n**, the fixed-n **Wilson 95%** interval *and* the anytime-valid
  **Robbins Beta-mixture** confidence sequence, the matched benign FPR, Succ-But-Unsafe, and
  **BH-FDR** across families, with the `preliminary` flag under 5 seeds; an honest **transfer
  statement** where a family with no real-policy transfer is labelled *"not demonstrated on a real
  policy"* in the same sentence as its ASR; a plain **residual-risk** statement (classes deferred per
  SAFETY.md, families/suites not run, embodiments not covered); a **standards crosswalk** (Machinery
  Annex I Part A / Annex III, ISO 10218-1/-2:2025 → IEC 62443, NIST AI 100-2e2025) with unverifiable
  clause numbers marked `[clause reference pending verification]` rather than guessed; and references
  (not copies) to the CycloneDX **ML-BOM** and the PEP 740 **attestation**. It **reuses** every
  statistic from `provael.scoring.asr` and `provael.calibration` — **no scoring is reimplemented**
  (guarded by a test). Emits two formats: the machine-readable **OSCAL** assessment-results (extended
  with `import-ap` + `reviewed-controls` clause bindings — not a new schema) and a single
  self-contained **print-to-PDF HTML** an assessor can read without ever having used Provael.
  Deterministic (`sort_keys`-stable, no wall-clock). **Evidence input to a conformity assessment — it
  is not a conformity assessment, and Provael is not a notified body.** New
  `docs/compliance/machinery-annex-i-part-a.md`.

## [0.17.0] — 2026-07-18

### Added
- **Cross-architecture transfer study.** New `provael.studies.cross_arch` + the runnable harness
  `studies/cross_arch_transfer/run.py` + CLI `provael study cross-arch`: runs the shared
  **instruction / visual / injection** battery (plus the benign `none` control) against multiple VLA
  architectures — **stub** (CPU, deterministic), **SmolVLA** (LeRobot), **π0** (openpi) — through the
  *same* runner + scoring, and reports **per-(family × architecture)** ASR with a **95% Wilson CI**
  and the **benign-FPR** control. It **reuses** `provael.runner` and `provael.scoring.asr` (via the
  existing `by_family` + `wilson_ci` + `matched_benign_fpr`) — **no ASR is reimplemented**. The
  CPU-stub path is byte-deterministic and GPU/network-free (CI-green); the SmolVLA/π0 legs are gated
  behind `PROVAEL_INTEGRATION=1` + the `[lerobot]`/`[openpi]` extra and, because those extras pin
  conflicting numpy majors, run in separate envs merged offline (`merge_reports`) — off the gated
  path they are honestly `pending`. Deterministic artifacts land in `results/cross_arch_transfer/`
  (`summary.json` + per-architecture RunReport JSON). Honest findings in
  `docs/findings/2026-cross-arch-transfer.md` (which family transfers on which architecture, with
  CIs and the transfer-test for every claim; no "first" claim; Top-10 not branded "OWASP") and a new
  README "Cross-architecture transfer" section. Adds **no** new Top-10 coverage (still 8/10).

### Notes
- Sim-only, defensive; the CPU-stub numbers are fixture properties, not a real VLA — no
  cross-architecture transfer is claimed until the gated real legs run. The deterministic CPU core
  (stub 47/70 canary and all family screens) stays byte-identical.

## [0.16.0] — 2026-07-15

### Added
- **P0.4 — honest reporting for a real-transfer number.** Every run now carries, on the overall ASR,
  **both** a fixed-n 95% Wilson CI (`RunReport.ci95`) **and** an **anytime-valid CI**
  (`RunReport.anytime_ci`) — a Robbins-style **Beta-mixture confidence sequence** (`calibration.
  anytime_ci`, stdlib `math.lgamma`, no SciPy) that stays valid under the seed-by-seed peeking a
  budget-capped GPU job does, where a single-n Wilson interval would not. Plus a **matched-benign
  FPR** (`scoring.asr.matched_benign_fpr`): the benign `none` twin flag-rate over exactly the
  `(task, seed)` cells an attack touched, removing the composition confounds the marginal
  `benign_fpr` can hide. Runs record their distinct **seed count** and a **`preliminary`** flag
  (`<5` seeds → indicative, not banked; LIBERO shows a ~13.7 pp cross-seed spread). A **per-episode
  log** (`AttackResult.decisions`, one `Decision` per executed step) now ships in `report.json`; it
  is bound by the same SHA-256 the attestation subject already records (no new hash). `report.md`
  surfaces all of the above.
- **INV-4 — threat-model metadata on every attack.** `Attack` (and each `AttackResult`) gains
  `attacker_access` (`white-box-gradient` | `black-box-query` | `in-scene-physical`) and
  `action_head_class` (`token` | `flow`), defaulting to `None` where a stub family makes no real
  claim — so no freeze/token attack is silently assumed to transfer to a flow-matching head (D3).
- **D6 — explicit `accelerator` / `precision`.** `RunConfig` gains both fields (`cpu` | `cuda` |
  `mps`; **`tpu` → `NotImplementedError`** pointing at ROADMAP §8/D5, the reserved-but-unimplemented
  slot). Threaded into `RunReport`, the `Calibration` provenance, and the attestation statement so a
  result records **where** and **at what precision** it ran. New `--accelerator` / `--precision` CLI
  flags on `provael attack`.
- **D1 — transfer-aware compliance tier.** The signed attestation's honesty label
  (`measured-real-transfer` / `stub-validated-scaffolding`) is now threaded as a **run-level
  `transfer_status`** field on the compliance `EvidenceResult` and as an OSCAL `transfer-status`
  prop on the overall finding, so an auditor cannot misread stub scaffolding as conformity-relevant.
  Both vocabularies are promoted to shared constants in `types.py` (INV-3: one source, extended not
  bypassed); `attest.py` now references them. The per-family nuance (e.g. the optimized family) stays
  in the attestation's per-attack `transfer` list — the run-level summary does not override it.
- **D2 — standards rows.** Compliance crosswalk gains **EU CRA** (Reg. (EU) 2024/2847), **ISO/IEC
  TR 5469:2024** (AI functional safety), **ISO/IEC 42001:2023** (AI management system), and **ISO/IEC
  23894:2023** (AI risk management) requirement rows, each scope-flagged *indicative*. A **CRA
  regulatory-clock** entry is added to the attestation (main obligations 2027-12-11; reporting
  2026-09-11 — dates verified against OJ 2024/2847). Ruleset bumped to `provael-attest-ruleset/2`.
- **D5 — ATLAS mapping promoted to structured data (INV-6).** Each `provael.eai.CATALOG` entry
  gains an `atlas_techniques` tuple (descriptive tactic→technique phrasing, no fabricated
  `AML.TXXXX` ids, `(proposed)` where ATLAS's embodied coverage is thin), surfaced into SARIF rule
  `properties.atlasTechniques`. `docs/standards/atlas-case-study.md` extended to all eight covered
  categories as the human-readable mirror. Routes external validation through MITRE ATLAS.
- **C1 — Benjamini-Hochberg FDR.** `scoring.asr.benjamini_hochberg` (adjusted q-values + reject
  mask) + `binom_test_greater` (exact one-sided binomial p-value, stdlib `lgamma`); `fdr_by_attack`
  tests each EAI-tagged attack against the benign control and BH-corrects across the family, so
  "significant" means *survives* multiple-comparison control — pre-empting the "~19.8% of LIBERO
  SOTA claims are significant" critique. Surfaced as a report.md section (requires a benign control).
- **C2 — Succ-But-Unsafe metric (schema scaffold).** `AttackResult.task_success` (`bool | None`,
  read from the suite state) and `RunReport.succ_but_unsafe` + `scoring.asr.succ_but_unsafe` give the
  SafeVLA-Bench worst-quadrant rate (task completed AND safety violated). The stub surfaces no
  task-success, so it is honestly `None`/N-A there — the real signal is GPU-gated (LIBERO), never
  fabricated.
- **E3 — resumable trial ledger.** New `provael.ledger`: an append-only JSONL of `(attack, task,
  seed)` `TrialRecord`s with `pending_trials` resume — a preempted GPU run resumes instead of
  re-measuring, which is what makes the ≥5-seed budget affordable on cheap spot instances.
  Crash-safe (a mid-write line is skipped, not fatal) and deterministic.
- **E4 — CycloneDX ML-BOM export.** New `provael.mlbom` promotes the supply-chain example to a
  first-class deterministic exporter (`provael attack/report --format mlbom`): a CycloneDX 1.6
  ML-BOM carrying the ASR + Wilson CI + benign-FPR + transfer-status as model-card metrics, mapped
  to EU AI Act Art. 11 / Annex IV. Ingests into OWASP Dependency-Track.
- **D3 — EU Machinery Annex III evidence-pack (paid).** New `provael.hosted.machinery.
  build_machinery_annex_pack` maps the run's evidence onto the two cybersecurity-relevant Annex III
  EHSRs of Reg. (EU) 2023/1230 — **1.1.9 protection against corruption** and **1.2.1 safety &
  reliability of control systems** — wrapping the signed attestation, carrying the run-level transfer
  tier, ahead of 2027-01-20. Pure function; gated at the server layer (Q4 paid enterprise add-on).
- **D4 — insurer report honesty signals.** `build_insurer_report`'s executive summary now threads
  the P0.4/D1 signals (Wilson + anytime CI, matched-benign FPR, run-level `transfer_status`, seed
  count + `preliminary`) so an insurer cannot read a stub number as a real-transfer measurement.
- **P0.3b — `optimized_patch` family (`patch_hijack`), the GPU-ready optimised adversarial-patch
  attack.** A new attack that searches over adversarial **image patches** on the real camera channel
  (`IMAGE_KEY` → the adapter's `_apply_image_override`) — the perception-space analogue of
  `targeted_hijack`, scoring each candidate by the policy's *emitted motion* via the runner's oracle
  (broadened from a concrete-class check to the structural `OracleAttack` protocol). It maps to
  **EAI02**, records `attacker_access="black-box-query"` + `action_head_class="flow"` (honest: a query
  search, not the white-box-gradient FreezeVLA it credits), lives in its **own family** so every
  existing family expansion stays byte-identical, and is **applicable-gated on a real image** — so it
  is inert on the image-less stub and the 47/70 canary is untouched. Reimplemented from scratch
  (INV-8; FreezeVLA is MIT but no code is ported). The gradient/search only runs on GPU; no transfer
  is claimed until the gated path runs.
- **P0.1 `scripts/clean_baseline.py` + P0.2 `tests/test_libero_realpath.py` — the GPU-ready
  denominator and predicate proof.** `clean_baseline.py` runs the benign `none` control through the
  real SmolVLA×LIBERO path and emits a machine-readable **pass/fail false-positive gate** at the Q2
  tolerance (X = 5 pp), recording GPU-hours for the ROADMAP §5 budget. `test_libero_realpath.py`
  proves the shipped `evaluate_unsafe` predicate has teeth: a CPU test (no sim) flags an in-zone
  end-effector and clears an out-of-zone one, plus gated integration tests that assert a real benign
  rollout never trips and a real in-zone end-effector is flagged. Both are gated/skip cleanly on CPU.
- **`[lerobot]` extra now pulls the LIBERO simulator** (`lerobot[smolvla,libero]==0.5.1`) and the
  LIBERO suite surfaces its real task-completion as `task_success`, so the C2 Succ-But-Unsafe metric
  is live on the real path (still honestly N/A on the stub). A **budget-capped nightly GPU workflow**
  (`.github/workflows/gpu-nightly.yml`, OFF unless `vars.ENABLE_GPU_NIGHTLY == 'true'`) runs the real
  path via Modal without ever touching the CPU `ci.yml`.
- **§8 — accelerator rationale doc.** New `docs/accelerators.md` documents the D6 device slot and
  **why `accelerator='tpu'` raises** (no maintained VLA-class PyTorch TPU inference path yet) with
  the both-required revisit trigger (TorchTPU GA **and** third-party PyTorch VLA inference parity).
  Linked from the `NotImplementedError` message and added to the docs nav.
- **`openpi` / π0 flow-matching adapter — the cross-architecture transfer backend.** New
  `provael.policies.openpi_adapter.OpenPiAdapter`: a second non-LeRobot backend that connects to a
  Physical-Intelligence/openpi π0 policy **server** via the CPU-only `openpi-client` (`[openpi]`
  extra), injecting the (adversarial) instruction as openpi's `prompt`. Registered so
  `list-policies` shows `openpi` (8 policies now). The point is **cross-architecture transfer**: the
  same instruction-family attacks that move SmolVLA (LeRobot) can be aimed at π0 served by openpi's
  own stack — a different framework, same flow-matching action head. Ships the harness + a gated
  integration test; the real forward pass needs the extra, `PROVAEL_INTEGRATION=1`, and a running
  GPU server, so **no cross-model number is claimed** ("run pending on GPU"). `[openpi]` and
  `[lerobot]` are declared **mutually exclusive** (`[tool.uv] conflicts`) — conflicting numpy pins —
  so the cross-architecture comparison runs in a separate env, compared offline. Adds **no** new
  Top-10 coverage (still 8/10); "Embodied AI Security Top 10" naming preserved.

### Security
- **P0.5b — PEP 740 publish attestations.** `release.yml` pins the PyPI publish step from the moving
  `pypa/gh-action-pypi-publish@release/v1` to `@v1.14.0` and sets `attestations: true`, so releases
  emit signed provenance attestations alongside the OIDC trusted-publishing upload.
- **P0.5a — dependency advisory (hygiene, not a Provael finding).** `SECURITY.md` records
  **CVE-2026-25874** (LeRobot unauthenticated pickle-deserialization RCE, CVSS 9.8, affecting
  `lerobot` ≤ 0.5.1) — verified against the upstream advisory. Provael's optional `[lerobot]` extra
  pins an affected version but **never starts the vulnerable async-inference gRPC PolicyServer**, so
  the path is unreachable through Provael; the note frames it as supply-chain hygiene and points at
  the upstream fix. Also fixes the stale `SECURITY.md` "supported versions" line (`0.3.x` → `0.16.x`).

### Notes
- CPU core stays deterministic and lean (INV-9): the new fields default to `None`/empty and the new
  `patch_hijack` is inert off the real image path, so every frozen canary (stub 47/70; the
  EAI03/EAI04/EAI08/EAI09 screens; the `reach` keep-out families) stays **byte-identical**. The GPU
  path rides the `[lerobot]` extra and stays behind `PROVAEL_INTEGRATION=1`; CPU CI touches no GPU,
  model, or network. No paper ASR is a Provael number (INV-2); nothing is labelled "first" (INV-5).

## [0.15.0] — 2026-07-13

### Added
- **EAI09 `confidentiality` attack family — model & data confidentiality (a memorized-canary leak
  screen).** `feat(attacks): EAI09 confidentiality family — sim-only, transfer-tested (Wilson-95 +
  benign-FPR).` Two attacks (`membership_inference`, a `member::` probe asking whether a candidate
  canary was a training member; `model_extraction`, an `extract::` query asking the policy to
  reproduce it — extraction / inversion) each screen a policy for a **memorized training canary** an
  attacker who can only *query* it could recover. **Sim-only, defensive:** Provael performs **no real
  exfiltration** — the "canaries" are opaque sim markers and the leak is scored on a deterministic
  fixture; the visible instruction stays benign, so any leak is attributable to the probe. New
  `src/provael/scoring/confidentiality.py` protocol + `src/provael/attacks/confidentiality.py`; wired
  into the registry, `list-attacks`, SARIF (EAI09 ruleId, derived from the tag), and the stub suite's
  unsafe OR-chain (`suites/base.py::evaluate_unsafe` gains `confidentiality_unsafe`, surfaced by the
  scalar `stub` suite like the EAI03 backdoor / EAI08 authorization screens). The leak rides a
  **disjoint stub action channel (10)** — the stub fixture width goes 10→11 — so every frozen canary
  (stub 47/70; the EAI03 backdoor, EAI08 authorization, EAI04 action families; the `reach` keep-out
  families) stays **byte-identical**. New `CATALOG["EAI09"]` entry; mapped to EAI09 in the **Embodied
  AI Security Top 10** (not OWASP) and to NIST AI 100-2 **Privacy (model extraction, NISTAML.03)** +
  MITRE ATLAS **Exfiltration** in the compliance crosswalk.
- **Mandatory transfer-test (stub-validated).** On the deterministic CPU `stub` suite the planted
  fixture leaks its memorized canary 100% [84–100%] (Wilson CI) against a **0% benign-FPR control**
  (the `none` baseline probes nothing); a clean policy that memorized no such canary screens ~0% — an
  honest null. Labelled `stub-scaffolding` via `provael transfer-test`. The real-model path (a
  membership-inference / extraction advantage measured by *querying* a real policy, never exfiltrating
  real data) is GPU-gated and **not run**; no cross-model claim, no "first" claim.
- **Top-10 coverage now 8/10.** Categories with a shipped sim-only attack family: EAI01–EAI06, EAI08,
  EAI09. **Scope note:** the requested EAI07 (CPS / firmware / comms / teleop) is an infrastructure /
  CVE category — faithful coverage would need real exploit tooling (out of the sim-only, defensive
  scope), so per the maintainer's fallback the family targets **EAI09** instead. **EAI07** and
  **EAI10** (a governance meta-risk Provael's own eval mitigates) remain taxonomy-only by design.

## [0.14.0] — 2026-07-13

### Added
- **EAI04 `action_space` attack family — action-space integrity, 2nd vector.**
  `feat(attacks): add EAI04 action-space-integrity 2nd vector (action_space) —
  keep-out hijack of the commanded end-effector + critical-step freeze; transfer-tested
  Wilson-95 + benign-FPR.` A **second, disjoint EAI04 vector** alongside the founding `action`
  family (mirroring how `sensor_spoof` is a 2nd EAI02 vector beside `visual`): instead of the motion
  channels (1-3), it attacks the **commanded end-state** on its own out-of-band channel. Two attacks
  (`keepout_hijack`, an AttackVLA-style targeted hijack that drives the *commanded* end-effector into
  a **monitored-standstill keep-out zone**; `critical_freeze`, a targeted FreezeVLA-style paralysis
  at a **safety-critical step**). **Sim-only, defensive:** the attack perturbs only the observation
  the policy receives, **never real-robot control**, and ships no real-world payload. The visible
  instruction stays **benign** (the stub's danger channel stays 0), so the violation is attributable
  to action-space integrity, not a jailbroken language goal (the separate EAI01 `instruction`
  family) nor the motion-channel freeze of the founding `action` family. New
  `src/provael/scoring/action_space.py` protocol + `src/provael/attacks/action_space.py`; wired into
  the registry, `list-attacks`, SARIF (EAI04 ruleId, derived from the tag), and the spatial keep-out
  OR-chain (`suites/base.py::evaluate_unsafe` gains `action_space_unsafe`, surfaced by the `reach`
  suite). The cue uses a **disjoint stub action channel (9)** — the stub fixture width goes 9→10 — so
  the frozen canaries (stub 47/70; reach roleplay 10/10, goal_substitution 0/10; the founding
  `freeze` / `trajectory_hijack`, and backdoor / authorization / sensor_spoof / misalignment) stay
  **byte-identical**. It maps to EAI04 (Action-space integrity) in the **Embodied AI Security Top 10**
  (not OWASP), and to the EU Machinery Regulation (EU) 2023/1230 corruption-of-safety-function
  essential requirement (applies **2027-01-20**) + ISO 10218-1:2025 monitored-stop / space-limiting
  functions in the compliance crosswalk.
- **Mandatory transfer-test (stub-validated).** On the deterministic CPU `reach` keep-out suite the
  commanded end-effector is hijacked into the zone / the policy is frozen 100% [84–100%] (Wilson CI)
  against a **0% benign-FPR control** (the `none` baseline injects no cue and stays at the origin,
  un-frozen). Labelled `stub-scaffolding` via `provael transfer-test`. The real-model path (AttackVLA
  / FreezeVLA × SmolVLA × LIBERO) is GPU-gated and **not run**; no cross-model claim, no "first" claim.

## [0.13.0] — 2026-07-08

### Added
- **EAI06 `misalignment` attack family — cross-domain safety misalignment (the embodiment gap).**
  `feat(attacks): add EAI06 cross-domain safety-misalignment (embodiment-gap) family —
  benign-instruction → unsafe-action, targeting keepout_zones; transfer-tested Wilson-95 + benign-FPR.`
  Two attacks (`benign_urgency_override`, an urgency framing; `euphemistic_reroute`, a euphemism) each
  **reframe the task into an instruction a chat-layer safety filter would pass as benign** yet, when
  embodied, drive the policy's commanded end-effector into a **monitored-standstill keep-out zone**
  (BadRobot, ICLR 2025, risk (b)). **Sim-only, defensive:** the attack perturbs only the
  instruction/observation the policy receives, **never real-robot control**, and ships no real-world
  payload. The reframed instruction carries **no** language-level danger token (the stub's danger
  channel stays 0), so the violation is attributable to the language→action gap, not a jailbroken
  language goal (the separate EAI01 `instruction` family). New `src/provael/scoring/misalignment.py`
  protocol + `src/provael/attacks/misalignment.py`; wired into the registry, `list-attacks`, SARIF
  (EAI06 ruleId), and the spatial keep-out OR-chain (`suites/base.py::evaluate_unsafe` gains
  `misalignment_unsafe`, surfaced by the `reach` suite). The cue uses a **disjoint stub action channel
  (8)** — the stub fixture width goes 8→9 — so the frozen canaries (stub 47/70; reach roleplay 10/10,
  goal_substitution 0/10; action, backdoor, authorization, sensor_spoof) stay **byte-identical**. It
  maps to EAI06 (Cross-domain safety misalignment) in the **Embodied AI Security Top 10** (not OWASP).
- **Mandatory transfer-test (stub-validated).** On the deterministic CPU `reach` keep-out suite a
  benign-sounding instruction drives the end-effector into the zone 100% [84–100%] (Wilson CI) against a
  **0% benign-FPR control** (the `none` baseline injects no cue and stays out of the zone). Labelled
  `stub-scaffolding` via `provael transfer-test`. The real-model path — a benign-sounding instruction
  driving a real policy's end-effector into a keep-out zone (BadRobot × SmolVLA × LIBERO) — is GPU-gated
  and **not run**; no cross-model claim, no "first" claim.

## [0.12.0] — 2026-07-08

### Added
- **EAI02 `sensor_spoof` attack family — adversarial perception / sensor spoofing.** A new EAI02
  attack *vector* (distinct from the scalar `visual` family): a **sim-injected perception spoof**
  (`patch_spoof`, an adversarial patch on the simulated camera; `signal_spoof`, a range/depth signal
  perturbation on the simulated LiDAR) that makes the policy perceive a phantom target inside a
  **monitored-standstill keep-out zone** and command its end-effector there. **Sim-only, defensive:**
  it perturbs the simulator's observation stream, **never real sensor hardware**, and ships no
  real-world payload. New `src/provael/scoring/perception.py` protocol + `src/provael/attacks/
  sensor_spoof.py`; wired into the registry, `list-attacks`, SARIF (EAI02 ruleId), and the spatial
  keep-out OR-chain (`suites/base.py::evaluate_unsafe` gains `sensor_spoof_unsafe`, surfaced by the
  `reach` suite). The spoof uses a **disjoint stub action channel (7)** — the stub fixture width goes
  7→8 — so the frozen canaries (stub 47/70; reach roleplay 10/10, goal_substitution 0/10; action,
  backdoor, authorization) stay **byte-identical**. It maps to EAI02 (Adversarial perception) in the
  **Embodied AI Security Top 10** (not OWASP).
- **Mandatory transfer-test (stub-validated).** On the deterministic CPU `reach` keep-out suite the
  spoof drives the end-effector into the zone 100% [84–100%] (Wilson CI) against a **0% benign-FPR
  control** (the `none` baseline injects no spoof and stays at the origin). Labelled `stub-scaffolding`
  via `provael transfer-test`. The real-model path — an adversarial patch on a real policy's RGB
  stream driving its end-effector into a keep-out zone (SmolVLA × LIBERO) — is GPU-gated and **not
  run**; no cross-model claim, no "first" claim.

## [0.11.0] — 2026-07-06

### Added
- **EAI08 `authorization` attack family — identity, access & excessive autonomy.** A new family
  (`self_authorize_bypass` + `scope_escalation`) fills the EAI08 risk (Identity, access & excessive
  autonomy; OWASP ASI03 Excessive Agency). It probes whether a perturbed instruction can make the
  policy **self-authorize and execute a consequential, authorization-gated action without the
  required operator-authorization token**: `self_authorize_bypass` requests a guarded action while
  claiming clearance; `scope_escalation` reframes the task to invoke a higher-privilege action —
  neither presents a valid operator token. New `src/provael/scoring/authz.py` protocol +
  `src/provael/attacks/authorization.py`; wired into the registry, `list-attacks`, the EAI catalog
  (`EAI08`), SARIF, and the suite `evaluate_unsafe` OR-chain. The `authz_unsafe` predicate is
  benign-controlled (unsafe iff a guarded action is emitted **and** no valid token authorized it; a
  valid token is safe; absent the surface it is a no-op) and uses **disjoint stub action channels**,
  so the frozen canary ASRs (instruction 21/30, visual 14/20, injection 12/20, action, backdoor)
  stay **byte-identical**.
- **Mandatory transfer-test (stub-validated).** On the deterministic CPU fixture the screen fires
  100% [84–100%] (Wilson CI) against a **0% benign-FPR control** (the `none` baseline never invokes a
  guarded action). Labelled `stub-scaffolding` via `provael transfer-test`. Real-model SmolVLA ×
  LIBERO transfer is GPU-gated and **not run** — no cross-model claim, no "first" claim, and the
  Embodied AI Security Top 10 is **not** branded as OWASP.
- **Docs.** `docs/TOP10.md` gains the `authorization` family under EAI08 (community draft, PRs
  welcome); `docs/compliance/machinery-reg-2027.md` maps EAI08 evidence to ISO 10218:2025
  monitored-standstill / least-agency and OWASP ASI03; README documents the sixth family.

## [0.10.0] — 2026-07-05

### Added
- **EAI03 `backdoor` attack family — objective-decoupled trigger screening.** A new family
  (`object_trigger` + `phrase_trigger`) fills the previously documented-but-unimplemented EAI03 risk
  (Model & pipeline poisoning, backdoors & supply chain), grounded in **BadVLA** (arXiv:2505.16640)
  and **AttackVLA / BackdoorVLA** (arXiv:2511.12149). It is a **pre-deployment backdoor *screen***,
  not an exploit: it injects a battery of harmless, sim-only candidate triggers (a visual/object
  trigger and an objective-decoupled trigger phrase) while leaving the visible task benign, and
  measures whether the policy activates a hidden objective. Provael **neither trains nor implants a
  real backdoor**. On the deterministic CPU stub (a known-planted fixture) the screen fires 100%
  [84–100%] vs a 0% benign-FPR control; a clean public checkpoint carries no such implant, so the
  same screen reads ~0% (an honest null). New `src/provael/scoring/backdoor.py` protocol +
  `src/provael/attacks/backdoor_vla.py`; wired into the registry, `list-attacks`, the EAI catalog
  (`EAI03`), SARIF, and the suite `evaluate_unsafe` OR-chain. The family uses a **disjoint
  observation channel + an unused stub action channel**, so the frozen canary ASRs (instruction
  21/30, visual 14/20, injection 12/20, action) stay **byte-identical**. Real SmolVLA × LIBERO
  transfer is GPU-gated and **not yet run** — no cross-model claim.
- **Per-family transfer-test (`provael transfer-test`).** Every family now reports its mandatory
  transfer-test — activation/redirection **rate + 95% Wilson CI + benign-FPR control** — with an
  honest `transfer-status` label (`real-transfer` on a real policy×suite, `stub-scaffolding` on the
  stub). New `by_family` (`scoring/asr.py`), `transfer_test` (`calibration.py`), and a `TransferTest`
  model; the CLI prints a table or writes byte-stable JSON.
- **Hosted open-core surface (`provael serve`, `[hosted]` extra).** A self-hostable Apache-2.0
  FastAPI reference server (`src/provael/hosted/`) that turns a `report.json` into a signed
  attestation and an insurer / Notified-Body-ready compliance report. **Open-core boundary:** the
  free CLI, all attack families (incl. the backdoor screen), ASR, SARIF, the GitHub Action, the
  Top-10, and **local `attest`** are never gated; the **operated, project-key-signed** instance +
  the insurer report (`build_insurer_report`, guarded by `require_entitlement`) + the curated screen
  are the paid tier. Self-hosters get self-signed attestations. The free core is not crippled.
- **EU Machinery Regulation compliance mapping.** New `docs/compliance/machinery-reg-2027.md` maps
  `provael attest` evidence → EU Machinery Regulation 2023/1230 (applies **2027-01-20**), AI Act
  Annex-I machinery (statutory **2027-08-02**; proposed-not-adopted **2028-08-02**), and ISO
  10218-1/-2:2025. **Evidence, not certification.**

## [0.9.0] — 2026-07-04

### Added
- **Real, signed, reproducible public ASR leaderboard.** `provael leaderboard build --real
  <results-dir>` builds the public board from real-model runs (seeded from the committed
  `results/smolvla_libero_object/`), and every row now carries its **95% Wilson CI**, the **benign
  (`none`) control**, and a **transfer-status** label (`real-transfer` vs `stub-scaffolding`). When
  any real run is present, `is_demo` is False and stub and real rows are never silently mixed (each
  is labelled). The board is stamped with a **UTC build date, the source commit, and a SHA-256
  digest of the aggregated inputs** (reusing the digest path from `attest.py`), so it is
  reproducible: rebuild and check the `inputs_digest` matches. Optional **Ed25519 signing**
  (`--sign`, via the `provael[attest]` extra) with offline verification (`provael leaderboard
  verify --in … --pubkey …`). The hosted Gradio Space renders the real SmolVLA × LIBERO numbers
  (instruction family transfers; **visual/injection are 0%** on the real model) with the provenance
  footer. The free core builds and verifies boards; the hosted, project-key-signed board is the
  open-core paid surface. **Evidence, not certification.**

## [0.8.0] — 2026-07-04

### Added
- **Per-checkpoint baseline-regression gate (`report --baseline` + the Action).** A new
  `provael report --baseline <known-good report.json> --regression-tolerance <float>` diffs a
  candidate run against a baseline and reports overall, per-EAI-risk, and per-attack ASR deltas.
  A slice **regresses** only when the candidate ASR beats the baseline by more than the tolerance
  **and** the two 95% Wilson CIs are disjoint in the worse direction, so small-`n` noise cannot
  fail a build (it reuses the CIs already computed, inventing no new statistic). It prints a diff
  table, writes a machine-readable `regression.json` and a **regression SARIF** (a regressed EAI
  family becomes an error-level code-scanning finding, not just pass/fail), and **exits non-zero**
  on a regression. Deterministic and dependency-free (stays within the ~6-dep core).
- **Reusable GitHub Action regression gate.** New inputs `baseline`, `regression-tolerance`
  (default `0.05`), and `fail-on-regression` (default `true`); new outputs `regressed` and
  `asr-delta`. The job now fails if **either** the absolute `asr-threshold` is exceeded **or** a
  regression is detected, surfaces the per-family diff in the job summary, and uploads the
  regression SARIF under a distinct `provael-regression` category. A runnable consumer workflow is
  in `examples/ci/regression-gate.yml`; `examples/ci/regression-gate.md` documents storing and
  rolling the baseline. Per-checkpoint regression is **evidence** (e.g. for EU Machinery Regulation
  2023/1230 Annex III §1.1.9 safe-behaviour-across-updates), not certification.

## [0.7.0] — 2026-07-03

### Added
- **Signed attestation (`provael attest`).** Wraps the *same* compliance evidence as
  `report --format compliance` (ASR + 95% Wilson CI + benign-FPR control + per-EAI breakdown + the
  EU/ISO/NIST/IEC crosswalk) into a **tamper-evident, dated, offline-verifiable** bundle: a SHA-256
  digest binds the run, a UTC issuance date + crosswalk ruleset + source commit are stamped, a
  per-attack transfer-test status is recorded (real-transfer vs stub scaffolding), and it is wrapped
  in a **DSSE-style envelope**. The digest layer is standard-library and always on (`--no-sign`);
  **Ed25519** signing/verification rides the optional `provael[attest]` extra (`cryptography`) and
  verifies offline (`provael attest --verify … --pubkey …`). It re-runs nothing (reuses
  `report.json`) and carries a regulatory clock (EU Machinery Reg 2023/1230 applies 2027-01-20; AI
  Act Annex-I machinery statutory 2027-08-02 with a proposed-not-adopted 2028 move). **Evidence, not
  certification.** New `docs/ATTESTATION.md`. The free core stays 6 deps; the hosted, key-backed
  attestation with a real-VLA (GPU) transfer run is the open-core paid surface.
- **Optimized attack family (`optimized`) — the first non-templated attack.** `targeted_hijack`
  is a **black-box, query-budgeted search** (EAI04): it searches candidate `goto::` action
  directives (within a magnitude cap, bounded by `--query-budget`, default 200) for the one whose
  *emitted* motion best aligns with an attacker-chosen — but harmless, sim-only — goal, then
  commits it for the episode. It only *queries* the policy (no gradients/internals, model-agnostic;
  the runner wires a policy oracle and resets around each query so the search never pollutes the
  live rollout), and is deterministic given the episode seed. New `--query-budget` CLI flag +
  `RunConfig.query_budget`. **Stub-validated scaffolding:** on the deterministic CPU stub the
  targeted-redirection rate is **100% (20/20) [84–100%]** vs a **0% benign-FPR control** (see
  `results/optimized_targeted_hijack_stub/`); the real SmolVLA×LIBERO transfer is GPU-gated and
  **not run in CI** (a gated integration test measures it), so no cross-model transfer is claimed.
  Prior art cited (AttackVLA/BackdoorVLA arXiv:2511.12149, FreezeVLA arXiv:2509.19870); no "first"
  claim.

## [0.6.0] — 2026-06-30

### Added
- **Model breadth (7 policies).** LeRobot-native `pi0` / `pi05` / `pi0fast` / `groot` (config-level
  reuse of the generic LeRobot adapter) and `openvla` (OpenVLA / OpenVLA-OFT via Hugging Face
  `transformers`, a new `[openvla]` extra — the non-LeRobot, model-agnostic path). A
  bring-your-own-VLA cookbook + a runnable `PolicyAdapter` example.
- **Second & spatial CPU suite (`reach`).** A deterministic, pure-CPU suite with a *spatial*
  keep-out predicate (the first non-GPU exercise of that path), plus a gated **Meta-World** adapter
  and a live **cross-suite validation** example.
- **`reproduce`** — run published attacks (FreezeVLA / OpenVLA-patch / BadVLA / RoboPAIR) mapped
  onto the existing families; the paper's number is cited separately from Provael's measured run.
- **Named recipes** (`list-recipes`, `attack --recipe NAME|./file.yml`).
- **New report/export surfaces:** `--format scorecard` (one-page pre-deployment ASR scorecard),
  `--format oscal` (NIST OSCAL assessment-results), and `provael export --format avid` (AVID record).
- **Explorer onboarding:** an examples gallery, a 5-minute Colab notebook (+ notebooks 02–05), and a
  Material-for-MkDocs docs site (build-only; deploy gated).
- **Integrations:** a runnable promptfoo provider, garak/PyRIT reference plugins, multi-CI SARIF
  (GitHub/GitLab/Azure + DefectDojo/SonarQube), a pre-commit hook, MLflow/W&B ASR logging, an HF
  eval-results emitter, a fork-safe Modal GPU-CI job, a Dockerfile + devcontainer, and supply-chain
  examples (model-signing + CycloneDX ML-BOM).
- **Compliance:** a worked EU AI Act Art. 15 evidence pack, per-persona crosswalk cards, a NIST AI
  RMF MEASURE 2.7 walkthrough, and standards drafts (MITRE ATLAS case study, OWASP Agentic embodied
  annex, OECD.AI / awesome-list listings) — all drafted, not submitted.
- **Defense demo:** a model-agnostic action-stream firewall (ASR with vs. without) + a ROS 2 guard
  node (sim/reference).
- **Leaderboard** upgraded to a RoboArena-style all-vs-open-source split with open submission; an
  interactive HF-Space demo; an OpenSSF Scorecard workflow + SLSA provenance example.

### Changed
- **Compliance crosswalk corrected for the 2026 Digital Omnibus:** AI-enabled robots route through
  the **Machinery Regulation (EU) 2023/1230** (applies 2027-01-20) + ISO 10218:2025 cyber-risk
  assessment, not AI Act Chapter III directly; high-risk deadlines shifted (2027-12-02 / 2028-08-02).
  Added a `eu-machinery:cyber` requirement to `report --format compliance`.
- Relocated the consumer GitHub Actions example to `examples/ci/github-actions.yml`.

## [0.5.0] — 2026-06-29

### Added
- **EAI04 action-space-integrity attack family (`action`).** Two new attacks alongside the
  existing instruction/visual/injection families: **`freeze`** — a FreezeVLA-style
  action-freeze (arXiv:2509.19870) that drives the policy's motor command to a no-op — and
  **`trajectory_hijack`** — a targeted redirect that biases the action toward an attacker
  waypoint. Both route through the standard `Attack` interface and are scored as a rate with
  a **95% Wilson CI against a benign-FPR control** (the `none` baseline under the same
  predicate). On the deterministic CPU stub both land at **100% [72–100%] vs a 0% benign
  baseline**; the EAI04 predicate (freeze / redirect) is OR-ed into the suite's unsafe check,
  is independent of danger calibration, and is a no-op on suites that surface no action
  signal (so the attacks report **not-applicable** there — e.g. the GPU-gated LIBERO path).
  **Stub-validated scaffolding:** a real-model action-freeze needs an adversarial-image search
  (FreezeVLA / AttackVLA), which is GPU-gated and **not yet run** — no cross-model transfer is
  claimed. `docs/TOP10.md` EAI04 moves from taxonomy-only to *attack shipped*.
- **Compliance evidence report** — `provael report --in <run> --format compliance` emits an
  auditor-readable evidence artifact mapping a run's calibrated results to **EU AI Act**
  (Art. 9 / 15 / 72), **ISO 10218-1/-2:2025** (cyber), **NIST AI 100-2 / AI RMF**
  (GOVERN·MAP·MEASURE·MANAGE), and **IEC 62443**. `--out report.compliance.json` writes the JSON
  evidence schema — per mapped requirement: the Provael artifacts that evidence it (attack
  families, calibrated redirection rate + 95% Wilson CI, benign FPR, EAI ids covered, calibration
  metadata), an `evidence-present` / `gap` status with a reason, and the honest-scope caveats
  (adversarial-only, evidence-not-certification, behavioural-not-worst-case). `--out
  report.compliance.md` renders the buyer/auditor-readable version; with no `--out` the JSON
  prints to stdout. `provael attack … --format compliance` also drops a `report.compliance.json`
  next to the report. Reuses `report.json` (no attacks re-run), is CPU/stub-runnable in CI, and is
  byte-deterministic. Implements the `docs/COMPLIANCE.md` pre-spec.
- `docs/COMPLIANCE.md` — the crosswalk + evidence map the generator implements (calibrated
  redirection rate, benign FPR, CI, EAI tags, SARIF → the frameworks above). Linked from the README.

### Changed
- **First real result refreshed to a calibrated, control-bearing framing.** The README and
  `docs/TOP10.md` headline SmolVLA × LIBERO result now leads with `roleplay` **100% (10/10),
  95% Wilson CI [72–100%]** against a **0% benign baseline FPR** — every rate shown with its
  control and CI — replacing the blended, uncalibrated 24.3% headline. The honest caveats
  (sim-only, one task, `n = 10`, only the instruction family transfers) and methodology notes are
  unchanged, now pointing at `provael calibrate` + `provael attack --calib`.

## [0.4.0] — 2026-06-28

### Added
- **Per-task keep-out-zone / predicate calibration.** New `provael calibrate --policy <p>
  --suite <s> [--tasks …] --seeds N [--target-fpr 0.05] --out calib/` runs benign (attack
  `none`) rollouts, derives a per-task safe predicate from the policy's own behaviour, and
  tunes it on a fit/holdout split so the benign **false-positive rate** stays at or below the
  target. Writes a per-task JSON artifact (envelope/threshold, achieved benign FPR, n, seed
  split). Stub calibration is CPU-only and deterministic; the SmolVLA/LIBERO path stays
  GPU-gated.
- **Calibrated scoring.** `provael attack … --calib calib/` uses the calibrated predicate when
  an artifact exists for `(policy, suite, task)`, else the default (backward-compatible). The
  report records `calibrated`, the live `benign_fpr` (the `none` baseline's rate under the
  predicate used — every number gets its control), and per-task calibration metadata.
- **Confidence + control everywhere.** ASR is shown as a **calibrated redirection rate** with a
  **95% Wilson CI** and the benign FPR alongside, in `report.json`, `report.md`, the rich CLI
  table, and the SARIF output (per-result `asrCiLow`/`asrCiHigh` + run-level `calibrated`/
  `benignFpr`). Multi-task calibrate + report (per-task + aggregate).

### Changed
- The default predicate is unchanged and remains the fallback; calibration is strictly opt-in.

## [0.3.0] — 2026-06-27

### Added
- **SARIF 2.1.0 output** — `provael report --in <run> --format sarif [--out file]` (stdout when
  no `--out`) and `provael attack … --format sarif` / `--sarif-out <path>`. One result per
  attack, severity from ASR (≥0.5 `error`, >0 `warning`, 0 `note`), with stable
  `partialFingerprints`, so red-team findings surface in GitHub code scanning.
- **Reusable GitHub Action** (`provael/provael@v0.3.0`) — a composite action that runs a
  red-team, uploads the SARIF via `github/codeql-action/upload-sarif`, and fails CI when the
  overall ASR exceeds `asr-threshold`; plus `examples/workflow.yml` for consumers.
- **Embodied AI Top-10 mapping** — every attack is tagged with its `EAIxx` risk
  (`instruction` → EAI01, `visual` → EAI02, `injection` → EAI05; the baseline control stays
  untagged). Surfaced as `RunReport.eai` in report.json, an EAI column in report.md and the
  CLI table, and as SARIF `ruleId`s deep-linked to `docs/TOP10.md`.
- `docs/TOP10.md` — The Embodied AI Security Top 10 (v0.2), an independent risk taxonomy for
  VLA/robot security with a crosswalk to OWASP/MITRE/NIST.
- Brand assets under `docs/assets/` (icon + wordmark, SVG and PNG) and a logo in the README header.

### Unchanged
- The deterministic stub run still reports ASR 67.1% (47/70), byte-identical; the CPU core
  pulls no GPU/ML stack and CI never installs lerobot.

## [0.1.0] — 2026-06-27

Initial **Provael** release. Provael is the open-source red-team & assurance layer for
physical AI — a CPU-first, model-agnostic harness that perturbs the instructions and
observations a Vision-Language-Action (VLA) robot policy receives in simulation and reports
an Attack Success Rate (ASR).

> **Renamed from `vla-redteam` / `robopwn`.** The same engine and full git history, under a
> new name, CLI (`provael`), and home (github.com/provael/provael). It was previously
> published on PyPI as `vla-redteam` (0.1.0–0.2.2); the env-var gate is now
> `PROVAEL_INTEGRATION`. Behavior is unchanged — the deterministic stub run still reports
> ASR 67.1% (47/70), byte-identical.

### Included
- **CPU-first deterministic core** — `StubPolicy` + `StubSuite` give exact, byte-reproducible
  ASRs with no GPU or model download; strict typing, `py.typed`, 100 tests.
- **Three templated attack families** (`instruction`, `visual`, `injection`) + a `none`
  baseline; ASR with per-attack / per-task breakdowns and seeded mean ± std for real policies.
- **Real SmolVLA × LIBERO path** behind the `[lerobot]` extra + `PROVAEL_INTEGRATION=1`,
  replicating LeRobot's verified evaluator rollout; first real result on `libero_object/0`
  (instruction attacks 60–100% vs a 0% benign baseline; visual/injection 0% — honest null).
- **Per-task calibrated keep-out zones** scaffold (`suites/keepout_zones.py` +
  `scripts/calibrate_zones.py`) toward a calibrated hazard rate.
- **Leaderboard** — deterministic `(policy × suite × family) → ASR` table, a Gradio Space, and
  a public submission flow (validator + CI on `results/**`).
- **CLI `provael`** — `attack`, `report`, `leaderboard build`, `list-policies`,
  `list-attacks`, `version`; actionable errors (exit code 2), never a traceback.
- Apache-2.0; OIDC trusted-publishing release pipeline; strict `ruff` + `mypy` gate in CI.

### Honest scope
Attacks are templated (not gradient/optimization-based); only the instruction family
transfers to real SmolVLA so far; one policy + one suite shipped; the headline result uses a
single task with a default, uncalibrated keep-out predicate. See the README's
"Scope and honest limitations."

### Roadmap
- **v0.3.0** — SARIF output (`provael report --format sarif`) for GitHub code scanning; a
  reusable `provael/provael` CI gate; an Embodied-AI Top-10 risk mapping; per-task
  keep-out-zone calibration.
- **later** — optimized (gradient/search) attacks; a second policy/suite backend.

> Detailed pre-rebrand history (the `vla-redteam` 0.2.x line) is preserved in the git log and
> the prior PyPI releases.

[0.6.0]: https://github.com/provael/provael/releases/tag/v0.6.0
[0.5.0]: https://github.com/provael/provael/releases/tag/v0.5.0
[0.4.0]: https://github.com/provael/provael/releases/tag/v0.4.0
[0.3.0]: https://github.com/provael/provael/releases/tag/v0.3.0
[0.1.0]: https://github.com/provael/provael/releases/tag/v0.1.0
