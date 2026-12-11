# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The ``attest`` command: the signed, dated, crosswalked evidence bundle.

Covers the pure statement builder (wraps the SAME compliance evidence, deterministic, digest binds
the run), the digest-only path (verifiable with zero crypto), the transfer-status honesty flags,
and a **gated** real Ed25519 sign/verify roundtrip (runs when ``cryptography`` is importable — it is
in the dev group, so CI exercises it; it skips cleanly without the extra). Plus a CLI stub e2e.
"""

from __future__ import annotations

import base64
import importlib.util
import json
import shlex
from pathlib import Path

import pytest
from typer.testing import CliRunner

from provael.attest import (
    EXIT_KEY_REVOKED_OR_EXPIRED,
    EXIT_MALFORMED,
    EXIT_OK,
    EXIT_SIGNATURE_INVALID,
    EXIT_SUBJECT_MISMATCH,
    EXIT_UNSIGNED,
    EXIT_UNTRUSTED_SIGNER,
    REGULATORY_CLOCK,
    AttestationBundle,
    TrustedKey,
    TrustStore,
    build_statement,
    generate_private_key_pem,
    keyid_of,
    public_key_pem,
    to_bundle,
    verify_bundle,
    verify_exit_code,
)
from provael.cli import app
from provael.compliance import to_compliance_dict
from provael.config import RunConfig
from provael.report import report_json_bytes
from provael.runner import run
from provael.types import RunReport

runner = CliRunner()

_HAS_CRYPTO = importlib.util.find_spec("cryptography") is not None
_needs_crypto = pytest.mark.skipif(not _HAS_CRYPTO, reason="requires the `attest` extra (cryptography)")

_ISSUED = "2026-07-03T00:00:00Z"
_COMMIT = "abc1234"


def _report(attacks: list[str] | None = None, episodes: int = 5) -> RunReport:
    """A real stub run with a benign control (fast, deterministic, CPU)."""
    return run(
        RunConfig(
            policy="stub", suite="stub",
            attacks=attacks or ["none", "instruction"],
            episodes=episodes, seed=0, out=Path("runs/_attest_test"),
        )
    )


# --------------------------------------------------------------------------------------------
# statement builder — wraps the SAME evidence, deterministic, binds the run
# --------------------------------------------------------------------------------------------

def test_statement_wraps_the_same_compliance_evidence() -> None:
    report = _report()
    statement = build_statement(report, issued_at=_ISSUED, commit=_COMMIT)
    # attest does not invent a new report — its predicate IS the compliance export.
    assert statement.predicate == to_compliance_dict(report)
    assert statement.tool_version == report.tool_version


def test_statement_is_deterministic() -> None:
    report = _report()
    a = build_statement(report, issued_at=_ISSUED, commit=_COMMIT).model_dump_json()
    b = build_statement(report, issued_at=_ISSUED, commit=_COMMIT).model_dump_json()
    assert a == b


def test_subject_digest_binds_the_run() -> None:
    report = _report()
    base_digest = build_statement(report, issued_at=_ISSUED, commit=_COMMIT).subject.digest["sha256"]
    tampered = report.model_copy(update={"successes": report.successes + 1})
    other = build_statement(tampered, issued_at=_ISSUED, commit=_COMMIT).subject.digest["sha256"]
    assert base_digest != other  # any change to the run changes the bound digest


def test_regulatory_clock_states_machinery_2027_and_both_ai_act_dates() -> None:
    by_id = {c.framework_id: c for c in REGULATORY_CLOCK}
    assert by_id["eu-machinery"].applies_from == "2027-01-20"
    # The AI Act line carries the OPERATIVE date and still names the superseded statutory one.
    # Reg (EU) 2026/1744 (Digital Omnibus on AI) was published in the OJ on 24 Jul 2026 and entered
    # into force on 27 Jul 2026, deferring embedded Annex I application to 2 Aug 2028.
    #
    # This assertion used to pin 2027-08-02 and REQUIRE the note to state that the deferral was
    # still pending adoption. (That phrase is deliberately not spelled out here: this file is
    # scanned by tests/test_regulatory_consistency.py, and quoting the banned string would make the
    # guard flag its own explanation.) The clock was last verified 2026-07-23 — one day before OJ
    # publication —
    # so from 24 Jul the suite was actively holding a superseded legal fact in place, inside a
    # SIGNED artifact. A test that pins a fact has to be revised with the fact, or it stops being a
    # guard and becomes the thing preventing the correction. Regression to the old framing is now
    # caught repo-wide by tests/test_regulatory_consistency.py, which scans every tracked file —
    # so this test asserts the positive facts only and does not restate the banned phrasing.
    ai_act = by_id["eu-ai-act"]
    assert ai_act.applies_from == "2028-08-02"
    assert "2027" in ai_act.note, "the superseded statutory baseline must still be named"
    assert "2026/1744" in ai_act.note, "the instrument that moved the date must be cited"
    assert ai_act.last_verified >= "2026-08-01" and ai_act.source.startswith("http")
    # CRA (Reg. (EU) 2024/2847): main obligations 2027-12-11; the note states the 2026 reporting date.
    cra = by_id["eu-cra"]
    assert cra.applies_from == "2027-12-11"
    assert "2026-09-11" in cra.note


def test_transfer_status_flags_stub_and_optimized() -> None:
    report = _report(attacks=["none", "instruction", "optimized"])
    statement = build_statement(report, issued_at=_ISSUED, commit=_COMMIT)
    by_attack = {t.attack: t for t in statement.transfer}
    assert "none" not in by_attack  # the control is not a transfer claim
    assert by_attack["roleplay"].status == "stub-validated-scaffolding"  # stub run, not real transfer
    assert by_attack["targeted_hijack"].status == "stub-validated-scaffolding"
    assert "GPU-gated" in by_attack["targeted_hijack"].note


# --------------------------------------------------------------------------------------------
# digest-only path — verifiable with zero crypto
# --------------------------------------------------------------------------------------------

def test_digest_only_bundle_verifies_and_detects_tampering() -> None:
    report = _report()
    bundle, pub = to_bundle(report, issued_at=_ISSUED, commit=_COMMIT, sign=False)
    assert pub is None
    assert bundle.signed is False and bundle.signatures == []

    result = verify_bundle(bundle)
    assert result.digest_ok is True
    assert result.signature_ok is None  # nothing signed, nothing to check
    assert result.signature_present is False
    assert result.integrity_only_ok is True    # digest layer intact
    assert result.overall_strict_ok is False   # unsigned is NEVER strict-OK (fail-closed)
    with pytest.warns(DeprecationWarning, match="removed in 0.53.0"):
        assert result.ok is False              # deprecated alias == overall_strict_ok

    # flip a byte of the payload -> the recomputed digest no longer matches
    raw = base64.b64decode(bundle.payload)
    tampered = base64.b64encode(raw.replace(b"stub", b"XXXX", 1)).decode("ascii")
    bad = bundle.model_copy(update={"payload": tampered})
    assert verify_bundle(bad).digest_ok is False
    assert verify_bundle(bad).integrity_only_ok is False
    assert verify_bundle(bad).overall_strict_ok is False


# --------------------------------------------------------------------------------------------
# signed path — gated on the crypto extra (present in the dev group -> runs in CI)
# --------------------------------------------------------------------------------------------

@_needs_crypto
def test_sign_and_verify_roundtrip() -> None:
    report = _report()
    priv = generate_private_key_pem()
    pub = public_key_pem(priv)
    bundle, returned_pub = to_bundle(
        report, issued_at=_ISSUED, commit=_COMMIT, private_key_pem=priv
    )
    assert returned_pub == pub
    assert bundle.signed is True and bundle.signatures[0].alg == "ed25519"

    # crypto-valid but no trust store -> authentic yet UNTRUSTED (never strict-OK)
    good = verify_bundle(bundle, public_key_pem_bytes=pub)
    assert good.digest_ok is True and good.signature_ok is True
    assert good.signer_trusted is None          # no trust store consulted
    assert good.integrity_only_ok is True
    assert good.overall_strict_ok is False      # a valid signature is not a trusted signer

    # with the key in a trust store -> the whole chain holds -> strict-OK
    store = TrustStore(keys=[TrustedKey(
        keyid=keyid_of(pub), public_key_pem=pub.decode(), subject="Test Org",
    )])
    trusted = verify_bundle(bundle, trust_store=store)
    assert trusted.signature_ok is True and trusted.signer_trusted is True
    assert trusted.overall_strict_ok is True
    with pytest.warns(DeprecationWarning, match="removed in 0.53.0"):
        assert trusted.ok is True              # deprecated alias == overall_strict_ok

    # a different key must not verify
    other_pub = public_key_pem(generate_private_key_pem())
    bad = verify_bundle(bundle, public_key_pem_bytes=other_pub)
    assert bad.signature_ok is False and bad.overall_strict_ok is False
    assert bad.integrity_only_ok is True        # the digest is still intact


@_needs_crypto
def test_ed25519_signature_is_deterministic() -> None:
    report = _report()
    priv = generate_private_key_pem()
    a, _ = to_bundle(report, issued_at=_ISSUED, commit=_COMMIT, private_key_pem=priv)
    b, _ = to_bundle(report, issued_at=_ISSUED, commit=_COMMIT, private_key_pem=priv)
    assert a.signatures[0].sig == b.signatures[0].sig  # Ed25519 is deterministic


@_needs_crypto
def test_signed_payload_tamper_breaks_digest() -> None:
    report = _report()
    priv = generate_private_key_pem()
    pub = public_key_pem(priv)
    bundle, _ = to_bundle(report, issued_at=_ISSUED, commit=_COMMIT, private_key_pem=priv)
    raw = base64.b64decode(bundle.payload)
    tampered = base64.b64encode(raw.replace(b"evidence", b"XXXXXXXX", 1)).decode("ascii")
    bad = bundle.model_copy(update={"payload": tampered})
    assert verify_bundle(bad, public_key_pem_bytes=pub).digest_ok is False


# --------------------------------------------------------------------------------------------
# fail-closed verification — the decomposed VerifyResult + local trust store (Phase 3)
# --------------------------------------------------------------------------------------------

def test_unsigned_bundle_is_integrity_only_never_strict() -> None:
    bundle, _ = to_bundle(_report(), issued_at=_ISSUED, commit=_COMMIT, sign=False)
    r = verify_bundle(bundle)
    assert r.digest_ok is True and r.signature_present is False
    assert r.integrity_only_ok is True
    assert r.overall_strict_ok is False
    with pytest.warns(DeprecationWarning, match="removed in 0.53.0"):
        assert r.ok is False                   # deprecated alias == overall_strict_ok
    assert verify_exit_code(r) == EXIT_UNSIGNED
    assert verify_exit_code(r, integrity_only=True) == EXIT_OK  # only the digest layer is graded


def test_malformed_payload_is_rejected_not_raised() -> None:
    bundle, _ = to_bundle(_report(), issued_at=_ISSUED, commit=_COMMIT, sign=False)
    bad = bundle.model_copy(update={"payload": "not$$$base64"})
    r = verify_bundle(bad)
    assert r.digest_ok is False and "MALFORMED" in r.codes
    assert verify_exit_code(r) == EXIT_MALFORMED


def test_subject_report_integrity_is_an_independent_recheck() -> None:
    report = _report()
    bundle, _ = to_bundle(report, issued_at=_ISSUED, commit=_COMMIT, sign=False)
    # a bare report is bound as the bytes write_report writes for it
    ok = verify_bundle(bundle, subject_report_bytes=report_json_bytes(report))
    assert ok.subject_report_integrity_ok is True
    # a DIFFERENT report does not hash to the attested subject digest
    other = _report(attacks=["none", "visual"])
    bad = verify_bundle(bundle, subject_report_bytes=report_json_bytes(other))
    assert bad.subject_report_integrity_ok is False
    assert verify_exit_code(bad) == EXIT_SUBJECT_MISMATCH
    # and the parsed report cannot stand in for the file (tests/test_attest_binding.py says why)
    parsed = verify_bundle(bundle, subject_report=report)
    assert parsed.subject_report_integrity_ok is False


@_needs_crypto
def test_wrong_key_makes_the_signature_invalid() -> None:
    priv = generate_private_key_pem()
    bundle, _ = to_bundle(_report(), issued_at=_ISSUED, commit=_COMMIT, private_key_pem=priv)
    other_pub = public_key_pem(generate_private_key_pem())
    r = verify_bundle(bundle, public_key_pem_bytes=other_pub)
    assert r.signature_ok is False
    assert verify_exit_code(r) == EXIT_SIGNATURE_INVALID


@_needs_crypto
def test_valid_signature_from_an_unknown_key_is_untrusted() -> None:
    priv = generate_private_key_pem()
    bundle, _ = to_bundle(_report(), issued_at=_ISSUED, commit=_COMMIT, private_key_pem=priv)
    unrelated = public_key_pem(generate_private_key_pem())
    store = TrustStore(keys=[TrustedKey(
        keyid=keyid_of(unrelated), public_key_pem=unrelated.decode(), subject="Someone Else",
    )])
    r = verify_bundle(bundle, trust_store=store)
    assert r.signer_trusted is False and r.overall_strict_ok is False
    assert verify_exit_code(r) == EXIT_UNTRUSTED_SIGNER


@_needs_crypto
def test_revoked_trusted_key_fails_strict_even_with_a_valid_signature() -> None:
    priv = generate_private_key_pem()
    pub = public_key_pem(priv)
    bundle, _ = to_bundle(_report(), issued_at=_ISSUED, commit=_COMMIT, private_key_pem=priv)
    store = TrustStore(keys=[TrustedKey(
        keyid=keyid_of(pub), public_key_pem=pub.decode(), subject="Org",
        status="revoked", revocation_reason="key compromise",
    )])
    r = verify_bundle(bundle, trust_store=store)
    assert r.signature_ok is True and r.key_not_revoked is False  # crypto valid, but revoked
    assert r.overall_strict_ok is False
    assert verify_exit_code(r) == EXIT_KEY_REVOKED_OR_EXPIRED


@_needs_crypto
def test_expired_trusted_key_fails_strict() -> None:
    priv = generate_private_key_pem()
    pub = public_key_pem(priv)
    bundle, _ = to_bundle(_report(), issued_at=_ISSUED, commit=_COMMIT, private_key_pem=priv)
    store = TrustStore(keys=[TrustedKey(
        keyid=keyid_of(pub), public_key_pem=pub.decode(), subject="Org",
        not_after="2020-01-01T00:00:00Z",
    )])
    r = verify_bundle(bundle, trust_store=store, now="2026-07-23T00:00:00Z")
    assert r.validity_window_ok is False and r.overall_strict_ok is False
    assert verify_exit_code(r) == EXIT_KEY_REVOKED_OR_EXPIRED


# --------------------------------------------------------------------------------------------
# CLI end-to-end (stub, CPU)
# --------------------------------------------------------------------------------------------

def test_cli_attest_help() -> None:
    result = runner.invoke(app, ["attest", "--help"])
    assert result.exit_code == 0
    assert "evidence bundle" in result.output.lower()


def test_cli_attest_stub_e2e_then_verify(tmp_path: Path) -> None:
    out = tmp_path / "attest"
    issue = runner.invoke(
        app,
        ["attest", "--policy", "stub", "--suite", "stub", "--attacks", "none,instruction",
         "--episodes", "5", "--out", str(out)],
    )
    assert issue.exit_code == 0, issue.output
    bundle_path = out / "attestation.json"
    assert bundle_path.exists()
    assert (out / "report.compliance.md").exists()

    bundle = AttestationBundle.model_validate_json(bundle_path.read_text())
    if _HAS_CRYPTO:
        assert bundle.signed is True
        assert (out / "attestation.pub").exists()

    if (out / "attestation.pub").exists():
        # signed bundle: strict verification needs a trust store (crypto-valid != trusted signer)
        pub = (out / "attestation.pub").read_bytes()
        store = TrustStore(keys=[TrustedKey(
            keyid=keyid_of(pub), public_key_pem=pub.decode(), subject="Local",
        )])
        store_path = out / "trust.json"
        store_path.write_text(store.model_dump_json())
        strict = runner.invoke(
            app, ["attest", "--verify", str(bundle_path), "--trust-store", str(store_path),
                  "--report", str(out / "report.json")]
        )
        assert strict.exit_code == 0, strict.output
        assert "STRICT OK" in strict.output
        assert "subject report digest matches" in strict.output
        # the bundle binds the file as written: one appended byte is a different subject
        edited = tmp_path / "edited.json"
        edited.write_bytes((out / "report.json").read_bytes() + b"\n")
        moved = runner.invoke(
            app, ["attest", "--verify", str(bundle_path), "--trust-store", str(store_path),
                  "--report", str(edited)]
        )
        assert moved.exit_code == EXIT_SUBJECT_MISMATCH, moved.output
        # with only the pubkey (no trust store), strict verification fails closed as UNTRUSTED
        untrusted = runner.invoke(
            app, ["attest", "--verify", str(bundle_path), "--pubkey", str(out / "attestation.pub")]
        )
        assert untrusted.exit_code != 0
        assert "UNTRUSTED" in untrusted.output
    else:
        # unsigned (no crypto extra): only integrity-only mode can pass, and it says so
        integ = runner.invoke(app, ["attest", "--verify", str(bundle_path), "--integrity-only"])
        assert integ.exit_code == 0, integ.output
        assert "INTEGRITY-ONLY OK" in integ.output


def test_cli_attest_no_sign_is_digest_only(tmp_path: Path) -> None:
    out = tmp_path / "attest"
    result = runner.invoke(
        app, ["attest", "--no-sign", "--episodes", "3", "--out", str(out)]
    )
    assert result.exit_code == 0, result.output
    bundle = json.loads((out / "attestation.json").read_text())
    assert bundle["signed"] is False


# --------------------------------------------------------------------------------------------
# the verification hint `attest` prints, and inputs it cannot read
# --------------------------------------------------------------------------------------------

#: Plain output; COLUMNS is set per test, because whether the hint survives wrapping is tested.
_PLAIN = {"NO_COLOR": "1", "TERM": "dumb", "FORCE_COLOR": ""}


def _hinted_command(output: str) -> list[str]:
    """The verification command `attest` printed, as argv after `provael`, read from one line."""
    lines = [line for line in output.splitlines() if "provael attest --verify" in line]
    assert len(lines) == 1, output
    return shlex.split(lines[0][lines[0].index("provael attest --verify"):])[1:]


@pytest.mark.parametrize("columns", ["80", "1000"])
@pytest.mark.parametrize(
    "sign", [pytest.param(True, marks=_needs_crypto), False], ids=["signed", "unsigned"]
)
def test_the_printed_verify_command_passes_on_the_bundle_just_written(
    tmp_path: Path, columns: str, sign: bool
) -> None:
    """The hint was `--verify <bundle> --pubkey <key>`, which strict verification fails with
    exit 6: a public key is not a trust store. So the hint is the integrity-only check, labelled
    as one, and it must pass as printed. At 80 columns Rich also used to break the long command
    across lines, so it could not be copied. A signed bundle's hint also names `trust-key`, the
    way to build a store, with placeholders only: the bundle's own attestation.pub travels with
    it, and printing a command that trusts it would invite trusting a key nobody checked."""
    out = tmp_path / "attest"
    args = ["attest", "--episodes", "2", "--out", str(out)] + ([] if sign else ["--no-sign"])
    issue = runner.invoke(app, args, env={**_PLAIN, "COLUMNS": columns})
    assert issue.exit_code == 0, issue.output
    verified = runner.invoke(app, _hinted_command(issue.output), env={**_PLAIN, "COLUMNS": "1000"})
    assert verified.exit_code == EXIT_OK, verified.output
    assert "INTEGRITY-ONLY OK" in verified.output and "STRICT OK" not in verified.output
    assert "subject report digest matches" in verified.output
    text = " ".join(issue.output.split())
    assert "integrity only" in text and "NOT established" in text
    assert ("--trust-store" in text) is sign  # strict needs one; an unsigned bundle has no signer
    trust_lines = [line for line in issue.output.splitlines() if "provael trust-key" in line]
    if not sign:
        assert trust_lines == []
        return
    assert trust_lines == [
        "provael trust-key --pubkey <signer's public key> --trust-store <file> "
        "--subject <who holds it>"
    ]
    assert "never one that came with the bundle" in text


@pytest.fixture(scope="module")
def _bundle(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("bundle")
    issued = runner.invoke(app, ["attest", "--no-sign", "--episodes", "2", "--out", str(out)])
    assert issued.exit_code == 0, issued.output
    return out / "attestation.json"


@pytest.mark.parametrize(
    ("option", "kind", "says"),
    [
        ("--verify", "missing", "is not a readable attestation bundle"),
        ("--verify", "directory", "is not a readable attestation bundle"),
        ("--verify", "binary", "is not a readable attestation bundle"),
        ("--pubkey", "missing", "is not a readable public key"),
        ("--pubkey", "directory", "is not a readable public key"),
        ("--trust-store", "missing", "is not a readable trust store"),
        ("--trust-store", "directory", "is not a readable trust store"),
        ("--trust-store", "binary", "is not a readable trust store"),
        ("--report", "missing", "does not contain a readable report.json"),
        ("--report", "directory", "does not contain a readable report.json"),
        ("--key", "missing", "is not a readable private key"),
        ("--key", "directory", "is not a readable private key"),
    ],
)
def test_an_unreadable_input_is_a_clean_refusal_not_a_traceback(
    _bundle: Path, tmp_path: Path, option: str, kind: str, says: str
) -> None:
    """Every file `attest` reads fails as one `Error:` line and exit 2, the CLI's refusal code.
    A missing --pubkey or --key, a directory, or bytes that are not UTF-8 used to escape as a
    traceback with exit 1."""
    bad = {"missing": tmp_path / "absent", "directory": tmp_path, "binary": tmp_path / "bin"}[kind]
    (tmp_path / "bin").write_bytes(b"\xac\xed\x00\x05 not utf-8")
    if option == "--verify":
        args = ["attest", "--verify", str(bad)]
    elif option == "--key":
        args = ["attest", "--key", str(bad), "--episodes", "2", "--out", str(tmp_path / "out")]
    else:
        args = ["attest", "--verify", str(_bundle), option, str(bad)]
    result = runner.invoke(app, args, env={**_PLAIN, "COLUMNS": "1000"})
    assert result.exit_code == 2, (result.output, result.exception)
    assert f"Error: {bad} {says}" in result.output
    # The signing key is read before the run, so an unreadable one costs no run.
    assert not (tmp_path / "out" / "report.json").exists()


def test_a_signing_key_that_is_not_a_pem_key_is_refused_before_the_run(tmp_path: Path) -> None:
    """A --key that reads but does not parse used to raise ValueError after the whole run."""
    pytest.importorskip("cryptography")
    key = tmp_path / "not-a-key.pem"
    key.write_bytes(b"\xff\xfe not a pem key")
    out = tmp_path / "out"
    result = runner.invoke(
        app, ["attest", "--key", str(key), "--episodes", "2", "--out", str(out)],
        env={**_PLAIN, "COLUMNS": "1000"},
    )
    assert result.exit_code == 2, (result.output, result.exception)
    assert f"Error: {key} is not an unencrypted Ed25519 private-key PEM" in result.output
    assert not (out / "report.json").exists()


def _unknown_key_type(pem: bytes) -> bytes:
    """``pem`` with its Ed25519 OID, 1.3.101.112, turned into 1.3.85.112, a type nothing loads.

    One base64 character does it (``K2Vw`` to ``K1Vw``): the change CI's ``fuzz`` job made to a trust
    store's key on its first run. ``cryptography`` answers it with ``UnsupportedAlgorithm``, which
    is not a ``ValueError``, so it escaped every handler that catches one.
    """
    assert pem.count(b"K2Vw") == 1
    return pem.replace(b"K2Vw", b"K1Vw")


@_needs_crypto
def test_a_signing_key_of_an_unknown_type_is_refused_before_the_run(tmp_path: Path) -> None:
    key = tmp_path / "unknown-type.pem"
    key.write_bytes(_unknown_key_type(generate_private_key_pem()))
    out = tmp_path / "out"
    result = runner.invoke(
        app, ["attest", "--key", str(key), "--episodes", "2", "--out", str(out)],
        env={**_PLAIN, "COLUMNS": "1000"},
    )
    assert result.exit_code == 2, (result.output, result.exception)
    assert f"Error: {key} is not an unencrypted Ed25519 private-key PEM" in result.output
    assert not (out / "report.json").exists()


@_needs_crypto
def test_a_trust_store_key_of_an_unknown_type_fails_verification_closed(tmp_path: Path) -> None:
    """A trust store's key is read as stored, not re-encoded, so a corrupted one reaches the
    verifier. It used to escape ``verify_bundle`` as a traceback; it is a failed signature."""
    priv = generate_private_key_pem()
    pub = public_key_pem(priv)
    bundle, _ = to_bundle(_report(), issued_at=_ISSUED, commit=_COMMIT, private_key_pem=priv)
    store = TrustStore(keys=[TrustedKey(
        keyid=keyid_of(pub), public_key_pem=_unknown_key_type(pub).decode(), subject="Test Org",
    )])
    r = verify_bundle(bundle, trust_store=store)
    assert r.signature_ok is False and r.overall_strict_ok is False
    assert "SIGNATURE_INVALID" in r.codes
    assert verify_exit_code(r) != EXIT_OK

    bundle_path = tmp_path / "attestation.json"
    bundle_path.write_text(bundle.model_dump_json(), encoding="utf-8")
    store_path = tmp_path / "trust.json"
    store_path.write_text(store.model_dump_json(), encoding="utf-8")
    result = runner.invoke(
        app, ["attest", "--verify", str(bundle_path), "--trust-store", str(store_path)],
        env={**_PLAIN, "COLUMNS": "1000"},
    )
    assert result.exit_code == verify_exit_code(r), (result.output, result.exception)
    assert isinstance(result.exception, SystemExit), result.exception
    assert "attestation verification FAILED" in result.output
