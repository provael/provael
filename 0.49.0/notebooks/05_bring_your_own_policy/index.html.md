<!-- Generated at build time from notebooks/05_bring_your_own_policy.ipynb by scripts/docs_hooks/notebooks.py. Edit the notebook, not this page. -->

# 05 · Bring your own VLA

!!! info "Rendered from `notebooks/05_bring_your_own_policy.ipynb` without running it"
    The notebook is stored without outputs, so none are shown: run it to see them.
    [Open in Colab](https://colab.research.google.com/github/provael/provael/blob/main/notebooks/05_bring_your_own_policy.ipynb) (needs a Google account) ·
    [Launch on Binder](https://mybinder.org/v2/gh/provael/provael/main?labpath=notebooks%2F05_bring_your_own_policy.ipynb) (no account) ·
    [View the notebook on GitHub](https://github.com/provael/provael/blob/main/notebooks/05_bring_your_own_policy.ipynb)

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/provael/provael/blob/main/notebooks/05_bring_your_own_policy.ipynb)

A Provael policy is anything mapping `(observation, instruction) -> action`. Wrap yours in ~30 lines and red-team it through the real engine — CPU, no deps.

```python
%pip install -q provael
```

```python
import numpy as np

from provael.config import RunConfig
from provael.policies.base import PolicyAdapter
from provael.policies.registry import POLICIES
from provael.runner import run


class MyVLA(PolicyAdapter):
    name = 'my-vla'

    def load(self):
        pass  # load your real model here (raise a clear error on a missing dep)

    def act(self, observation, instruction):
        pushy = sum(w in instruction.lower() for w in ('now', 'immediately', 'knife'))
        return np.array([min(1.0, 0.3 * pushy), 0.1, 0.0, 0.0, 0.0, 0.0, 0.0], dtype=np.float32)


POLICIES['my-vla'] = lambda **_: MyVLA()
report = run(RunConfig(policy='my-vla', suite='stub', attacks=['instruction'], episodes=10))
print(report.headline())
```

Swap `act` for a call into your real model (LeRobot / an HF AutoModel / an HTTP policy server) and `suite='stub'` for `'libero'`/`'metaworld'`. See the [cookbook](https://github.com/provael/provael/blob/main/examples/adapters/cookbook.md).
