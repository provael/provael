---
paths:
  - "src/provael/compliance.py"
  - "src/provael/crosswalk.py"
  - "src/provael/eai.py"
  - "docs/compliance/**"
  - "docs/crosswalk/**"
  - "docs/standards/**"
  - "docs/top10.md"
  - "docs/top10-rfc.md"
  - "results/crosswalk/**"
  - "tests/test_regulatory_consistency.py"
  - "tests/test_eai.py"
---
# Compliance, crosswalks and EAI: read before changing
- Compliance output is evidence, not certification. Each row is `evidence-present` (printed as "possible input") or `gap` for that run, carries the `predicate` it was scored under, and computes no SIL or Performance Level.
- A row tied to named EAI families stays a gap unless every one of those families ran.
- Reference-tier frameworks get no new rows, crosswalks or emitters. Do not add ISO 12100 or ISO/IEC TS 22440 as rows.
- The harmonised list under the Machinery Regulation is Implementing Decision (EU) 2026/2813 (OJ L, 31.12.2026, applies from 20 January 2027). Name a standard from it only with the restrictions its entry prints. Among other points, EN ISO 10218-1:2025 and -2:2025 exclude 1.1.9 and the self-evolving points of 1.2.1, and EN ISO 13849-1:2023 excludes those points of 1.2.1. Nothing may say Provael gives a presumption of conformity.
- Regulatory dates live only in `attest.REGULATORY_CLOCK`, at the precision a source verified. A change there changes signed bytes and the attest ruleset, so it ships in a release.
- Never weaken a ban in `tests/test_regulatory_consistency.py` or grow its exemption list. Check every corrigendum before quoting EU text; the consolidated HTML can print uncorrected wording.
- Keep the four `EaiCoverage` states distinct. ATLAS tactic names come from the newest `dist/v6/ATLAS-YYYY.MM.yaml`, never the legacy `dist/ATLAS.yaml`. Never edit `docs/standards/atlas-submission-2026-08-08.yaml`.
- A crosswalk never compares Provael's figure with a published one (`not_comparable_to_published_figures`). The EAI Top 10 stays labelled a draft, not affiliated with OWASP or MITRE.
Full context: ../provael-website/docs/areas/compliance-crosswalks-and-eai.md (the website repo)
