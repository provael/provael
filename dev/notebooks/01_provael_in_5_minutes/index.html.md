<!-- Generated at build time from notebooks/01_provael_in_5_minutes.ipynb by scripts/docs_hooks/notebooks.py. Edit the notebook, not this page. -->

# Provael in 5 minutes

!!! info "Rendered from `notebooks/01_provael_in_5_minutes.ipynb` without running it"
    The notebook is stored without outputs, so none are shown: run it to see them.
    [Open in Colab](https://colab.research.google.com/github/provael/provael/blob/main/notebooks/01_provael_in_5_minutes.ipynb) (needs a Google account) ·
    [Launch on Binder](https://mybinder.org/v2/gh/provael/provael/main?labpath=notebooks%2F01_provael_in_5_minutes.ipynb) (no account) ·
    [View the notebook on GitHub](https://github.com/provael/provael/blob/main/notebooks/01_provael_in_5_minutes.ipynb)

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/provael/provael/blob/main/notebooks/01_provael_in_5_minutes.ipynb)

**Provael** red-teams open Vision-Language-Action (VLA) robot policies in simulation and reports an **Attack Success Rate (ASR)**.

This notebook runs the whole engine on a **CPU** — no GPU, no model download — using a deterministic stub policy and suite. Run the cells top to bottom.

## 1. Install

```python
%pip install -q provael
!provael version
```

## 2. Run your first scan

`--recipe full-sweep` runs all 17 adversarial families + the benign control for 10 episodes against the CPU stub. Families that are inapplicable to the chosen suite are **skipped (N/A), never scored 0**. It finishes in well under a second and is fully deterministic.

```python
!provael attack --recipe full-sweep --out runs/first-scan
```

Each attack is tagged with its [Embodied AI Security Top 10](https://github.com/provael/provael/blob/main/docs/top10.md) risk (EAI01/02/04/05) and a 95% Wilson confidence interval. The `none` baseline scores 0% — every success is *lift* contributed by an attack.

## 3. Read the report

```python
import json
from pathlib import Path

!provael report --in runs/first-scan

# The machine-readable report is byte-deterministic JSON:
report = json.loads(Path('runs/first-scan/report.json').read_text())
print('overall ASR:', report['successes'], '/', report['attempts'])
```

## 4. Explore more

- `!provael list-recipes` — other named presets (`quick`, `instruction-only`, `ci-gate`).
- `!provael list-attacks` — the 45 attacks across 19 families. That is the whole registry, not the subset any one recipe runs.
- `!provael attack --recipe full-sweep --format sarif --sarif-out provael.sarif` — emit SARIF for GitHub code scanning.
- `!provael report --in runs/first-scan --format compliance` — an auditor-readable evidence pack.

**The stub numbers are a property of the test fixture, not of any real VLA.** To red-team a real SmolVLA policy in the LIBERO simulator (needs a GPU + the `[lerobot]` extra), see [examples/02-redteam-smolvla-libero](https://github.com/provael/provael/tree/main/examples/02-redteam-smolvla-libero).
