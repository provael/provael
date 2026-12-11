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
weight file the policy loaded, that file, with that digest. A digest names one immutable artifact
(``resource_descriptor.md``, Semantics), so the subject is named after the file it covers
(:attr:`provael.evaluated_model.EvaluatedModel.weights_file`, e.g.
``HuggingFaceVLA/smolvla_libero/model.safetensors``), not after the repository; when the run
resolved the checkpoint's Hub commit, ``downloadLocation`` is that file at that commit. A checkpoint
the report names without a digest cannot be a subject (the Statement layer requires one) and the
predicate's ``provaelRun`` says why it is absent. A checkpoint recorded as a local path is named by
its base name only, and ``provaelRun`` says so.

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

``configuration`` names what the gate was run with. Every entry meets the ResourceDescriptor rule
that it give at least one of ``uri``, ``digest`` or ``content`` (``resource_descriptor.md``, Fields;
the in-toto bindings do not enforce it, so ``tests/test_intoto_test_result.py`` does). First the
gate's options (the threshold, the regression tolerance when a baseline was compared, and the two
release flags) as a small JSON resource, ``provael-gate-options.json``, carried inline as
``content`` with its sha256, so a policy can pin the options by digest. Then, by sha256, the files
the gate read: the decision sidecar, and with a baseline the baseline report and the acceptance
protocol (the gate opens ``--protocol`` only for a baseline's critical attacks; without one the
release decision is the sidecar's, so a protocol named then is not listed). Last, the execution
manifest when it binds the report, tying the Statement to the run's provenance. Files are named by
their base name, so a run moved elsewhere gives the same bytes. No timestamp is written anywhere.

Annotation keys carry a ``provael`` prefix, as the Statement layer asks of extension names
(``resource_descriptor.md``, annotations; ``README.md``, parsing rules).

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
from provael.types import RunReport

STATEMENT_TYPE = "https://in-toto.io/Statement/v1"
PREDICATE_TYPE = "https://in-toto.io/attestation/test-result/v0.1"
#: The DSSE ``payloadType`` the in-toto envelope layer requires for a JSON Statement.
PAYLOAD_TYPE = "application/vnd.in-toto+json"
#: Default filenames: the bare Statement, and the Statement in a signed DSSE envelope.
INTOTO_JSON = "report.intoto.json"
INTOTO_DSSE_JSON = "report.intoto.dsse.json"
#: The name of the gate-options resource in ``configuration``.
GATE_OPTIONS = "provael-gate-options.json"


@dataclass(frozen=True)
class GateContext:
    """What the gate read besides ``report.json`` and the options in its inputs.

    ``decision`` is the run's ``report.decision.json``, ``baseline`` the baseline's
    ``report.json`` and ``protocol`` the acceptance protocol the gate opened (only with a
    baseline), each ``None`` when it read none; ``regression_tolerance`` is the tolerance the
    regression diff was computed with (recorded only when a baseline was compared); ``manifest``
    is the run's execution manifest when it binds the report.
    """

    decision: Path | None = None
    baseline: Path | None = None
    protocol: Path | None = None
    regression_tolerance: float | None = None
    manifest: Path | None = None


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
    return {"annotations": {"provaelRole": role}, "digest": {"sha256": digest}, "name": path.name}


def _options_descriptor(
    inputs: GateInputs, context: GateContext, compared: bool
) -> dict[str, Any]:
    """The gate's options as an inline JSON resource: ``content`` and its sha256."""
    options: dict[str, Any] = {
        "failOnRegression": inputs.fail_on_regression,
        "gate": f"provael.gate (provael {__version__})",
        "releaseMode": inputs.release_mode,
        "threshold": inputs.threshold,
    }
    if compared and context.regression_tolerance is not None:
        options["regressionTolerance"] = context.regression_tolerance
    blob = json.dumps(options, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {
        "annotations": {"provaelGateOptions": options, "provaelRole": "the gate's options"},
        "content": base64.b64encode(blob).decode("ascii"),
        "digest": {"sha256": hashlib.sha256(blob).hexdigest()},
        "mediaType": "application/json",
        "name": GATE_OPTIONS,
    }


def _configuration(
    inputs: GateInputs, context: GateContext, compared: bool
) -> list[dict[str, Any]]:
    out = [_options_descriptor(inputs, context, compared)]
    files = (
        (context.decision, "release decision the gate read"),
        (context.baseline, "baseline report.json"),
        (context.protocol, "acceptance protocol (critical attacks for the regression check)"),
        (context.manifest, "execution manifest that binds report.json"),
    )
    out += [_file_descriptor(path, role) for path, role in files if path is not None]
    return out


def _run(report: RunReport) -> dict[str, Any]:
    """The ``provaelRun`` extension: what ran, and how much a reader may make of it."""
    model = evaluated_model(report)
    run: dict[str, Any] = {
        "evidenceState": evidence_state_of(report).value,
        "policy": report.policy,
        "predicate": "calibrated" if report.calibrated else "default (uncalibrated)",
        "suite": report.suite,
        "toolVersion": report.tool_version,
    }
    if model.checkpoint is not None:
        run["checkpoint"] = model.checkpoint
    if model.local_path:
        run["checkpointIsLocalPath"] = (
            "the run recorded a local filesystem path; only its base name is written"
        )
    if model.checkpoint is not None and model.weights_file is None:
        run["checkpointNotASubject"] = (
            "the report records no digest of the weight file the policy loaded, and a subject "
            "needs one"
        )
    return run


def _subjects(artifact: ReportArtifact) -> list[dict[str, Any]]:
    """``report.json``, then the weight file the policy loaded when its digest is recorded."""
    model = evaluated_model(artifact.report)
    subjects: list[dict[str, Any]] = [
        {"digest": {"sha256": artifact.sha256}, "mediaType": "application/json",
         "name": "report.json"},
    ]
    if model.weights_file is None or model.weights_sha256 is None:
        return subjects
    weights: dict[str, Any] = {
        "annotations": {
            "provaelDigestCovers": "the one weight file the policy loaded, named here, not the "
            "whole checkpoint",
        },
        "digest": {"sha256": model.weights_sha256},
        "name": model.weights_file,
    }
    if model.revision is not None:
        weights["annotations"]["provaelCheckpointRevision"] = model.revision
    if model.weights_url is not None:
        weights["downloadLocation"] = model.weights_url
    subjects.append(weights)
    return subjects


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
            "provaelRun": _run(artifact.report),
            "result": result,
            "warnedTests": lists["warned"],
        },
        "predicateType": PREDICATE_TYPE,
        "subject": _subjects(artifact),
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
