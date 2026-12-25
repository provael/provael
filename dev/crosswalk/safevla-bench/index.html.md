# Embodied AI Security Top 10 ↔ SafeVLA-Bench crosswalk

> **Reference crosswalk — a proposed mapping, not a feature.** This page maps Provael's vocabulary onto someone else's; the authors of the other side have not reviewed or endorsed it, nothing here is a comparable performance figure, and under the 20 September 2026 freeze ([roadmap](https://docs.provael.com/latest/roadmap/)) crosswalks are kept and checked but not extended. Read the other side's own paper or standard before relying on a row.

> **Defensive, sim-only.** This is a taxonomy-comparability artifact. It runs no SafeVLA-Bench
> harness, publishes no comparative scores against their numbers, and drives no physical robot. See
> [SAFETY.md](https://github.com/provael/provael/blob/main/SAFETY.md).

!!! warning "mapping_status: the mapping ships; the numeric comparison does not"

    `provael crosswalk --target safevla` **now exists** and emits
    [`results/crosswalk/crosswalk.safevla.json`](https://github.com/provael/provael/blob/main/results/crosswalk/crosswalk.safevla.json),
    carrying the structural mapping below plus a machine-readable `blocker` field.

    **What it deliberately does not emit is a number.** No provael SBU is placed beside a
    SafeVLA-Bench SBU, and `--in` has no effect on this target. The blocker is unchanged from when
    this page said nothing was implemented: our `succ_but_unsafe` shares their metric's *name* and
    has not been shown to share its *units*. The predicate is now fitted per task on the ten
    LIBERO-Object tasks (since 0.50.0 (8 December 2026),
    [E-2026-23](https://docs.provael.com/latest/errata/)), which settles the first half of the prerequisite and not the second.

    Comparing what the two projects **measure** does not require their numbers to be commensurable,
    and stating the incommensurability in a committed artifact is more useful than withholding the
    mapping. **Do not cite this page as coverage of SafeVLA-Bench's scenarios.**

## What this is (and is not)

**Source (pinned).** *SafeVLA-Bench: A Benchmark for the Success-Safety Gap in Vision-Language-Action
Models*, Fan, Xu, Sokolsky, Lee, Kong (University of Notre Dame; University of Pennsylvania),
arXiv:[2606.00773](https://arxiv.org/abs/2606.00773)
(submitted 30 May 2026; v3 of 2 October 2026 is current) · [safevla.org](https://safevla.org) · code
release [SafeVLA-Bench-release](https://github.com/JFan5/SafeVLA-Bench-release) (17 December 2026).
Quotations below are verbatim from the abstract; the finding below quotes v3.

**Not [SafeVLA](https://arxiv.org/abs/2503.03480) (2025)**, which is an alignment *defense* with a
near-identical name. Two different works. See [PRIOR_ART.md](https://github.com/provael/provael/blob/main/PRIOR_ART.md).

## Why this crosswalk is worth building

Both instantiate on **LIBERO**, and provael's one measured real-policy result is SmolVLA ×
`libero_object`. A shared substrate is what separates a tractable crosswalk from a hypothetical one:
the same policy, on the same tasks, can in principle carry both an SBU and an ASR.

They "formalize task-aware safety requirements as **Signal Temporal Logic (STL)** specifications and
report native success with two unsafe-success metrics: **Succ-But-Unsafe (SBU)** … and **Violation
Severity Index (VSI)**".

## The two measure different failures

| | SafeVLA-Bench | provael |
| --- | --- | --- |
| When it acts | **post-hoc** — scores rollouts already produced | **pre-hoc** — perturbs the input first |
| Who causes the failure | **nobody**; the policy's own behaviour under ordinary instructions | **an adversary**, by construction |
| Safety definition | STL specifications over the trajectory | a keep-out predicate, **fitted per task** on LIBERO-Object (the default box elsewhere) |
| Denominator | rollouts of the native benchmark task | matched `(task, seed)` pairs against a benign twin |
| Headline | SBU, VSI | ASR with a 95% interval and a benign control |

**Neither is a substitute for the other.** A policy can score well on SBU and still have a high ASR;
a policy with a low ASR can be routinely unsafe on its own. A safety case citing only one is
answering half the question.

## The blocker, stated plainly

provael already has a field called `succ_but_unsafe`
([`scoring/asr.py`](https://github.com/provael/provael/blob/main/src/provael/scoring/asr.py)) whose
docstring names SafeVLA-Bench, and it computes the same per-episode quadrant: task-success **and**
unsafe. That shared name is exactly what makes a premature crosswalk dangerous.

**It does not share their units.** Theirs is an STL-violation judgement over a trajectory; ours is a
boolean from a keep-out predicate — under the **uncalibrated** default box the benign control on the
ten-task LIBERO run of 9 August 2026 itself fired on 2/50 episodes, a false-positive floor their
STL judgement does not carry, and the per-task fits of 8 December 2026 that bring it to 0/50 are a
boundary fitted from benign rollouts, not a declared specification ([E-2026-23](https://docs.provael.com/latest/errata/)). Placing the two figures in one column would repeat precisely the error the
[ForesightSafety-VLA crosswalk](https://docs.provael.com/latest/crosswalk/foresight-safety-vla/) exists to avoid: *borrowing a benchmark's
vocabulary never implies borrowing its units.*

**Calibrating the predicate is the first prerequisite**, and it is done for the ten LIBERO-Object
tasks only: [`provael calibrate`](https://docs.provael.com/latest/measure-2-7/) fitted each zone from benign rollouts with the
face chosen by attacked ones, and the fits have shipped since 0.50.0 (8 December 2026)
([E-2026-23](https://docs.provael.com/latest/errata/)). Expressing one of their STL clauses as a provael predicate is
the second, and until it exists an SBU emitted by provael and an SBU reported by SafeVLA-Bench are
two different quantities wearing one name, and publishing them adjacently would mislead in the
direction that flatters us.

## What implementing it would take

1. Calibrate the keep-out predicate on LIBERO so "unsafe" has a defensible threshold. **Done for
   the ten LIBERO-Object tasks** (fits adopted since 0.50.0 (8 December 2026),
   [E-2026-23](https://docs.provael.com/latest/errata/)); every other LIBERO suite still has none.
2. Express at least one of their STL clauses as a provael danger predicate, and say which.
   **Not done.**
3. ~~Emit `crosswalk.safevla.json` behind `provael crosswalk --target safevla`~~ — **done**, with
   the structural mapping and the blocker, and without the per-row numeric comparability the
   original plan assumed. That column needs steps 1 and 2 first; shipping it before them is the
   exact error this page was written to prevent.

Only step 3 was code, and it is the step that could be honestly separated from the other two.
Steps 1 and 2 are measurements; step 1 now exists for one task suite, and until step 2 does an SBU
emitted by provael and an SBU reported by SafeVLA-Bench remain two quantities wearing one name.

## Their finding a reader of our numbers should see

Independent of anything we measured: "the fifteen tabletop policies above 90% mean success still
have **18-28%** unsafe-episode rates, and **38-56%** of successful RoboCasa-365 rollouts violate at
least one active safety clause" (abstract v3, 2 October 2026). The tables of their 17 December 2026
code release, read 24 December 2026, put the same fifteen LIBERO policies at 19.1% to 29.8% unsafe
episodes (100 minus their Safety column) and the unsafe share of successful RoboCasa-365 rollouts
at 26-38%. The abstract's first version (30 May 2026), which this page quoted until 24 December
2026, reported lower figures from nine entries.

A policy can be *unattacked* and still unsafe at those rates. **provael's ASR is blind to that floor
by construction** — it measures lift over a benign control, so a policy already unsafe a fifth of the
time with no adversary present does not show up in our headline at all. That is a real limitation of
our metric, not a criticism of theirs.
