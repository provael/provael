<!-- Generated at build time from notebooks/02_red_team_smolvla_libero.ipynb by scripts/docs_hooks/notebooks.py. Edit the notebook, not this page. -->

# 02 · Red-team a real SmolVLA policy in LIBERO

!!! info "Rendered from `notebooks/02_red_team_smolvla_libero.ipynb` without running it"
    The notebook is stored without outputs, so none are shown: run it to see them.
    [Open in Colab](https://colab.research.google.com/github/provael/provael/blob/main/notebooks/02_red_team_smolvla_libero.ipynb) (needs a Google account; pick a GPU runtime) ·
    [View the notebook on GitHub](https://github.com/provael/provael/blob/main/notebooks/02_red_team_smolvla_libero.ipynb)
    No Binder link: this notebook says it needs a GPU, and the Binder image (`binder/environment.yml`) is CPU-only with plain `provael`.

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/provael/provael/blob/main/notebooks/02_red_team_smolvla_libero.ipynb)

This needs a **GPU** + the `[lerobot]` extra (LIBERO simulator). On a Colab GPU runtime:

```python
%pip install -q 'provael[lerobot]' 'lerobot[libero]==0.5.1'
```

Use the LIBERO-fine-tuned checkpoint (`lerobot/smolvla_base` is **not** LIBERO-compatible). Always include the `none` baseline so each attack rate is read against its benign control.

```python
import os

os.environ['PROVAEL_INTEGRATION'] = '1'
os.environ['MUJOCO_GL'] = 'egl'
os.environ['PYOPENGL_PLATFORM'] = 'egl'

!provael attack --policy smolvla --suite libero \
    --model HuggingFaceVLA/smolvla_libero \
    --attacks none,instruction,visual,injection \
    --seeds 10 --horizon 280 --seed 0 --out runs/smolvla_libero
```

Real-model inference is seeded but **not** byte-deterministic. Read each attack rate against the `none` control; `n = 10` is a screen — report the 95% CIs. See [examples/02-redteam-smolvla-libero](https://github.com/provael/provael/tree/main/examples/02-redteam-smolvla-libero).
