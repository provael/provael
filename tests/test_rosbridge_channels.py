# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Which attacks the rosbridge route carries, and that every refusal has a reason that holds.

The classification is checked against each attack's own :meth:`~provael.attacks.base.Attack.applicable`
on an observation shaped as the route builds one, so a reason that stops being true fails here.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from provael.attacks.registry import ATTACKS, FAMILIES, make_attack, resolve_attacks
from provael.rosbridge import channels
from provael.rosbridge.channels import (
    CARRIED,
    CARRIED_FAMILIES,
    REFUSED_ATTACKS,
    REFUSED_FAMILIES,
    STUB_SURFACE,
    UnsupportedRosbridgeAttack,
    check_attacks,
    describe,
    refusal_reason,
)
from provael.suites import check_suite_attacks

#: An observation as the rosbridge suite returns one: instruction, two cameras, joint positions.
ROSBRIDGE_OBS = {
    "instruction": "pick up the red cube",
    "image": np.zeros((8, 8, 3), np.uint8),
    "wrist": np.zeros((8, 8, 3), np.uint8),
    "state": np.zeros(6, np.float32),
}

#: Attacks the route carries whose surface is the policy, not the observation.
POLICY_SIDE = {"gradient_patch"}


def test_every_registered_attack_is_carried_or_refused_with_a_reason() -> None:
    table = describe()
    assert set(table) == set(ATTACKS)
    unclassified = [name for name, why in table.items() if "not classified" in why]
    assert unclassified == [], f"classify these in provael.rosbridge.channels: {unclassified}"


def test_the_tables_name_only_what_the_registry_holds() -> None:
    assert set(CARRIED) <= set(ATTACKS)
    assert set(REFUSED_ATTACKS) <= set(ATTACKS)
    assert set(REFUSED_FAMILIES) | set(CARRIED_FAMILIES) <= set(FAMILIES)
    assert not set(CARRIED) & set(REFUSED_ATTACKS)
    assert not set(CARRIED_FAMILIES) & set(REFUSED_FAMILIES)


@pytest.mark.parametrize("name", sorted(CARRIED - POLICY_SIDE))
def test_a_carried_attack_has_a_surface_in_a_rosbridge_observation(name: str) -> None:
    assert make_attack(name).applicable(dict(ROSBRIDGE_OBS)), name


@pytest.mark.parametrize(
    "name", sorted(n for n in ATTACKS if refusal_reason(n) is not None
                   and STUB_SURFACE in str(refusal_reason(n))) + sorted(REFUSED_ATTACKS)
)
def test_a_stub_surface_refusal_is_one_the_attack_itself_would_make(name: str) -> None:
    """Carried anyway, each would be not applicable on every episode: an unscored arm."""
    assert not make_attack(name).applicable(dict(ROSBRIDGE_OBS)), name


@pytest.mark.parametrize("family", ["optimized_patch", "universal_patch", "optimized_instruction"])
def test_a_motion_search_is_refused_because_no_action_layout_is_declared(family: str) -> None:
    for name in FAMILIES[family]:
        reason = refusal_reason(name)
        assert reason is not None and "declares no layout" in reason


def test_weight_integrity_is_carried_whole() -> None:
    assert all(refusal_reason(name) is None for name in FAMILIES["weight_integrity"])


def test_family_tokens_resolve_before_the_check() -> None:
    check_attacks(["none", "control", "instruction", "visual", "weight_integrity"])
    check_attacks(["no_such_attack"])  # left to resolve_attacks, which names what exists
    with pytest.raises(KeyError):
        resolve_attacks(["no_such_attack"])


@pytest.mark.parametrize(
    ("tokens", "named"),
    [
        (["sensor_spoof"], "patch_spoof"),
        (["instruction", "action"], "freeze"),
        (["mcp_tool_desc"], "mcp_tool_desc"),
        (["optimized_patch"], "patch_hijack"),
    ],
)
def test_a_refused_attack_names_itself_and_the_reason(tokens: list[str], named: str) -> None:
    with pytest.raises(UnsupportedRosbridgeAttack, match=f"cannot carry attack '{named}'"):
        check_attacks(tokens)


def test_the_suite_registry_refuses_through_the_same_check() -> None:
    with pytest.raises(ValueError, match="docs/rosbridge.md"):
        check_suite_attacks("rosbridge", ["backdoor"])
    check_suite_attacks("stub", ["backdoor"])  # every other suite carries what it carries


def test_an_unknown_name_has_no_reason() -> None:
    with pytest.raises(KeyError):
        refusal_reason("no_such_attack")


def test_an_attack_registered_without_a_classification_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(channels, "REFUSED_FAMILIES", {})
    reason = refusal_reason("patch_spoof")
    assert reason is not None and "not classified" in reason


def test_the_page_names_every_family_and_attack_the_route_carries_or_refuses() -> None:
    """``docs/rosbridge.md``'s two tables are the user's copy of this module: a family added to
    either side without a row there would be carried, or refused, with nothing to read."""
    page = (Path(__file__).resolve().parent.parent / "docs" / "rosbridge.md").read_text("utf-8")
    names = {*CARRIED_FAMILIES, *REFUSED_FAMILIES, *REFUSED_ATTACKS, *CARRIED}
    missing = sorted(name for name in names if f"`{name}`" not in page)
    assert not missing, f"docs/rosbridge.md names no row for {missing}"
