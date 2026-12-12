---
paths:
  - "src/provael/policies/**"
  - "src/provael/suites/**"
  - "src/provael/calibration.py"
  - "src/provael/workspace.py"
  - "src/provael/datasets/**"
  - "src/provael/plugins.py"
  - "src/provael/rosbridge/**"
  - "src/provael/vla_eval/**"
  - "scripts/adopt_calibrations.py"
  - "scripts/calibrate_zones.py"
  - "examples/remote-policy/**"
  - "pyproject.toml"
---
# Policies, suites and calibration: read before changing
- A backend is measured only when `MEASURED_POLICIES` / `MEASURED_SUITES` declare it with a committed run; tests hold both equal to `coverage()`. Status is declared, never probed from `results/` or `docs/` (not packaged). Everything else is scaffolding and is called that.
- On LIBERO the seed does not pick the scene; lerobot's reset counter does. Every result records `init_state`. Only `--pin-init-states` runs share scenes across arms and resume onto the same scenes.
- A calibration fit never reuses a scored run's seeds or starting scenes. `scripts/gpu_arm_plan.py` and `adopt_calibrations.py` hold the windows; do not restate them elsewhere.
- A file in `suites/calibrations/` is the predicate. Adopt only through `adopt_calibrations.py --write` (bytes unchanged). Read a fit's `kind` from the file. A LIBERO task with no fit is refused unless `PROVAEL_REQUIRE_CALIBRATED=0`.
- The lerobot pin moves by a validated run (CPU load, then the `repin` GPU stage), never a version-string edit (`SECURITY.md`). No allow-list is widened in a pin-move PR. CI never installs `[lerobot]`.
- Loading fails closed. Preflight refusals raise; `PROVAEL_OVERRIDE_PREFLIGHT` never reaches the `pi05_base` refusal or the frame check. `trust_remote_code=True` goes to lerobot only when the integrity check refused and `PROVAEL_TRUST_CHECKPOINT_CODE=1` is set.
- `remote` refuses the suite's raw main frame (taken before any attack). `onnx` never resizes a frame and refuses external data outside the model's folder.
- Plugins, `rosbridge`, the vla-eval proxy and `ros-audit` never enter a coverage count, and are `adapter-smoke` at most. The proxy and `ros-audit` never write `report.json` or a rate. `ros-audit` only subscribes.
Full context: ../provael-website/docs/areas/policies-suites-and-calibration.md (the website repo)
