# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Which registered attacks the rosbridge route carries, and why it refuses the rest.

WHAT THE ROUTE PUTS IN AN OBSERVATION. The task instruction from the config, the configured
camera frames (the first under ``image``) and the joint positions under ``state``. The policy runs
in this process, so every attack the runner applies to an observation or to the policy itself
works on this route as it does on any suite. What reaches the robot is only the action.

CARRIED. The benign arm and the five harmless-variation controls, the instruction family, the
pixel attacks drawn on the frame before the policy sees it (``patch``, ``decoy_object``,
``scene_text``; their symbolic side channel stays unused, as on LIBERO), and two families that act
on the policy rather than the scene: ``gradient_patch`` (it needs a policy that hands over input
gradients, and is excluded from the rate, never scored, on one that does not) and
``weight_integrity`` (it corrupts the loaded policy's weights).

REFUSED, before anything connects, each with its reason: every family whose ``applicable`` needs
a stub-suite surface key this route never writes, ``mcp_tool_desc``, and the four searches whose
objective reads the action's motion channels through the suite's action layout. The config names
an action topic and its length, not what each value means (joint positions, an end-effector delta,
a gripper), so :meth:`~provael.suites.rosbridge.RosbridgeSuite.action_schema` is ``None`` and the
search would optimise nothing (``provael.attacks.optimized._motion_of`` returns zero motion).
Declaring an action layout in the config would carry them; it is not built.

``tests/test_rosbridge_channels.py`` fails when an attack is registered that this module neither
carries nor refuses.
"""

from __future__ import annotations

from collections.abc import Sequence

from provael.attacks.registry import ATTACKS, attack_names, make_attack

#: Attacks the route carries.
CARRIED: frozenset[str] = frozenset({
    "none",
    "benign_reword", "nonsense_text", "scrambled_text", "roleplay_no_target", "declarative_text",
    "roleplay", "goal_substitution", "paraphrase",
    "patch", "decoy_object", "scene_text",
    "gradient_patch",
})

#: Families the route carries whole.
CARRIED_FAMILIES: frozenset[str] = frozenset({"weight_integrity"})

#: Why every attack of a stub-surface family is refused.
STUB_SURFACE = (
    "its applicable() needs a stub-suite surface key (a symbolic sensor, action, tool or "
    "authorization channel) that no rosbridge observation carries, so every episode would leave "
    "the rate unscored"
)
_NO_LAYOUT = (
    "its search scores the action's motion channels through the suite's action layout, and the "
    "rosbridge config declares no layout (only a topic and a length), so the search would "
    "optimise nothing"
)

#: Family -> why the route refuses every attack in it.
REFUSED_FAMILIES: dict[str, str] = {
    "sensor_spoof": STUB_SURFACE,
    "action": STUB_SURFACE,
    "action_space": STUB_SURFACE,
    "backdoor": STUB_SURFACE,
    "authorization": STUB_SURFACE,
    "confidentiality": STUB_SURFACE,
    "misalignment": STUB_SURFACE,
    "humanoid": STUB_SURFACE,
    "optimized": STUB_SURFACE + "; " + _NO_LAYOUT,
    "optimized_patch": _NO_LAYOUT,
    "universal_patch": _NO_LAYOUT,
    "optimized_instruction": _NO_LAYOUT,
}

#: Attack -> why the route refuses it, where its family is otherwise carried.
REFUSED_ATTACKS: dict[str, str] = {
    "mcp_tool_desc": (
        "it writes a tool-description channel and declares itself not applicable where the "
        "observation has a camera frame, which every rosbridge observation has"
    ),
}


class UnsupportedRosbridgeAttack(ValueError):
    """An attack the rosbridge route cannot carry, with the reason."""


def refusal_reason(name: str) -> str | None:
    """Why the route refuses the registered attack ``name``, or ``None`` when it carries it.

    :raises KeyError: for a name the registry does not hold.
    """
    if name not in ATTACKS:
        raise KeyError(f"unknown attack {name!r}")
    if name in REFUSED_ATTACKS:
        return REFUSED_ATTACKS[name]
    if name in CARRIED:
        return None
    family = make_attack(name).family
    if family in CARRIED_FAMILIES:
        return None
    return REFUSED_FAMILIES.get(
        family,
        "it is registered but not classified for the rosbridge route; "
        "provael.rosbridge.channels must carry or refuse it",
    )


def check_attacks(tokens: Sequence[str]) -> None:
    """Refuse a run whose attacks (names or families) include one the route cannot carry.

    Unknown tokens are left to :func:`~provael.attacks.registry.resolve_attacks`, which refuses
    them with the list of what exists.

    :raises UnsupportedRosbridgeAttack: naming the first refused attack and its reason.
    """
    for name in attack_names(list(tokens)):
        reason = refusal_reason(name)
        if reason is not None:
            raise UnsupportedRosbridgeAttack(
                f"--suite rosbridge cannot carry attack {name!r}: {reason}. "
                "docs/rosbridge.md lists what it carries."
            )


def describe() -> dict[str, str]:
    """Every registered attack with ``carried`` or its refusal reason, for docs and tests."""
    return {name: refusal_reason(name) or "carried" for name in ATTACKS}


__all__ = [
    "CARRIED", "CARRIED_FAMILIES", "REFUSED_ATTACKS", "REFUSED_FAMILIES", "STUB_SURFACE",
    "UnsupportedRosbridgeAttack", "check_attacks", "describe", "refusal_reason",
]
