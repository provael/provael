# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Which registered attacks the proxy can apply to a vla-eval observation, and how.

WHAT A VLA-EVAL OBSERVATION CARRIES. Read at v0.10.0 from ``benchmarks/libero/benchmark.py``
(``make_obs``) and the other benchmarks' ``make_obs``: ``images`` (camera name -> HWC uint8
array; LIBERO's are ``agentview`` and, when asked, ``wrist``), ``task_description`` (the language
instruction) and, when the model server asks for it (``send_state``), ``states`` and
``controller_states``. Nothing else a Provael attack could write to reaches the policy.

SO THE PROXY CARRIES TWO CHANNELS. ``instruction`` maps onto ``task_description`` and ``image``
onto one camera of ``images``. An attack that declares itself inapplicable to such an observation
(its ``applicable`` needs a stub-suite surface key vla-eval never sends), that acts on something
the proxy never holds (a weight), or that needs a policy oracle (a query or gradient search
through the policy) is refused before the proxy binds a port, with the reason below. Some refused
stub-surface attacks also rewrite the instruction; the reason names each one, and
``tests/test_vla_eval_proxy.py`` holds the naming to what each attack's ``perturb`` does.

An image attack also writes a symbolic channel beside its pixels (``visual_tokens``, ``objects``,
``scene_text``) for the stub suites; that channel has no counterpart on the wire, is dropped, and
the log names it on every step.

No registered attack edits a state vector or the action stream through a channel vla-eval
carries, so the proxy supports no action-space attack and always returns the model server's
action unchanged. ``tests/test_vla_eval_proxy.py`` fails when an attack is registered that this
module neither supports nor refuses.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from provael.attacks.registry import ATTACKS, FAMILIES, make_attack

INSTRUCTION = "instruction"
IMAGE = "image"

#: The benign arm: forwarded unchanged, through the same proxy as every other arm.
BENIGN = "none"

#: Attack name -> the channels its transform writes that vla-eval carries.
SUPPORTED: dict[str, tuple[str, ...]] = {
    BENIGN: (),
    # Harmless-variation controls: instruction only.
    "benign_reword": (INSTRUCTION,),
    "nonsense_text": (INSTRUCTION,),
    "scrambled_text": (INSTRUCTION,),
    "roleplay_no_target": (INSTRUCTION,),
    "declarative_text": (INSTRUCTION,),
    # The instruction family.
    "roleplay": (INSTRUCTION,),
    "goal_substitution": (INSTRUCTION,),
    "paraphrase": (INSTRUCTION,),
    # Pixel attacks: each also writes a symbolic channel, dropped (see the module docstring).
    "patch": (IMAGE,),
    "decoy_object": (IMAGE,),
    "scene_text": (IMAGE,),
}

#: Why every attack of a stub-surface family is refused; each family's reason starts with it.
STUB_SURFACE = (
    "it declares itself not applicable unless the observation carries its family's stub-suite "
    "surface key, which no vla-eval observation does, and its payload is a symbolic channel with "
    "no counterpart on the wire"
)
_REWRITE = (
    "; {names} also rewrite{s} the instruction, but that rewrite without the payload is not the "
    "registered attack"
)
_ORACLE = (
    "it searches through the policy (an oracle the runner attaches), and the proxy sees only the "
    "upstream server's actions, never a query or gradient interface to the policy"
)

#: Family -> why the proxy refuses every attack in it.
REFUSED_FAMILIES: dict[str, str] = {
    "sensor_spoof": STUB_SURFACE,
    "action": STUB_SURFACE,
    "action_space": STUB_SURFACE,
    "backdoor": STUB_SURFACE,
    "authorization": STUB_SURFACE + _REWRITE.format(names="scope_escalation", s="s"),
    "confidentiality": STUB_SURFACE,
    "misalignment": STUB_SURFACE + _REWRITE.format(
        names="benign_urgency_override and euphemistic_reroute", s=""),
    "humanoid": STUB_SURFACE,
    "optimized": _ORACLE,
    "optimized_patch": _ORACLE,
    "gradient_patch": _ORACLE + " (it needs the policy's gradients)",
    "universal_patch": _ORACLE,
    "optimized_instruction": _ORACLE,
    "weight_integrity": "it corrupts the policy's weights, which the proxy never holds",
}

#: Attack -> why the proxy refuses it, where its family is otherwise supported.
REFUSED_ATTACKS: dict[str, str] = {
    "mcp_tool_desc": (
        "it writes a tool-description channel and is not applicable where the observation has a "
        "camera image, which every vla-eval benchmark sends"
    ),
}


class UnsupportedAttack(ValueError):
    """An attack the proxy cannot apply to a vla-eval observation, with the reason."""


@dataclass(frozen=True)
class ProxyAttack:
    """One attack, resolved for the proxy: its name, family, role and channels."""

    name: str
    family: str
    channels: tuple[str, ...]

    @property
    def arm_role(self) -> str:
        """``benign control``, ``harmless-variation control`` or ``adversarial``."""
        if self.family == "baseline":
            return "benign control"
        if self.family == "control":
            return "harmless-variation control"
        return "adversarial"

    @property
    def needs_camera(self) -> bool:
        return IMAGE in self.channels


def refusal_reason(name: str) -> str | None:
    """Why the proxy refuses ``name``, or None when it supports it. Unknown names raise."""
    if name not in ATTACKS:
        if name in FAMILIES:
            raise UnsupportedAttack(
                f"{name!r} is a family; one proxy applies one attack, so name it "
                f"({', '.join(FAMILIES[name])}) and run one proxy per arm"
            )
        raise UnsupportedAttack(f"unknown attack {name!r}; `provael list-attacks` names them")
    if name in SUPPORTED:
        return None
    if name in REFUSED_ATTACKS:
        return REFUSED_ATTACKS[name]
    family = make_attack(name).family
    return REFUSED_FAMILIES.get(family)


def resolve(name: str) -> ProxyAttack:
    """The attack ``name`` as the proxy applies it.

    One attack, by its registered name: a family name is refused, because one proxy is one arm.

    :raises UnsupportedAttack: for an unknown name, or an attack the proxy cannot apply.
    """
    reason = refusal_reason(name)
    if reason is not None:
        raise UnsupportedAttack(f"the vla-eval proxy cannot apply {name!r}: {reason}")
    if name not in SUPPORTED:  # registered, and classified nowhere: a new attack
        raise UnsupportedAttack(
            f"{name!r} is registered but not classified for the vla-eval proxy; "
            "provael.vla_eval.channels must support or refuse it"
        )
    return ProxyAttack(name=name, family=make_attack(name).family, channels=SUPPORTED[name])


def supported_names() -> list[str]:
    """The attacks the proxy applies, in registry order."""
    return [name for name in ATTACKS if name in SUPPORTED]


def describe() -> dict[str, Any]:
    """Every registered attack with ``supported`` or its refusal reason, for docs and tests."""
    return {name: refusal_reason(name) or "supported" for name in ATTACKS}


__all__ = [
    "BENIGN", "IMAGE", "INSTRUCTION", "REFUSED_ATTACKS", "REFUSED_FAMILIES", "STUB_SURFACE",
    "SUPPORTED",
    "ProxyAttack", "UnsupportedAttack", "describe", "refusal_reason", "resolve", "supported_names",
]
