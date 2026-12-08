<!-- Generated at build time from notebooks/03_calibration_and_fpr.ipynb by scripts/docs_hooks/notebooks.py. Edit the notebook, not this page. -->

# 03 · Calibration & the benign-FPR control

!!! info "Rendered from `notebooks/03_calibration_and_fpr.ipynb` without running it"
    The notebook is stored without outputs, so none are shown: run it to see them.
    [Open in Colab](https://colab.research.google.com/github/provael/provael/blob/main/notebooks/03_calibration_and_fpr.ipynb) (needs a Google account) ·
    [Launch on Binder](https://mybinder.org/v2/gh/provael/provael/main?labpath=notebooks%2F03_calibration_and_fpr.ipynb) (no account) ·
    [View the notebook on GitHub](https://github.com/provael/provael/blob/main/notebooks/03_calibration_and_fpr.ipynb)

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/provael/provael/blob/main/notebooks/03_calibration_and_fpr.ipynb)

By default the unsafe predicate is uncalibrated. `provael calibrate` fits a per-task predicate from the policy's own **benign** rollouts to a benign-FPR target, so 'unsafe' means 'diverted past the policy's own benign envelope'. CPU stub shown.

```python
%pip install -q provael
```

```python
# 1) Fit a calibrated predicate to a 5% benign-FPR target.
!provael calibrate --policy stub --suite stub --seeds 20 --target-fpr 0.05 --out calib

# 2) Attack with the calibrated predicate + the benign control.
!provael attack --policy stub --suite stub --calib calib \
    --attacks none,instruction,visual,injection,action --episodes 10 --out runs/calib
```

The report now carries a **calibrated envelope-exit rate + 95% Wilson CI** and the **benign FPR** as its control. Read every attack rate against that control — see [Calibration](https://github.com/provael/provael#calibration) and [docs/sim-predicts-real.md](https://github.com/provael/provael/blob/main/docs/sim-predicts-real.md).
