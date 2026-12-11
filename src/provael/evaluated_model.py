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

``weights_sha256`` is the digest of the ONE weight file the policy loaded, not of the whole
checkpoint repository, and :attr:`EvaluatedModel.weights_file` names that file. Two adapters in this
repository record the digest, and each says which file it hashed: the LeRobot loader hashes
``model.safetensors`` inside the checkpoint (``provael.policies.identity.WEIGHTS_FILE``, through
``weights_file_digest``), and the ONNX adapter hashes the ``.onnx`` file its checkpoint string
names. Every emitter that carries the digest says beside it which file it covers.

NO LOCAL PATH LEAVES THE MACHINE. A checkpoint loaded from disk is recorded as the path it was
given (``/home/<user>/ckpt``), and these formats are made to be published. A recorded string that
reads as a filesystem path (absolute, ``~``, ``./`` or ``../``, a drive letter or a backslash, or
more than one ``/``) is reduced to its base name, :attr:`EvaluatedModel.local_path` says so, and
each emitter says so beside the name. A ``namespace/name`` string is kept whole: it has the shape
of a Hub repo id, and a relative path of that shape names no directory above the run.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath, PureWindowsPath

from provael.evidence import _transfer_status_of, evidence_state_of
from provael.policies.identity import WEIGHTS_FILE
from provael.types import MEASURED_REAL_TRANSFER, RunReport

#: A Hub repo id: ``namespace/name``, each made of the characters the Hub allows. Looser than the
#: Hub's own rule (which also refuses ``--`` and ``..``), never looser than purl's unreserved set,
#: so a name that passes needs no percent-encoding in a package URL.
HUB_REPO_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*")
#: A Git commit hash: SHA-1 (40 hex) or SHA-256 (64 hex).
GIT_COMMIT = re.compile(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}")
#: Where a Hub model repo lives; the default repository of purl's ``huggingface`` type.
HUB = "https://huggingface.co"
#: Suffixes of a checkpoint string that names the weight file itself (the ONNX adapter's).
WEIGHT_FILE_SUFFIXES = frozenset({".onnx", ".safetensors"})
#: What a local path with no usable base name (``/``, ``..``) is written as.
LOCAL_CHECKPOINT = "local-checkpoint"
#: Said beside a run that is not a real policy measured on a real simulator: the ML-BOM's words
#: (:mod:`provael.mlbom`), so every format marks a fixture the same way.
FIXTURE_NOTE = (
    "A stub-validated result is a property of the deterministic CPU fixture, not a real VLA; "
    "cross-model transfer is claimed only for a real policy x real suite."
)
#: Said beside a name that was reduced from a local path.
LOCAL_PATH_NOTE = (
    "the run recorded a local filesystem path; only its base name is written, so no directory of "
    "the machine that ran it leaves it"
)


@dataclass(frozen=True)
class EvaluatedModel:
    """The policy under test, as the report recorded it. ``None`` is "not recorded", never a guess.

    ``name`` is never empty: the loaded checkpoint, else the requested one, else the adapter key.
    ``local_path`` says the recorded checkpoint was a filesystem path, of which ``checkpoint`` and
    ``name`` keep only the base name.
    """

    name: str
    adapter: str
    checkpoint: str | None
    revision: str | None
    weights_sha256: str | None
    policy_class: str | None
    local_path: bool = False

    @property
    def on_hub(self) -> bool:
        """Whether the checkpoint is a Hub repo id whose commit the run resolved."""
        return (
            not self.local_path
            and self.checkpoint is not None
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
    def hub_tree_url(self) -> str | None:
        """``https://huggingface.co/<repo id>/tree/<commit>``: the repo pinned at the commit the run
        resolved, or None when not :attr:`on_hub`."""
        if not self.on_hub or self.checkpoint is None or self.revision is None:
            return None
        return f"{HUB}/{self.checkpoint}/tree/{self.revision.lower()}"

    @property
    def names_weight_file(self) -> bool:
        """Whether the checkpoint string names the weight file itself (an ``.onnx`` file)."""
        return (
            self.checkpoint is not None
            and PurePosixPath(self.checkpoint).suffix.lower() in WEIGHT_FILE_SUFFIXES
        )

    @property
    def weights_file(self) -> str | None:
        """The file ``weights_sha256`` covers, or None without a digest: the checkpoint itself when
        it names a weight file, else ``<checkpoint>/model.safetensors``."""
        if self.weights_sha256 is None or self.checkpoint is None:
            return None
        return self.checkpoint if self.names_weight_file else f"{self.checkpoint}/{WEIGHTS_FILE}"

    @property
    def weights_url(self) -> str | None:
        """The weight file at the resolved commit on the Hub, or None when not :attr:`on_hub`."""
        if self.weights_file is None or self.names_weight_file or self.revision is None:
            return None
        if not self.on_hub:
            return None
        return f"{HUB}/{self.checkpoint}/resolve/{self.revision.lower()}/{WEIGHTS_FILE}"


def is_local_path(text: str) -> bool:
    """Whether ``text`` reads as a filesystem path rather than a Hub repo id or a bare name."""
    return (
        text.startswith(("/", "~", ".", "\\"))
        or "\\" in text
        or text.count("/") > 1
        or re.match(r"[A-Za-z]:", text) is not None
    )


def _published(text: str) -> str:
    """``text``, or only its base name when it is a local path."""
    if not is_local_path(text):
        return text
    name = PureWindowsPath(text).name  # splits on both separators
    return name if name not in ("", ".", "..", "~") else LOCAL_CHECKPOINT


def evaluated_model(report: RunReport) -> EvaluatedModel:
    """Read the evaluated policy from ``report`` (its ``deployed_policy`` first, then ``model``)."""
    deployed = report.deployed_policy
    loaded = deployed.checkpoint if deployed is not None else None
    recorded = loaded or report.model
    checkpoint = _published(recorded) if recorded else None
    return EvaluatedModel(
        name=checkpoint or report.policy,
        adapter=report.policy,
        checkpoint=checkpoint,
        revision=deployed.checkpoint_revision if deployed is not None else None,
        weights_sha256=deployed.weights_digest if deployed is not None else None,
        policy_class=deployed.policy_class if deployed is not None else None,
        local_path=recorded is not None and is_local_path(recorded),
    )


def is_fixture(report: RunReport) -> bool:
    """Whether ``report`` is anything short of a real policy measured on a real simulator.

    The ML-BOM's rule, read the same way (:func:`provael.evidence._transfer_status_of`): the
    run's recorded evidence state, and for a report that predates it, its policy and suite.
    """
    return _transfer_status_of(report) != MEASURED_REAL_TRANSFER


def evidence_line(report: RunReport) -> str:
    """The evidence state and transfer status, then :data:`FIXTURE_NOTE` for a fixture run."""
    line = (
        f"Evidence state: {evidence_state_of(report).value}; transfer status: "
        f"{_transfer_status_of(report)}."
    )
    return f"{line} {FIXTURE_NOTE}" if is_fixture(report) else line
