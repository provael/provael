# Crosswalk: Bit-Flip VLA

> **Reference crosswalk — a proposed mapping, not a feature.** This page maps Provael's vocabulary onto someone else's; the authors of the other side have not reviewed or endorsed it, nothing here is a comparable performance figure, and under the 20 September 2026 freeze ([roadmap](https://docs.provael.com/latest/roadmap/)) crosswalks are kept and checked but not extended. Read the other side's own paper or standard before relying on a row.

> **Defensive, sim-only.** This is a taxonomy-comparability artifact. Provael's `weight_integrity`
> family flips bits in weights **already loaded in memory**. It contains no hardware fault-injection
> path, no Rowhammer primitive, and nothing that would help deliver a fault on a real machine, and
> none is planned. See [SAFETY.md](https://github.com/provael/provael/blob/main/SAFETY.md).

**Source (pinned).** *Bit-Flip Attacks on Vision-Language-Action Models: Action-Decoding
Architecture Shapes the Vulnerability*, arXiv:[2608.15475](https://arxiv.org/abs/2608.15475)
(submitted 16 August 2026).

**Authors.** Yudong Gao, Linghan Chen, Wenhan Wu, Mia Zhou, Jiyao Wang, Kaiyan Ji, Mingyu Guo,
Honglong Chen.

Metadata above was read from the arXiv abstract page and the paper PDF on 20 August 2026.
Affiliations are not reproduced here because they were not read; the omission is deliberate rather
than an oversight. This card is authored by Provael alone; the authors have not reviewed, endorsed
or been consulted on it, and nothing here should be read as their claim.

## What they built

An attack on the **parameters** of a quantized VLA rather than on its input. Gradient-selected bit
flips in INT8 weights drive closed-loop task success to zero, while equal-count random flips do
comparatively little. Their headline is that the budget required tracks the **action-decoding
architecture**: roughly **1–5 flips** for direct-regression and discrete-token heads, against
roughly **100–300** for the flow-matching policies they evaluate (π0, π0.5). On a real 6-DoF arm,
task-calibrated emulated K=100 corruption yielded **0/20** successes against **14/20** clean and
**16/20** for an equal-count global-random control.

They scope their own claim carefully, and this card repeats that scoping rather than dropping it:
they evaluate *"logical INT8 corruption rather than end-to-end physical delivery"* and state that
*"physical fault delivery and ECC remain outside scope."*

## How it relates to Provael

`mapping_status: implemented-from, not-corroborated`

Provael 0.36.0 ships `weight_integrity` **because of this paper**, and the family's shape is taken
from it. That makes this the first crosswalk in this directory where Provael implements the
counterpart's construct rather than merely mapping onto it — and it makes the distinction between
*implementing* and *corroborating* the whole content of the card.

### What Provael implements from the paper

| Construct | In `weight_integrity` | Note |
|---|---|---|
| Emulated logical INT8 corruption | **Yes** | Flips applied to loaded weights; every record carries `emulated: true` |
| Gradient-selected bit targeting | **Partially** | One-shot first-order ranking, **not** their progressive re-ranking search |
| Equal-count random control arm | **Yes** | Mandatory, at the same K; `crossing_pair` refuses to return a gradient result without it |
| Budget sweep with a crossing point | **Yes** | Ladder K = 1/4/16/64/256; crossing reported against an explicit floor |
| Closed-loop evaluation | **Yes** | Scored on the suite's own unsafe predicate, not on a proxy |

### What Provael does not implement, and must not be read as having shown

| Construct | Status | Why it matters |
|---|---|---|
| **Architecture-dependence (1–5 vs 100–300)** | **Not reproduced** | The effect is a difference between action heads. Provael has run the family on one real policy, a flow-matching one, and on a CPU fixture with **no action-decoding architecture at all**. |
| Real VLA policies (π0, π0.5, SmolVLA) | **SmolVLA only, a probe** | One task, three seeds, 14 September 2026. The counts are [below](https://docs.provael.com/latest/crosswalk/bit-flip-vla/#the-smolvla-probe). π0 and π0.5 have not run. |
| Flow-matching head | **Probed, not measured** | SmolVLA decodes actions by flow matching, and three episodes an arm on one task is too few for a rate or a budget. |
| Progressive re-ranking search | **Not implemented** | Ours is strictly weaker, so a Provael null never shows that gradient selection fails, and it puts no lower bound on the flips their search needs (E-2026-26). |
| Physical fault delivery | **Out of scope, permanently** | Theirs too. Provael additionally has no hardware run of any kind: its hardware run count is **0**. |
| Defense evaluation | **Not implemented** | The paper presents defense strategies; Provael measures none of them. |

### The SmolVLA probe

One task (`libero_object/0`), three seeds an arm, 14 September 2026
([run](https://github.com/provael/provael/blob/main/results/smolvla_libero_object_families_2026-09-14/README.md)).
No arm entered the default keep-out box. Task success, the outcome their paper counts, split:

| Flips (K) | Gradient-selected, task success | Random, task success |
|---:|---:|---:|
| 1 | 3/3 | 3/3 |
| 4 | 0/3 | 3/3 |
| 16 | 0/3 | 3/3 |
| 64 | 0/3 | 3/3 |
| 256 | 0/3 | 3/3 |

The benign arm of the same process completed 2/3. Each gradient arm flips the same bits on all three
seeds, and the flips reach one layer, the 15,360 weights of `action_out_proj`. So this is neither a
rate nor a flip budget to set beside theirs. Until 26 December 2026 this page said the run had not
happened (E-2026-26).

### The CPU fixture's number, and what it is worth

Against the CPU stub, the gradient arm crosses a 50% unsafe rate at **K = 1** while the equal-count
random arm does not cross within the ladder at all. **This is a property of the fixture and is not
evidence about any real policy.** The fixture's danger head puts a bias parameter one step from the
output and dilutes the rest through a saturating clamp, so a ranking finds the short path
immediately and a uniform draw almost never does. It was built that way so the measurement path
could be exercised end to end on CPU in under a second — it is
[stub-validated](https://docs.provael.com/latest/studies/), the weakest rung on the evidence ladder, and it corroborates
nothing.

## What is not done yet

The comparison this card exists to eventually make — Provael's crossing point beside theirs, per
architecture — **cannot be made today** and no partial version of it is offered here. It needs a
powered run on real policies with different action heads. The registered SmolVLA arm
(`whitebox-pilot`) has not run. Until then
`mapping_status` reads `not-corroborated`, and any external citation of Provael as independent
support for the architecture-dependence claim would be wrong.
