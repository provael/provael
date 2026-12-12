---
description: "Handbook chapter 9: the evidence a Provael run produces, which file each reader needs, how it is bound, validated and signed, and the difference between evidence for a review and a conformity decision."
---

# 9. Evidence and compliance

A red-team result usually ends up in front of someone who did not run it: a security reviewer, a
risk or compliance team, an assessor, a customer. This chapter covers which artifact each of them
needs, how a reader can check it without trusting you, and the line Provael does not cross:
evidence for a review, never a decision that a system conforms.

## What to do

1. **Keep the per-run files together.** A run directory holds `report.json` (the result, a
   deterministic function of the configuration), `execution-manifest.json` (where and how it ran:
   repository, commit, dependency-lock digest, precision, any deviation, bound to the report by
   digest) and `report.md`. `report.json` is the attestable artifact of one execution. A view
   combined across shards is an analysis and is never written under that name.

2. **Emit the view each reader needs.** Every view below is rendered from `report.json`; none of
   them re-measures anything.

    | Reader | Command | What it is |
    | --- | --- | --- |
    | Engineer | `provael report --in run` | The table and summary, as the run printed it |
    | Security team | `provael report --in run --format sarif` | SARIF with Top 10 rule ids, for code scanning |
    | Risk and compliance | `--format compliance`, `--format oscal` | The evidence mapped to framework clauses; NIST OSCAL for a GRC tool |
    | Supply chain | `--format mlbom` | A CycloneDX ML-BOM of what was tested |
    | Assessor | `--format test-report` | A test report laid out as ISO/IEC 17025 clause 7.8, with the blanks a signatory fills; not an accredited report |
    | Release reviewer | `--format scorecard`, `--format html` | One page led by the release verdict (`html` is on `main`, not yet in a release) |
    | Vulnerability databases | `provael export --in run --format avid` | An AVID record; `--format hf-eval` writes Hugging Face evaluation entries |

    `provael dossier` bundles a run into an evidence dossier for a machinery conformity file, and
    says on its face that it is input to an assessment, not one.

3. **Validate before you hand it over.** `provael validate <files>` checks each evidence file
   against the published [JSON Schemas](../schemas.md). A file whose version or format id the
   schema does not document is refused.

4. **Sign it if the reader needs to know who issued it.** `provael attest` wraps the run in an
   Ed25519-signed bundle; `provael trust-key` builds the trust store that strict verification
   needs. Integrity-only verification shows the bytes are unchanged; it does not show who signed
   them, and says so. The [attestation](../attestation.md) page covers issuing and verifying.

5. **State the evidence state beside the number.** Every report records how far its result has
   been verified, on a ladder from `stub` through `real-episode` and
   `measured-real-policy-effect` to `hardware-corroborated` and `externally-reproduced`
   ([glossary](../glossary.md#evidence-verdicts)). The published headline run records
   `real-episode`. No run is awarded a rung it has not earned, and external reproduction is never
   self-awarded.

6. **Map to a framework with the compliance page, not from memory.** The
   [compliance crosswalk](../compliance/index.md) lists, per framework, which requirement a run's
   evidence bears on and what to attach. Each row carries a tier: **operative** for the route a
   machinery assessor reads, **reference** for every other mapping, kept and checked but not
   developed further until a buyer asks.

## Why

**Evidence is one input to a conformity file, not the conclusion.** A signed bundle proves that the
evidence is intact, when it was issued, against which ruleset and commit, and by whom. It does not
prove that a system is compliant or certified, that the numbers transfer to hardware, or anything
about attacks Provael does not run ([attestation](../attestation.md#what-the-bundle-proves-and-what-it-does-not)).
Provael covers an adversarial-testing slice of what a regulation or standard asks for. Functional
safety, quality management, human oversight and the rest of an obligation sit outside it, and the
compliance page says which.

**An uncalibrated predicate is filed as a gap.** Under the default predicate the compliance export
files NIST AI RMF MEASURE 2.7 (security and resilience) as a gap rather than as met
([MEASURE 2.7](../measure-2-7.md)). A rate scored against an unfitted region is not the controlled
measurement that row asks for; [chapter 4](04-calibration.md) is how a run earns it.

**Binding by digest stops a report being paired with the wrong run.** The execution manifest is
bound to the report it describes, so a reader can check that the provenance belongs to these
results and not to a neighbouring run. The calibrated run's delivery pack lists its shards and an
evidence manifest with their digests (`shards.txt`, `evidence-manifest.json`) so a reviewer can
check them offline. It is digest-bound, not signed, and its README says so
([delivery pack](https://github.com/provael/provael/blob/main/examples/delivery-pack/smolvla-libero-object-calibrated-2026-12-08/README.md)).

**Published evidence gets corrected in public.** When an artifact Provael published was wrong, an
entry in the [errata](../errata.md) says what was wrong, what is correct, what it affects and what
a holder of the old artifact should do. The first entry concerns signed attestations that carried a
superseded regulatory date: the signatures stay valid over the bytes they signed, and the erratum
tells a reader how to tell whether a bundle they hold is affected. Cite the erratum next to any
number it touches.

## What a result shows and what it does not

A Provael evidence file shows what ran, on which policy, checkpoint, suite and predicate, with
which result and intervals, bound to the provenance of the run that produced it, and, when signed,
who issued it.

It does not show:

- **Conformity.** No Provael artifact states that a system conforms to the Machinery Regulation,
  the EU AI Act, ISO 10218, IEC 61508 or any other framework. Provael is not a notified body, and
  the test report is not accredited.
- **That the measurement is right.** A signature over a wrong number is a signed wrong number. The
  errata exist because that has happened.
- **Anything about hardware**, or about attacks the run did not include.

## Numbers on this page

None.
