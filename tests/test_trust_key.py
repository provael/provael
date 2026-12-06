# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`provael trust-key`: the trust store strict verification needs, built from a public key.

Before this command, `attest --verify` could pass strictly only with a hand-written JSON file, and
the docs carried a Python snippet to write one. What is held here:

* the end-to-end path: a bundle signed with a test key reads UNTRUSTED (exit 6) without a store and
  STRICT OK with the store `trust-key` built from the key's public half;
* the keyid recorded is the one a signer stamps, whatever line endings the PEM file was saved with;
* a second key is added beside the first, a repeated key is not duplicated, and an existing entry
  is never edited, relabelled or reinstated from revoked;
* a file that is not an Ed25519 public key, or a store that is not a trust store, is one `Error:`
  line and exit 2, and nothing is written; a `report.json` named as the store is left untouched,
  which is the case a permissive parse once let through;
* the key that signs the published attestation test vectors, whose seed is public, is refused
  however it is encoded, and the key the product refuses is held to the committed vector files;
* the help says the command records a decision, and does not establish whose key it is.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.main import get_command
from typer.testing import CliRunner, Result

from provael.attest import (
    EXIT_OK,
    EXIT_UNTRUSTED_SIGNER,
    PUBLISHED_TEST_KEY_SEED,
    TRUST_STORE_FORMAT,
    AttestationBundle,
    ed25519_public_key_pem,
    generate_private_key_pem,
    keyid_of,
    load_trust_store,
    public_key_pem,
    published_test_keyid,
)
from provael.cli import app

pytest.importorskip("cryptography")

RUNNER = CliRunner()
#: Plain and wide, so a message is one line and can be matched whole.
_PLAIN = {"NO_COLOR": "1", "TERM": "dumb", "FORCE_COLOR": "", "COLUMNS": "1000"}


def _invoke(args: list[str]) -> Result:
    return RUNNER.invoke(app, args, env=_PLAIN)


def _key_pair(tmp_path: Path, name: str) -> tuple[Path, Path]:
    """A fresh Ed25519 key: the private PEM and its public half, written under ``tmp_path``."""
    private = generate_private_key_pem()
    private_path, public_path = tmp_path / f"{name}.pem", tmp_path / f"{name}.pub"
    private_path.write_bytes(private)
    public_path.write_bytes(public_key_pem(private))
    return private_path, public_path


def _trust(pub: Path, store: Path, subject: str = "Example Org release key") -> Result:
    """`trust-key` under `--json`: the exact message is in the envelope, the human line on stderr."""
    return _invoke(["trust-key", "--pubkey", str(pub), "--trust-store", str(store),
                    "--subject", subject, "--json"])


def _refusal(result: Result) -> str:
    """The one refusal `result` printed, unwrapped: exit 2, one `Error:` line, the same message
    in the JSON envelope. Read from the envelope because Rich wraps the human line to a width it
    takes from COLUMNS when the module is imported, which a test cannot widen afterwards."""
    assert result.exit_code == 2, (result.output, result.exception)
    assert result.stderr.count("Error:") == 1, result.stderr
    message: str = json.loads(result.stdout)["error"]["message"]
    return message


def _unwrapped(text: str) -> str:
    """Console text with Rich's line breaks removed (it keeps the space it breaks at)."""
    return text.replace("\n", "")


# ── the end-to-end path ───────────────────────────────────────────────────────────────────────


def test_a_store_built_from_the_signers_key_turns_untrusted_into_strict_ok(tmp_path: Path) -> None:
    private, public = _key_pair(tmp_path, "signer")
    out = tmp_path / "attest"
    issued = _invoke(["attest", "--key", str(private), "--episodes", "2", "--out", str(out)])
    assert issued.exit_code == 0, issued.output
    bundle = out / "attestation.json"
    verify = ["attest", "--verify", str(bundle), "--report", str(out / "report.json")]

    without = _invoke(verify)
    assert without.exit_code == EXIT_UNTRUSTED_SIGNER, without.output
    assert "UNTRUSTED" in without.output

    store = tmp_path / "trust.json"
    built = _trust(public, store)
    assert built.exit_code == 0, built.output
    assert json.loads(built.stdout)["result"]["written"] == [str(store)]
    signed_keyid = AttestationBundle.model_validate_json(bundle.read_text()).signatures[0].keyid
    loaded = load_trust_store(store)
    assert loaded.format == TRUST_STORE_FORMAT
    assert [k.keyid for k in loaded.keys] == [signed_keyid]
    assert loaded.keys[0].subject == "Example Org release key"
    assert loaded.keys[0].status == "active"
    assert f"added keyid {signed_keyid} to {store}" in _unwrapped(built.stderr)

    strict = _invoke([*verify, "--trust-store", str(store)])
    assert strict.exit_code == EXIT_OK, strict.output
    assert "STRICT OK" in strict.output
    assert "signer trusted: Example Org release key" in strict.output


def test_the_keyid_is_the_one_a_signer_stamps_whatever_the_line_endings(tmp_path: Path) -> None:
    """The keyid hashes the PEM's bytes, so CRLF or a blank line would give a keyid no signature
    carries. The key is re-encoded first, and the canonical PEM is what the store holds."""
    _, public = _key_pair(tmp_path, "signer")
    canonical = public.read_bytes()
    crlf = tmp_path / "crlf.pub"
    crlf.write_bytes(b"\r\n" + canonical.replace(b"\n", b"\r\n") + b"\r\n\r\n")
    assert keyid_of(crlf.read_bytes()) != keyid_of(canonical)
    store = tmp_path / "trust.json"
    assert _trust(crlf, store).exit_code == 0
    (entry,) = load_trust_store(store).keys
    assert entry.keyid == keyid_of(canonical)
    assert entry.public_key_pem == canonical.decode("ascii")


# ── adding to an existing store ───────────────────────────────────────────────────────────────


def test_a_second_key_is_added_and_a_repeated_key_is_not_duplicated(tmp_path: Path) -> None:
    _, first = _key_pair(tmp_path, "first")
    _, second = _key_pair(tmp_path, "second")
    store = tmp_path / "trust.json"
    assert _trust(first, store, "First signer").exit_code == 0
    added = _trust(second, store, "Second signer")
    assert added.exit_code == 0, added.output
    assert json.loads(added.stdout)["result"]["added"] is True
    keyids = [k.keyid for k in load_trust_store(store).keys]
    assert keyids == [keyid_of(first.read_bytes()), keyid_of(second.read_bytes())]

    before = store.read_bytes()
    again = _trust(first, store, "First signer")
    assert again.exit_code == 0, again.output
    result = json.loads(again.stdout)["result"]
    assert result == {"added": False, "keyid": keyids[0], "keys": 2, "subject": "First signer",
                      "written": []}
    assert store.read_bytes() == before
    assert "nothing written" in _unwrapped(again.stderr)


def test_fields_this_version_does_not_model_survive_an_added_key(tmp_path: Path) -> None:
    """The store is written back from the parsed document, not a re-serialised model, which would
    drop a note someone added to an entry by hand."""
    _, first = _key_pair(tmp_path, "first")
    _, second = _key_pair(tmp_path, "second")
    pem = first.read_bytes()
    store = tmp_path / "trust.json"
    store.write_text(json.dumps({"keys": [{
        "keyid": keyid_of(pem), "public_key_pem": pem.decode(), "subject": "Hand-written",
        "not_after": "2030-01-01T00:00:00Z", "note": "checked by phone, 3 Dec",
    }]}))
    assert _trust(second, store).exit_code == 0
    document = json.loads(store.read_text())
    assert document["format"] == TRUST_STORE_FORMAT
    assert document["keys"][0]["note"] == "checked by phone, 3 Dec"
    assert document["keys"][0]["not_after"] == "2030-01-01T00:00:00Z"
    assert len(load_trust_store(store).keys) == 2


@pytest.mark.parametrize(
    ("existing", "differs"),
    [
        ({"subject": "Someone else"}, "subject"),
        ({"status": "revoked", "revocation_reason": "key leaked"}, "status, revocation_reason"),
        ({"not_after": "2027-01-01T00:00:00Z"}, "not_after"),
    ],
    ids=["relabel", "reinstate", "window"],
)
def test_an_existing_entry_is_never_edited_or_reinstated(
    tmp_path: Path, existing: dict[str, str], differs: str
) -> None:
    """A revoked key silently left revoked would read as trusted to the person who ran the command,
    and silently reinstated would undo someone's revocation. Either way: refuse, change nothing."""
    _, public = _key_pair(tmp_path, "signer")
    pem = public.read_bytes()
    store = tmp_path / "trust.json"
    entry = {"keyid": keyid_of(pem), "public_key_pem": pem.decode(),
             "subject": "Example Org release key", **existing}
    store.write_text(json.dumps({"format": TRUST_STORE_FORMAT, "keys": [entry]}))
    before = store.read_bytes()
    assert _refusal(_trust(public, store)) == (
        f"keyid {keyid_of(pem)} is already in {store}, and that entry differs in {differs}; "
        "trust-key never edits or reinstates an entry, so change it by hand if you mean to"
    )
    assert store.read_bytes() == before


# ── refusals ──────────────────────────────────────────────────────────────────────────────────


def _not_a_public_key(tmp_path: Path, kind: str) -> Path:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    path = tmp_path / f"{kind}.pem"
    _, public = _key_pair(tmp_path, "real")
    if kind == "private":
        path.write_bytes(generate_private_key_pem())
    elif kind == "text":
        path.write_text("not a key at all\n")
    elif kind == "binary":
        path.write_bytes(b"\xac\xed\x00\x05 not utf-8")
    elif kind == "ec":
        path.write_bytes(ec.generate_private_key(ec.SECP256R1()).public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    elif kind == "two":
        _, other = _key_pair(tmp_path, "other")
        path.write_bytes(public.read_bytes() + other.read_bytes())
    elif kind == "broken":
        path.write_bytes(b"-----BEGIN PUBLIC KEY-----\nnot base64\n-----END PUBLIC KEY-----\n")
    elif kind == "missing":
        return tmp_path / "absent.pub"
    elif kind == "directory":
        return tmp_path
    return path


@pytest.mark.parametrize(
    ("kind", "says"),
    [
        ("private", "is not an Ed25519 public-key PEM: it is a private key, and a trust store "
                    "holds public keys only"),
        ("text", "is not an Ed25519 public-key PEM: it holds no PEM block"),
        ("binary", "is not an Ed25519 public-key PEM: it holds no PEM block"),
        ("ec", "is not an Ed25519 public-key PEM: it is not an Ed25519 key ("),
        ("two", "is not an Ed25519 public-key PEM: it holds 2 PEM blocks, and a trust-store "
                "entry is one key"),
        ("broken", "is not an Ed25519 public-key PEM: it is not a public-key PEM"),
        ("missing", "is not a readable public key"),
        ("directory", "is not a readable public key"),
    ],
)
def test_a_file_that_is_not_an_ed25519_public_key_is_one_error_line(
    tmp_path: Path, kind: str, says: str
) -> None:
    bad = _not_a_public_key(tmp_path, kind)
    store = tmp_path / "trust.json"
    result = _trust(bad, store)
    assert _refusal(result).startswith(f"{bad} {says}")
    assert not store.exists()
    if kind == "private":
        assert "PRIVATE KEY" not in result.output  # the refusal never quotes the file


@pytest.mark.parametrize(
    ("content", "says"),
    [
        ("{not json", "is not a readable trust store"),
        ('{"keys": [{"keyid": "x"}]}', "is not a readable trust store"),
        ('{"format": "provael-trust-store/v2", "keys": []}',
         "is a trust store in format 'provael-trust-store/v2', and trust-key writes only "
         "provael-trust-store/v1"),
        ('{"keys": [], "comment": "x"}',
         "is not a trust store: its top level must hold only format and keys"),
        ("{}", "is not a trust store: its top level must hold only format and keys"),
    ],
    ids=["not-json", "bad-entry", "other-format", "extra-key", "empty-object"],
)
def test_a_store_that_is_not_a_v1_trust_store_is_refused_and_left_alone(
    tmp_path: Path, content: str, says: str
) -> None:
    _, public = _key_pair(tmp_path, "signer")
    store = tmp_path / "trust.json"
    store.write_text(content)
    assert _refusal(_trust(public, store)) == f"{store} {says}"
    assert store.read_text() == content


def test_a_report_named_as_the_store_is_never_written(tmp_path: Path) -> None:
    """`TrustStore` ignores keys it does not model, so a report.json parses as an empty store; the
    first version of this command appended `keys` to one. The top-level check is what stops it."""
    run = tmp_path / "run"
    assert _invoke(["attack", "--recipe", "quick", "--out", str(run)]).exit_code == 0
    report = run / "report.json"
    before = report.read_bytes()
    _, public = _key_pair(tmp_path, "signer")
    assert _refusal(_trust(public, report)) == (
        f"{report} is not a trust store: its top level must hold only format and keys"
    )
    assert report.read_bytes() == before


#: Where the published attestation test vectors live; their key is the one no store may list.
VECTORS = Path(__file__).resolve().parent / "vectors" / "attestation"


def _vector_refusal(pub: Path) -> str:
    keyid = keyid_of(ed25519_public_key_pem(pub.read_bytes()))
    return (
        f"{pub} is the published test-vector key (keyid {keyid}): its seed is public with "
        "Provael's attestation test vectors, so anyone can sign with it, and a trust store must "
        "never list it"
    )


def test_the_refused_key_is_the_one_the_committed_vectors_are_signed_with() -> None:
    """The product derives the key from its seed (the wheel does not ship tests/); this holds that
    derivation to the committed vector files, so the refusal cannot quietly guard another key."""
    pub = (VECTORS / "attestation.pub").read_bytes()
    vector = json.loads((VECTORS / "vector.json").read_text(encoding="utf-8"))
    bundle = AttestationBundle.model_validate_json((VECTORS / "attestation.json").read_text())
    assert published_test_keyid() == keyid_of(pub) == vector["keyid"]
    assert bundle.signatures[0].keyid == published_test_keyid()
    assert vector["seed_hex"] == PUBLISHED_TEST_KEY_SEED.hex()


def test_the_published_test_vector_key_is_refused(tmp_path: Path) -> None:
    """docs/attestation-format.md: "Never put its key id in a trust store." Its seed is public."""
    pub = VECTORS / "attestation.pub"
    store = tmp_path / "trust.json"
    assert _refusal(_trust(pub, store)) == _vector_refusal(pub)
    assert not store.exists()


def test_the_test_vector_key_is_refused_in_any_encoding_and_in_any_store(tmp_path: Path) -> None:
    """Compared by keyid after re-encoding, so CRLF does not slip it past; and refused before the
    store is read for it, so a store that already lists it gets no "already there" pass."""
    crlf = tmp_path / "vector-crlf.pub"
    crlf.write_bytes((VECTORS / "attestation.pub").read_bytes().replace(b"\n", b"\r\n"))
    store = tmp_path / "trust.json"
    pem = (VECTORS / "attestation.pub").read_text()
    store.write_text(json.dumps({"format": TRUST_STORE_FORMAT, "keys": [{
        "keyid": keyid_of(pem.encode()), "public_key_pem": pem,
        "subject": "Example Org release key", "status": "active",
    }]}))
    before = store.read_bytes()
    assert _refusal(_trust(crlf, store)) == _vector_refusal(crlf)
    assert store.read_bytes() == before


def test_an_empty_subject_is_refused(tmp_path: Path) -> None:
    _, public = _key_pair(tmp_path, "signer")
    result = _trust(public, tmp_path / "trust.json", "   ")
    assert _refusal(result) == "--subject is empty: name whose key this is"
    assert not (tmp_path / "trust.json").exists()


# ── what it says ──────────────────────────────────────────────────────────────────────────────


def test_the_help_says_it_records_a_decision_and_does_not_check_the_key() -> None:
    command = get_command(app).commands["trust-key"]  # type: ignore[attr-defined]
    text = " ".join(command.help.split())
    assert "Record your decision to trust" in text
    assert "It does not make one: nothing here checks whose key the file holds." in text
    assert "compare the keyid this prints with one its owner gives you" in text
    pubkey_help = next(p.help for p in command.params if p.name == "pubkey")
    assert "confirmed with its owner, not one that came with the bundle" in pubkey_help


def test_every_run_restates_the_decision(tmp_path: Path) -> None:
    _, public = _key_pair(tmp_path, "signer")
    store = tmp_path / "trust.json"
    for _ in range(2):  # the first adds the key, the second finds it
        result = _trust(public, store)
        assert result.exit_code == 0
        said = _unwrapped(result.stderr)
        assert "this records your decision to trust keyid" in said
        assert "confirm the keyid with its owner over a channel you already trust" in said
