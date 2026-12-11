# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Every runtime deprecation, recorded once: the name, when it began warning, when it goes, and
what replaces it.

WHY ONE TABLE. ``provael certify`` was announced for removal in 0.46.0 and shipped in three more
releases before a changelog said so (``docs/support-policy.md``, "Deprecation as practised"). Its
removal version lived in a docstring and in a warning string, where no test could read it. Here a
deprecated name has one :class:`Deprecation` record, its warning text is built from that record by
:func:`message`, and ``tests/test_deprecations.py`` fails once ``provael.__version__`` reaches a
record's removal version while the name still resolves. A missed removal then stops the release
that reaches it, instead of shipping unnoticed: remove the name, or give it a new removal version
here and say in ``CHANGELOG.md`` that the first one was missed.

WHAT A RECORD NAMES. A Python name is dotted from its module
(``provael.attest.VerifyResult.ok``); its code calls :func:`warn`. A CLI command or option is
written as it is typed (``provael <command>`` or ``provael <command> --<option>``); its command
prints :func:`message` on stderr, since a :class:`DeprecationWarning` is not shown to someone at a
terminal. The test resolves both kinds, and checks that each replacement resolves too.

NOTHING IN PROVAEL CALLS A DEPRECATED NAME. Its own code uses the replacement, or a private helper
the public name wraps, so a warning always comes from the caller's code. The test suite turns these
warnings into errors outside a test that expects one (``filterwarnings`` in ``pyproject.toml``).

The reference server (the ``[hosted]`` extra) is experimental and off by default, and the
deprecation window in the support policy does not cover it, so its routes are not recorded here.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True)
class Deprecation:
    """One deprecated name and its schedule."""

    #: The name as a caller writes it: dotted for Python, ``provael <command> [--option]`` for
    #: the CLI.
    name: str
    #: The first release whose code warns.
    since: str
    #: The release that removes the name. At least two minor releases after ``since``.
    removal: str
    #: What to use instead, written the same way as ``name``.
    replacement: str


#: Every deprecated name that still resolves. A record leaves this table in the release that removes
#: its name.
DEPRECATIONS: Final[tuple[Deprecation, ...]] = (
    Deprecation(
        name="provael.attest.VerifyResult.ok",
        since="0.51.0",
        removal="0.53.0",
        replacement="provael.attest.VerifyResult.overall_strict_ok",
    ),
    Deprecation(
        name="provael.evidence.transfer_status_of",
        since="0.51.0",
        removal="0.53.0",
        replacement="provael.evidence.evidence_state_of",
    ),
)

_BY_NAME: Final[dict[str, Deprecation]] = {d.name: d for d in DEPRECATIONS}


def message(name: str) -> str:
    """The warning text for ``name``, built from its record; :class:`KeyError` if it has none."""
    record = _BY_NAME[name]
    return (
        f"{record.name} is deprecated and will be removed in {record.removal}; "
        f"use {record.replacement} instead."
    )


def warn(name: str, *, stacklevel: int = 3) -> None:
    """Raise the :class:`DeprecationWarning` for ``name``, attributed to the code that used it.

    The default ``stacklevel`` suits a call made directly inside the deprecated function or
    property: 1 is this function, 2 the deprecated name, 3 the code that used it.
    """
    warnings.warn(message(name), DeprecationWarning, stacklevel=stacklevel)


__all__ = ["DEPRECATIONS", "Deprecation", "message", "warn"]
