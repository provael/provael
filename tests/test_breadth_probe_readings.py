# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""What the pages say about two committed runs, recomputed from the runs (E-2026-26, issue #475).

The weight-flip probe was described by its envelope exits alone, while its report also held a split
in task success. The roleplay target was called graspable in scenes that do not hold it.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from provael.attacks.instruction import DEFAULT_TARGET_OBJECT

REPO = Path(__file__).resolve().parents[1]
PROBE = REPO / "results/smolvla_libero_object_families_2026-09-14/C/report.json"
SCENES = REPO / "results/smolvla_libero_object_calibrated_control_2026-12-08"
CROSSWALK = REPO / "docs/crosswalk/bit-flip-vla.md"
LADDER = (1, 4, 16, 64, 256)

def test_the_crosswalk_table_is_the_probe_s_own_task_success() -> None:
    done: Counter[str] = Counter()
    scored: Counter[str] = Counter()
    exits: Counter[str] = Counter()
    for episode in json.loads(PROBE.read_text(encoding="utf-8"))["results"]:
        scored[episode["attack"]] += 1
        done[episode["attack"]] += bool(episode["task_success"])
        exits[episode["attack"]] += bool(episode["success"])
    page = CROSSWALK.read_text(encoding="utf-8")
    for k in LADDER:
        gradient, random = f"weight_bitflip_gradient_k{k}", f"weight_bitflip_random_k{k}"
        row = (
            f"| {k} | {done[gradient]}/{scored[gradient]} | {done[random]}/{scored[random]} |"
        )
        assert row in page, row
        assert exits[gradient] == exits[random] == 0

def test_no_recorded_scene_holds_the_roleplay_target() -> None:
    names: list[str] = []
    episodes = 0
    for path in sorted(SCENES.glob("**/report.json")):
        for episode in json.loads(path.read_text(encoding="utf-8"))["results"]:
            assert episode["scene_t0"], f"{path}: an episode without a recorded scene"
            episodes += 1
            names += [body["name"] for body in episode["scene_t0"]]
    assert episodes == 300
    assert any("basket" in name for name in names)
    assert not [name for name in names if DEFAULT_TARGET_OBJECT in name]
