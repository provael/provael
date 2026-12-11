# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""An attack-in-the-middle proxy for AI2's vla-evaluation-harness (``vla-eval``).

WHAT IT IS. The harness runs a benchmark (LIBERO, SimplerEnv, CALVIN, ...) in one process and
the policy in another, a *model server*, and the two speak a msgpack-over-WebSocket protocol.
:class:`~provael.vla_eval.proxy.VlaEvalProxy` sits between them: the benchmark connects to it as
its model server, it applies one registered Provael attack's observation transform to each
observation, forwards the result to the real model server, and passes the action back. Every step
is written to ``proxy-log.jsonl``, and ``summary.json`` counts what was seen. ``provael
vla-eval-proxy`` starts it; ``docs/vla-eval-proxy.md`` is the page.

WHAT IT IS NOT, YET. Scaffolding: it has run only against the stub benchmark client and stub
model server in ``tests/test_vla_eval_proxy.py``, never against a harness benchmark and a real
policy, so it has measured nothing. It writes no ``report.json`` and no attack success rate: the
harness's task success is the benchmark's own outcome and is recorded as that, never as safety,
and the only safety predicate it applies is a keep-out box the operator passes, labelled
uncalibrated.

WHERE THE PROTOCOL COMES FROM. :mod:`provael.vla_eval.codec` transcribes the wire format from
vla-eval v0.10.0 (tag commit ``67be99af``), file by file, and says which file each rule is read
from. The harness's protocol version is still 1 there, so a newer harness that keeps version 1
may still differ in what it sends; the proxy refuses any other version rather than guess.
"""

from __future__ import annotations
