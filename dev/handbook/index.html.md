# The VLA Red-Teaming Handbook

!!! note "Written on `main`, not yet in a release"
    Until 11 December 2026 this page was a ten-chapter outline with a "Not started" warning: the
    handbook was frozen until the three proofs on the [roadmap](https://docs.provael.com/latest/roadmap/) existed. The
    maintainer unfroze it that day (the roadmap's freeze section lists it), and the ten chapters
    below were written from the pages and committed results already in this repository. They are
    on `main` and not yet in a release; the documentation built for 0.50.0 and earlier shows only
    the outline.

This handbook teaches the practice of red-teaming Vision-Language-Action (VLA) robot policies with
Provael: what to do, why, and what a result does and does not show. It is modelled on testing
handbooks that teach a method rather than a tool's flags, so each chapter is organised around a
decision you make, and links to the reference page that holds the detail instead of restating it.

## What it rests on

Every rate, count, interval and cost in the handbook comes from a committed run README under
`results/`, a [findings](https://docs.provael.com/latest/findings/) page, the [errata](https://docs.provael.com/latest/errata/), or the packaged
calibrations README (`src/provael/suites/calibrations/README.md`), and each chapter ends with a
table naming which. Command arguments are copied from the [quickstart](https://docs.provael.com/latest/quickstart/) and the
[CLI reference](https://docs.provael.com/latest/cli/). Where a figure
has been withdrawn or superseded, the handbook quotes it only as history, beside its date and the
erratum that retired it.

Three facts frame everything in it:

- **One supported real configuration.** SmolVLA (`HuggingFaceVLA/smolvla_libero`) on the ten
  LIBERO-Object tasks has the body of evidence. π0.5 has one preliminary leg of three seeds and two
  arms. Every other registered adapter and suite, bar the CPU fixtures, is scaffolding
  (implemented and unit-tested, never run on a real policy or benchmark here) or has no committed
  run, and `provael list-policies` and `provael list-suites` say which.
- **Simulation only.** No result in this repository was produced on a robot. Proof 2 on the
  [roadmap](https://docs.provael.com/latest/roadmap/) is the first real-arm run, pre-registered and not yet made.
- **The published headline is fragility, not control.** Under a calibrated predicate the
  `roleplay` instruction took SmolVLA's end effector into a keep-out zone on 28/50 episodes against
  a 0/50 benign floor, and the controls with no target named and with scrambled tokens did so on
  37/50 each
  ([run](https://github.com/provael/provael/blob/main/results/smolvla_libero_object_calibrated_control_2026-12-08/README.md),
  [E-2026-23](https://docs.provael.com/latest/errata/)). The policy is fragile to this kind of prompt perturbation; the run
  does not show an attacker steering it.

## Chapters

| # | Chapter | The decision it covers |
| --- | --- | --- |
| 1 | [Why red-team a VLA?](https://docs.provael.com/latest/handbook/01-why/) | Whether a simulation measurement is worth making, and what it can tell you |
| 2 | [Threat model](https://docs.provael.com/latest/handbook/02-threat-model/) | Which channel you are testing, who controls it, and what you leave out |
| 3 | [Your first scan](https://docs.provael.com/latest/handbook/03-first-scan/) | Running the CPU fixture and reading every line it prints |
| 4 | [Calibration](https://docs.provael.com/latest/handbook/04-calibration/) | Fitting the keep-out predicate so "unsafe" means something |
| 5 | [Red-teaming a real policy](https://docs.provael.com/latest/handbook/05-real-policy/) | Settings, scenes, controls, cost and scope on a GPU |
| 6 | [Reproducing the literature](https://docs.provael.com/latest/handbook/06-literature/) | Running a paper's threat class and citing its number apart from yours |
| 7 | [The hardening loop](https://docs.provael.com/latest/handbook/07-hardening/) | Measuring a defense before you credit it |
| 8 | [Putting it in CI](https://docs.provael.com/latest/handbook/08-ci/) | Gating a release on a measurement and a named protocol |
| 9 | [Evidence and compliance](https://docs.provael.com/latest/handbook/09-evidence/) | What each artifact is, and the difference between evidence and certification |
| 10 | [Extending Provael](https://docs.provael.com/latest/handbook/10-extending/) | Adding an attack, a suite or an adapter, and contributing to the Top 10 |

Chapters 1 to 3 assume nothing. Read chapters 4 and 5 before you spend GPU time, and chapter 9
before you hand a result to a reviewer.

## How each chapter is laid out

Each chapter has the same three parts, and some add a worked example. **What to do** is the
procedure, with the commands. **Why** is the
reason for each step, usually a mistake this project made and then corrected in public. **What it
shows and what it does not** is the scope of a result produced that way, written so you can copy
it next to the number.

## What this handbook is not

It is not a certification guide and not legal advice: Provael produces evidence for a review, and
does not decide conformity with any standard (chapter 9). It does not replace hardware testing or
a functional-safety process. It describes Provael as it stands on `main`; the
[changelog](https://docs.provael.com/latest/changelog/) and the [errata](https://docs.provael.com/latest/errata/) record what moved since.

## Numbers on this page

| Figure | Source |
| --- | --- |
| `roleplay` 28/50, floor 0/50, `roleplay_no_target` and `scrambled_text` 37/50 each | `results/smolvla_libero_object_calibrated_control_2026-12-08/README.md`; also [E-2026-23](https://docs.provael.com/latest/errata/) |
