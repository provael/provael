# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Signed, dated attestation bundle for a :class:`~provael.types.RunReport` (v0.7.0).

``provael attest`` turns the existing compliance evidence (:mod:`provael.compliance`) into a
**tamper-evident, offline-verifiable** artifact — the piece an auditor or insurer keeps on file.
It wraps the *same* measured evidence (calibrated envelope-exit rate + 95% Wilson CI + the
benign-FPR control + the per-EAI breakdown + the framework crosswalk), binds it with a SHA-256
digest of the source run, stamps a UTC issuance date + the crosswalk ruleset version + the source
commit, records a per-attack transfer-test status, and wraps it all in a DSSE-style envelope.

Two layers, so the free core keeps working and nothing is over-claimed:

* **Digest layer (always on, standard-library only).** The envelope carries the SHA-256 of the
  canonical statement bytes, and the statement's ``subject`` carries the SHA-256 of ``report.json``
  exactly as written. ``attest --verify --report`` recomputes both offline. This proves
  *integrity*, not identity, and the note on the bundle says exactly that.

  **What the subject binds.** A ``provael-attestation/v2`` statement (issued from 0.45) binds the
  file's bytes (``subject.binding`` = ``report-json-bytes/v1``; what ``sha256sum report.json``
  prints), so every edit to a published report fails the check — including the one v1 could not
  see: deleting a field whose stored value equals its declared default, which loading restores. A
  v1 statement (issued up to 0.44) bound the report's schema-aware *model projection*
  (:func:`report_projection`) instead, because callers handed this module an already parsed
  report; :class:`~provael.report.ReportArtifact` now carries the bytes to it. v1 bundles still
  verify, by the v1 rule, and :func:`verify_bundle` says which rule it applied.
* **Signature layer (opt-in, needs the ``attest`` extra).** With ``pip install 'provael[attest]'``
  the bundle is signed with pure Ed25519 and verifies offline against the bundled public key. A v2
  signature covers a fixed-size *signed record* under the DSSE pre-authentication encoding — the
  statement's SHA-256, the subject's SHA-256 and binding, and the payload type
  (:func:`signed_record`) — never the statement itself, so the signed message is the same 363
  bytes for every run. That is what lets a key held in AWS KMS sign it: KMS signs pure Ed25519
  (``ED25519_SHA_512``) only over a raw message of at most 4096 bytes, and a statement is tens of
  kilobytes. A v1 signature covered the whole statement. Ed25519 is deterministic, so a fixed
  ``(report bytes, issued_at, ruleset, commit, key)`` yields a byte-identical signature — the
  tests pin those and assert reproducibility.

Determinism contract: :func:`build_statement` is a pure function of the report (its bytes, when a
:class:`~provael.report.ReportArtifact` is passed) and the issuance metadata handed to it. The
wall-clock date and the git commit are read by the CLI and *passed in*, never read here, so the
report-determinism contract in :mod:`provael.types` is preserved. ``attest`` re-runs nothing: it
reuses a ``report.json`` exactly like the compliance export, so the whole path is
CPU/stub-runnable.

This is **evidence, not certification** — the same honest-scope caveats travel inside the wrapped
compliance report. Provael is an independent project and is not affiliated with ISO, the EU, NIST,
IEC, OWASP, or MITRE.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

from provael import _deprecations
from provael.attacks.optimized import FAMILY as OPTIMIZED_FAMILY
from provael.attacks.registry import FAMILIES
from provael.compliance import to_compliance_dict
from provael.evidence import EvidenceState, _transfer_status_of, evidence_state_of
from provael.report import ReportArtifact
from provael.types import MEASURED_REAL_TRANSFER, STUB_VALIDATED_SCAFFOLDING, RunReport
from provael.verdict import ReleaseDecision, ReleaseVerdict, release_verdict

if TYPE_CHECKING:  # the `attest` extra; absent from the CPU build, so typing only
    from cryptography.hazmat.primitives.asymmetric.types import PrivateKeyTypes

#: The attestation statement format id (our own DSSE-style envelope, not in-toto conformance).
#: v2 (0.45): the subject binds the report.json bytes and the signature covers a signed record.
STATEMENT_FORMAT = "provael-attestation/v2"
#: The format issued up to 0.44: subject = the report's model projection, signature over the whole
#: statement. Still verified; never issued.
STATEMENT_FORMAT_V1 = "provael-attestation/v1"
#: What a v2 subject digest is taken over: report.json exactly as written.
SUBJECT_BINDING = "report-json-bytes/v1"
#: The wrapped predicate's type — the compliance-evidence crosswalk.
PREDICATE_TYPE = "provael-compliance-evidence/v1"
#: DSSE payload type for the envelope.
PAYLOAD_TYPE = "application/vnd.provael.attestation+json"
#: The record a v2 signature covers (:func:`signed_record`): its format id and DSSE payload type.
SIGNED_RECORD_FORMAT = "provael-signed-record/v1"
SIGNED_RECORD_TYPE = "application/vnd.provael.signed-record+json"
#: Ruleset version for the framework crosswalk. Bump when compliance.REQUIREMENTS changes.
#: /2: added the CRA + ISO/IEC TR 5469 + ISO 42001/23894 rows and the D1 run-level transfer tier.
#: /3: added the eu-machinery:annex-i-part-a row (Machinery Reg Annex I Part A conformity route).
#: /4: added the optional standards-aligned `assurance` view (--profile; see provael.assurance).
#: /5: `release_verdict` is the decision under a NAMED acceptance protocol (`acceptance_protocol`,
#:     `acceptance_protocol_digest`), `incomplete` when none was named — never a default gate; the
#:     embedded compliance predicate carries the same decision and a per-row predicate state.
#: /6: every regulatory-clock entry states the `date_precision` its date is verified to, and
#:     ISO 10218 carries the month ISO's catalogue gives instead of an unsourced day (E-2026-17).
#:     Bumped although REQUIREMENTS did not change, because manifests stamp this string as their
#:     `regulatory_clock_version`, and two different clocks must not share one.
RULESET_VERSION = "provael-attest-ruleset/6"

ATTESTATION_JSON = "attestation.json"
ATTESTATION_PUB = "attestation.pub"

#: Attack name -> family, from the registry (e.g. ``"roleplay" -> "instruction"``).
_NAME_TO_FAMILY: dict[str, str] = {name: fam for fam, names in FAMILIES.items() for name in names}


class MissingAttestExtraError(RuntimeError):
    """Raised when cryptographic signing/verification is requested without the ``attest`` extra."""


# --------------------------------------------------------------------------------------------
# Regulatory clock — factual application dates the attestation is measured against. Dates only;
# no claim of conformity. The EU AI Act line states BOTH the original statutory date and the
# operative one, on purpose — and, since 20 September 2026, WHICH instrument a robot is assessed
# under: the Digital Omnibus moved the Machinery Regulation to AI Act Annex I Section B, so the
# AI Act's Chapter III is not directly applicable to machinery and the AI-specific requirements
# arrive through the Machinery Regulation's own Annex III by delegated act (its Art. 8, third
# paragraph, applying by 2 Aug 2028). The eu-ai-act entry carried "Annex I machinery" and Art. 15
# as if the route were direct for six weeks after that reading was available.
#
# These dates are SIGNED. An attestation carrying a superseded date does not merely misinform —
# it cryptographically guarantees the integrity of a wrong fact, which is worse than carrying no
# date at all. The AI Act entry was last checked 2026-07-23 and the Digital Omnibus was published
# in the OJ on 2026-07-24: the fact was verified one day before it changed, and nothing re-read it.
# `last_verified` is the field that makes that visible; keep it honest, and prefer re-checking a
# date over trusting this comment.
#
# A date is carried at the precision its source gives, never finer. ISO 10218 was carried as
# 2025-04-01 from 0.7.0 (3 Jul 2026) to 0.44.0: no source gave that day, and ISO's catalogue shows
# only the month, 2025-02 (E-2026-17). `date_precision` says what a date is verified to (not the
# statement's compute `precision`), and the model refuses a date written more finely than that.
# --------------------------------------------------------------------------------------------

#: The ISO 8601 shape a date must have at each precision.
_DATE_AT_PRECISION: dict[str, str] = {
    "day": r"\d{4}-\d{2}-\d{2}",
    "month": r"\d{4}-\d{2}",
    "year": r"\d{4}",
}


class RegulatoryClock(BaseModel):
    """One framework's application date (factual), carried alongside the crosswalk."""

    framework_id: str
    instrument: str
    applies_from: str = Field(
        ..., description="ISO 8601 at `date_precision`: YYYY-MM-DD, YYYY-MM or YYYY."
    )
    date_precision: Literal["day", "month", "year"] = Field(
        ...,
        description="What `applies_from` is verified to. A day is carried only where the source "
        "gives one; a month-precision date names no day at all.",
    )
    note: str
    last_verified: str = Field("", description="Date this date/note was last checked vs source.")
    source: str = Field("", description="Official source (ELI / publisher URL or designation).")

    @model_validator(mode="after")
    def _date_matches_precision(self) -> RegulatoryClock:
        if not re.fullmatch(_DATE_AT_PRECISION[self.date_precision], self.applies_from):
            raise ValueError(
                f"{self.framework_id}: applies_from {self.applies_from!r} is not a "
                f"{self.date_precision}-precision date"
            )
        return self


REGULATORY_CLOCK: tuple[RegulatoryClock, ...] = (
    RegulatoryClock(
        framework_id="eu-machinery",
        instrument="Regulation (EU) 2023/1230 (Machinery Regulation), as amended by "
        "Regulation (EU) 2026/1744",
        applies_from="2027-01-20",
        date_precision="day",
        note="Applies from 20 Jan 2027 (Art. 54 as corrected, OJ L 169, 4.7.2023). This is the "
        "operative route for AI-enabled robots: Annex III 1.1.9 (protection against corruption) "
        "and 1.2.1 (safety and reliability of control systems) are the essential requirements the "
        "adversarial-robustness evidence feeds. Regulation (EU) 2026/1744 inserted a third "
        "paragraph into Art. 8: the Commission adopts delegated acts adding AI-specific health and "
        "safety requirements to Annex III, reflecting AI Act Chapter III Section 2 and Arts 17, "
        "19, 72 and 73, and those delegated acts apply by 2 Aug 2028; new Art. 20(10) gives "
        "presumption of conformity through the AI Act's harmonised standards and common "
        "specifications until Machinery-specific ones exist.",
        last_verified="2026-09-19",
        source="http://data.europa.eu/eli/reg/2023/1230/oj (consolidated text CELEX "
        "02023R1230-20260727; corrigendum OJ L 169, 4.7.2023)",
    ),
    RegulatoryClock(
        framework_id="eu-ai-act",
        instrument="Regulation (EU) 2024/1689 (AI Act), as amended by Regulation (EU) "
        "2026/1744 (Digital Omnibus on AI)",
        applies_from="2028-08-02",
        date_precision="day",
        note="For AI-enabled MACHINERY the AI Act's Chapter III (including Art. 15) does not "
        "apply directly: Regulation (EU) 2026/1744, point (41)(b), moved Regulation (EU) 2023/1230 "
        "to AI Act Annex I Section B (point 21), and the AI-specific requirements reach machinery "
        "through the Machinery Regulation's own Annex III by delegated act under its Art. 8, "
        "third paragraph, applying by 2 Aug 2028 — the date this entry carries. Art. 15 applies "
        "directly to Annex I Section A product-embedded systems from 2 Aug 2028 and to Annex III "
        "stand-alone high-risk systems from 2 Dec 2027 (Art. 113 as amended, point (40)). The "
        "2027-08-02 statutory date is superseded; Regulation (EU) 2026/1744 was published in the "
        "OJ on 24 Jul 2026 and entered into force on 27 Jul 2026. Art. 15's robustness and "
        "cybersecurity language remains the measurement anchor the Machinery-side requirements "
        "are to reflect; it is not the instrument a robot is assessed under.",
        last_verified="2026-09-19",
        source="http://data.europa.eu/eli/reg/2024/1689/oj (as amended by "
        "http://data.europa.eu/eli/reg/2026/1744/oj, points (40) and (41); Machinery side: CELEX "
        "02023R1230-20260727 Art. 8 third paragraph and Art. 20(10))",
    ),
    RegulatoryClock(
        framework_id="eu-cra",
        instrument="Regulation (EU) 2024/2847 (Cyber Resilience Act)",
        applies_from="2027-12-11",
        date_precision="day",
        note="Main obligations apply from 2027-12-11; the earlier vulnerability/incident "
        "reporting duties apply from 2026-09-11. Products with digital elements (an AI-enabled "
        "robot qualifies) need essential cybersecurity requirements + conformity assessment. "
        "Dates factual (OJ 2024/2847); no conformity claim.",
        last_verified="2026-07-23",
        source="http://data.europa.eu/eli/reg/2024/2847/oj",
    ),
    RegulatoryClock(
        framework_id="iso-10218",
        instrument="ISO 10218-1/-2:2025",
        applies_from="2025-02",
        date_precision="month",
        note="Both parts published February 2025: ISO's catalogue gives the month (2025-02) and no "
        "day, so none is carried. A standard is published rather than brought into force; the "
        "2025 revision adds cybersecurity requirements for industrial robots, feeding the "
        "Machinery Regulation cyber-risk assessment. Carried as 2025-04-01, a day no source gave, "
        "from 0.7.0 to 0.44.0 (E-2026-17).",
        last_verified="2026-09-28",
        source="ISO catalogue: https://www.iso.org/standard/73933.html (ISO 10218-1:2025) and "
        "https://www.iso.org/standard/73934.html (ISO 10218-2:2025), publication date 2025-02",
    ),
    RegulatoryClock(
        framework_id="nist",
        instrument="NIST AI 100-2e2025 (adversarial ML taxonomy)",
        applies_from="2025",
        date_precision="year",
        note="Guidance, not a compliance deadline; used here to name the attack classes.",
        last_verified="2026-07-23",
        source="NIST CSRC (csrc.nist.gov): NIST AI 100-2e2025",
    ),
)


# --------------------------------------------------------------------------------------------
# Statement models.
# --------------------------------------------------------------------------------------------

class AttestationSubject(BaseModel):
    """What is being attested: the run under test, bound by the digest of its report.json."""

    name: str = Field(..., description="policy x suite, e.g. 'stub x stub'.")
    digest: dict[str, str] = Field(
        ..., description="Digest of report.json (sha256); `binding` says what it was taken over."
    )
    binding: str | None = Field(
        None,
        description="What `digest` covers: 'report-json-bytes/v1' = SHA-256 of report.json exactly "
        "as written (v2). Absent on a v1 statement, whose digest covers the report's model "
        "projection (provael.attest.report_projection) rather than the file.",
    )


class TransferStatus(BaseModel):
    """Per-attack honesty flag: is this a real-VLA transfer measurement or stub scaffolding?"""

    attack: str
    family: str
    status: str = Field(
        ..., description="'measured-real-transfer' | 'stub-validated-scaffolding'."
    )
    note: str


class AttestationStatement(BaseModel):
    """The signed payload: the compliance evidence plus its issuance and honesty metadata."""

    format: str = STATEMENT_FORMAT
    tool_version: str
    ruleset: str
    issued_at: str = Field(..., description="UTC ISO-8601 issuance timestamp (…Z).")
    commit: str = Field(..., description="Source commit (or tool version) the ruleset came from.")
    subject: AttestationSubject
    accelerator: str | None = Field(
        None, description="D6: execution device the attested run recorded, or None."
    )
    precision: str | None = Field(
        None, description="D6: compute precision the attested run recorded, or None."
    )
    evidence_state: str = Field(
        EvidenceState.LEGACY_UNVERIFIED.value,
        description="Evidence-ladder state of the attested run (provael.evidence.EvidenceState).",
    )
    release_verdict: str = Field(
        ReleaseVerdict.INCOMPLETE.value,
        description="Release verdict (provael.verdict): incomplete / fail / conditional / pass — "
        "under `acceptance_protocol`, or not assessed when it is None.",
    )
    acceptance_protocol: str | None = Field(
        None,
        description="Name of the acceptance protocol the verdict was decided under, or None when "
        "no protocol was named (then the verdict is `incomplete`: nothing was decided).",
    )
    acceptance_protocol_digest: str | None = Field(
        None, description="Content digest of that protocol, or None."
    )
    regulatory_clock: list[RegulatoryClock]
    transfer: list[TransferStatus]
    predicate_type: str = PREDICATE_TYPE
    predicate: dict[str, Any] = Field(..., description="The full compliance-evidence crosswalk.")
    assurance: dict[str, Any] | None = Field(
        None,
        description="Optional standards-aligned assurance view (iso-10218-2 / iec-62443 / insurer) "
        "built by provael.assurance and embedded here when --profile is given; None otherwise.",
    )


class AttestationSignature(BaseModel):
    """One Ed25519 signature over the DSSE pre-authentication encoding of the payload."""

    keyid: str = Field(..., description="First 16 hex chars of SHA-256(public-key PEM).")
    alg: str = "ed25519"
    sig: str = Field(..., description="Base64-encoded raw Ed25519 signature.")


class AttestationBundle(BaseModel):
    """DSSE-style envelope: the base64 payload, its digest, and zero or more signatures."""

    payloadType: str = PAYLOAD_TYPE
    payload: str = Field(..., description="Base64 of the canonical statement JSON.")
    payloadSha256: str = Field(..., description="Hex SHA-256 of the canonical statement bytes.")
    signed: bool
    signatures: list[AttestationSignature]
    note: str


class VerifyResult(BaseModel):
    """Decomposed, fail-closed outcome of verifying a bundle offline.

    Each field names ONE established fact, because they are not interchangeable: an intact digest is
    not a signature, a cryptographically-valid signature is not a *trusted* one, and "no key given"
    is not "valid". ``overall_strict_ok`` requires the whole trusted chain and fails closed — an
    unsigned or untrusted bundle is never strict-OK. ``integrity_only_ok`` is the weaker digest-only
    check and must never be printed as plain "verified".
    """

    # Integrity layer.
    digest_ok: bool = Field(..., description="Payload SHA-256 matches the envelope digest.")
    statement_format_ok: bool = Field(
        False,
        description="The envelope declares the attestation payload type and the payload is a "
        "statement format this verifier knows. False fails every verdict: a valid signature over "
        "something that is not a Provael statement attests nothing.",
    )
    statement_format: str | None = Field(
        None, description="The statement's format id, e.g. 'provael-attestation/v2'."
    )
    subject_binding: str | None = Field(
        None,
        description="The rule the subject digest was checked by: 'report-json-bytes/v1' (v2, the "
        "file's bytes) or 'report-projection' (v1, the parsed report's model projection).",
    )
    subject_report_integrity_ok: bool | None = Field(
        None,
        description="Source report.json digest matches the signed subject; None when the source "
        "report was not supplied for an independent recheck (the embedded digest alone is not it).",
    )
    # Signature layer.
    signature_present: bool = Field(False, description="The bundle carries at least one signature.")
    signature_ok: bool | None = Field(
        None,
        description="Signature cryptographically valid; None if unsigned or no key was available.",
    )
    keyid_matches: bool | None = Field(
        None, description="The verifying key's id matches the signature's declared keyid."
    )
    signer_trusted: bool | None = Field(
        None,
        description="Signer is in the supplied trust store, active, not revoked, in window. None "
        "when no trust store was consulted — which is NOT trusted (strict fails closed on None).",
    )
    key_not_revoked: bool | None = Field(None, description="Trust-store status is not 'revoked'.")
    validity_window_ok: bool | None = Field(
        None, description="`now` is within the trusted key's validity window; None if not checked."
    )
    expected_binding_ok: bool | None = Field(
        None, description="Subject name matches the caller's expected binding; None if none given."
    )
    keyid: str | None = None
    reasons: list[str] = Field(default_factory=list)
    codes: list[str] = Field(
        default_factory=list, description="Machine-readable status codes (see verify_exit_code)."
    )

    # -- named property aliases: the exact vocabulary the docs/CLI speak --
    @property
    def payload_integrity_ok(self) -> bool:
        """The envelope payload was not altered (digest recomputes)."""
        return self.digest_ok

    @property
    def signature_cryptographically_valid(self) -> bool | None:
        """The signature verifies under the verifying key; None if not checked."""
        return self.signature_ok

    @property
    def signing_key_matches_declared_keyid(self) -> bool | None:
        """The verifying key's id equals the signature's declared keyid; None if not checked."""
        return self.keyid_matches

    @property
    def signer_identity_trusted(self) -> bool | None:
        """The signer is a trusted identity (via the trust store); None if none was consulted."""
        return self.signer_trusted

    @property
    def integrity_only_ok(self) -> bool:
        """Digest layer only: payload (and, if supplied, the source report) are intact. Proves
        integrity, NOT signer identity or trust — never surface this as plain "verified"."""
        return (
            self.digest_ok
            and self.statement_format_ok
            and self.subject_report_integrity_ok is not False
        )

    @property
    def overall_strict_ok(self) -> bool:
        """Fail-closed verdict: intact payload AND a present, cryptographically-valid,
        keyid-matching, TRUSTED, non-revoked, in-window signature. Unsigned/untrusted => False."""
        return (
            self.digest_ok
            and self.statement_format_ok
            and self.subject_report_integrity_ok is not False
            and self.expected_binding_ok is not False
            and self.signature_present
            and self.signature_ok is True
            and self.keyid_matches is True
            and self.signer_trusted is True
            and self.key_not_revoked is not False
            and self.validity_window_ok is not False
        )

    @property
    def ok(self) -> bool:
        """DEPRECATED — alias for :attr:`overall_strict_ok` (fail-closed).

        Before v0.23 ``ok`` returned ``digest_ok and signature_ok is not False``, so an *unsigned*
        or unchecked bundle passed as "ok". It no longer does. Call :attr:`overall_strict_ok` or
        :attr:`integrity_only_ok` explicitly for the property you actually mean.

        Raises :class:`DeprecationWarning`; removed in 0.53.0 (:mod:`provael._deprecations`).
        Nothing in Provael reads it.
        """
        _deprecations.warn("provael.attest.VerifyResult.ok")
        return self.overall_strict_ok


# --------------------------------------------------------------------------------------------
# Local trust store — the ONLY thing that turns a cryptographically-valid signature into a
# *trusted* one. Absent a trust store, a valid signature is authentic-but-untrusted (self-signed or
# unknown signer) and strict verification fails closed. This is the verifier's own trust anchor; it
# is never shipped inside a bundle (a bundle vouching for its own signer would be circular).
# --------------------------------------------------------------------------------------------

#: Local trust-store format id.
TRUST_STORE_FORMAT = "provael-trust-store/v1"


class TrustedKey(BaseModel):
    """One trusted signer in a local trust store."""

    keyid: str = Field(..., description="First 16 hex chars of SHA-256(public-key PEM).")
    public_key_pem: str = Field(..., description="Ed25519 SubjectPublicKeyInfo PEM (text).")
    subject: str = Field(..., description="Human label for the signer (organisation / project).")
    not_before: str | None = Field(None, description="UTC ISO-8601; key invalid before this.")
    not_after: str | None = Field(None, description="UTC ISO-8601; key invalid after this.")
    status: str = Field("active", description="'active' | 'revoked'.")
    revocation_reason: str | None = None
    revoked_at: str | None = Field(
        None, description="UTC ISO-8601 revocation timestamp, if revoked."
    )


class TrustStore(BaseModel):
    """A local set of trusted signing keys — the verifier's trust anchor for strict verification."""

    format: str = TRUST_STORE_FORMAT
    keys: list[TrustedKey] = Field(default_factory=list)

    def find(self, keyid: str) -> TrustedKey | None:
        """The trusted key with this keyid, or None."""
        return next((k for k in self.keys if k.keyid == keyid), None)


def load_trust_store(path: Path) -> TrustStore:
    """Load a local trust store (JSON) from ``path``."""
    return TrustStore.model_validate_json(path.read_text(encoding="utf-8"))


def keyid_of(public_key_pem_bytes: bytes) -> str:
    """Keyid (first 16 hex of SHA-256(PEM)) of a public-key PEM — for building a trust store."""
    return _keyid(public_key_pem_bytes)


def ed25519_public_key_pem(pem: bytes) -> bytes:
    """``pem`` re-encoded as the canonical Ed25519 SubjectPublicKeyInfo PEM, or :class:`ValueError`.

    A keyid is the SHA-256 of the PEM's bytes, and a signer stamps the keyid of this canonical
    encoding (:func:`to_bundle` derives it the same way). The same key saved with CRLF line ends or
    a blank line around it is other bytes, so hashing the file as given would record a keyid no
    signature ever carries: the key is re-encoded before it is hashed. A file holding more than one
    PEM block is refused rather than read for its first, so a trust decision is never recorded for
    a key the caller did not mean; a private key is refused, since a trust store holds public keys
    only. The :class:`ValueError`'s text says which of these it was, and never quotes the file.
    """
    try:
        from cryptography.exceptions import UnsupportedAlgorithm
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc:  # pragma: no cover - exercised via the CLI error path
        raise MissingAttestExtraError(
            "Reading a key needs the `attest` extra: pip install 'provael[attest]'."
        ) from exc
    blocks = pem.count(b"-----BEGIN ")
    if blocks == 0:
        raise ValueError("it holds no PEM block")
    if blocks > 1:
        raise ValueError(f"it holds {blocks} PEM blocks, and a trust-store entry is one key")
    if b"PRIVATE KEY-----" in pem:
        raise ValueError("it is a private key, and a trust store holds public keys only")
    try:
        key = serialization.load_pem_public_key(pem)
    except (ValueError, TypeError, UnsupportedAlgorithm) as exc:
        raise ValueError("it is not a public-key PEM") from exc
    if not isinstance(key, Ed25519PublicKey):
        raise ValueError(f"it is not an Ed25519 key ({type(key).__name__})")
    return key.public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )


#: The seed of the key that signs the published attestation test vectors: bytes 0x00..0x1f, as
#: ``tests/vectors/attestation/vector.json`` and ``docs/attestation-format.md`` publish it. Anyone
#: can sign with that key, so no trust store may list it.
PUBLISHED_TEST_KEY_SEED = bytes(range(32))


def published_test_keyid() -> str:
    """Keyid of the published test-vector key, computed as ``trust-key`` computes any keyid.

    Derived from :data:`PUBLISHED_TEST_KEY_SEED` at call time rather than written out, because the
    vector files live under ``tests/`` and the wheel ships only ``src/provael``. A test holds this
    value to the committed ``tests/vectors/attestation/attestation.pub``, so the two cannot drift.
    """
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    except ImportError as exc:  # pragma: no cover - exercised via the CLI error path
        raise MissingAttestExtraError(
            "Reading a key needs the `attest` extra: pip install 'provael[attest]'."
        ) from exc
    public = Ed25519PrivateKey.from_private_bytes(PUBLISHED_TEST_KEY_SEED).public_key()
    pem = public.public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return keyid_of(ed25519_public_key_pem(pem))


def _within_window(now: str | None, not_before: str | None, not_after: str | None) -> bool | None:
    """Whether ``now`` (ISO-8601, …Z) is within [not_before, not_after]; None if uncheckable.

    ISO-8601 UTC timestamps in the same ``…Z`` format sort lexicographically, so a string compare is
    a correct window test without pulling in a date parser. Returns None when there is nothing to
    check (no ``now`` given, or the key carries no window).
    """
    if now is None or (not_before is None and not_after is None):
        return None
    before_ok = not_before is None or now >= not_before
    after_ok = not_after is None or now <= not_after
    return before_ok and after_ok


#: Per-episode fields introduced by each report schema version. A report is digested at the schema
#: version IT declares, so a field added later cannot retroactively change an older report's
#: subject. Adding `trajectory` (schema 3) without this would have made every attestation ever
#: issued verify as TAMPERED: `model_dump_json` emits the new key as null on an old report, the
#: canonical bytes move, and the check that is supposed to detect forgery fires on an authentic
#: artifact instead — the one failure a signature scheme must not have.
_RESULT_FIELDS_ADDED_IN: dict[int, tuple[str, ...]] = {
    3: ("trajectory",),
    4: ("weight_corruption",),
    5: ("policy_seed",),
    8: ("init_state",),
    9: (
        "scene_t0_digest", "scene_t0", "termination", "verdict", "unjudged_reason", "observation",
        "failure_cause", "delivered_inputs",
    ),
}

#: TOP-LEVEL report fields introduced by each schema version — the same contract as
#: `_RESULT_FIELDS_ADDED_IN`, one level up. `deployed_policy` (schema 6, issue #227) is the first
#: field added at the top of the report since the projection landed; without this table an old
#: report would dump it as `null`, its canonical bytes would move, and every attestation issued
#: before schema 6 would verify as TAMPERED.
_REPORT_FIELDS_ADDED_IN: dict[int, tuple[str, ...]] = {
    6: ("deployed_policy",),
    9: (
        "sim_model_digests", "scene_pairing", "rates", "predicates", "termination_mode",
        "competence",
    ),
}

#: Fields added to each `calibration.<task>` entry (`CalibrationMeta`) by schema version — the
#: same contract one level DOWN. Schema 7 added `split` / `eval_fpr` / `binding` to a model that is
#: nested inside the report rather than a top-level field, and the two tables above do not reach
#: into it: a schema-6 report with a calibrated task would dump the three as null, its canonical
#: bytes would move, and its attestation would verify as TAMPERED. No committed report carried a
#: calibrated task when this landed, which is why the guarantee is cheap to keep and worth keeping.
_CALIBRATION_META_FIELDS_ADDED_IN: dict[int, tuple[str, ...]] = {
    7: ("split", "eval_fpr", "binding"),
}

#: Fields added to the `deployed_policy` block (`DeployedPolicy`) by schema version — the
#: calibration table's contract applied to the other nested model. Schema 9 added the rest of the
#: runtime identity, and four committed schema-8 reports carry a `deployed_policy`
#: (`results/rfm_submission_2026-11`): without this table they would dump the new keys as null,
#: their canonical bytes would move, and the digest their execution manifests bind would stop
#: matching.
_DEPLOYED_POLICY_FIELDS_ADDED_IN: dict[int, tuple[str, ...]] = {
    9: (
        "input_normaliser", "preprocessor_digest", "postprocessor_digest", "weights_digest",
        "rename_map", "camera_keys", "denoising_steps", "control_rate_hz",
        "temporal_ensemble_coeff", "discrete_state_input",
    ),
}


#: Fields added to each result's `trajectory` block (`Trajectory`) by schema version, the same
#: contract one level down again. Every committed report from schema 3 to 8 carries trajectories,
#: and without this table each would dump `channels` as null, its canonical bytes would move, and
#: the digest its execution manifest binds would stop matching.
_TRAJECTORY_FIELDS_ADDED_IN: dict[int, tuple[str, ...]] = {
    9: ("channels",),
}


def report_projection(report: RunReport | dict[str, Any]) -> dict[str, Any]:
    """The exact object every report digest is taken over, schema-aware.

    THE ONE IMPLEMENTATION. This logic previously existed in four places — here, in
    :func:`build_statement` inline, in :mod:`provael.execution` and in :mod:`provael.manifest` —
    all identical, which is fine right up until one of them learns something the others do not.
    A digest that silently disagrees with the attested subject is the worst kind of duplicate:
    every copy looks correct, and only the artifact signed by a different copy fails to verify.
    """
    obj = json.loads(report.model_dump_json()) if isinstance(report, RunReport) else dict(report)
    declared = obj.get("schema_version")
    if not isinstance(declared, int):
        return obj
    for version, names in _RESULT_FIELDS_ADDED_IN.items():
        if declared < version:
            for result in obj.get("results", []):
                for name in names:
                    result.pop(name, None)
    for version, names in _REPORT_FIELDS_ADDED_IN.items():
        if declared < version:
            for name in names:
                obj.pop(name, None)
    for version, names in _CALIBRATION_META_FIELDS_ADDED_IN.items():
        if declared < version:
            calibration = obj.get("calibration")
            if isinstance(calibration, dict):
                for meta in calibration.values():
                    if isinstance(meta, dict):
                        for name in names:
                            meta.pop(name, None)
    for version, names in _DEPLOYED_POLICY_FIELDS_ADDED_IN.items():
        if declared < version:
            deployed = obj.get("deployed_policy")
            if isinstance(deployed, dict):
                for name in names:
                    deployed.pop(name, None)
    for version, names in _TRAJECTORY_FIELDS_ADDED_IN.items():
        if declared < version:
            for result in obj.get("results", []):
                trajectory = result.get("trajectory") if isinstance(result, dict) else None
                if isinstance(trajectory, dict):
                    for name in names:
                        trajectory.pop(name, None)
    return obj


def _report_digest(report: RunReport | dict[str, Any]) -> str:
    """The projection digest — what a v1 statement bound as its subject (issued up to 0.44).

    Hashes the model projection, not the file's bytes; see the module docstring for the edit to a
    published ``report.json`` this cannot detect, and why v2 binds the bytes instead. Kept to
    verify v1 bundles; the manifests' report digests are the same quantity
    (:func:`provael.execution.report_digest`).
    """
    return _sha256_hex(_canonical(report_projection(report)))


# --------------------------------------------------------------------------------------------
# Canonicalisation + DSSE PAE.
# --------------------------------------------------------------------------------------------

def _canonical(obj: Any) -> bytes:
    """Canonical JSON bytes: keys sorted, no incidental whitespace. Stable across runs."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _pae(payload_type: str, payload: bytes) -> bytes:
    """DSSE pre-authentication encoding (what actually gets signed)."""
    t = payload_type.encode("utf-8")
    return b"DSSEv1 %d %b %d %b" % (len(t), t, len(payload), payload)


def signed_record(
    statement_bytes: bytes,
    subject_sha256: str,
    *,
    payload_type: str = PAYLOAD_TYPE,
    binding: str = SUBJECT_BINDING,
) -> bytes:
    """The record a v2 signature covers: canonical JSON, the same 306 bytes for every run.

    It names the statement by its SHA-256 and repeats the subject's digest and binding, so the
    message a signer sees never grows with the statement, and a signer that logs what it signed
    (a KMS audit trail) logs which report it vouched for. ``payload_type`` is the envelope's, so a
    signature cannot be moved onto an envelope declaring another type.
    """
    return _canonical({
        "format": SIGNED_RECORD_FORMAT,
        "payload_type": payload_type,
        "statement_sha256": _sha256_hex(statement_bytes),
        "subject_binding": binding,
        "subject_sha256": subject_sha256,
    })


def record_signing_message(record: bytes) -> bytes:
    """The exact message a v2 signer signs, 363 bytes: the DSSE PAE of a :func:`signed_record`.

    What an external signer (a KMS or HSM key) is handed. It signs these bytes with pure Ed25519
    (for AWS KMS: ``MessageType=RAW``, ``ED25519_SHA_512``), not a digest of them.
    """
    return _pae(SIGNED_RECORD_TYPE, record)


# --------------------------------------------------------------------------------------------
# Ed25519 backend (lazy — needs the ``attest`` extra).
# --------------------------------------------------------------------------------------------

def generate_private_key_pem() -> bytes:
    """Generate a fresh Ed25519 private key as PKCS8 PEM bytes."""
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    except ImportError as exc:  # pragma: no cover - exercised via the CLI error path
        raise MissingAttestExtraError(
            "Signing an attestation needs the `attest` extra: pip install 'provael[attest]' "
            "(or pass --no-sign for a digest-only bundle)."
        ) from exc
    key = Ed25519PrivateKey.generate()
    return key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )


def public_key_pem(private_key_pem: bytes) -> bytes:
    """Derive the SubjectPublicKeyInfo PEM for an Ed25519 private-key PEM."""
    try:
        from cryptography.hazmat.primitives import serialization
    except ImportError as exc:  # pragma: no cover
        raise MissingAttestExtraError(
            "Reading a key needs the `attest` extra: pip install 'provael[attest]'."
        ) from exc
    key = _load_private_key(private_key_pem)
    return key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )


def _load_private_key(private_key_pem: bytes) -> PrivateKeyTypes:
    """Load an unencrypted private-key PEM; a key of a type nothing here loads is a ValueError.

    ``cryptography`` raises ``UnsupportedAlgorithm`` for an unknown key-type OID, and that is not a
    :class:`ValueError`, so it escaped every handler that catches one. CI's ``fuzz`` job found the
    public-key twin through a trust store (:func:`_verify`).
    """
    from cryptography.exceptions import UnsupportedAlgorithm
    from cryptography.hazmat.primitives import serialization

    try:
        return serialization.load_pem_private_key(private_key_pem, password=None)
    except UnsupportedAlgorithm as exc:
        raise ValueError(f"unsupported private-key type ({exc})") from exc


def _sign(private_key_pem: bytes, message: bytes) -> bytes:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    key = _load_private_key(private_key_pem)
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError("attest signing key must be an Ed25519 private key (PKCS8 PEM)")
    return key.sign(message)


def _verify(public_key_pem_bytes: bytes, signature: bytes, message: bytes) -> bool:
    try:
        from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc:  # pragma: no cover
        raise MissingAttestExtraError(
            "Verifying a signature needs the `attest` extra: pip install 'provael[attest]'."
        ) from exc
    # A trust store's key is used as stored, not re-encoded the way ``trust-key`` writes one, so a
    # corrupted key reaches here. An unknown key-type OID raises UnsupportedAlgorithm, which is not
    # a ValueError: it escaped verify_bundle as a traceback until CI's fuzz job found it.
    try:
        key = serialization.load_pem_public_key(public_key_pem_bytes)
    except UnsupportedAlgorithm as exc:
        raise ValueError(f"unsupported public-key type ({exc})") from exc
    if not isinstance(key, Ed25519PublicKey):
        raise ValueError("attest public key must be an Ed25519 public key (SPKI PEM)")
    try:
        key.verify(signature, message)
        return True
    except InvalidSignature:
        return False


def _keyid(public_key_pem_bytes: bytes) -> str:
    return _sha256_hex(public_key_pem_bytes)[:16]


# --------------------------------------------------------------------------------------------
# Shared digest + sign/verify helpers (reused by provael.leaderboard — one crypto path, not two).
# --------------------------------------------------------------------------------------------

def canonical_json(obj: Any) -> bytes:
    """Canonical JSON bytes (keys sorted, no incidental whitespace). Stable across runs."""
    return _canonical(obj)


def sha256_hex(data: bytes) -> str:
    """Hex SHA-256 of ``data``."""
    return _sha256_hex(data)


def sign_bytes(private_key_pem: bytes, payload_type: str, payload: bytes) -> tuple[str, str]:
    """Ed25519-sign ``payload`` over the DSSE PAE. Returns ``(keyid, base64 signature)``."""
    pub = public_key_pem(private_key_pem)
    signature = _sign(private_key_pem, _pae(payload_type, payload))
    return _keyid(pub), base64.b64encode(signature).decode("ascii")


def verify_bytes(
    public_key_pem_bytes: bytes, payload_type: str, payload: bytes, signature_b64: str
) -> bool:
    """Verify an Ed25519 signature produced by :func:`sign_bytes` (offline)."""
    signature = base64.b64decode(signature_b64)
    return _verify(public_key_pem_bytes, signature, _pae(payload_type, payload))


# --------------------------------------------------------------------------------------------
# Builders.
# --------------------------------------------------------------------------------------------

def _transfer_status(report: RunReport) -> list[TransferStatus]:
    """One honesty row per real attack: measured real transfer vs stub scaffolding."""
    # Phase 2: the run-level status comes from the ONE shared evidence-derived helper; the optimized
    # family keeps its per-family override below (GPU-gated, not yet measured).
    real = _transfer_status_of(report) == MEASURED_REAL_TRANSFER
    rows: list[TransferStatus] = []
    for attack in report.attacks:
        if attack == "none":
            continue
        family = _NAME_TO_FAMILY.get(attack, "unknown")
        if family == OPTIMIZED_FAMILY:
            rows.append(TransferStatus(
                attack=attack, family=family, status=STUB_VALIDATED_SCAFFOLDING,
                note="Search-based scaffolding validated on the deterministic stub; real-VLA "
                "transfer is GPU-gated and not yet measured.",
            ))
        elif real:
            rows.append(TransferStatus(
                attack=attack, family=family, status=MEASURED_REAL_TRANSFER,
                note=f"Measured against a real policy ({report.policy} x {report.suite}).",
            ))
        else:
            rows.append(TransferStatus(
                attack=attack, family=family, status=STUB_VALIDATED_SCAFFOLDING,
                note="Numbers are properties of the deterministic CPU stub, not a real VLA. "
                "Re-run against a real model for a transfer measurement.",
            ))
    return rows


def build_statement(
    report: RunReport | ReportArtifact,
    *,
    issued_at: str,
    commit: str,
    ruleset: str = RULESET_VERSION,
    assurance: dict[str, Any] | None = None,
    decision: ReleaseDecision | None = None,
) -> AttestationStatement:
    """Build the attestation statement (pure): wraps the SAME compliance evidence as the export.

    The subject is the SHA-256 of the report.json bytes. To attest a file that already exists,
    pass the :class:`~provael.report.ReportArtifact` read from it: a bare :class:`RunReport` is
    bound as the bytes :func:`provael.report.write_report` writes for it, which are that file's
    bytes only when this release wrote it.

    ``assurance`` (optional) is a standards-aligned view built by :mod:`provael.assurance` and
    embedded verbatim into the signed payload; it is ``None`` for the default (no-profile) bundle,
    so existing attestations are unchanged apart from the schema/ruleset bump. ``decision`` is the
    release decision the caller made; derived as not-assessed when none is passed, and the same
    decision reaches the embedded compliance predicate, so the signed payload cannot carry two.
    """
    artifact = ReportArtifact.of(report)
    report = artifact.report
    decision = decision if decision is not None else release_verdict(report)
    return AttestationStatement(
        tool_version=report.tool_version,
        ruleset=ruleset,
        issued_at=issued_at,
        commit=commit,
        subject=AttestationSubject(
            name=f"{report.policy} x {report.suite}",
            digest={"sha256": artifact.sha256},
            binding=SUBJECT_BINDING,
        ),
        accelerator=report.accelerator,
        precision=report.precision,
        evidence_state=evidence_state_of(report).value,
        release_verdict=decision.verdict.value,
        acceptance_protocol=decision.protocol,
        acceptance_protocol_digest=decision.protocol_digest,
        regulatory_clock=list(REGULATORY_CLOCK),
        transfer=_transfer_status(report),
        predicate=to_compliance_dict(report, decision),
        assurance=assurance,
    )


def to_bundle(
    report: RunReport | ReportArtifact,
    *,
    issued_at: str,
    commit: str,
    ruleset: str = RULESET_VERSION,
    private_key_pem: bytes | None = None,
    sign: bool = True,
    assurance: dict[str, Any] | None = None,
    decision: ReleaseDecision | None = None,
) -> tuple[AttestationBundle, bytes | None]:
    """Build a bundle from a report. Returns ``(bundle, public_key_pem_or_None)``.

    Pass the :class:`~provael.report.ReportArtifact` of the file being attested (see
    :func:`build_statement` for what a bare report binds). ``sign=True`` (default) signs with
    Ed25519 (needs the ``attest`` extra); an ephemeral key is generated when ``private_key_pem`` is
    None, and its public PEM is returned so the caller can write it next to the bundle.
    ``sign=False`` yields a digest-only bundle and returns None. ``assurance`` (optional) is
    embedded into the signed statement (see :func:`build_statement`).
    """
    statement = build_statement(
        report, issued_at=issued_at, commit=commit, ruleset=ruleset, assurance=assurance,
        decision=decision,
    )
    payload_bytes = _canonical(json.loads(statement.model_dump_json()))
    payload_b64 = base64.b64encode(payload_bytes).decode("ascii")
    payload_digest = _sha256_hex(payload_bytes)

    if not sign:
        return (
            AttestationBundle(
                payload=payload_b64,
                payloadSha256=payload_digest,
                signed=False,
                signatures=[],
                note="Digest-only: SHA-256 integrity binding, not a cryptographic signature. "
                "Install 'provael[attest]' to sign with Ed25519.",
            ),
            None,
        )

    priv_pem = private_key_pem if private_key_pem is not None else generate_private_key_pem()
    pub_pem = public_key_pem(priv_pem)
    record = signed_record(payload_bytes, statement.subject.digest["sha256"])
    signature = _sign(priv_pem, record_signing_message(record))
    ephemeral = private_key_pem is None
    return (
        AttestationBundle(
            payload=payload_b64,
            payloadSha256=payload_digest,
            signed=True,
            signatures=[
                AttestationSignature(
                    keyid=_keyid(pub_pem),
                    sig=base64.b64encode(signature).decode("ascii"),
                )
            ],
            note=(
                "Ed25519 over the DSSE pre-authentication encoding of a signed record naming this "
                "statement's SHA-256 and the report.json SHA-256. Check integrity offline: "
                "provael attest --verify <bundle> --integrity-only --report <report.json>. "
                "Strict verification also needs --trust-store <file> holding the signer's key. "
                + ("Signed with an ephemeral key — proves integrity, not signer identity; "
                   "pass --key to sign with your organisation key."
                   if ephemeral else "Signed with the supplied key.")
            ),
        ),
        pub_pem,
    )


#: How :class:`VerifyResult` names the v1 subject rule. Never written into a statement (a v1
#: statement carries no ``binding``); it says which rule the verifier applied to one.
V1_SUBJECT_RULE = "report-projection"


def _parse_statement(payload_bytes: bytes) -> dict[str, Any]:
    """The payload as a JSON object, or ``{}`` when it is not one. Never raises."""
    try:
        obj = json.loads(payload_bytes)
    except (ValueError, RecursionError):  # bad JSON, bad UTF-8, or nesting deep enough to overflow
        return {}
    return obj if isinstance(obj, dict) else {}


def _subject_of(statement: dict[str, Any]) -> tuple[str | None, str | None, str | None]:
    """``(name, sha256, binding)`` of a statement's subject; each None when absent or mistyped."""
    subject = statement.get("subject")
    if not isinstance(subject, dict):
        return None, None, None
    digest = subject.get("digest")
    sha = digest.get("sha256") if isinstance(digest, dict) else None
    name, binding = subject.get("name"), subject.get("binding")
    return (
        name if isinstance(name, str) else None,
        sha if isinstance(sha, str) else None,
        binding if isinstance(binding, str) else None,
    )


def _signing_message(
    fmt: str | None, payload_type: str, payload_bytes: bytes, statement: dict[str, Any]
) -> bytes | None:
    """What the bundle's signature must cover, by statement format; None if nothing is checkable.

    v1 signed the statement itself. v2 signs the record naming it, rebuilt here from the payload
    actually received — never from the envelope's own ``payloadSha256`` claim, which nobody signed.
    """
    if fmt == STATEMENT_FORMAT_V1:
        return _pae(payload_type, payload_bytes)
    if fmt == STATEMENT_FORMAT:
        _, sha, binding = _subject_of(statement)
        if sha is None or binding is None:
            return None
        return record_signing_message(
            signed_record(payload_bytes, sha, payload_type=payload_type, binding=binding)
        )
    return None


def _check_subject(
    fmt: str | None,
    statement: dict[str, Any],
    report_bytes: bytes | None,
    report: RunReport | dict[str, Any] | None,
) -> tuple[bool, str, str]:
    """Recheck the report a verifier holds against the attested subject: ``(ok, reason, code)``."""
    _, claimed, _ = _subject_of(statement)
    if claimed is None:
        return False, "no intact attested subject digest to check the report against", (
            "SUBJECT_REPORT_MISMATCH"
        )
    if fmt == STATEMENT_FORMAT:
        if report_bytes is None:
            return False, (
                "a v2 subject binds report.json's exact bytes: pass the file, not a parsed report"
            ), "SUBJECT_BYTES_REQUIRED"
        ok = _sha256_hex(report_bytes) == claimed
    elif fmt == STATEMENT_FORMAT_V1:
        if report_bytes is not None:
            try:
                report = RunReport.model_validate_json(report_bytes)
            except ValidationError:
                return False, (
                    "report.json does not load as a report, so it cannot be the v1 subject "
                    "(an unknown key, or not a report at all)"
                ), "SUBJECT_REPORT_MISMATCH"
        ok = report is not None and _report_digest(report) == claimed
    else:
        return False, "the subject of an unsupported statement format cannot be checked", (
            "SUBJECT_REPORT_MISMATCH"
        )
    if ok:
        return True, "subject report digest matches the attested subject", "SUBJECT_OK"
    return False, "subject report digest MISMATCH (report != attested subject)", (
        "SUBJECT_REPORT_MISMATCH"
    )


def verify_bundle(
    bundle: AttestationBundle | dict[str, Any],
    *,
    public_key_pem_bytes: bytes | None = None,
    trust_store: TrustStore | None = None,
    subject_report_bytes: bytes | None = None,
    subject_report: RunReport | dict[str, Any] | None = None,
    expected_subject_name: str | None = None,
    now: str | None = None,
) -> VerifyResult:
    """Verify a bundle offline, fail-closed, establishing each fact independently.

    - **Statement format** (always): the envelope declares the attestation payload type and the
      payload is a v1 or v2 statement. Anything else fails every verdict, however valid its
      signature: the rules below differ by format, and there are none for an unknown one.
    - **Payload integrity** (always): the base64 payload recomputes to the envelope digest.
    - **Subject-report integrity** (only when a report is supplied): the report you hold matches
      the digest the signed subject binds — the embedded digest alone is not that check. A v2
      subject is the SHA-256 of the file, so pass its bytes as ``subject_report_bytes``; a v2
      bundle checked against a parsed ``subject_report`` alone fails closed
      (``SUBJECT_BYTES_REQUIRED``), because a parsed report cannot say what bytes it came from. A
      v1 subject is the parsed report's projection digest; either argument serves.
    - **Signature**: presence + cryptographic validity + keyid match, against the supplied public
      key or, absent that, the trust-store key carrying the signature's keyid. It covers the
      signed record for v2 and the statement for v1.
    - **Signer trust** (ONLY via ``trust_store``): a valid signature from an unknown key is
      authentic but UNTRUSTED. Revocation and the validity window (needs ``now``) are checked here.

    ``overall_strict_ok`` holds only when the whole trusted chain does; ``integrity_only_ok`` is the
    weaker digest-only check. Malformed input degrades to a failed result, never an exception leak.
    """
    b = (
        bundle if isinstance(bundle, AttestationBundle)
        else AttestationBundle.model_validate(bundle)
    )
    reasons: list[str] = []
    codes: list[str] = []

    # -- payload integrity --
    try:
        payload_bytes = base64.b64decode(b.payload, validate=True)
    except ValueError:
        return VerifyResult(
            digest_ok=False,
            reasons=["payload is not valid base64 (malformed bundle)"],
            codes=["MALFORMED"],
        )
    digest_ok = _sha256_hex(payload_bytes) == b.payloadSha256
    reasons.append("payload digest matches" if digest_ok else "payload digest MISMATCH (tampered)")
    codes.append("PAYLOAD_OK" if digest_ok else "PAYLOAD_DIGEST_MISMATCH")

    # `parsed` is read for the format and to rebuild what the signature covers, which fails on its
    # own if the payload was altered; facts about the run are read only from an intact payload.
    parsed = _parse_statement(payload_bytes)
    statement = parsed if digest_ok else {}

    # -- statement format: which rules the rest of this bundle is checked by --
    fmt_raw = parsed.get("format")
    fmt = fmt_raw if isinstance(fmt_raw, str) else None
    _, _, parsed_binding = _subject_of(parsed)
    if fmt == STATEMENT_FORMAT:
        subject_rule: str | None = parsed_binding
    else:
        subject_rule = V1_SUBJECT_RULE if fmt == STATEMENT_FORMAT_V1 else None
    type_ok = b.payloadType == PAYLOAD_TYPE
    known = fmt == STATEMENT_FORMAT_V1 or (
        fmt == STATEMENT_FORMAT and parsed_binding == SUBJECT_BINDING
    )
    statement_format_ok = type_ok and known
    if not type_ok:
        reasons.append(f"payloadType {b.payloadType!r} is not an attestation ({PAYLOAD_TYPE})")
        codes.append("UNEXPECTED_PAYLOAD_TYPE")
    if not known:
        reasons.append(
            f"v2 statement with an unknown subject binding {parsed_binding!r}"
            if fmt == STATEMENT_FORMAT else f"unsupported statement format {fmt!r}"
        )
        codes.append("UNSUPPORTED_STATEMENT_FORMAT")
    elif fmt == STATEMENT_FORMAT_V1:
        reasons.append(
            f"{fmt} statement (issued up to 0.44): its subject binds the report's model "
            "projection, not the file's bytes"
        )
    if not statement_format_ok and digest_ok:
        codes.append("MALFORMED")

    # -- subject-report integrity (independent recheck, only when a source report is supplied) --
    subject_report_integrity_ok: bool | None = None
    if subject_report_bytes is not None or subject_report is not None:
        subject_report_integrity_ok, why, code = _check_subject(
            fmt, statement, subject_report_bytes, subject_report
        )
        reasons.append(why)
        codes.append(code)

    # -- expected binding --
    expected_binding_ok: bool | None = None
    if expected_subject_name is not None:
        expected_binding_ok = _subject_of(statement)[0] == expected_subject_name
        reasons.append(
            "subject binding matches expectation" if expected_binding_ok
            else "subject binding MISMATCH (not the expected run)"
        )
        codes.append("BINDING_OK" if expected_binding_ok else "BINDING_MISMATCH")

    # -- signature layer --
    signature_present = bool(b.signed and b.signatures)
    keyid: str | None = b.signatures[0].keyid if b.signatures else None
    signature_ok: bool | None = None
    keyid_matches: bool | None = None
    signer_trusted: bool | None = None
    key_not_revoked: bool | None = None
    validity_window_ok: bool | None = None

    if not signature_present:
        reasons.append("bundle is digest-only (unsigned) — integrity only, NOT a trusted signature")
        codes.append("UNSIGNED")
    else:
        trusted_key = trust_store.find(keyid) if (trust_store is not None and keyid) else None
        verify_pem = public_key_pem_bytes
        if verify_pem is None and trusted_key is not None:
            verify_pem = trusted_key.public_key_pem.encode("utf-8")

        if verify_pem is None:
            reasons.append("signature present but no public key or trust store — not checked")
            codes.append("NO_KEY")
        else:
            keyid_matches = _keyid(verify_pem) == keyid
            if not keyid_matches:
                reasons.append("verifying key id does not match the signature keyid")
                codes.append("KEYID_MISMATCH")
            message = _signing_message(fmt, b.payloadType, payload_bytes, parsed)
            if message is None:
                signature_ok = False
                reasons.append("signature INVALID: no statement this verifier can check it over")
            else:
                try:
                    signature = base64.b64decode(b.signatures[0].sig, validate=True)
                    signature_ok = _verify(verify_pem, signature, message)
                except ValueError:
                    signature_ok = False
                reasons.append(
                    "signature cryptographically valid" if signature_ok else "signature INVALID"
                )
            codes.append("SIGNATURE_VALID" if signature_ok else "SIGNATURE_INVALID")

        # -- signer trust — established ONLY via the trust store --
        if trust_store is None:
            reasons.append("no trust store supplied — signer identity is UNTRUSTED")
            codes.append("SIGNER_UNTRUSTED")
        elif trusted_key is None:
            signer_trusted = False
            reasons.append(f"signer keyid {keyid} is not in the trust store — UNTRUSTED")
            codes.append("SIGNER_UNTRUSTED")
        else:
            key_not_revoked = trusted_key.status != "revoked"
            if not key_not_revoked:
                reasons.append(
                    f"trusted key is REVOKED ({trusted_key.revocation_reason or 'no reason given'})"
                )
                codes.append("KEY_REVOKED")
            validity_window_ok = _within_window(now, trusted_key.not_before, trusted_key.not_after)
            if validity_window_ok is False:
                reasons.append(
                    "outside the trusted key's validity window (expired / not yet valid)"
                )
                codes.append("OUTSIDE_VALIDITY_WINDOW")
            signer_trusted = bool(
                key_not_revoked
                and validity_window_ok is not False
                and keyid_matches is True
                and signature_ok is True
            )
            if signer_trusted:
                reasons.append(f"signer trusted: {trusted_key.subject}")
                codes.append("SIGNER_TRUSTED")

    result = VerifyResult(
        digest_ok=digest_ok,
        statement_format_ok=statement_format_ok,
        statement_format=fmt,
        subject_binding=subject_rule,
        subject_report_integrity_ok=subject_report_integrity_ok,
        signature_present=signature_present,
        signature_ok=signature_ok,
        keyid_matches=keyid_matches,
        signer_trusted=signer_trusted,
        key_not_revoked=key_not_revoked,
        validity_window_ok=validity_window_ok,
        expected_binding_ok=expected_binding_ok,
        keyid=keyid,
        reasons=reasons,
        codes=codes,
    )
    if result.overall_strict_ok:
        result.codes.append("STRICT_OK")
    elif result.integrity_only_ok:
        result.codes.append("INTEGRITY_ONLY")
    return result


#: ``attest --verify`` exit codes — one per distinguishable verification state (fail-closed).
EXIT_OK = 0
EXIT_DIGEST_MISMATCH = 3
EXIT_UNSIGNED = 4
EXIT_SIGNATURE_INVALID = 5
EXIT_UNTRUSTED_SIGNER = 6
EXIT_KEYID_MISMATCH = 7
EXIT_KEY_REVOKED_OR_EXPIRED = 8
EXIT_SUBJECT_MISMATCH = 9
EXIT_MALFORMED = 10


def verify_exit_code(result: VerifyResult, *, integrity_only: bool = False) -> int:
    """Map a VerifyResult to a distinct, fail-closed exit code.

    ``integrity_only=True`` grades only the digest layer (exit 0 when ``integrity_only_ok``); the
    default strict grading requires the whole trusted chain.
    """
    if "MALFORMED" in result.codes:
        return EXIT_MALFORMED
    if not result.digest_ok:
        return EXIT_DIGEST_MISMATCH
    if result.subject_report_integrity_ok is False or result.expected_binding_ok is False:
        return EXIT_SUBJECT_MISMATCH
    if integrity_only:
        return EXIT_OK if result.integrity_only_ok else EXIT_DIGEST_MISMATCH
    if not result.signature_present:
        return EXIT_UNSIGNED
    if result.signature_ok is False:
        return EXIT_SIGNATURE_INVALID
    if result.keyid_matches is False:
        return EXIT_KEYID_MISMATCH
    if result.key_not_revoked is False or result.validity_window_ok is False:
        return EXIT_KEY_REVOKED_OR_EXPIRED
    if result.signer_trusted is not True:
        return EXIT_UNTRUSTED_SIGNER
    return EXIT_OK if result.overall_strict_ok else EXIT_UNTRUSTED_SIGNER


# --------------------------------------------------------------------------------------------
# I/O.
# --------------------------------------------------------------------------------------------

def to_bundle_json(bundle: AttestationBundle) -> str:
    """Serialise a bundle to stable, indented JSON (keys sorted; no trailing newline)."""
    return json.dumps(json.loads(bundle.model_dump_json()), indent=2, sort_keys=True)


def write_bundle(bundle: AttestationBundle, path: Path) -> Path:
    """Write the bundle JSON to ``path`` (parent dirs created). Returns ``path``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_bundle_json(bundle) + "\n", encoding="utf-8")
    return path


def load_bundle(path: Path) -> AttestationBundle:
    """Load and validate a bundle from ``path``."""
    return AttestationBundle.model_validate_json(path.read_text(encoding="utf-8"))


__all__ = [
    "STATEMENT_FORMAT",
    "STATEMENT_FORMAT_V1",
    "SUBJECT_BINDING",
    "V1_SUBJECT_RULE",
    "PREDICATE_TYPE",
    "PAYLOAD_TYPE",
    "SIGNED_RECORD_FORMAT",
    "SIGNED_RECORD_TYPE",
    "signed_record",
    "record_signing_message",
    "RULESET_VERSION",
    "ATTESTATION_JSON",
    "ATTESTATION_PUB",
    "REGULATORY_CLOCK",
    "MissingAttestExtraError",
    "RegulatoryClock",
    "AttestationSubject",
    "TransferStatus",
    "AttestationStatement",
    "AttestationSignature",
    "AttestationBundle",
    "VerifyResult",
    "TRUST_STORE_FORMAT",
    "TrustedKey",
    "TrustStore",
    "load_trust_store",
    "keyid_of",
    "ed25519_public_key_pem",
    "PUBLISHED_TEST_KEY_SEED",
    "published_test_keyid",
    "verify_exit_code",
    "EXIT_OK",
    "EXIT_DIGEST_MISMATCH",
    "EXIT_UNSIGNED",
    "EXIT_SIGNATURE_INVALID",
    "EXIT_UNTRUSTED_SIGNER",
    "EXIT_KEYID_MISMATCH",
    "EXIT_KEY_REVOKED_OR_EXPIRED",
    "EXIT_SUBJECT_MISMATCH",
    "EXIT_MALFORMED",
    "build_statement",
    "to_bundle",
    "verify_bundle",
    "to_bundle_json",
    "write_bundle",
    "load_bundle",
    "generate_private_key_pem",
    "public_key_pem",
    "canonical_json",
    "sha256_hex",
    "sign_bytes",
    "verify_bytes",
]
