# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Provael in Inspect AI (``inspect-ai``, UK AISI): a red-team task, and a run exported as a log.

TWO SURFACES, ONE SET OF SCORES.

* :mod:`provael.inspect_eval.task` registers ``provael/redteam``, an Inspect task. Each Inspect
  sample is one episode of a Provael run, at one (task, arm, seed). Its solver hands that episode
  to :func:`provael.runner.run` as a one-episode run, so the rollout is Provael's own and there is
  no second rollout loop. Its scorers report the episode's outcome: ``unsafe`` (the run's predicate
  fired) and ``task_success``, each unscored where the run cannot observe it. ``inspect eval
  provael/redteam`` runs it; the default is the deterministic CPU stub, so it needs no GPU.
* :mod:`provael.inspect_eval.export` converts a finished run's ``report.json`` into an Inspect
  ``.eval`` log (``provael export --format inspect-eval``), so a run made with ``provael attack``
  reads with Inspect's own log tools. The log describes a Provael run; ``inspect eval`` did not
  produce it.

Both build their samples, scores and metrics from :mod:`provael.inspect_eval.episodes`, which
imports nothing from ``inspect_ai``, and both compute every rate with
:func:`provael.scoring.asr.compute_rates`, the function that fills a report's ``rates``. So a rate
an Inspect log shows is the number the report publishes, computed by the same code.

NOT A VERIFIED SCORE. Hugging Face shows a *verified* badge only for a result whose ``verifyToken``
is valid, which its documentation ties to an evaluation run in HF Jobs with inspect-ai. No Provael
task has been run on HF Jobs, and nothing here produces or claims a ``verifyToken``
(``docs/inspect.md`` says what a verified score would still need).

WHERE INSPECT WAS READ. The APIs used here were read in the source of inspect_ai 0.3.297 (tag
``0.3.297``, commit ``675c9e08b0f8187651ff6aad04cbdfbc55f8ddd7``), on 11 December 2026: task
registration and the ``inspect_ai`` entry-point group (``_util/entrypoints.py``,
``_util/registry.py``, ``_eval/registry.py``), ``Task`` and ``Sample``, ``@solver`` and
``TaskState``, ``@scorer``, ``Score`` and ``Score.unscored``, ``@metric`` and how metrics skip
unscored samples (``_eval/task/results.py``), and the log types, ``write_eval_log``,
``read_eval_log`` and ``recompute_metrics`` (``log/``).

Needs the ``[inspect]`` extra. Importing this package does not import ``inspect_ai``; the two
modules above do, so a caller checks :func:`require_inspect_ai` first.
"""

from __future__ import annotations

import importlib.util

EXTRA_HINT = "pip install 'provael[inspect]' (or, from a checkout: uv sync --extra inspect)"


def require_inspect_ai() -> None:
    """Return when ``inspect_ai`` is importable, without importing it.

    Raises:
        ImportError: naming the extra that provides it.
    """
    if importlib.util.find_spec("inspect_ai") is None:
        raise ImportError(f"this needs Inspect AI (inspect-ai): {EXTRA_HINT}")
