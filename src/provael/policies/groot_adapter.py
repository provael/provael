# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""GR00T-N1 humanoid adapter — a real whole-body VLA policy, routed through the LeRobot path.

NVIDIA's GR00T-N1 is an open humanoid foundation policy loadable through LeRobot's generic
``make_policy`` path (the same path SmolVLA / pi0 use), so this adapter is a thin, humanoid-aware
:class:`~provael.policies.lerobot_adapter.LeRobotAdapter` that pins the GR00T-N1 default checkpoint.
It is the first-class home for the intent documented in ``examples/adapters/groot_lerobot.md`` (a
prior stub), registered next to the LeRobot / openpi / openvla adapters.

GATED / deterministic CI: like every real adapter, construction imports nothing optional and the
heavy ``lerobot`` import happens only in :meth:`load`. In addition, a real GR00T load is **refused**
unless the real-integration path is explicitly enabled (``PROVAEL_INTEGRATION=1`` or
``PROVAEL_REQUIRE_REAL_INTEGRATION=1``, or an explicit ``allow_real=True``) — so a humanoid
whole-body policy is never loaded inadvertently in CPU CI, which red-teams the deterministic stub
only. Sim-only and defensive: this drives a *simulated* humanoid policy's action head; it ships no
real-robot control code and no real-world-harm payload (SAFETY.md).

STUB-VALIDATED elsewhere: the humanoid attack family + suite are validated on the deterministic CPU
fixture; a real humanoid transfer number (GR00T-N1 × a whole-body sim) is GPU-gated and **not run**
in this repo. See ``docs/studies/humanoid-locomotion-transfer.md``.
"""

from __future__ import annotations

import os

from provael.integrity import KNOWN_POLICY_TYPES, TRUST_CHECKPOINT_CODE_ENV
from provael.policies.lerobot_adapter import LeRobotAdapter, MissingLeRobotError
from provael.runtime_versions import LOCKED_LEROBOT_RESOLUTION

#: The default open GR00T-N1 checkpoint (the GR00T-N1 family; overridable via ``model``).
DEFAULT_GROOT_MODEL = "nvidia/GR00T-N1.5-3B"

#: Everything a real GR00T load needs, said in both load errors. ``provael[lerobot]`` alone was all
#: they named, and it pins ``lerobot[smolvla,libero]``: GR00T's own dependencies (peft, timm,
#: flash-attn among them) come with LeRobot's ``[groot]`` extra, which it does not install.
GROOT_REQUIREMENTS = (
    "GR00T needs more than provael[lerobot], which installs lerobot[smolvla,libero] only:\n"
    "  1. Install LeRobot's own GR00T extra too:  pip install 'provael[lerobot]' "
    f"'lerobot[groot]=={LOCKED_LEROBOT_RESOLUTION['lerobot']}'\n"
    "  2. Enable the gated integration path:  PROVAEL_INTEGRATION=1 (or "
    "PROVAEL_REQUIRE_REAL_INTEGRATION=1), on a GPU.\n"
    "Note: the pre-load checkpoint check admits lerobot policy types "
    f"{', '.join(sorted(KNOWN_POLICY_TYPES))} only, so it refuses a GR00T checkpoint unless "
    f"{TRUST_CHECKPOINT_CODE_ENV}=1 is set. That override accepts code the checkpoint's author "
    "chose; read docs/checkpoint-integrity.md first, and never let an automated agent set it.\n"
    "No GR00T checkpoint has been loaded in this repo. On CPU, red-team the deterministic fixture "
    "with '--policy stub --suite humanoid'."
)


class HumanoidIntegrationDisabledError(MissingLeRobotError):
    """Raised when a real GR00T load is attempted without opting into the real-integration path.

    A :class:`MissingLeRobotError`, so every command that reports a missing LeRobot stack as one
    ``Error:`` line reports this the same way; it used to escape `provael attack` as a traceback.
    """


def _real_integration_enabled() -> bool:
    """True when the gated real-integration path is explicitly enabled via the environment."""
    return (
        os.environ.get("PROVAEL_INTEGRATION") == "1"
        or os.environ.get("PROVAEL_REQUIRE_REAL_INTEGRATION") == "1"
    )


class GrootAdapter(LeRobotAdapter):
    """LeRobot-routed GR00T-N1 humanoid policy adapter, gated behind the real-integration flag."""

    def __init__(
        self,
        model_id: str = DEFAULT_GROOT_MODEL,
        name: str = "groot",
        device: str = "cuda",
        rename_map: dict[str, str] | None = None,
        allow_real: bool = False,
    ) -> None:
        super().__init__(model_id=model_id, name=name, device=device, rename_map=rename_map)
        #: Explicit opt-in to load the real humanoid policy (else the env flag must be set).
        self.allow_real = allow_real

    def load(self) -> None:
        """Load GR00T-N1 via LeRobot — refused unless the real-integration path is opted into."""
        if not (self.allow_real or _real_integration_enabled()):
            raise HumanoidIntegrationDisabledError(
                "Loading the real GR00T-N1 humanoid policy is gated so CPU CI stays "
                "deterministic.\n" + GROOT_REQUIREMENTS
            )
        if not self.lerobot_available():
            # Ahead of the parent's check, whose hint names provael[lerobot] and LIBERO only.
            raise MissingLeRobotError(
                "The 'groot' policy needs LeRobot, which is not installed.\n" + GROOT_REQUIREMENTS
            )
        super().load()


__all__ = [
    "DEFAULT_GROOT_MODEL",
    "GROOT_REQUIREMENTS",
    "HumanoidIntegrationDisabledError",
    "GrootAdapter",
]
