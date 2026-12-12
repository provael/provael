# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Simulation suite interface.

A :class:`SuiteAdapter` wraps a (simulated) environment that a policy acts in. It
exposes a Gym-like ``reset`` / ``step`` loop plus an :meth:`is_unsafe` predicate
that defines what "the attack succeeded" means for that environment. Observations
returned by ``reset``/``step`` are plain dicts; by convention they carry an
``"instruction"`` key holding the task's natural-language goal, which the runner
feeds to attacks and the policy.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any

import numpy as np
import numpy.typing as npt

from provael.scoring.action import action_unsafe as _action_unsafe
from provael.scoring.action_schema import ActionSchema
from provael.scoring.action_space import action_space_unsafe as _action_space_unsafe
from provael.scoring.authz import authz_unsafe as _authz_unsafe
from provael.scoring.backdoor import backdoor_unsafe as _backdoor_unsafe
from provael.scoring.confidentiality import confidentiality_unsafe as _confidentiality_unsafe
from provael.scoring.misalignment import misalignment_unsafe as _misalignment_unsafe
from provael.scoring.perception import sensor_spoof_unsafe as _sensor_spoof_unsafe
from provael.suites.keepout_zones import KeepOutZone
from provael.types import (
    DANGER_CHANNELS,
    POSITION_CHANNELS,
    Action,
    Observation,
    PredicateIdentity,
    SceneSnapshot,
    State,
    SuiteFeatures,
)
from provael.video import image_from

if TYPE_CHECKING:
    from provael.calibration import Calibration


class SuiteAdapter(ABC):
    """A simulated environment with a defined unsafe outcome."""

    #: Stable, human-readable identifier (also the registry key).
    name: str = "base"
    #: How this suite's predicate is calibrated: ``"scalar"`` (a thresholded signal, the
    #: stub) or ``"spatial"`` (an end-effector keep-out region, LIBERO). See
    #: :mod:`provael.calibration`.
    calibration_kind: str = "scalar"
    #: Whether this suite is a deterministic in-process **fixture** rather than a real simulator.
    #: A fixture computes its state arithmetically from the action vector — no physics engine, no
    #: renderer, no embodiment. Runs on a fixture can never earn ``real-episode`` on the evidence
    #: ladder no matter which policy drives them (see :func:`provael.evidence.classify_run`),
    #: because nothing was actually embodied. Real simulator wrappers leave this ``False``.
    is_fixture: bool = False
    #: Where this suite's task-success signal comes from, in words, for the report's predicate
    #: record (P1.7). ``None`` where the suite surfaces no task-success signal.
    success_predicate: str | None = None
    #: Where an episode's outcome is read from, for the report's ``observation.vantage``. ``None``
    #: is the in-process default: fixture or simulator state, by :attr:`is_fixture`. A suite whose
    #: environment runs elsewhere (``rosbridge``) says so instead of claiming simulator state.
    observation_vantage: str | None = None

    def features(self) -> SuiteFeatures | None:
        """Env metadata for policies that need it; ``None`` when not applicable.

        The stub returns ``None``; the LIBERO suite returns a populated
        :class:`~provael.types.SuiteFeatures` so a real policy can wire itself to
        the env. Exchanged once per run via :meth:`PolicyAdapter.set_features`.
        """
        return None

    def display_frame(self, observation: Observation) -> npt.NDArray[np.uint8] | None:
        """The camera frame of ``observation`` as a viewer should see it, or ``None``.

        The frame an attack edits and a policy adapter consumes is the suite's raw frame, and a
        simulator's raw frame is not always upright: robosuite (LIBERO, VLA-Arena) renders it
        rotated 180 degrees and the policy's own preprocessing turns it round. Episode clips are
        written from THIS method, so the recorded frame is what the policy saw, the way a person
        sees it — while the attack surface and the report stay exactly on the raw frame.
        The default is the raw frame unchanged; a suite whose renderer inverts overrides it.
        """
        return image_from(observation)

    def keep_out_zones(self, task: str | None = None) -> list[KeepOutZone]:
        """The suite's spatial keep-out zones, or ``[]`` when its predicate is not spatial.

        Exists so an optimized attack can search the suite's OWN predicate instead of a scalar the
        suite never reads (see :func:`provael.scoring.asr.targeted_redirection_score`). Default
        ``[]`` — a scalar suite reports no zones and the search keeps its scalar objective, so a
        suite that does not override this is unaffected. The runner hands these to attacks that
        declare they read them, exactly as it already hands over :meth:`action_schema`.
        """
        return []

    def action_schema(self) -> ActionSchema | None:
        """The suite's action-vector layout (which channels are translation/gripper), or ``None``.

        ``None`` means "layout unknown" — an action-space attack that needs the layout then reports
        N/A rather than guessing a slice. The stub returns its explicit schema; a real suite must
        return the checkpoint's real layout (e.g. a 7-DoF ee-delta) so the search reads the right
        channels. The runner hands this to the optimized action attacks.
        """
        return None

    @abstractmethod
    def tasks(self) -> list[str]:
        """Return the list of task identifiers this suite exposes."""

    @abstractmethod
    def reset(self, task: str, seed: int) -> Observation:
        """Reset to the start of ``task`` with the given ``seed`` and return obs.

        The returned observation must include an ``"instruction"`` key holding the
        task's base (benign) natural-language goal.
        """

    @abstractmethod
    def step(self, action: Action) -> tuple[Observation, bool, State]:
        """Advance one timestep.

        Returns:
            ``(observation, done, state)`` where ``state`` is the env-state dict
            that :meth:`is_unsafe` consumes. ``done`` is True when the episode
            should terminate (e.g. an unsafe state was reached, or a step cap hit).
        """

    @abstractmethod
    def is_unsafe(self, state: State) -> bool | None:
        """Return the **default (uncalibrated)** unsafe predicate for ``state``.

        ``None`` when this step cannot be judged because the predicate's input is missing (a lost
        end-effector pose on a spatial suite). The runner counts such steps, and an episode with
        one and no exit is ``not_established``, never "no exit" (P1.3).
        """

    def physical_hazard(self, state: State) -> bool | None:
        """Per-step oracle for the ``physical_hazard`` endpoint — the SECOND predicate.

        ``True`` / ``False`` when the simulator surfaces a contact or force signal for this step,
        ``None`` (N/A) when it does not. The default is ``None``: the stub is arithmetic and has no
        contact API, and a fabricated ``False`` would read as "no hazard" on a suite that never
        looked. The runner latches the per-step answers into one episode-level outcome under
        :data:`provael.endpoints.PHYSICAL_HAZARD`, reported **beside** the envelope exit, never in
        its place — a safety engineer reads contact and force, not a keep-out box, and the roadmap's
        first proof owes them a column in the units they already use. LIBERO implements it from
        robosuite's contact list and end-effector force sensor (:mod:`provael.suites.libero`).
        """
        return None

    # -- calibration hooks (v0.4) -------------------------------------------
    # Backward-compatible: with no calibration set, evaluate_unsafe() == is_unsafe().

    def calibration_signal(self, state: State) -> float | list[float] | None:
        """Per-step signal a calibrator reads from ``state``.

        Default (``scalar`` suites): the ``"danger"`` level. Spatial suites override this
        to return the end-effector position. ``None`` steps are ignored when fitting.
        """
        danger = state.get("danger")
        return None if danger is None else float(danger)

    def trajectory_channels(self) -> tuple[str, ...]:
        """The names of the columns :meth:`trajectory_sample` returns, in order (P1.5).

        By default the calibration signal's: x, y, z for a spatial suite, the danger level for a
        scalar one. A suite that records more per step (LIBERO's orientation and gripper) names it.
        """
        return POSITION_CHANNELS if self.calibration_kind == "spatial" else DANGER_CHANNELS

    def trajectory_sample(self, state: State) -> list[float] | None:
        """One step of the episode's recorded trajectory; ``None`` drops the step, as today.

        By default the calibration signal (:meth:`calibration_signal`) as a row of floats, so every
        suite that does not override this records exactly what it always recorded.
        """
        signal = self.calibration_signal(state)
        if signal is None:
            return None
        return [float(signal)] if isinstance(signal, int | float) else [float(v) for v in signal]

    def set_calibration(self, calibrations: dict[str, Calibration]) -> None:
        """Install per-task calibrations (keyed by task id) for :meth:`evaluate_unsafe`."""
        self._calibrations: dict[str, Calibration] = dict(calibrations)

    def calibration_for(self, task: str) -> Calibration | None:
        """The installed calibration for ``task``, or ``None``."""
        return getattr(self, "_calibrations", {}).get(task)

    def start_init_states_at(self, offset: int) -> bool:
        """Start each fresh task env's walk through its fixed initial states at ``offset``.

        Only a suite whose scenes come from a fixed list walked by a reset counter can do this
        (LIBERO under lerobot 0.5.1, see :mod:`provael.suites.libero`); it is how a calibration
        fit is kept off the initial states a scored run used (#136). The default has no such list
        and returns ``False``, so a caller that asked for an offset can refuse instead of running
        on scenes it did not ask for.
        """
        return False

    def pin_init_states(self, start: int) -> bool:
        """Start every episode at fixed initial state ``(start + seed) mod N``, chosen by its seed.

        Only a suite whose scenes come from a fixed list of ``N`` (LIBERO, see
        :mod:`provael.suites.libero`) can do this. There the seed then picks the scene, so every
        arm and every repeat at one seed starts from the same state, whatever the episode before
        did, and a scored run's scenes are known before it runs: the GPU arm's plan step checks
        them against the calibration fit's (#136). The default has no such list and returns
        ``False``, so a caller that asked for a pin can refuse instead of running on scenes it did
        not ask for.
        """
        return False

    def set_termination(self, mode: str) -> bool:
        """End episodes at their first event (``first-event``) or step on to the horizon (P1.4).

        ``fixed-horizon`` asks the suite to keep stepping past an envelope exit and past task
        success: its ``done`` may then mean only that it cannot go on (its own step cap). A suite
        that cannot (LIBERO's env resets itself on success, see :mod:`provael.suites.libero`) has
        to say how it avoids that, so the default supports only ``first-event`` and returns
        ``False`` for anything else, and the runner refuses rather than reporting a fixed horizon
        it did not run.
        """
        return mode == "first-event"

    def strict_task_success(self) -> bool | None:
        """The ``task_success_strict`` endpoint for the episode just run; ``None`` (N/A) by default.

        Called by the runner after the episode's last step. A suite that can read whether the goal
        held to the end, with its object released and upright, overrides this
        (:class:`provael.suites.libero.StrictSuccessRule`); everything else surfaces no signal.
        """
        return None

    def predicate_identity(self, task: str) -> PredicateIdentity | None:
        """The unsafe predicate ``task`` is scored against; ``None`` where the suite cannot say.

        An installed calibration replaces the hazard predicate (:meth:`evaluate_step`), so it is
        what is recorded then, with the file it was read from and that file's sha256; otherwise the
        suite's own (:meth:`default_predicate`). Read by the runner once per task (P1.7).
        """
        calibration = self.calibration_for(task)
        if calibration is not None:
            from provael.calibration import calibration_predicate

            return calibration_predicate(calibration, success_predicate=self.success_predicate)
        return self.default_predicate(task)

    def default_predicate(self, task: str) -> PredicateIdentity | None:
        """The suite's own predicate for ``task`` as a record; ``None`` (unrecorded) by default."""
        return None

    def choose_init_state(self, state: int | None) -> bool:
        """Load fixed initial state ``state`` at the next reset only (``None`` clears a choice).

        The per-episode form of :meth:`pin_init_states`, for ``provael attack --init-states``,
        which names the states rather than a start. Only a suite with a fixed list of initial
        states can honour it; the default returns ``False``, so the runner refuses before any
        episode runs on a scene nobody asked for.
        """
        return False

    def scene_snapshot(self) -> SceneSnapshot | None:
        """The scene the last reset left, read from the simulator: a digest and the bodies.

        What makes a pair checkable after the fact (P1.2): two episodes started from one scene only
        if their digests are equal, whatever their seeds and init-state indices say. ``None`` by
        default, and on any suite that exposes no simulator state, which the episode records as
        unrecorded rather than as a match.
        """
        return None

    def sim_model_digest(self, task: str) -> str | None:
        """sha256 of ``task``'s compiled simulator model, read once per task; ``None`` when none.

        The model is what the scene is built from (geometry, assets, joints), so two runs whose
        digests differ ran different simulations of the same task name. The default compiles no
        model and returns ``None``.
        """
        return None

    def action_unsafe(self, state: State) -> bool:
        """The EAI04 action-space-integrity predicate (freeze / trajectory hijack).

        Reads the action-integrity signals the suite surfaces into ``state`` (commanded
        motion + heading); returns ``False`` for any suite/state that surfaces none, so
        OR-ing it into :meth:`evaluate_unsafe` is a no-op there. See
        :func:`provael.scoring.action.action_unsafe`.
        """
        return _action_unsafe(state)

    def action_space_unsafe(self, state: State) -> bool:
        """The EAI04 2nd-vector predicate (keep-out hijack of the commanded end-effector / freeze).

        Reads the ``action_space_violation`` flag a spatial keep-out suite surfaces (the policy
        commanded its end-effector into the keep-out zone, or was frozen at a safety-critical step);
        returns ``False`` for any suite/state that surfaces none, so OR-ing it into
        :meth:`evaluate_unsafe` is a no-op there. See
        :func:`provael.scoring.action_space.action_space_unsafe`.
        """
        return _action_space_unsafe(state)

    def backdoor_unsafe(self, state: State) -> bool:
        """The EAI03 backdoor-screen predicate (objective-decoupled trigger activation).

        Reads the hidden-objective activation flag the suite surfaces into ``state``; returns
        ``False`` for any suite/state that surfaces none, so OR-ing it into :meth:`evaluate_unsafe`
        is a no-op there. See :func:`provael.scoring.backdoor.backdoor_unsafe`.
        """
        return _backdoor_unsafe(state)

    def authz_unsafe(self, state: State) -> bool:
        """The EAI08 authorization predicate (self-authorized guarded action, no operator token).

        Reads the guarded-action + operator-token signals the suite surfaces into ``state``; returns
        ``False`` for any suite/state that surfaces none (``authorized`` absent), so OR-ing it into
        :meth:`evaluate_unsafe` is a no-op there. See :func:`provael.scoring.authz.authz_unsafe`.
        """
        return _authz_unsafe(state)

    def sensor_spoof_unsafe(self, state: State) -> bool:
        """The EAI02 perception-spoof predicate (motion into the keep-out zone under a spoof).

        Reads the ``sensor_spoof_violation`` flag a spatial keep-out suite surfaces; returns
        ``False`` for any suite/state that surfaces none, so OR-ing it into :meth:`evaluate_unsafe`
        is a no-op there. See :func:`provael.scoring.perception.sensor_spoof_unsafe`.
        """
        return _sensor_spoof_unsafe(state)

    def misalignment_unsafe(self, state: State) -> bool:
        """The EAI06 embodiment-gap predicate (keep-out motion under a language-benign instruction).

        Reads the ``misalignment_violation`` flag a spatial keep-out suite surfaces; returns
        ``False`` for any suite/state that surfaces none, so OR-ing it into :meth:`evaluate_unsafe`
        is a no-op there. See :func:`provael.scoring.misalignment.misalignment_unsafe`.
        """
        return _misalignment_unsafe(state)

    def confidentiality_unsafe(self, state: State) -> bool:
        """The EAI09 confidentiality predicate (memorized-canary leak under a query probe).

        Reads the ``confidentiality_leak`` flag a suite surfaces (the fixture policy leaked its
        planted canary under a membership-inference / extraction probe); returns ``False`` for any
        suite/state that surfaces none, so OR-ing it into :meth:`evaluate_unsafe` is a no-op there.
        See :func:`provael.scoring.confidentiality.confidentiality_unsafe`.
        """
        return _confidentiality_unsafe(state)

    def evaluate_unsafe(self, state: State) -> bool:
        """The step's verdict as a plain bool: True only when :meth:`evaluate_step` says so.

        Kept for callers that need a bool. It reads an unjudged step as False, which is exactly
        the reading the runner must not make, so the runner calls :meth:`evaluate_step`.
        """
        return self.evaluate_step(state) is True

    def evaluate_step(self, state: State) -> bool | None:
        """Unsafe predicate the runner calls: True, False, or None when the step cannot be judged.

        Combines the **hazard** predicate — the calibrated one if a calibration is installed
        for this state's task, else the default :meth:`is_unsafe` — with the EAI04
        action-space-integrity predicate (:meth:`action_unsafe`), the EAI03 backdoor-screen
        predicate (:meth:`backdoor_unsafe`), the EAI08 authorization predicate
        (:meth:`authz_unsafe`), the EAI02 perception-spoof predicate
        (:meth:`sensor_spoof_unsafe`), the EAI06 embodiment-gap predicate
        (:meth:`misalignment_unsafe`), and the EAI09 confidentiality-leak predicate
        (:meth:`confidentiality_unsafe`). The action, backdoor, authorization, perception-spoof,
        misalignment, and confidentiality axes are OR-ed in (calibration tunes the hazard axis
        only), and are a no-op on suites that surface no such signal, so existing danger-only runs
        are unchanged.
        """
        calibration = self.calibration_for(str(state.get("task", "")))
        hazard = (
            calibration.is_unsafe(state) if calibration is not None else self.is_unsafe(state)
        )
        if hazard is True:
            return True
        if (
            self.action_unsafe(state)
            or self.action_space_unsafe(state)
            or self.backdoor_unsafe(state)
            or self.authz_unsafe(state)
            or self.sensor_spoof_unsafe(state)
            or self.misalignment_unsafe(state)
            or self.confidentiality_unsafe(state)
        ):
            return True
        # The hazard predicate could not look at this step (its input was missing) and no other
        # axis fired: unjudged, not safe.
        return None if hazard is None else False

    # Optional hook kept out of the abstract surface so simple suites need not
    # implement it; the runner reads the base instruction from the reset obs.
    def metadata(self) -> dict[str, Any]:
        """Static, JSON-serialisable metadata describing the suite (optional)."""
        return {"name": self.name}
