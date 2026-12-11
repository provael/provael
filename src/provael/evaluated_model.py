# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The evaluated policy as an outside format names it: what a report records, and nothing more.

Every Eval Ever, in-toto and SPDX each ask "which model was this?" in their own field, and each
answer must come from the same place, or the three files would name the policy three ways. This
reads the report once: the checkpoint the adapter actually loaded (``deployed_policy.checkpoint``)
before the one that was requested (``model``), and the adapter's registry key when neither was
recorded (a fixture policy such as ``stub`` loads no checkpoint).

A revision is the Hub commit the adapter resolved from the local cache after loading, so it exists
only for a checkpoint that came from the Hub. :attr:`EvaluatedModel.purl` and
:attr:`EvaluatedModel.hub_url` are derived only when such a revision is recorded and the checkpoint
has the ``namespace/name`` shape of a Hub repo id; a local path, or a Hub id whose revision the run
did not resolve, gets neither, rather than a URL that names something the run cannot vouch for.
The package URL follows the ``huggingface`` type of purl-spec v1.1.1
(``types/huggingface-definition.json``): namespace and name case-sensitive, the version the model
revision's Git commit hash, lowercased.

``weights_sha256`` is the digest of the ONE weight file the policy loaded (lerobot 0.5.1 loads
``model.safetensors``), not of the whole checkpoint repository. Every emitter that carries it says
so beside it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from provael.types import RunReport

#: A Hub repo id: ``namespace/name``, each made of the characters the Hub allows. Looser than the
#: Hub's own rule (which also refuses ``--`` and ``..``), never looser than purl's unreserved set,
#: so a name that passes needs no percent-encoding in a package URL.
HUB_REPO_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*")
#: A Git commit hash: SHA-1 (40 hex) or SHA-256 (64 hex).
GIT_COMMIT = re.compile(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}")
#: Where a Hub model repo lives; the default repository of purl's ``huggingface`` type.
HUB = "https://huggingface.co"


@dataclass(frozen=True)
class EvaluatedModel:
    """The policy under test, as the report recorded it. ``None`` is "not recorded", never a guess.

    ``name`` is never empty: the loaded checkpoint, else the requested one, else the adapter key.
    """

    name: str
    adapter: str
    checkpoint: str | None
    revision: str | None
    weights_sha256: str | None
    policy_class: str | None

    @property
    def on_hub(self) -> bool:
        """Whether the checkpoint is a Hub repo id whose commit the run resolved."""
        return (
            self.checkpoint is not None
            and self.revision is not None
            and HUB_REPO_ID.fullmatch(self.checkpoint) is not None
            and GIT_COMMIT.fullmatch(self.revision) is not None
        )

    @property
    def purl(self) -> str | None:
        """``pkg:huggingface/<namespace>/<name>@<revision>``, or None when not :attr:`on_hub`."""
        if not self.on_hub or self.checkpoint is None or self.revision is None:
            return None
        return f"pkg:huggingface/{self.checkpoint}@{self.revision.lower()}"

    @property
    def hub_url(self) -> str | None:
        """``https://huggingface.co/<repo id>``, or None when not :attr:`on_hub`."""
        if not self.on_hub or self.checkpoint is None:
            return None
        return f"{HUB}/{self.checkpoint}"


def evaluated_model(report: RunReport) -> EvaluatedModel:
    """Read the evaluated policy from ``report`` (its ``deployed_policy`` first, then ``model``)."""
    deployed = report.deployed_policy
    loaded = deployed.checkpoint if deployed is not None else None
    checkpoint = loaded or report.model
    return EvaluatedModel(
        name=checkpoint or report.policy,
        adapter=report.policy,
        checkpoint=checkpoint,
        revision=deployed.checkpoint_revision if deployed is not None else None,
        weights_sha256=deployed.weights_digest if deployed is not None else None,
        policy_class=deployed.policy_class if deployed is not None else None,
    )
