# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Write the attestation test vectors under ``tests/vectors/attestation/``.

The vectors let someone implement ``provael-attestation/v2`` verification in another language
and check it against bytes Provael produced (``docs/attestation-format.md`` walks through them).
Everything is fixed: the key comes from a published 32-byte seed, the report from a seeded stub
run, and ``issued_at`` and ``commit`` are constants, so this script writes the same bytes every
time it runs on the same Provael.

THE VECTORS ARE FROZEN ONCE COMMITTED. The statement wraps the compliance crosswalk and the tool
version, so a later Provael writes a different statement, and with it a different digest, record,
message and signature. ``tests/test_attestation_vectors.py`` checks the committed files, not a
regeneration: rerun this only when the format itself changes, and say so in the commit.

THE KEY IS PUBLIC. Its seed is in ``vector.json``; anyone can sign with it. Never put its keyid in
a trust store.
"""

from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from provael.attest import (
    SIGNED_RECORD_TYPE,
    keyid_of,
    record_signing_message,
    signed_record,
    to_bundle,
    to_bundle_json,
)
from provael.config import RunConfig
from provael.report import ReportArtifact, report_json_bytes
from provael.runner import run

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "vectors" / "attestation"

#: The published test seed: bytes 0x00..0x1f.
SEED = bytes(range(32))
ISSUED_AT = "2026-01-01T00:00:00Z"
COMMIT = "0000000000000000000000000000000000000000"


def _key() -> tuple[bytes, bytes, bytes]:
    """(private PKCS8 PEM, public SPKI PEM, raw 32-byte public key) for :data:`SEED`."""
    key = Ed25519PrivateKey.from_private_bytes(SEED)
    private_pem = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    public = key.public_key()
    public_pem = public.public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    raw = public.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return private_pem, public_pem, raw


def _vector(
    report_bytes: bytes, bundle_json: str, public_pem: bytes, raw: bytes
) -> dict[str, object]:
    bundle = json.loads(bundle_json)
    payload = base64.b64decode(bundle["payload"])
    subject = json.loads(payload)["subject"]
    record = signed_record(payload, subject["digest"]["sha256"])
    message = record_signing_message(record)
    signature = base64.b64decode(bundle["signatures"][0]["sig"])
    return {
        "description": "provael-attestation/v2 test vector. The key is PUBLIC (its seed is "
        "below): never trust its keyid. See docs/attestation-format.md.",
        "seed_hex": SEED.hex(),
        "public_key_raw_hex": raw.hex(),
        "public_key_pem": public_pem.decode("ascii"),
        "keyid": keyid_of(public_pem),
        "issued_at": ISSUED_AT,
        "commit": COMMIT,
        "report_sha256": hashlib.sha256(report_bytes).hexdigest(),
        "payload_type": bundle["payloadType"],
        "statement_sha256": hashlib.sha256(payload).hexdigest(),
        "subject_binding": subject["binding"],
        "signed_record_type": SIGNED_RECORD_TYPE,
        "signed_record": record.decode("ascii"),
        "signed_record_length": len(record),
        "message_hex": message.hex(),
        "message_length": len(message),
        "signature_hex": signature.hex(),
        "signature_base64": bundle["signatures"][0]["sig"],
    }


def main() -> None:
    private_pem, public_pem, raw = _key()
    report = run(RunConfig(policy="stub", suite="stub", attacks=["none", "roleplay"],
                           episodes=2, seed=0))
    report_bytes = report_json_bytes(report)
    bundle, pub = to_bundle(ReportArtifact.from_bytes(report_bytes), issued_at=ISSUED_AT,
                            commit=COMMIT, private_key_pem=private_pem)
    assert pub == public_pem  # noqa: S101 - the bundle must carry the vector key
    bundle_json = to_bundle_json(bundle) + "\n"
    vector = _vector(report_bytes, bundle_json, public_pem, raw)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "report.json").write_bytes(report_bytes)
    (OUT / "attestation.json").write_bytes(bundle_json.encode("utf-8"))
    (OUT / "attestation.pub").write_bytes(public_pem)
    (OUT / "message.bin").write_bytes(bytes.fromhex(str(vector["message_hex"])))
    (OUT / "signature.bin").write_bytes(bytes.fromhex(str(vector["signature_hex"])))
    (OUT / "vector.json").write_text(json.dumps(vector, indent=2, sort_keys=True) + "\n",
                                     encoding="utf-8")
    for name in sorted(p.name for p in OUT.iterdir()):
        print(f"wrote tests/vectors/attestation/{name}")


if __name__ == "__main__":
    main()
