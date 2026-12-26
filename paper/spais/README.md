# SPAIS @ CoRL 2026 — four-page submission (draft 1 on the CoRL template, 21 September 2026)

Deadline **1 October 2026 AoE** (OpenReview due 2 Oct 11:59 UTC); up to 4 pages excluding references,
double-blind, non-archival, on the **CoRL 2026 anonymized template** — `corl_2026.sty` and
`corlabbrvnat.bst` here are the unmodified files from the template zip the CFP links
(spais-ws.org/cfp → "CoRL 2026 (anonymized)", downloaded 21 September 2026). With no package option
the style produces the submission form: line numbers, the "Submitted to the 10th Conference on Robot
Learning (CoRL 2026). Do not distribute." footnote, and the template's own anonymous author block.
Topic: Evaluation & Red-Teaming; the CFP welcomes rigorous negative results, replications and
open-source tooling. OpenReview venue: `robot-learning.org/CoRL/2026/Workshop/SPAIS`; notification
17 October 2026.

Draft 1 (21 September 2026) fills the 14 September skeleton from the committed runs under
`results/`; the source directory behind each table is named in a comment at the top of `paper.tex`
(never in the PDF), and nothing is typed from memory. No `\todo{}` remains. On the CoRL template it
compiles to four pages including references (the body ends on page 4, so the "4 pages excluding
references" rule holds with margin) and passes `check_anonymity.sh` — the style writes a proceedings
`pdfsubject`, an "Anonymous Submission" `pdfauthor` and the `\keywords` line into `pdfkeywords`, and
`paper.tex` clears all four after the style so the gate's empty-metadata rule still holds.

Submitted to SPAIS@CoRL 2026 on OpenReview before the deadline as submission #35; not accepted,
notified 17 October 2026. The committed `paper.pdf` was last rebuilt in
d54c965 (#299, 27 September 2026). The calibrated predicate is not in the submitted paper: its
re-fit was due 24 October 2026 and missed that date, then missed 14 November 2026; it was delivered
8 December 2026 (#136), and the calibrated result is published in `docs/errata.md`, E-2026-23
(`roleplay` 28/50 against a 0/50 floor). `paper.tex` stays the submitted text and keeps the
14 September 2026 figures under the default box.

`paper.tex` gained the E-2026-19 sentences on the scene pairing on 7 November 2026, after submission.
The committed `paper.pdf` is still the submitted build, so rebuild it before the arXiv posting.

Build (needs `tectonic`): `tectonic -X compile paper.tex && ./check_anonymity.sh`

On 26 December 2026 `paper.tex` was corrected for E-2026-26: the bit-flip sentence, the prompt's
target, the count of arms that do not apply, and task success on the further suites. `paper.pdf` is
still the submitted build and has the old text.
