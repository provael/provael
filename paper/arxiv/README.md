# arXiv preprint (proof 3): draft, results pending

This is the de-anonymised paper that proof 3 on the [roadmap](../../docs/roadmap.md) uploads to
arXiv. It reports the calibrated re-run (proof 1, [#136](https://github.com/provael/provael/issues/136)),
so it cannot be finished before that run is committed. Everything else is written: the threat
model, the measurement design, the calibration fit and its binding, the setup, related work,
limitations, and the readings of each possible outcome, which were written before the re-run.

It is archival and has no page limit, so it uses the plain `article` class. The SPAIS four-pager in
[`../spais/`](../spais/) stays as submitted.

## What is still pending

Every placeholder renders in bold red, so a PDF built from this source cannot pass for the
finished paper.

- `\pending{...}`: a number or statement only proof 1 produces. The abstract, Tables 1 and 2
  (`\pendingcell`), the results paragraphs, the release used, the billed cost and the results
  directory names.
- The $\pi_{0.5}$ leg: run under its own fit, or stated as not run. A fit binds one checkpoint, so
  SmolVLA's fits cannot stand in for one.
- The `declarative_text` stage: run beside the re-run, or stated as not run.
- `\citeneeded{...}`: the LIBERO and SmolVLA papers. Neither is in the repository's citation
  sources (`PRIOR_ART.md`, `docs/standards/published-asr-baselines.md`, `docs/crosswalk/`), so
  both need adding there first, checked against their arXiv pages.
- The maintainer's arXiv endorsement and the upload itself, then the arXiv ID into `CITATION.cff`
  and `README.md`.

## Where every number comes from

`paper.tex` opens with a `% Sources` block. Results come from three committed results READMEs (the
uncalibrated headline, its controls run and the preliminary $\pi_{0.5}$ leg); design parameters,
such as the 14/13/13 seed split and the 2.9% bound on 130 eval episodes, are named against the file
that defines them (D1 to D6). `tests/test_paper_sources.py` holds every fraction in the body to one
of those READMEs, as it does for the SPAIS draft.

## Build

Needs [`tectonic`](https://tectonic-typesetting.github.io/), which fetches its TeX bundle on first
use:

```
make          # compile paper.pdf
make clean
```

The compiled PDF is not committed: it would carry the red placeholders, and a stale committed PDF
is worse than none. A PDF is built and checked for leftover placeholders before upload
(`make check` fails while any remains).
