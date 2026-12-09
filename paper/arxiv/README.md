# arXiv preprint (proof 3): draft and upload pending

This is the de-anonymised paper that proof 3 on the [roadmap](../../docs/roadmap.md) uploads to
arXiv. It reports proof 1, the calibrated re-run ([#136](https://github.com/provael/provael/issues/136)):
the ten per-task keep-out fits and the re-run of the attack and its four controls under them, both
measured with release 0.49.0 and published in 0.50.0 ([E-2026-23](../../docs/errata.md)). The
readings of each outcome were written before the re-run and are unchanged; the results section says
which of them the data select.

It is archival and has no page limit, so it uses the plain `article` class. The SPAIS four-pager in
[`../spais/`](../spais/) stays as submitted.

## What is still pending

Every placeholder renders in bold red, so a PDF built from this source cannot pass for the
finished paper. `make check` counts the lines that still use one, and fails until none is left.
Three lines are left:

- `\pending{...}` on three lines, each a measurement proof 1 did not make. The `declarative_text`
  stage (Section 4.1) and the $\pi_{0.5}$ leg (the setup and the results). Each is filled by its
  run, or by a sentence saying it was not run and why. The $\pi_{0.5}$ leg needs a fit of its own:
  a fit binds one checkpoint, so SmolVLA's fits would score it with an invalid binding.

Then the maintainer's arXiv endorsement, the upload itself, and the arXiv ID into `CITATION.cff`
and `README.md`. The PDF builds (`make`, checked 9 December 2026), with the three placeholders in
red.

## Where every number comes from

`paper.tex` opens with a `% Sources` block. Results come from four committed results READMEs (the
uncalibrated headline, its controls run, the preliminary $\pi_{0.5}$ leg and proof 1's calibrated
re-run, C1) and from the packaged calibrations README (`src/provael/suites/calibrations/README.md`,
C2), whose fit table is hand written and is held cell by cell to the fit files. Design parameters,
such as the 14/13/13 seed split and the 2.9% bound on 130 eval episodes, are named against the file
that defines them (D1 to D7). Each filled number carries a `%` comment naming its source.
`tests/test_paper_sources.py` holds every fraction in the body to one of those READMEs, as it does
for the SPAIS draft.

References are held the same way. Every `\bibitem` carries an arXiv ID or a URL that
`PRIOR_ART.md`, `docs/standards/published-asr-baselines.md` or a `docs/crosswalk/` page also
carries, and every `\cite` key has a `\bibitem`; `tests/test_paper_sources.py` fails on either.
SmolVLA and LIBERO went into `PRIOR_ART.md` on 9 December 2026, each checked against its arXiv
page, and LIBERO's venue against the NeurIPS 2023 proceedings.

The GPU-hours come from C1's notes (the re-run, about 11.6) and C2 (the fit, about 20.6, summed from
the run's per-shard elapsed lines); the dollar figures are those hours at the L4 rate
`scripts/gpu_arm_plan.py` prices with.

## Build

Needs [`tectonic`](https://tectonic-typesetting.github.io/), which fetches its TeX bundle (about
43 MB) on first use and caches it:

```
make          # compile paper.pdf
make check    # fail while any placeholder is still used
make clean
```

The compiled PDF is not committed: it would carry the red placeholders, and a stale committed PDF
is worse than none. A PDF is built and checked for leftover placeholders before upload.
