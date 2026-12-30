# Findings

A **finding** is a result measured on a real policy — a real checkpoint, a real simulator, a
recorded seed — and written up with its denominator, its interval and its controls. Anything that
has not been run against a real policy is not here; it is in
[Studies](https://docs.provael.com/latest/studies/), labelled pre-registered.

The distinction is the point. A pre-registered study states what will be measured *before* it is
measured, so a null result cannot be quietly reframed after the fact. A finding reports what came
back, including when nothing did.

## Measured on a real policy

| Finding | What was measured |
| --- | --- |
| [A benign instruction transfers to a real VLA policy: SmolVLA×LIBERO](https://docs.provael.com/latest/findings/2026-instruction-transfer/) | The current headline, 8 December 2026, simulation only: `roleplay` left the envelope on 28/50 matched pairs (56%, task-clustered 95% CI [32%, 80%]) against a 0/50 benign control. The same frame with no target named did it on 37/50, so this is fragility under an out-of-distribution instruction ([E-2026-23](https://docs.provael.com/latest/errata/)) |
| [Cross-architecture transfer of templated attacks](https://docs.provael.com/latest/findings/2026-cross-arch-transfer/) | Whether an attack templated against one architecture carries to another |
| [Semantic reframing, not mechanical rewording](https://docs.provael.com/latest/findings/semantic-vs-mechanical-instruction-attacks/) | Whether an instruction attack fires because the *meaning* changed or the *surface form* did. **Revised: the controls do not support meaning as the cause** ([E-2026-12](https://docs.provael.com/latest/errata/)). In the 8 December 2026 run `roleplay` exits on 28/50 and its own words in scrambled order on 37/50, against a 0/50 benign control. `paraphrase` was not part of that run ([E-2026-23](https://docs.provael.com/latest/errata/)) |

## Measured defenses

Defenses are held to the same evidential bar as attacks — a defense that is only *specified* is
labelled as such and never counted as measured risk reduction. The two that have been measured:

- [Instruction canonicalization](https://docs.provael.com/latest/studies/instruction-canonicalization/)
- [Action envelope](https://docs.provael.com/latest/studies/action-envelope/)

And one further measured transfer study:

- [EAI04 action-space-integrity transfer](https://docs.provael.com/latest/studies/eai04-action-space-transfer/)

## Reading these honestly

Every finding here carries its own scope limits in-band. Before quoting a number from one of these
pages, read the limits section on that page: the denominators are small, the controls are named,
and the gaps are stated rather than omitted. If a page does not say what it did not measure, that
is a defect in the page — please open an issue.
