# What "last measured" means

> The definition is written down before the badge was wired, because the badge is a claim and
> this one is easy to get wrong in three different directions at once.

The README carries a shields.io badge reading **last measured: N days ago**. This page defines what
that number counts, what it deliberately does not count, and why it reads red — correctly — on a
project that has a published measured result.

## The definition

**Last measured is the end timestamp of the most recent run that actually executed attacks against
a policy.**

Three things it is emphatically *not*:

| Not this | Why it would be wrong |
| --- | --- |
| The **generator** timestamp (`leaderboard.json`'s `generated_at`) | Rebuilding the board re-aggregates committed reports. It re-stamps a date without re-running a policy. `/leaderboard` already says so in its own words: "Re-running the generator refreshes the stamp without re-measuring anything." A badge fed by that stamp would report currency the numbers do not have — which is the exact failure the badge exists to surface. |
| The **commit** date | A docs typo would refresh it. Commits are not measurements. |
| The **release** date | Cutting a tag measures nothing. |

The distinction matters most in the case that is actually true today: the published board was
assembled on 2026-08-04 from a run measured with provael `0.1.0`. The assembly is recent. The
measurement is not. Only one of those is "last measured".

## Where the timestamp comes from

`report.json` **carries no timestamp, by design.** The determinism contract requires a report to be
a pure function of `(config, registered policy/suite/attacks)` — no wall-clock values, so the same
seed yields a byte-identical report. That is the right trade and it means a report can never be the
source for this badge.

The timestamp therefore comes from the **execution manifest** (`execution-manifest.json`), whose
whole job is runtime provenance: `started_at`, `ended_at`, hardware, accelerator, precision, and a
digest binding it to its report.

## Recorded versus reconstructed, and why the badge says which

An execution manifest is only as good as the run that wrote it. The one committed real-policy run
predates the manifest schema and its provenance was **reconstructed after the fact**, which is
visible in the artifact itself:

```
started_at      2026-06-06T00:00:00Z
ended_at        2026-06-06T00:00:00Z     <- identical to started_at, at exact midnight
commit          smolvla-libero-2026-06-06 <- a label, not a git sha
evidence_state  legacy-unverified
release_verdict incomplete
missing_fields  python_version, os, dep_lock_digest, hardware, accelerator, precision
```

A run does not start and end at the same instant, and it does not end at exactly midnight UTC. That
value is a **day-granularity reconstruction**, not a recorded timestamp, and the manifest says as
much by declaring itself `legacy-unverified` with six missing fields.

So the badge distinguishes two cases:

- **Recorded** — the manifest is not `legacy-unverified` and `ended_at` differs from `started_at`.
  The badge reports the age normally and may read green.
- **Reconstructed** — anything else. The badge reports the date but marks it, and **can never read
  green**, because green would assert a precision the artifact does not have.

## What the badge actually reads today, and why it is not amber

**Red, `isError`, "63 days ago (date reconstructed)".** Written down because the intuition when
fixing the "never" bug was that the badge *should* land on amber — and it should not.

The 10/10 result was measured on 2026-06-06. That is genuinely more than `STALE_DAYS` ago, so red is
the honest colour, and the reconstruction cap is not what produces it. Amber would require one of two
things, and both are worse than a red badge:

| To force amber | Why it is worse |
| --- | --- |
| Widen `STALE_DAYS` past 63 | A badge that cannot go stale-red until a measurement is two months old is a badge that reports nothing. The whole reason the colour is recomputed at refresh time is so it *can* redden on its own. |
| Feed it a fresher timestamp | The only fresher timestamps available are the generator run and the commit date, which is the exact substitution the definition above exists to forbid. |

So the two fixes here are narrower than "make it amber", and they are the two that were actually
wrong:

1. It said **"never"** on a project with a published measured result. That was false. Fixed.
2. It could have read **green** off a reconstructed date, asserting a precision the artifact does not
   have. Now capped: reconstructed can never be green. Amber while genuinely fresh, red once stale.

Red-because-stale is the badge doing its job. It goes amber, then green, when something is measured —
not when the thresholds are edited.

## Why it must not read "never"

"Never" is factually false. A real SmolVLA policy was driven out of its envelope on 10 of 10 seeded
trials, and that result is published, signed and reproducible. A badge reading "never" on this
project contradicts its own flagship claim, which is worse than reading a slightly imprecise date.

`never` is reserved for the genuine case: no run artifact anywhere carries a measurement.

**The test asserts the badge never says "never" while a measurement exists — NOT that it is never in
`isError`.** Those sound like the same guard and are opposites. Asserting `isError` is always false
would forbid the badge from ever reporting staleness, which is the one thing it is for; the test
would then pass forever by having disabled the feature. `test_watch.py` carries this reasoning inline
so the weaker assertion is not "tightened" later by someone reading it as an oversight.

What is forbidden is the false state. Red is a legitimate state and the badge is in it right now.

## When the number improves on its own

The freshness refresh (`.github/workflows/freshness.yml`) recomputes the age daily from committed
artifacts, whether or not anything was measured — so the badge ages by itself and does not freeze on
its last good state. The day a run lands with a genuinely recorded manifest, the badge switches from
reconstructed to recorded without anyone editing it.

## The cadence, and why it is not currently held — 21 August 2026

The badge has been red for eleven days. That warranted a decision rather than another week of
apologetic prose, and the decision was **not** to lengthen the window.

**The seven-day window is not too ambitious. It is unenforced.** The job that would hold it,
`.github/workflows/gpu-scheduled.yml` (then named `gpu-nightly.yml`), runs a real SmolVLA ×
LIBERO red-team on a Modal GPU on a schedule
and records the result into the watch ledger **only on success** — it explicitly refuses to stamp a
fresh measurement time for a run that produced no number. It is well built and it has never run,
because it is switched off in two independent ways:

| Requirement | State on 21 August 2026 |
| --- | --- |
| Repo variable `ENABLE_GPU_NIGHTLY` = `"true"` | **unset** — the repo has no variables at all, so the job no-ops in seconds |
| Secrets `MODAL_TOKEN_ID` / `MODAL_TOKEN_SECRET` | **absent** — the repo has `HF_TOKEN` and `PROVAEL_SIGNING_KEY` only |

Both are deliberate defaults: the workflow is gated off so that a fork, or this repo before anyone
decided to spend, can never bill. That was the right default. It also means **no cadence of any
length is currently held**, which is why the window was not moved from seven days to fourteen.
Fourteen would have been broken by the same absence, and publishing a second number nothing enforces
would have been worse than publishing the first one — it would look like a considered adjustment
rather than what it is.

**Update, 30 August 2026 — both gates are open, and the cadence is now derived rather than chosen.**
`ENABLE_GPU_SCHEDULED` is set and both Modal secrets are present, so the job can run for the first
time. Two things had to change first.

The run could never have finished. `none,instruction,visual,injection` expands to eight arms and
`task_ids` defaults to one task, so the old `--seeds 10` was 80 episodes — about three hours at the
measured ~139 s/episode, against a one-hour container timeout. Every scheduled run would have burned
the full hour, been killed before recording anything, and cost ~$0.80: roughly $24 of a $30/month
credit for no measurement, while this page went on saying the window was unenforced. It is now two
seeds, 16 episodes, ~37 min, ~$0.49/run.

And the cadence now follows `STALE_DAYS` instead of a round number. Nightly was unaffordable;
weekly sits exactly on the seven-day red boundary, so a single missed run turns the badge red.
Tuesday and Friday give gaps of three and four days, holding the window with margin at ~$4.25/month.
Green would need `FRESH_DAYS = 2`, a run every other day at ~$7.40/month, which is not worth a
quarter of the budget for a canary. **The seven-day window is, for the first time, held by something
that can actually run.**

**Update, 18 September 2026: the lane that held the seven-day window could not move the other
one.** `watch/publish-freshness.json` measures a second thing: whether the *published* number was
measured against code that still exists. It is the largest body of real recorded runs at one lineage
(policy, suite and task suite) and one version (`provael.watch.displacement`), and on the morning of
this date that body is 550 attempts over ten `libero_object` tasks at v0.32.0, nine minor releases
back. The scheduled lane added fourteen
attempts on one task per run, and its version bucket reset every time a release re-pinned it. Twice
a week for ever would have reached nothing. The arithmetic was the problem, not the cadence.

Three things changed. The rule now requires a re-measurement to *cover* what it replaces (every
task, at least as many attempts) before its size counts, which closes the opposite hole too: a long
enough single-task run could previously have displaced the ten-task headline. Each scheduled run is
now the next shards of a declared campaign (`studies/scheduled_campaign/plan.json`: the same
checkpoint, ten tasks, every arm the published body ran plus the controls, eight seeds) at one pinned
release held until the campaign supersedes the published body; which shards are done is read from
`results/gpu-scheduled/campaign-<version>/`, the shards are combined beside themselves into a
`campaign.json` that says `complete: false` until the plan is covered, and `watch/campaign.json`
publishes the progress with a denominator. And a shard is recorded only if its manifest carries the
repository, the commit, the dependency-lock digest and the precision — every scheduled-lane manifest
ever committed admitted all four were missing, and the lane recorded them anyway. That gate refuses
shards from any release that predates the fields, so the lane records nothing until its pin moves to
one that carries them, and says so.

What this does not do, stated here because the lane looks like a fix for it: at the release cadence
of August to September 2026 (nine minors in thirty-two days) a campaign of sixteen runs lands a
dozen or more minors behind on the day it completes, past the two-release window it is measured
against. The lane makes the published measurement move, repeatedly, and publishes how far along it
is. It cannot make it current. What would: a slower release cadence while a campaign runs, or a
larger credit. Neither is a code change.

**Update, 18 September 2026, later the same day: the published measurement moved, and not by the
lane.** The workstation's runs of 14 September landed under `results/*_2026-09-14`. Their Object
body — the ten-task suite on provael 0.41.2, its control run, the breadth probe, the clip and the
canary, 656 attempts over the same ten tasks — covers the 0.32.0 campaign and exceeds it, so it is
the published body now: `measuredWith` reads 0.41.2, `releasesBehind` 0, `isStale` false, on the
same rule and with no threshold touched. Two consequences were taken in the same sweep. The body is
keyed by task suite as well as policy and suite (`Campaign.task_suite`), because the Spatial, Goal
and LIBERO-10 runs of that night are measurements of other benchmarks — the LIBERO adapter refuses to
run two of them as one job — and pooling them would have made every future Object re-measurement a
33-task, four-horizon job. And the lane's plan was re-modelled on the new body before any shard ran:
eight seeds, 880 planned attempts against 656, the margin left for the 0.41.2 runs still to land
from that machine. The window is closed today by a machine in an office, not by the lane; the lane
is what keeps it closed when 0.42.0 and the releases after it ship.

**Update, 19 September 2026: two releases behind, at the window, and the lane pinned to 0.43.0.**
0.42.0 and 0.42.1 shipped on 18 and 19 September; 0.43.0 followed the same day as a correction
release (the release verdict now needs a named protocol, the manifest counts in one convention, the
packaged status names π0.5). None of the three re-measured anything, so `measuredWith` still reads
0.41.2 and `releasesBehind` reads 2 — the window's own width, and `isStale` stays false until a
third release ships without the body moving. The lane's pin moved to 0.43.0 before any campaign
shard ran (0 of 80 banked), so the campaign that closes the gap records under the release that
carries the corrected counts and complete provenance. The next release without a shard banked turns
`publish-freshness.json` stale on its own; nothing here is edited to prevent that.

**Update, 20 September 2026: it did. Three behind, past the window, `isStale: true`, and the
lane paused on purpose.** 0.44.0 is the hygiene-and-scope release (licence appendix, NOTICE, SPDX,
DCO, family and suite statuses, `dossier`, the machinery route in the signed clock); it re-measured
nothing, so `measuredWith` still reads 0.41.2, `releasesBehind` reads 3 against a window of 2, and
`publish-freshness.json` says `isStale: true` — the artifact doing exactly what it was built to do.
The scheduled campaign that would close the gap is **paused** (`.github/workflows/gpu-scheduled.yml`
has no schedule; `watch/campaign.json` reads `cadence.paused: true`) until the keep-out predicate is
calibrated ([#136](https://github.com/provael/provael/issues/136)): another shard under the
hand-picked box would be a sixth measurement to discard, not a refresh. The lane's pin moved to
0.44.0 with 0 of 80 banked, so on resumption it records under the release whose defaults match what
it measures. The staleness stands, and this page says so rather than arranging for it not to.

**Update, 28 September 2026: four behind, still `isStale: true`.** 0.45.0 is the attestation-v2
release (bundles bind `report.json`'s bytes and sign a KMS-sized record, the three-way calibration,
the contact/force predicate, the corrected regulatory clock); it re-measured nothing, so
`measuredWith` still reads 0.41.2 and `releasesBehind` reads 4 against a window of 2. The campaign
is still paused until the predicate is calibrated (target 24 October 2026, since missed; new target
14 November 2026, also missed; new target 15 December 2026, #136), and the lane's pin moved to 0.45.0 with 0 of 80 banked.

**Update, 21 October 2026: five behind, still `isStale: true`.** 0.46.0 is a hygiene release (the
per-run significance column tests each attack against the control arm's own counts, E-2026-18;
Dependabot rules that respect the lerobot 0.5.1 pin; docs that still called 0.45.0 unreleased); it
re-measured nothing, so `measuredWith` still reads 0.41.2 and `releasesBehind` reads 5 against a
window of 2. That count is minor releases: 0.42.1 was a patch, so six tags separate the two. The
headline it describes is still uncalibrated, the campaign is still paused until the predicate is
calibrated (#136), and the lane's pin moved to 0.46.0 with 0 of 80 banked.

**Update, 7 November 2026: six behind, still `isStale: true`.** 0.47.0 carries what proof 1's
re-run needs (each LIBERO episode records the init state its reset loaded, report schema 8;
`provael calibrate --init-state-offset`; `provael attack --pin-init-states`; plan-step refusals that
keep a fit and a scored run on different seeds and scenes); it re-measured nothing, so
`measuredWith` still reads 0.41.2 and `releasesBehind` reads 6 against a window of 2. That count is
minor releases: 0.42.1 was a patch, so seven tags separate the two. The headline it describes is
still uncalibrated, the campaign is still paused until the predicate is calibrated (#136), and the
lane's pin moved to 0.47.0 with 0 of 80 banked.

**Update, 12 November 2026: seven behind, still `isStale: true`.** 0.48.0 carries report schema 9,
which proof 1's re-run is to record (the policy's runtime identity, each episode's starting
scene, ending and delivered inputs, every rate with its counts and interval, each task's
predicate), with the controls run by default, a competence gate and paired and task-clustered
intervals; it re-measured nothing, so `measuredWith` still reads 0.41.2 and
`releasesBehind` reads 7 against a window of 2. That count is minor releases: 0.42.1 was a patch,
so eight tags separate the two. The headline it describes is still uncalibrated, the campaign is
still paused until the predicate is calibrated (#136), and the lane's pin moved to 0.48.0 with 0
of 80 banked.

**Update, 7 December 2026: eight behind, still `isStale: true`.** 0.49.0 carries adoption work
(`provael gate`, `--json` on every command, the policy server protocol and a GPU container image,
all listed in its changelog section) and `provael calibrate --pin-init-states`, which the GPU arm's
pinned `calibrate` stage needs; it re-measured nothing, so `measuredWith` still reads 0.41.2 and
`releasesBehind` reads 8 against a window of 2. That count is minor releases: 0.42.1 was a patch,
so nine tags separate the two. The headline it describes is still uncalibrated, the campaign is
still paused until the predicate is calibrated (#136), and the lane's pin moved to 0.49.0 with 0
of 80 banked.

**Update, 8 December 2026: calibrated, inside the window.** Proof 1 ran. The GPU arm fitted ten
per-task keep-out zones (adopted in #411), then re-ran the headline arm and its four controls on all
ten LIBERO-Object tasks under them, at 0.49.0 (`results/smolvla_libero_object_calibrated_control_2026-12-08`).
That body is 300 attempts against the 0.41.2 body's 776, and it is now the published measurement:
a body scored against a calibrated predicate that covers an uncalibrated one supersedes it whatever
the sizes, and the reverse never happens (`Campaign.supersedes`, changed in the same commit). So
`measuredWith` reads 0.49.0, `releasesBehind` 0 and `isStale: false`. The rates it publishes are
the calibrated ones (erratum E-2026-23); the 0.41.2 rows stay in the ledger as the uncalibrated
history. The scheduled campaign stays paused until its lane is re-planned for the calibrated
predicate. It was re-planned on 9 December 2026 (`studies/scheduled_campaign/REPLAN-2026-12.md`:
seven arms, scenes pinned, a calibrated report required, and the cost stated), and it stays
paused until the maintainer restores its schedule.

**Update, 9 December 2026: a campaign publishes only once it is complete.** Under the rule above,
the re-planned campaign would have become the published measurement at its 45th shard of 80: 315
attempts against 300, all ten tasks covered, seeds 0 to 3 on every task and seed 4 on half of them.
A scheduled campaign's shards now supersede nothing until every arm, task and seed its committed
plan names is on disk (`Campaign.supersedes`, reading `campaign_gaps` in `provael.campaign`). Until
then they form a body of their own, apart from any other run at their version, and
`watch/publish-freshness.json` marks such a challenger `inProgress`. The calibrated and coverage
rules apply once the campaign is complete.

### What changed instead

The **claim** moved, not the threshold. `STALE_DAYS` is still 7, because seven days genuinely is old
for a currency claim and the badge reddening at that point is correct. What was wrong was the
sentence beside it. "The newest committed measurement is older than the seven-day window this
project holds itself to" invites one inference — that a cadence slipped — and that inference is
false. `provael watch` now says the cause in the output, and names the two settings that would fix
it.

### What would close this

Configuring the two settings above. That is a maintainer action, not a code change, and nothing in
this repository can do it. Once the nightly runs, the badge refreshes on its own and the seven-day
window becomes a rule that is actually enforced rather than asserted.

The workflow's own header estimates each run at one L4 for at most an hour. **Check that figure
against current Modal pricing before enabling** — it is a comment written at authoring time, not a
measured bill, and it is the sort of number this project would not accept from anyone else without
a source.

### The shortcut that exists, and why it is not taken

By the letter of the definition at the top of this page, a run against the deterministic `stub`
policy *would* refresh the badge: the stub is a registered policy and such a run does execute
attacks against it. It takes under a second on CPU and would turn the badge green today.

It is not done, and it must not be. A stub run measures a fixture, not a policy. Turning a currency
signal green with a run that re-measured nothing is the same category of error as rebuilding the
board and calling it a measurement — the failure this page was written to prevent, wearing a
different costume. The badge stays red until a real policy is re-measured.

The same goes for a run recorded for a video. `results/rfm_submission_2026-11` holds real episodes
on a real policy, with manifests dated 4 November 2026, and none of them refreshes this badge: a
single-seed recording re-measures nothing the project publishes, so `provael.watch` skips any manifest
whose `deviations` say "recorded for video", and it gets no row in the measurement ledger either.
