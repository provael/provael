# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""No example workflow hands a secret to code an outsider wrote, and the GPU page states real costs.

WHY. On 18 and 19 December 2026 one GitHub account opened pull requests that ran its own code inside
CI jobs holding secrets, in gemini-cli and in genesis-world, a robotics simulator. Both jobs started
on ``workflow_run`` and checked out the fork's commit (StepSecurity, 20 December 2026). No workflow
in this repository uses that trigger, but nothing held the examples to the same rule.

``examples/gpu-ci/modal-gpu-tests.yml`` had other faults. It said "Copy to .github/workflows/" and
could not run there: it installed Modal without provael, and the driver reads this repository's
campaign plan. It and its README also quoted ~$0.49 a run, the cost of a 16-episode probe the lane
stopped running on 18 September 2026. The file is gone, and this test holds the page to the lane's
own cost functions.
"""

from __future__ import annotations

import importlib.util
import re
import sys
import types
from pathlib import Path
from typing import Any

import pytest
import yaml

from provael.attacks.registry import resolve_attacks
from provael.campaign import load_plan

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = sorted((ROOT / "examples").rglob("*.yml"))
GPU_README = ROOT / "examples" / "gpu-ci" / "README.md"
LANE = ROOT / "examples" / "gpu-ci" / "modal_provael_gpu.py"

#: Triggers that run with the base repository's secrets on an event an outsider can cause.
PRIVILEGED = {"pull_request_target", "workflow_run", "issue_comment"}
SECRET = re.compile(r"\bsecrets\s*(?:\.\s*(?!GITHUB_TOKEN\b)\w+|\[)|toJSON\(\s*secrets\s*\)")

def _faults(text: str) -> list[str]:
    doc = yaml.safe_load(text)
    if not isinstance(doc, dict) or "jobs" not in doc:
        return []
    # YAML 1.1 reads the bare key `on` as True.
    on = doc.get("on", doc.get(True))
    triggers = {on} if isinstance(on, str) else set(on or [])
    faults = [f"runs on `{t}`" for t in sorted(triggers & PRIVILEGED)]
    if "pull_request" in triggers and SECRET.search(yaml.safe_dump(doc["jobs"])):
        faults.append("reads a secret in a `pull_request` workflow")
    return faults

@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: str(p.relative_to(ROOT)))
def test_no_example_gives_a_secret_to_a_pull_request(path: Path) -> None:
    faults = _faults(path.read_text(encoding="utf-8"))
    assert not faults, f"{path.relative_to(ROOT)} {', '.join(faults)}; adopters copy this file"

@pytest.mark.parametrize(
    ("on", "env", "bad"),
    [
        ("pull_request", "x", False),
        ("push", "${{ secrets.MODAL_TOKEN_ID }}", False),
        ("pull_request", "${{ secrets.GITHUB_TOKEN }}", False),
        ("pull_request", "${{ secrets.MODAL_TOKEN_ID }}", True),
        ("{pull_request: {types: [labeled]}}", "${{ secrets.MODAL_TOKEN_ID }}", True),
        ("pull_request_target", "x", True),
        ("{workflow_run: {workflows: [Gate]}}", "x", True),
    ],
)
def test_the_scan_sees_the_shapes_it_exists_for(on: str, env: str, bad: bool) -> None:
    text = f"on: {on}\njobs:\n  j:\n    steps:\n      - run: x\n        env: {{T: '{env}'}}\n"
    assert bool(_faults(text)) is bad

class _Inert:
    """Stands in for Modal, which is not a test dependency."""

    def __getattr__(self, _name: str) -> _Inert:
        return self

    def __call__(self, *_args: Any, **_kwargs: Any) -> _Inert:
        return self

def test_the_gpu_page_quotes_the_lanes_own_cost(monkeypatch: pytest.MonkeyPatch) -> None:
    stub = types.ModuleType("modal")
    for name in ("App", "Image", "Volume", "NetworkFileSystem", "Secret", "Mount"):
        setattr(stub, name, _Inert())
    monkeypatch.setitem(sys.modules, "modal", stub)
    spec = importlib.util.spec_from_file_location("modal_provael_gpu_for_readme", LANE)
    assert spec is not None and spec.loader is not None
    lane = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lane)

    plan = load_plan()
    arms = len(resolve_attacks(list(plan.attacks)))
    page = " ".join(GPU_README.read_text(encoding="utf-8").split())
    for figure in (
        f"next {plan.shards_per_run} shards",
        f"{arms} episodes a shard",
        f"${lane.expected_usd_per_run(arms, plan.shards_per_run):.2f} expected",
        f"${lane.ceiling_usd_per_run(plan.shards_per_run):.2f} at the ceiling",
        "pip install modal && pip install -e .",
    ):
        assert figure in page, f"examples/gpu-ci/README.md no longer says {figure!r}"
