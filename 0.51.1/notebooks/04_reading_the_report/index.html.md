<!-- Generated at build time from notebooks/04_reading_the_report.ipynb by scripts/docs_hooks/notebooks.py. Edit the notebook, not this page. -->

# 04 · Reading the report — SARIF, scorecard, compliance, OSCAL, AVID

!!! info "Rendered from `notebooks/04_reading_the_report.ipynb` without running it"
    The notebook is stored without outputs, so none are shown: run it to see them.
    [Open in Colab](https://colab.research.google.com/github/provael/provael/blob/main/notebooks/04_reading_the_report.ipynb) (needs a Google account) ·
    [Launch on Binder](https://mybinder.org/v2/gh/provael/provael/main?labpath=notebooks%2F04_reading_the_report.ipynb) (no account) ·
    [View the notebook on GitHub](https://github.com/provael/provael/blob/main/notebooks/04_reading_the_report.ipynb)

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/provael/provael/blob/main/notebooks/04_reading_the_report.ipynb)

One run; every evidence format Provael emits.

```python
%pip install -q provael
!provael attack --recipe full-sweep --out runs/scan
```

```python
!provael report --in runs/scan --format scorecard --threshold 0.5   # one-page verdict
!provael report --in runs/scan --format sarif --out provael.sarif   # GitHub code scanning
!provael report --in runs/scan --format compliance --out report.compliance.md
!provael report --in runs/scan --format oscal --out report.oscal.json   # NIST OSCAL
!provael export --in runs/scan --format avid --out report.avid.json     # AVID record
```

SARIF lands in GitHub/GitLab/Azure code scanning and DefectDojo/SonarQube; OSCAL feeds GRC tooling; AVID makes the result citable. See [docs/compliance/index.md](https://github.com/provael/provael/blob/main/docs/compliance/index.md).
