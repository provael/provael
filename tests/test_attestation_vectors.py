# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The v2 attestation test vectors, and the page that tells another language how to use them.

WHY. A signature scheme only one implementation can check is a scheme nobody else can audit.
`docs/attestation-format.md` states the v2 message byte by byte so a verifier can be written
without Python; these tests make that page a test rather than a promise, three ways:

* the committed vectors verify under Provael's own verifier (strict, with a trust store);
* the message the PAGE describes, rebuilt here from the page's rules by string concatenation and
  `hashlib` alone — no `provael.attest` helper, no `json.dumps` — equals the bytes `attest.py`
  signs and the committed `message.bin`, and verifies under a raw Ed25519 key;
* `openssl` alone verifies the vector, and the page's shell recipe runs as written, each
  reported as SKIPPED, never passed, where the tools are missing.

The vectors are frozen (`scripts/gen_attestation_vectors.py` explains why); nothing here
regenerates them.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from provael.attest import (
    TrustedKey,
    TrustStore,
    load_bundle,
    record_signing_message,
    signed_record,
    verify_bundle,
)

ROOT = Path(__file__).resolve().parent.parent
VECTORS = ROOT / "tests" / "vectors" / "attestation"
PAGE = ROOT / "docs" / "attestation-format.md"
RECIPE_MARKER = "<!-- attestation-format: shell recipe"

#: The page's step 7 type and step 9 DER prefix, restated from the PAGE, not imported from code.
RECORD_TYPE = b"application/vnd.provael.signed-record+json"
SPKI_ED25519_PREFIX = bytes.fromhex("302a300506032b6570032100")


def _vector() -> dict:
    return json.loads((VECTORS / "vector.json").read_text(encoding="utf-8"))


def _bundle() -> dict:
    return json.loads((VECTORS / "attestation.json").read_text(encoding="utf-8"))


def test_the_vector_key_is_the_published_seed() -> None:
    """Seed 00..1f gives the committed public key, PEM and key id."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    vector = _vector()
    assert bytes.fromhex(vector["seed_hex"]) == bytes(range(32))
    public = Ed25519PrivateKey.from_private_bytes(bytes(range(32))).public_key()
    raw = public.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    assert raw.hex() == vector["public_key_raw_hex"]
    assert (VECTORS / "attestation.pub").read_bytes() == vector["public_key_pem"].encode("ascii")


def test_provael_verifies_the_vector_strictly() -> None:
    """Integrity, subject, signature, key id and — with the key in a trust store — trust."""
    pub = (VECTORS / "attestation.pub").read_bytes()
    vector = _vector()
    store = TrustStore(keys=[TrustedKey(keyid=vector["keyid"], public_key_pem=pub.decode(),
                                        subject="test vector key (public seed): never trust")])
    result = verify_bundle(
        load_bundle(VECTORS / "attestation.json"),
        trust_store=store,
        subject_report_bytes=(VECTORS / "report.json").read_bytes(),
    )
    assert result.overall_strict_ok, result.reasons
    assert result.statement_format == "provael-attestation/v2"
    assert result.keyid == vector["keyid"]


def test_a_tampered_report_fails_the_vector() -> None:
    """The vector would prove nothing if any report passed it."""
    tampered = (VECTORS / "report.json").read_bytes().replace(b"\n", b"\r\n", 1)
    result = verify_bundle(load_bundle(VECTORS / "attestation.json"),
                           public_key_pem_bytes=(VECTORS / "attestation.pub").read_bytes(),
                           subject_report_bytes=tampered)
    assert result.subject_report_integrity_ok is False


def _message_from_the_page_rules(bundle: dict, report: bytes) -> bytes:
    """Steps 1 to 7 of docs/attestation-format.md, by concatenation and hashlib only."""
    assert bundle["payloadType"] == "application/vnd.provael.attestation+json"
    statement_bytes = base64.b64decode(bundle["payload"], validate=True)
    h = hashlib.sha256(statement_bytes).hexdigest()
    assert h == bundle["payloadSha256"]
    statement = json.loads(statement_bytes)
    assert statement["format"] == "provael-attestation/v2"
    binding = statement["subject"]["binding"]
    s = statement["subject"]["digest"]["sha256"]
    assert binding == "report-json-bytes/v1"
    assert s == hashlib.sha256(report).hexdigest()
    record = (
        '{"format":"provael-signed-record/v1","payload_type":"' + bundle["payloadType"]
        + '","statement_sha256":"' + h + '","subject_binding":"' + binding
        + '","subject_sha256":"' + s + '"}'
    ).encode("utf-8")
    assert len(record) == 306
    return (b"DSSEv1 " + str(len(RECORD_TYPE)).encode() + b" " + RECORD_TYPE + b" "
            + str(len(record)).encode() + b" " + record)


def test_the_page_rules_rebuild_the_exact_message_attest_signs() -> None:
    bundle, vector = _bundle(), _vector()
    message = _message_from_the_page_rules(bundle, (VECTORS / "report.json").read_bytes())
    assert len(message) == 363 == vector["message_length"]
    assert message == bytes.fromhex(vector["message_hex"]) == (VECTORS / "message.bin").read_bytes()
    statement_bytes = base64.b64decode(bundle["payload"])
    subject_sha = json.loads(statement_bytes)["subject"]["digest"]["sha256"]
    assert message == record_signing_message(signed_record(statement_bytes, subject_sha)), (
        "docs/attestation-format.md and provael.attest disagree about the signed message"
    )


def test_the_page_rules_verify_under_a_raw_ed25519_key() -> None:
    """Step 8 with the raw 32-byte key and step 9's PEM and key id, built from the page."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    bundle, vector = _bundle(), _vector()
    raw = bytes.fromhex(vector["public_key_raw_hex"])
    message = _message_from_the_page_rules(bundle, (VECTORS / "report.json").read_bytes())
    signature = base64.b64decode(bundle["signatures"][0]["sig"], validate=True)
    assert signature == (VECTORS / "signature.bin").read_bytes()
    Ed25519PublicKey.from_public_bytes(raw).verify(signature, message)  # raises when invalid
    pem = (b"-----BEGIN PUBLIC KEY-----\n" + base64.b64encode(SPKI_ED25519_PREFIX + raw)
           + b"\n-----END PUBLIC KEY-----\n")
    assert len(pem) == 113 and pem == (VECTORS / "attestation.pub").read_bytes()
    assert hashlib.sha256(pem).hexdigest()[:16] == bundle["signatures"][0]["keyid"]


def test_the_page_quotes_the_committed_vector() -> None:
    """Every value the page prints for the vector is the committed one."""
    page, vector = PAGE.read_text(encoding="utf-8"), _vector()
    for key in ("public_key_raw_hex", "keyid", "report_sha256", "statement_sha256",
                "signature_hex", "signed_record"):
        assert vector[key] in page, f"docs/attestation-format.md does not show the vector's {key}"
    assert f"{(VECTORS / 'report.json').stat().st_size:,} bytes" in page


def _openssl_3() -> str | None:
    """Path of an OpenSSL (not LibreSSL) 3.x or later on PATH, else None."""
    exe = shutil.which("openssl")
    if exe is None:
        return None
    version = subprocess.run([exe, "version"], capture_output=True, text=True).stdout  # noqa: S603
    match = re.match(r"OpenSSL (\d+)\.", version)
    return exe if match and int(match.group(1)) >= 3 else None


def test_openssl_alone_verifies_the_vector(tmp_path: Path) -> None:
    exe = _openssl_3()
    if exe is None:
        pytest.skip("no OpenSSL 3 on PATH (LibreSSL cannot verify raw Ed25519 this way)")
    cmd = [exe, "pkeyutl", "-verify", "-pubin", "-inkey", str(VECTORS / "attestation.pub"),
           "-rawin", "-in", str(VECTORS / "message.bin"),
           "-sigfile", str(VECTORS / "signature.bin")]
    ok = subprocess.run(cmd, capture_output=True, text=True)  # noqa: S603
    assert ok.returncode == 0 and "Signature Verified Successfully" in ok.stdout, ok.stdout + ok.stderr
    bad = tmp_path / "message.bin"
    bad.write_bytes((VECTORS / "message.bin").read_bytes().replace(b"DSSEv1", b"DSSEv2"))
    refused = subprocess.run([*cmd[:-4], str(bad), *cmd[-2:]], capture_output=True, text=True)  # noqa: S603
    assert refused.returncode != 0, "openssl accepted a tampered message, so it checked nothing"


def _recipe() -> str:
    text = PAGE.read_text(encoding="utf-8")
    after = text[text.index(RECIPE_MARKER):]
    match = re.search(r"```bash\n(.*?)```", after, re.DOTALL)
    assert match is not None, "the shell recipe block under the marker is gone"
    return match.group(1)


def test_the_page_shell_recipe_runs_as_written(tmp_path: Path) -> None:
    """The block on the page, verbatim, in a copy of the vectors: it must pass and rebuild M."""
    bash, jq = shutil.which("bash"), shutil.which("jq")
    if bash is None or jq is None or _openssl_3() is None:
        pytest.skip("needs bash, jq and OpenSSL 3 on PATH")
    work = tmp_path / "vectors"
    shutil.copytree(VECTORS, work)
    (work / "message.bin").unlink()
    (work / "signature.bin").unlink()
    run = subprocess.run([bash, "-c", _recipe()], cwd=work, capture_output=True, text=True)  # noqa: S603
    assert run.returncode == 0, run.stdout + run.stderr
    assert "Signature Verified Successfully" in run.stdout
    assert (work / "message.bin").read_bytes() == (VECTORS / "message.bin").read_bytes()
    (work / "report.json").write_bytes(b" " + (VECTORS / "report.json").read_bytes())
    tampered = subprocess.run([bash, "-c", _recipe()], cwd=work, capture_output=True, text=True)  # noqa: S603
    assert tampered.returncode != 0, "the recipe passed a report that is not the subject"
