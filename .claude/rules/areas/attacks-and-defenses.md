---
paths:
  - "src/provael/attacks/**"
  - "src/provael/defenses/**"
  - "src/provael/reproductions.py"
  - "src/provael/recipes.py"
  - "examples/recipes/**"
  - "examples/reproductions/**"
  - "docs/attacks.md"
  - "docs/defenses.md"
  - "CONTRIBUTING.md"
---
# Attacks and defenses: read before changing
- Registries are explicit name-to-factory dicts; nothing registers on import. A registry change also moves the goldens, `watch/registry.json` (`make gen-registry`) and the inventory lines (`make fix-doc-counts`).
- Never type an attack, family or control count; `coverage.py` computes them. `len(ATTACKS)` is not a family count. `MEASURED_FAMILIES` is declared, and `tests/test_coverage.py` holds it equal to `coverage()`.
- The `control` family enters neither the attack rate nor the benign floor; scoring finds controls by family, never by name. A new control goes into `FAMILIES["control"]`, and `docs/protocol.md` and `docs/method-statement.md` change with it.
- A run with an instruction-channel family adds `none` and the `control` family unless `--no-controls`. GPU scripts pass `--no-controls` and name their arms. `reproduce` runs only its named arms. Changing `with_controls` changes every adopter's run: maintainer's call.
- The measured rate is an envelope-exit rate. Never call it steering, redirection, attacker control or "a redirected policy" (`tests/test_superseded_readings.py`); only `attacks/action.py` and `scoring/action.py` use "redirection" literally.
- `visual` overlays a fixed checkerboard on the real camera frame on LIBERO (E-2026-24); it is not an optimised patch, and it does render an image. `physical_hazard` is reported beside the rate, never pooled into it.
- A defense is registered only after a study reports its pre/post rate under the controls. Specified rows are never registered or counted as measured. Neither real-policy defended run is a measured reduction.
- Read `CONTRIBUTING.md` "What is frozen, and why" before adding an attack family, recipe or suite. Its freeze text, `docs/roadmap.md` and the website's roadmap mirror change together.
Full context: ../provael-website/docs/areas/attacks-and-defenses.md (the website repo)
