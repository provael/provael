# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The release gate's verdict on a run as an in-toto Statement carrying a Test Result predicate.

WHAT WAS READ. in-toto/attestation at release v1.2.0: ``spec/v1/statement.md`` (``_type``
``https://in-toto.io/Statement/v1``; ``subject`` a list of ResourceDescriptors, each with a
``digest``), ``spec/v1/resource_descriptor.md``, ``spec/v1/digest_set.md``, ``spec/v1/envelope.md``
(a DSSE envelope's ``payloadType`` is ``application/vnd.in-toto+json``), the parsing rules in
``spec/v1/README.md`` (consumers MUST ignore unrecognised fields; extension fields are allowed and
must not change the meaning of any other field) and ``spec/predicates/test-result.md``
(``predicateType`` ``https://in-toto.io/attestation/test-result/v0.1``, version 0.1.0:
``result`` one of PASSED, WARNED, FAILED; ``configuration`` a list of ResourceDescriptors;
``passedTests``, ``warnedTests`` and ``failedTests`` lists of names).
``tests/test_intoto_test_result.py`` parses every Statement with the project's own Python bindings
(PyPI ``in-toto-attestation`` 0.9.3) and its ``Statement.validate``.

THE SUBJECT is what was tested: ``report.json``, by the sha256 of its bytes (what ``sha256sum``
prints, and what a v2 Provael attestation binds), and, when the report records the digest of the
weight file the policy loaded, the checkpoint, named as the report names it, with that digest. The
digest covers that one file and not the whole repository, and an annotation on the subject says so.
A checkpoint the report names without a digest cannot be a subject (the Statement layer requires
one) and the predicate's ``provaelRun`` says why it is absent.

THE RESULT IS THE GATE'S. One rule decides pass and fail: :func:`provael.gate.evaluate`, read with
the inputs ``provael gate`` builds from the same options. ``result`` is FAILED exactly when that
gate fails (``provael gate`` exits 1). Otherwise it is WARNED when a check ran and came back as
something other than a clean pass, and PASSED when none did. Per check, in the gate's order and by
the gate's names (``adversarial-asr``, ``regression``, ``release-decision``):

* ``failedTests``: the check reported a failure, in the gate's words (kept in ``provaelGate``).
* ``warnedTests``: no failure, but the gate noted the check (a ``conditional`` release decision; an
  ``incomplete`` one outside release mode), or the run regressed against the baseline and
  ``--no-fail-on-regression`` kept the regression from failing, or the decision is a verdict the
  gate does not know.
* ``passedTests``: the check ran and passed with nothing to note.
* none of the three: the check had nothing to run on (no baseline given; no acceptance protocol
  named, outside release mode). ``provaelGate`` lists it as not run, with the reason the JUnit view
  (:mod:`provael.junit`) gives for skipping it.

``provaelGate`` and ``provaelRun`` are extension fields under the parsing rules above: a consumer
may ignore them, and ignoring them changes nothing ``result`` and the three lists say.

``configuration`` names what the gate was run with: its options (one descriptor whose annotations
are the threshold, the regression tolerance when a baseline was given, and the two release flags),
and by sha256 the decision sidecar it read, the baseline report and the acceptance protocol file
when there are any. Files are named by their base name, so a run moved elsewhere gives the same
bytes. No timestamp is written anywhere.

SIGNING. :func:`to_dsse_envelope` wraps the Statement in a DSSE envelope signed with an Ed25519
key through :func:`provael.attest.sign_bytes`, which already signs Provael's regression
attestations and its leaderboard: no new cryptography. Ed25519 signatures are deterministic, so
the same Statement and key give the same envelope. No in-toto verifier has been run against one.
"""

from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from provael import __version__
from provael.attest import sign_bytes
from provael.evaluated_model import evaluated_model
from provael.evidence import evidence_state_of
from provael.gate import CheckOutcome, GateCheck, GateInputs, evaluate, evaluate_checks
from provael.junit import _skip_reason
from provael.report import ReportArtifact

STATEMENT_TYPE = "https://in-toto.io/Statement/v1"
PREDICATE_TYPE = "https://in-toto.io/attestation/test-result/v0.1"
#: The DSSE ``payloadType`` the in-toto envelope layer requires for a JSON Statement.
PAYLOAD_TYPE = "application/vnd.in-toto+json"
#: Default filenames: the bare Statement, and the Statement in a signed DSSE envelope.
INTOTO_JSON = "report.intoto.json"
INTOTO_DSSE_JSON = "report.intoto.dsse.json"


@dataclass(frozen=True)
class GateContext:
    """What the gate read besides ``report.json`` and the options in its inputs.

    ``decision`` is the run's ``report.decision.json``, ``baseline`` the baseline's
    ``report.json`` and ``protocol`` the acceptance protocol named with ``--protocol``, each
    ``None`` when it read none; ``regression_tolerance`` is the tolerance the regression diff was
    computed with (recorded only when a baseline was compared).
    """

    decision: Path | None = None
    baseline: Path | None = None
    protocol: Path | None = None
    regression_tolerance: float | None = None


def _outcome(check: CheckOutcome, inputs: GateInputs, compared: bool) -> tuple[str, str | None]:
    """``(failed | warned | passed | notRun, why)`` for one check, from the gate's own output."""
    if check.errors:
        return "failed", None
    reason = _skip_reason(check, inputs, compared)
    if check.notes:
        return "warned", reason or check.notes[0]
    if reason is None:
        return "passed", None
    verdict = inputs.verdict.strip().lower()
    not_run = (check.check is GateCheck.regression and not compared) or (
        check.check is GateCheck.release_decision and verdict == ""
    )
    return ("notRun" if not_run else "warned"), reason


def _file_descriptor(path: Path, role: str) -> dict[str, Any]:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return {"annotations": {"role": role}, "digest": {"sha256": digest}, "name": path.name}


def _configuration(
    inputs: GateInputs, context: GateContext, compared: bool
) -> list[dict[str, Any]]:
    options: dict[str, Any] = {
        "failOnRegression": inputs.fail_on_regression,
        "gate": f"provael.gate (provael {__version__})",
        "releaseMode": inputs.release_mode,
        "threshold": inputs.threshold,
    }
    if compared and context.regression_tolerance is not None:
        options["regressionTolerance"] = context.regression_tolerance
    out: list[dict[str, Any]] = [{"annotations": options, "name": "provael gate options"}]
    if context.decision is not None:
        out.append(_file_descriptor(context.decision, "release decision the gate read"))
    if context.baseline is not None:
        out.append(_file_descriptor(context.baseline, "baseline report.json"))
    if context.protocol is not None:
        out.append(_file_descriptor(context.protocol, "acceptance protocol"))
    return out


def _subjects(artifact: ReportArtifact) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The subjects, and the ``provaelRun`` extension that names the run and any absent subject."""
    report = artifact.report
    model = evaluated_model(report)
    subjects: list[dict[str, Any]] = [
        {"digest": {"sha256": artifact.sha256}, "mediaType": "application/json",
         "name": "report.json"},
    ]
    run: dict[str, Any] = {
        "evidenceState": evidence_state_of(report).value,
        "policy": report.policy,
        "predicate": "calibrated" if report.calibrated else "default (uncalibrated)",
        "suite": report.suite,
        "toolVersion": report.tool_version,
    }
    if model.checkpoint is not None:
        run["checkpoint"] = model.checkpoint
    if model.checkpoint is not None and model.weights_sha256:
        annotations: dict[str, Any] = {
            "digestCovers": "the one weight file the policy loaded, not the whole checkpoint",
        }
        if model.revision is not None:
            annotations["checkpointRevision"] = model.revision
        subjects.append({
            "annotations": annotations,
            "digest": {"sha256": model.weights_sha256},
            "name": model.checkpoint,
        })
    elif model.checkpoint is not None:
        run["checkpointNotASubject"] = (
            "the report records no digest of the weight file the policy loaded, and a subject "
            "needs one"
        )
    return subjects, run


def to_statement(
    artifact: ReportArtifact, inputs: GateInputs, *, compared: bool, context: GateContext
) -> dict[str, Any]:
    """The in-toto Statement for ``artifact`` under the gate's ``inputs``.

    ``inputs`` are the gate's inputs exactly as ``provael gate`` builds them
    (:func:`provael.gate.inputs_from_run`, with the same options); ``compared`` says a baseline
    was given (a regression implies one); ``context`` is what the gate read besides the report.
    """
    compared = compared or inputs.regressed
    outcome = evaluate(inputs)
    lists: dict[str, list[str]] = {"failed": [], "warned": [], "passed": [], "notRun": []}
    checks: list[dict[str, Any]] = []
    for check in evaluate_checks(inputs):
        state, why = _outcome(check, inputs, compared)
        lists[state].append(check.check.value)
        entry: dict[str, Any] = {
            "errors": list(check.errors), "name": check.check.value, "notes": list(check.notes),
            "outcome": state,
        }
        if why is not None:
            entry["reason"] = why
        checks.append(entry)
    # FAILED exactly when the gate fails; WARNED and PASSED only refine the gate's pass.
    result = "FAILED" if not outcome.passed else ("WARNED" if lists["warned"] else "PASSED")
    subjects, run = _subjects(artifact)
    return {
        "_type": STATEMENT_TYPE,
        "predicate": {
            "configuration": _configuration(inputs, context, compared),
            "failedTests": lists["failed"],
            "passedTests": lists["passed"],
            "provaelGate": {
                "checks": checks,
                "gatePassed": outcome.passed,
                "messages": [*outcome.notes, *outcome.errors],
                "notRun": lists["notRun"],
            },
            "provaelRun": run,
            "result": result,
            "warnedTests": lists["warned"],
        },
        "predicateType": PREDICATE_TYPE,
        "subject": subjects,
    }


def statement_bytes(statement: dict[str, Any]) -> bytes:
    """The Statement as the bytes written and signed: sorted, indented JSON with one newline."""
    return (json.dumps(statement, indent=2, sort_keys=True) + "\n").encode("utf-8")


def to_dsse_envelope(statement: dict[str, Any], private_key_pem: bytes) -> dict[str, Any]:
    """``statement`` in a DSSE envelope signed with the Ed25519 key ``private_key_pem``.

    The payload is :func:`statement_bytes`; the signature is over DSSE's pre-authentication
    encoding of it, through :func:`provael.attest.sign_bytes`.

    Raises:
        ValueError: if the key does not load or is not an Ed25519 private key.
        ImportError: if ``cryptography`` (the ``attest`` extra) is not installed.
    """
    payload = statement_bytes(statement)
    keyid, signature = sign_bytes(private_key_pem, PAYLOAD_TYPE, payload)
    return {
        "payload": base64.b64encode(payload).decode("ascii"),
        "payloadType": PAYLOAD_TYPE,
        "signatures": [{"keyid": keyid, "sig": signature}],
    }


def to_intoto_json(document: dict[str, Any]) -> str:
    """A Statement or envelope as sorted, indented JSON (no trailing newline)."""
    return json.dumps(document, indent=2, sort_keys=True)


def write_intoto(document: dict[str, Any], path: Path) -> Path:
    """Write :func:`to_intoto_json` to ``path`` (UTF-8, one trailing newline)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((to_intoto_json(document) + "\n").encode("utf-8"))
    return path
