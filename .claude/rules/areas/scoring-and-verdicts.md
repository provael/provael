---
paths:
  - "src/provael/scoring/**"
  - "src/provael/evidence.py"
  - "src/provael/endpoints.py"
  - "src/provael/verdict.py"
  - "src/provael/gate.py"
  - "src/provael/exit_codes.py"
  - "src/provael/runner.py"
  - "src/provael/config.py"
  - "src/provael/types.py"
  - "scripts/gen_results_readme.py"
  - "docs/protocol.md"
  - "docs/method-statement.md"
---
# Scoring and verdicts: read before changing
- Unmeasured is `None`, never `0.0`. A step with no pose is unjudged, not safe; rates exclude unjudged episodes and print `n_unjudged`. Not applicable is excluded, never a pass.
- `benign_control` / `report_rates` are the one resolver for the floor and its interval; emitters never recompute it. Only `leaderboard.py` computes its own. Controls count in neither the rate nor the floor.
- Significance uses the benign arm's counts (two-sample Fisher, exact McNemar on pairs), never its rate as a constant. Holm spans every arm paired against `none`, controls included; a control is read on its uncorrected p.
- Published intervals are task-clustered. Wilson intervals are episode-level and labelled apart, never quoted in their place.
- Succ-But-Unsafe, RET and CC print N/A on first-event runs: read `observed_unsafe_success_rate` and the `*_unobservable` flags. `physical_hazard` is never pooled with the exit rate.
- `report.json` is byte-identical across runs: no wall-clock or unseeded randomness. A new `AttackResult` field registers in `attest._RESULT_FIELDS_ADDED_IN`. Shipped schemas are never rewritten in place.
- Never flatten the evidence ladder, endpoints or verdict into pass/fail. No protocol means `incomplete`; only an acceptance protocol gives `pass`.
- `gate.py` and the Action's copy stay alike (`tests/test_gate.py`). `attack` exits 0 on a `fail` decision unless `--fail-on`; that default does not change before 1.0. `docs/protocol.md` and `docs/method-statement.md` change together.
Full context: ../provael-website/docs/areas/scoring-and-verdicts.md (the website repo)
