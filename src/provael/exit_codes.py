# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The process exit codes the ``provael`` command uses, named, as they are today.

WHY THIS MODULE NAMES THEM AND DOES NOT RENUMBER THEM. A CI script or a coding agent decides what
to do next from the exit status, so the codes are a public interface, and scripts written against
0.48 already branch on them. The codes grew one command at a time, and two of them mean more than
one thing; ``docs/exit-codes.md`` says exactly which command uses which code for what, and
``tests/test_exit_codes.py`` holds that page to the code. Renumbering would be cleaner and would
break every one of those scripts, so it waits for a major version, if it happens at all.

The overloads, stated plainly:

* **1** is a check that ran and failed (``provael gate``, ``attack --fail-on``, a
  ``report --baseline`` regression, ``leaderboard verify``), but also a ``submit`` step that
  failed, an ``sim-to-real --dry-run`` that produced a malformed artifact set, a ``power-trace``
  that wrote a trace it cannot use (no samples, or the device's calibration constants unconfirmed
  or different), a ``ros-audit`` observation that ended before its bound or could not be written
  to its end, and any uncaught Python exception: a traceback on stderr means a crash, not a
  verdict.
* **2** is bad input or usage (click's own usage errors and most refusals), but also a check that
  failed in ``verify-checkpoint``, ``mitigation`` (a defense rejected for its benign cost),
  ``submit`` (a report that does not validate) and ``offline-study`` (an artifact that failed its
  own shape check).
* **3 to 10** are ``attest --verify`` only, one per distinguishable verification failure
  (:mod:`provael.attest`).
"""

from __future__ import annotations

from provael.attest import (
    EXIT_DIGEST_MISMATCH,
    EXIT_KEY_REVOKED_OR_EXPIRED,
    EXIT_KEYID_MISMATCH,
    EXIT_MALFORMED,
    EXIT_OK,
    EXIT_SIGNATURE_INVALID,
    EXIT_SUBJECT_MISMATCH,
    EXIT_UNSIGNED,
    EXIT_UNTRUSTED_SIGNER,
)

#: The command did what it was asked and found nothing to fail on.
OK = EXIT_OK

#: A check ran and failed (see the module docstring for the other uses of 1).
CHECK_FAILED = 1

#: Bad input or usage, the default for a refusal (see the module docstring for the other uses).
USAGE = 2

#: ``attest --verify`` only: each code names one failure, so a script can branch on which.
ATTEST_VERIFY: dict[int, str] = {
    EXIT_DIGEST_MISMATCH: "digest mismatch: the payload does not match its digest",
    EXIT_UNSIGNED: "unsigned: there is no signature to verify",
    EXIT_SIGNATURE_INVALID: "signature invalid",
    EXIT_UNTRUSTED_SIGNER: (
        "untrusted signer: the signature checks out, but not against a key you trust"
    ),
    EXIT_KEYID_MISMATCH: "key id mismatch: the signature names another key",
    EXIT_KEY_REVOKED_OR_EXPIRED: "key revoked, or outside its validity window",
    EXIT_SUBJECT_MISMATCH: "subject mismatch: the bundle binds another report",
    EXIT_MALFORMED: "malformed bundle",
}

#: Every code the CLI can exit with on purpose.
DOCUMENTED: frozenset[int] = frozenset({OK, CHECK_FAILED, USAGE, *ATTEST_VERIFY})

__all__ = ["ATTEST_VERIFY", "CHECK_FAILED", "DOCUMENTED", "OK", "USAGE"]
