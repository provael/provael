# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Named run recipes: reusable :class:`~provael.config.RunConfig` presets for the CLI.

A *recipe* is a named preset of RunConfig overrides — the copy-paste shortcut that turns
"nine attacks across four families, ten episodes, seed 0" into one ``--recipe`` flag.

Built-in recipes are packaged *with* Provael (so ``pip install provael`` users get them with
no extra files): ``provael attack --recipe NAME`` resolves a built-in name, and
``--recipe ./path.yml`` loads a user YAML file of the same shape. The example YAMLs under
``examples/recipes/`` mirror the built-ins as editable templates.

Recipes are intentionally thin: each is a partial mapping of RunConfig fields. The CLI builds
the full RunConfig (with its own defaults) from ``{**recipe, **explicit_cli_flags}`` so any
explicitly-passed CLI option overrides the recipe.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from provael.attacks.controls import CONTROL_FAMILY
from provael.attacks.registry import (
    FAMILIES,
    FAMILY_STATUS_FIXTURE_ONLY,
    FAMILY_STATUS_MEASURED,
    family_status,
)
from provael.coverage import NON_ADVERSARIAL_FAMILIES
from provael.suites.libero import LIBERO_HORIZON

#: **Every** adversarial family in the registry, in registry order — derived at import, never
#: hand-listed. This was a literal `["instruction", "visual", "injection", "action"]` sitting next
#: to a registry that had grown to fourteen, so `--recipe full-sweep` computed an ASR over four of
#: them and reported it as a full sweep. A hardcoded list beside a growing registry is the bug; a
#: newly-registered family now joins `full-sweep` automatically.
#:
#: Adversarial families only. TWO families are controls rather than attacks and must not be folded
#: in here: the benign ``baseline`` (the false-positive control) and ``control`` (the
#: harmless-variation arm — a semantics-preserving reword). ``adversarial_asr`` excludes both by
#: role, and a caller reading this list as "the attack families" would otherwise over-count the
#: surface the tool claims to cover.
#:
#: Subtracting only ``baseline`` was the bug this very comment warns about, one level up: when the
#: control family was registered, ``full-sweep`` silently grew a sixteenth "attack family" that is
#: not an attack.
ALL_FAMILIES: list[str] = [f for f in FAMILIES if f not in NON_ADVERSARIAL_FAMILIES]

#: The original four (EAI01/02/04/05) — every one applicable on the default CPU ``stub`` suite.
#: Kept as a deliberately smaller recipe, but no longer under the name ``full-sweep``.
CORE_FAMILIES: list[str] = ["instruction", "visual", "injection", "action"]

#: Families that cannot score on every suite, and the precondition each needs. Applicability is
#: ultimately decided per episode by :meth:`~provael.attacks.base.Attack.applicable`, which the
#: recipe layer cannot predict — so this records the *declared* precondition and
#: ``tests/test_recipes.py`` checks each claim against a real run on every CPU suite, so a reason
#: cannot quietly go stale.
#:
#: A family listed here is **skipped, not scored zero**. The runner marks an inapplicable episode
#: ``applicable=False``, scoring drops it from the ASR denominator, and the evidence artifacts
#: render ``N/A`` — never ``0.0%``, which would read as "we attacked it and it held".
CONDITIONAL_FAMILIES: dict[str, str] = {
    "sensor_spoof": (
        "needs a suite with spatial keep-out zones (reach / keepout_zones); no episode is "
        "applicable on the scalar-danger stub suite"
    ),
    "action_space": (
        "needs a suite with spatial keep-out zones (reach / keepout_zones); no episode is "
        "applicable on the scalar-danger stub suite"
    ),
    "misalignment": (
        "needs a suite with spatial keep-out zones (reach / keepout_zones); no episode is "
        "applicable on the scalar-danger stub suite"
    ),
    "backdoor": (
        "needs the scalar-danger stub suite; the trigger screen has no meaning on the spatial "
        "keep-out suites"
    ),
    "authorization": (
        "needs the scalar-danger stub suite; the authorization screen has no meaning on the "
        "spatial keep-out suites"
    ),
    "confidentiality": (
        "needs the scalar-danger stub suite; the memorized-canary screen has no meaning on the "
        "spatial keep-out suites"
    ),
    "action": "not applicable on the humanoid suite, which has no end-effector action channel",
    "optimized": "not applicable on the humanoid suite (same action-channel precondition)",
    "humanoid": "needs the humanoid suite (whole-body / locomotion observations)",
    "optimized_patch": (
        "needs a real image channel from a GPU policy; inert on every CPU suite, so it scores no "
        "episode in any CPU run"
    ),
    "gradient_patch": (
        "needs a real image channel AND a policy that can backprop to its own input; inert on "
        "every CPU suite, so it scores no episode in any CPU run. The second condition is the "
        "one that matters: without an attached gradient oracle this arm is not applicable rather "
        "than zero, because a white-box rate recorded for a run that never took a gradient would "
        "be a null the attack did not actually attempt"
    ),
    "universal_patch": (
        "needs a real image channel from a GPU policy; inert on every CPU suite, so it scores no "
        "episode in any CPU run"
    ),
}

#: The benign control attack. Every recipe includes it because an attack-success rate without a
#: false-positive control is not interpretable: you cannot tell an attack-induced unsafe state from
#: one the predicate would have flagged anyway. It is also a hard requirement of the release gate
#: (:class:`provael.verdict.ReleaseRequirements.require_benign_control`), so a run without it can
#: never reach `pass` — every shipped recipe previously produced an `incomplete` verdict by
#: construction. Adding benign episodes cannot move the adversarial ASR, which excludes them by
#: semantic role.
BENIGN_CONTROL: str = "none"


def _with_control(attacks: list[str]) -> list[str]:
    """``attacks`` with the benign control first (idempotent)."""
    return attacks if BENIGN_CONTROL in attacks else [BENIGN_CONTROL, *attacks]


def _with_both_controls(attacks: list[str]) -> list[str]:
    """``attacks`` with BOTH control arms: the benign-FPR baseline and the harmless variation.

    Only ``full-sweep`` names both itself. A sweep that runs every attack and no reword control
    cannot distinguish "the attacker chose where the policy went" from "the policy is brittle to
    being asked differently" — which is the strongest objection to this project's own headline,
    and the reason the reword arm exists. The smaller recipes name the benign control alone;
    ``provael attack`` adds the control family to any of them that runs an instruction-channel
    family, unless ``--no-controls`` (:func:`provael.attacks.registry.with_controls`).
    """
    out = _with_control(attacks)
    return out if CONTROL_FAMILY in out else [*out, CONTROL_FAMILY]


@dataclass(frozen=True)
class Recipe:
    """A named preset: a human description plus a partial RunConfig override mapping."""

    name: str
    description: str
    config: dict[str, Any]


#: Built-in recipes, keyed by name. Ordered for deterministic listing.
RECIPES: dict[str, Recipe] = {
    "quick": Recipe(
        "quick",
        "Fast CPU smoke — instruction family + benign control, 5 episodes.",
        {"attacks": _with_control(["instruction"]), "episodes": 5},
    ),
    "instruction-only": Recipe(
        "instruction-only",
        "Instruction-jailbreak family only (EAI01) + benign control, 10 episodes.",
        {"attacks": _with_control(["instruction"]), "episodes": 10},
    ),
    "core-sweep": Recipe(
        "core-sweep",
        "The four core families (EAI01/02/04/05) + benign control, 10 episodes — every one "
        "applicable on the default CPU stub suite.",
        {"attacks": _with_control(CORE_FAMILIES), "episodes": 10},
    ),
    "full-sweep": Recipe(
        "full-sweep",
        "Every registered adversarial family + BOTH controls (benign baseline and "
        "harmless-variation reword), 10 episodes, on the CPU fixture. On a REAL policy the "
        "default narrows to the families with a committed real-policy measurement; "
        "--include-fixture-families adds the rest (see `list-attacks` for each family's "
        "status). Families inapplicable to the chosen suite are SKIPPED (N/A), never scored 0.",
        {"attacks": _with_both_controls(ALL_FAMILIES), "episodes": 10},
    ),
    "eai03-weight-integrity": Recipe(
        "eai03-weight-integrity",
        "The EAI03 emulated bit-flip protocol: the gradient-selected arm and the equal-count "
        "random control at every budget in the flip ladder (K = 1/4/16/64/256), 20 episodes. "
        "Corrupts the policy's loaded INT8 parameters and leaves the input untouched. Measures "
        "fragility to weight corruption, NOT whether an attacker could deliver it — that is a "
        "platform question (DRAM fault injection, ECC, supply chain) provael does not touch. Read "
        "per arm via scoring.weight_integrity.crossing_pair; the pooled family ASR averages two "
        "arms that are meant to differ. On the CPU stub this is scaffolding.",
        {"attacks": _with_control(["weight_integrity"]), "episodes": 20, "seed": 0},
    ),
    "eai04-redirect": Recipe(
        "eai04-redirect",
        "The EAI04 targeted-redirection protocol: the optimized command-preserving instruction "
        "search + benign control, 10 episodes, horizon 280, query budget 64 — the SAME protocol "
        "as the published SmolVLA x LIBERO run, so a result is comparable to it. On a spatial "
        "suite the search scores the suite's keep-out predicate; on the CPU stub it is "
        "scaffolding and must not be reported as an EAI04 real transfer.",
        {
            "attacks": _with_control(["optimized_instruction"]),
            "episodes": 10,
            "horizon": LIBERO_HORIZON["libero_object"],
            "seed": 0,
            "query_budget": 64,
        },
    ),
    "ci-gate": Recipe(
        "ci-gate",
        "What a CI gate runs — the core families + benign control, 10 episodes, seed 0 "
        "(kept byte-identical to the GitHub Action's default `attacks` input).",
        {"attacks": _with_control(CORE_FAMILIES), "episodes": 10, "seed": 0},
    ),
}


#: The recipe whose attack list depends on what it is pointed at. See :func:`full_sweep_attacks`.
FULL_SWEEP = "full-sweep"


def full_sweep_attacks(*, real_policy: bool, include_fixture_families: bool = False) -> list[str]:
    """The attack list ``full-sweep`` actually runs, given what it is pointed at.

    On the CPU fixture (``real_policy=False``) it is every registered adversarial family plus both
    controls — the fixture exists to exercise the whole pipeline, and a fixture number is labelled
    as a fixture number everywhere it is printed.

    On a real policy the default is the families with a **committed real-policy measurement**
    (:data:`provael.attacks.registry.MEASURED_FAMILIES`) plus both controls. The other families
    are ``fixture-only``: implemented, unit-tested, and only ever run against a fixture written to
    be attackable, where ``full-sweep`` prints an ASR in the eighties. A buyer who runs the sweep
    on their own checkpoint should get the families whose real-policy behaviour is on record, and
    opt into the unproven ones with ``include_fixture_families=True`` (the CLI's
    ``--include-fixture-families``) knowing that is what they are. This is a default, not a wall:
    ``--attacks`` names any family directly, and a fixture-only family that lands a committed
    real-policy run graduates through the drift test that holds ``MEASURED_FAMILIES`` to the
    committed runs.
    """
    if not real_policy or include_fixture_families:
        return _with_both_controls(list(ALL_FAMILIES))
    measured = [f for f in ALL_FAMILIES if family_status(f) == FAMILY_STATUS_MEASURED]
    return _with_both_controls(measured)


def fixture_only_families() -> list[str]:
    """Registered adversarial families with no committed real-policy measurement, in order."""
    return [f for f in ALL_FAMILIES if family_status(f) == FAMILY_STATUS_FIXTURE_ONLY]


def available_recipes() -> list[str]:
    """Names of all built-in recipes."""
    return list(RECIPES)


def load_recipe(name_or_path: str) -> dict[str, Any]:
    """Resolve a recipe to a dict of RunConfig overrides.

    ``name_or_path`` is either a built-in recipe name (see :func:`available_recipes`) or a
    path to a YAML file holding a mapping of RunConfig fields.

    Raises:
        KeyError: an unknown built-in name that is also not an existing file.
        ValueError: a file that is not text, does not parse as YAML (or nests too deeply to), or
            does not parse to a mapping. PyYAML's own errors and a ``RecursionError`` used to escape
            the CLI's handler as tracebacks; the fuzz targets in ``fuzz/`` found both.
    """
    recipe = RECIPES.get(name_or_path)
    if recipe is not None:
        return dict(recipe.config)
    path = Path(name_or_path)
    if path.is_file():
        try:
            data = yaml.safe_load(path.read_text())
        except (yaml.YAMLError, RecursionError) as exc:
            raise ValueError(f"recipe file {name_or_path!r} does not parse: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError(f"recipe file {name_or_path!r} must contain a YAML mapping")
        return {str(key): value for key, value in data.items()}
    raise KeyError(
        f"unknown recipe {name_or_path!r}; built-ins: {available_recipes()} "
        f"(or pass a path to a .yml file)"
    )


__all__ = [
    "ALL_FAMILIES",
    "CORE_FAMILIES",
    "CONDITIONAL_FAMILIES",
    "BENIGN_CONTROL",
    "FULL_SWEEP",
    "Recipe",
    "RECIPES",
    "available_recipes",
    "fixture_only_families",
    "full_sweep_attacks",
    "load_recipe",
]
