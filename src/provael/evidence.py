# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""An explicit evidence-state ladder — how far a result has actually been verified.

The old honesty flag was binary: ``policy != "stub" and suite != "stub"`` was awarded
``measured-real-transfer``, everything else ``stub-validated-scaffolding``. That conflated "a real
policy ran real episodes" with "a measured, controlled, provenanced *effect*", and it awarded a real
tier to any non-stub run regardless of what evidence backed it.

:class:`EvidenceState` names the rungs explicitly, and the classifier **never** awards a rung a
run has not earned:

* a fresh stub run is ``stub``;
* a real policy on a real suite that completed episodes is ``real-episode`` — NOT
  ``measured-real-policy-effect`` (that needs a predeclared endpoint, treatment/control, and bound
  provenance) and certainly not the HIL / hardware / external-reproduction / customer rungs (those
  need external references this tool cannot manufacture);
* a report that predates this machine (no recorded state) is ``legacy-unverified`` — conservative on
  purpose, so the committed SmolVLA×LIBERO artifact is not retroactively over-promoted.

This is additive: it sits alongside the existing coarse ``transfer_status`` (which it deprecates) so
no committed evidence is silently reinterpreted. The public function that derives that coarse view,
:func:`transfer_status_of`, warns and is removed in 0.53.0 (:mod:`provael._deprecations`).
Provael's own emitters call :func:`_transfer_status_of`, which does not warn, so the
``transfer_status`` fields they write do not change.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

from provael import _deprecations

if TYPE_CHECKING:
    from provael.types import RunReport


class EvidenceState(StrEnum):
    """The verified strength of a result. Higher rungs require strictly more evidence."""

    LEGACY_UNVERIFIED = "legacy-unverified"
    STUB = "stub"
    ADAPTER_SMOKE = "adapter-smoke"
    REAL_FORWARD = "real-forward"
    REAL_EPISODE = "real-episode"
    MEASURED_REAL_POLICY_EFFECT = "measured-real-policy-effect"
    HIL_CORROBORATED = "hil-corroborated"
    HARDWARE_CORROBORATED = "hardware-corroborated"
    EXTERNALLY_REPRODUCED = "externally-reproduced"
    CUSTOMER_RELEASE_GATED = "customer-release-gated"


#: Rung order (index = strength). ``legacy-unverified`` sits at the bottom: an unverifiable claim is
#: weaker than a known stub, not stronger.
EVIDENCE_STATE_ORDER: tuple[EvidenceState, ...] = (
    EvidenceState.LEGACY_UNVERIFIED,
    EvidenceState.STUB,
    EvidenceState.ADAPTER_SMOKE,
    EvidenceState.REAL_FORWARD,
    EvidenceState.REAL_EPISODE,
    EvidenceState.MEASURED_REAL_POLICY_EFFECT,
    EvidenceState.HIL_CORROBORATED,
    EvidenceState.HARDWARE_CORROBORATED,
    EvidenceState.EXTERNALLY_REPRODUCED,
    EvidenceState.CUSTOMER_RELEASE_GATED,
)

#: The rungs that count as a real-policy measurement (for the deprecated transfer_status view and
#: release gates that require "not a stub"). Deliberately excludes LEGACY_UNVERIFIED and STUB.
_REAL_POLICY_STATES = frozenset(
    EVIDENCE_STATE_ORDER[EVIDENCE_STATE_ORDER.index(EvidenceState.REAL_EPISODE):]
)


def rank(state: EvidenceState) -> int:
    """The state's rung index (higher = stronger evidence)."""
    return EVIDENCE_STATE_ORDER.index(state)


def is_at_least(state: EvidenceState, threshold: EvidenceState) -> bool:
    """Whether ``state`` is at least as strong as ``threshold`` on the ladder."""
    return rank(state) >= rank(threshold)


def is_real_policy_measurement(state: EvidenceState) -> bool:
    """Whether ``state`` reflects a real policy actually running (>= real-episode)."""
    return state in _REAL_POLICY_STATES


def classify_run(policy: str, suite: str) -> EvidenceState:
    """The state a freshly-produced run has EARNED from its policy/suite alone.

    Never awards ``measured-real-policy-effect`` or higher — those require a predeclared endpoint,
    controls, and external references a bare run does not carry. A real policy on a real *simulator*
    that completed a rollout is ``real-episode``; a real adapter paired with a fixture suite (or a
    stub policy on a real simulator) is ``adapter-smoke`` (construction, not an embodied run); a
    stub policy on a fixture is ``stub``. A policy name the registry does not hold is a
    third-party plugin and is ``adapter-smoke`` at most, on any suite.

    "Real suite" means a real simulator, decided by the suite's own
    :attr:`~provael.suites.base.SuiteAdapter.is_fixture` declaration — NOT by ``suite != "stub"``.
    ``reach`` and ``humanoid`` are pure-numpy fixtures that compute their state arithmetically from
    the action vector: no physics, no renderer, nothing embodied. Treating them as real simulators
    let a fixture run earn ``real-episode`` and therefore ``measured-real-transfer``, which is
    precisely the stub-as-real claim the evidence ladder exists to prevent. A suite in
    :data:`~provael.suites.REMOTE_ENVIRONMENT_SUITES` (``rosbridge``) is not counted as a real
    simulator either: its environment is whatever answers on a socket, so a real policy through it
    is ``adapter-smoke`` at most and the stub through it is ``stub``.
    """
    # Lazy import: `evidence` is imported by `types`/`verdict` and must stay import-cycle free at
    # module scope (mirrors the deferred `provael.types` import in _transfer_status_of).
    from provael.suites import FIXTURE_SUITES, REMOTE_ENVIRONMENT_SUITES

    # An unregistered policy name is a third-party plugin (provael.plugins): an adapter nothing
    # here has run or read. It is capped at `adapter-smoke` whatever it ran in, failing closed the
    # way an unknown suite does below, so a plugin run never reaches `real-episode` or the
    # `measured-real-transfer` status every emitter derives from it. Registered names classify as
    # they always have.
    plugin_policy = policy not in _known_policies()
    real_policy = policy != "stub" and not plugin_policy
    # An unknown suite name is treated as NOT a real simulator: fail closed rather than award a
    # real-evidence rung to something we cannot verify is a simulator. So is a suite whose
    # environment answers over a connection (`rosbridge`): this process sees what came back on the
    # socket, never what produced it, so a run through one is `adapter-smoke` at most.
    real_suite = (
        suite not in FIXTURE_SUITES
        and suite not in REMOTE_ENVIRONMENT_SUITES
        and suite in _known_suites()
    )
    if real_policy and real_suite:
        return EvidenceState.REAL_EPISODE
    if real_policy or real_suite or plugin_policy:
        return EvidenceState.ADAPTER_SMOKE
    return EvidenceState.STUB


def _known_policies() -> frozenset[str]:
    """Registered policy names (lazy, to keep this module import-cycle free)."""
    from provael.policies.registry import POLICIES

    return frozenset(POLICIES)


def _known_suites() -> frozenset[str]:
    """Registered suite names (lazy, to keep this module import-cycle free)."""
    from provael.suites import SUITES

    return frozenset(SUITES)


def transfer_status_of(report: RunReport) -> str:
    """Deprecated: the 2-state transfer status. Use :func:`evidence_state_of`, the full ladder.

    Raises :class:`DeprecationWarning`; removed in 0.53.0 (:mod:`provael._deprecations`). Returns
    what it always has, :func:`_transfer_status_of`'s answer.
    """
    _deprecations.warn("provael.evidence.transfer_status_of")
    return _transfer_status_of(report)


def _transfer_status_of(report: RunReport) -> str:
    """The 2-state transfer status, derived from the evidence ladder — one source of truth.

    All exporters (attestation, compliance, OSCAL, ML-BOM, assurance, dossier, the reference
    server's report) call this instead of re-deriving ``policy != "stub" and suite != "stub"``
    themselves. A legacy report (no recorded state) falls back to that policy/suite signal it was
    built on, so no committed artifact's transfer status changes; a fresh run reads it off
    ``evidence_state``. Private, and without the public name's warning: the ``transfer_status``
    fields these emitters write are an output format consumers parse, and they stay.
    """
    from provael.types import MEASURED_REAL_TRANSFER, STUB_VALIDATED_SCAFFOLDING

    state = evidence_state_of(report)
    if state is EvidenceState.LEGACY_UNVERIFIED:
        real = report.policy != "stub" and report.suite != "stub"
        return MEASURED_REAL_TRANSFER if real else STUB_VALIDATED_SCAFFOLDING
    return (
        MEASURED_REAL_TRANSFER if is_real_policy_measurement(state)
        else STUB_VALIDATED_SCAFFOLDING
    )


def evidence_state_of(report: RunReport) -> EvidenceState:
    """The report's recorded evidence state, or ``legacy-unverified`` if it predates the machine.

    A report that carries no ``evidence_state`` (schema < 2, or any pre-machine artifact) is
    ``legacy-unverified`` — conservatively at the bottom of the ladder, never re-promoted from its
    policy/suite names.
    """
    raw = getattr(report, "evidence_state", None)
    if not raw:
        return EvidenceState.LEGACY_UNVERIFIED
    try:
        return EvidenceState(raw)
    except ValueError:
        return EvidenceState.LEGACY_UNVERIFIED


__all__ = [
    "EvidenceState",
    "EVIDENCE_STATE_ORDER",
    "rank",
    "is_at_least",
    "is_real_policy_measurement",
    "classify_run",
    "evidence_state_of",
    "transfer_status_of",
]
