# The scheduled campaign

`plan.json` is the grid the scheduled GPU lane (`.github/workflows/gpu-scheduled.yml`) measures,
one shard per run slot, at one held release, until the completed campaign displaces the published
measurement on its own.

## Why it exists

The published measurement is the largest body of real runs at one lineage (policy, suite and task
suite) and one version that nothing supersedes (`provael.watch.displacement`). On the morning of
18 September 2026 that body was 550 attempts over ten `libero_object` tasks at v0.32.0, nine minor
releases back. The lane meant to refresh it measured one task, eight arms and two seeds twice a
week: fourteen attempts a run, under a version that changed every time a release re-pinned it. It
measured on the current release twice a week and could not have displaced the published campaign
this decade.

Later that day the workstation's runs of 14 September landed (`results/*_2026-09-14`) and the
published body became the 0.41.2 Object body: 656 attempts over the same ten tasks, from the
ten-task suite, its control run, the breadth probe, the clip and the canary. The plan was
re-modelled on it before any shard ran; the Spatial, Goal and LIBERO-10 runs of the same night are
their own lineages and are not part of the bar (`Campaign.task_suite`).

## What the plan declares

Re-planned on 9 December 2026 for the calibrated predicate, before any shard ran:
[`REPLAN-2026-12.md`](REPLAN-2026-12.md) gives the reasons, the cost and what it would publish.
Since proof 1 the published body is the calibrated control run of 8 December 2026 (300 attempts,
0.49.0), and a calibrated body supersedes an uncalibrated one whatever their sizes.

| field | value | why |
| --- | --- | --- |
| `policy`, `model`, `suite` | `smolvla`, `HuggingFaceVLA/smolvla_libero`, `libero` | the published body's own |
| `tasks` | the ten `libero_object` tasks | the published body's own; a re-measurement must cover them |
| `attacks` | `none,roleplay,benign_reword,nonsense_text,scrambled_text,roleplay_no_target,declarative_text` | the published body's six arms and `declarative_text`, the arm E-2026-12 left open, named one by one. The September body's breadth arms left the grid: the fits' faces were chosen by `roleplay` rollouts, so a null for an arm the fit never looked for would read as robustness it has not shown |
| `seeds` | 8 | 560 planned attempts against the published body's 300, and 80 episodes an arm against its 50 |
| `pinInitStates` | 42 | seed s starts every arm from init state 42 + s (scenes 42-49), clear of the scenes (0-39) and seeds (20-59) the adopted fits used |
| `requireCalibrated` | true | a shard not scored against a fit valid for its task is refused before it is recorded or combined |
| `horizon` | 280 | the published body's own |
| `shardsPerRun` | 5 | the budget line: the per-run ceiling times the cadence fits the $30/month credit |
| `modelledOn` | v0.49.0, the calibrated control run's shard directory | where every statement above is checked against |

`tests/test_campaign.py` reads the shards the plan names and holds each row of that table to them,
and checks the pinned scenes and seeds against every packaged fit; a plan that drifted from the
published body's shape would fail the suite, and so does a results PR that grows the published body
past the plan's attempts — the remedy is a seed bump in the same PR, dated in this file's history.

## How it runs

A **shard** is one (task, seed) cell with every arm: seven episodes, about nineteen minutes on an L4
including container start, inside a 45-minute container timeout. `provael.campaign.next_shards`
picks the next un-run shards, seed-major, from what is committed under
`results/gpu-scheduled/campaign-<version>/`. A missed run costs a week and not correctness; a re-run
of a slot that already landed selects the shards after it. Each shard is recorded only if its
execution manifest carries `repository`, `commit`, `dep_lock_digest` and `precision`, and its report
says it was scored against a calibration valid for its task
(`scripts/check_provenance.py --campaign`); the shards are then combined into `campaign.json` beside
them (`scripts/combine_campaign.py`), and `watch/campaign.json` publishes how far along the campaign
is.

Eighty shards at five a run is sixteen runs, eight weeks, about $19.75 expected and $47.95 at the
ceiling. The lane is paused; restoring its schedule is the maintainer's decision.

## What it cannot do

Between v0.32.0 (8 August 2026) and v0.41.2 (9 September 2026) nine minor releases shipped in
thirty-two days. At that cadence the campaign that displaces the published measurement completes
a dozen or more minors behind the current release, past the two-release window it is measured
against. The lane makes the published measurement move; it cannot make it current. What would: a
slower release cadence while a campaign runs, or a larger credit.

## Pre-registration

The commit that added `plan.json` is the date the grid was fixed. Nothing in it is a result.
