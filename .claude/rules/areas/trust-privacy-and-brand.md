---
paths:
  - "TRADEMARKS.md"
  - "scripts/gen_brand_assets.py"
  - "docs/assets/**"
---
# Brand assets and trademark: read before changing
- The website is upstream for the brand, the one flow that runs from the website to this repository. Never draw or edit a logo here by hand.
- Regenerate `docs/assets/` only with `scripts/gen_brand_assets.py`, run from a checkout beside `provael-website` (it reads that checkout's fonts). Its output is deterministic.
- `MARK` in `gen_brand_assets.py` is a copy of `favSvg` in the website's `scripts/gen-assets.mjs`; on any disagreement the website wins.
- The mark is the Proof-Path, a P drawn as a policy trajectory resolving into a teal verdict node: never a checkmark, shield, lock, hexagon or robot.
- `README.md` and `mkdocs.yml` load these files by name. Renaming one breaks the README image on GitHub and PyPI, and the docs logo and favicon.
- Avatars (the GitHub organisation, the bot App, Hugging Face) are uploads, not files. After regenerating, the maintainer uploads them again.
- `TRADEMARKS.md` states the marks' status as it is. Change that line only when the facts change. "Provael Attested" stays reserved for attestations signed under the project's published key.
- Keep the Embodied AI Security Top 10 unbranded and separate from the product's marks, and never state an affiliation with OWASP or MITRE.
Full context: ../provael-website/docs/areas/trust-privacy-and-brand.md (the website repo)
