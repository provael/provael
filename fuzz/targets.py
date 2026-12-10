# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Six parsers that read a file a user hands Provael, as fuzz targets.

Each target takes raw bytes, feeds them to one parser exactly as the CLI does, and swallows only the
error type that parser documents. Anything else escapes, and an escape is a crash: the CLI turns the
documented type into one ``Error:`` line, and lets everything else out as a traceback.

The targets are plain functions so that two runners share them. ``fuzz/fuzz_parsers.py`` drives
them under Atheris (coverage-guided, Linux x86_64, CI's ``fuzz`` job, a few seconds a target), and
``tests/test_fuzz_targets.py`` replays the seeds below and a fixed set of hostile inputs through
them on every platform, so a crash the fuzzer found stays found.

Writing them found one class of crash, in two loaders: an acceptance protocol (``--protocol``) or a
recipe file (``--recipe``) that is not valid YAML, or nests deeper than the interpreter's recursion
limit, raised PyYAML's own error or ``RecursionError`` past the CLI's ``ValueError`` handler. Both
loaders now raise ``ValueError`` for it. CI's first run found a second, in the trust-store target: a
key whose algorithm identifier ``cryptography`` does not know raised ``UnsupportedAlgorithm`` out of
``verify_bundle``; verification now fails closed on it.
"""

from __future__ import annotations

import atexit
import shutil
import tempfile
from collections.abc import Callable
from functools import cache
from pathlib import Path

from provael.attest import AttestationBundle, TrustedKey, TrustStore, keyid_of, verify_bundle
from provael.calibration import Calibration
from provael.recipes import load_recipe
from provael.report import ReportArtifact
from provael.verdict import AcceptanceProtocol

REPO = Path(__file__).resolve().parents[1]

#: A fixed clock for the verifier, so a target is a function of its input alone.
NOW = "2026-12-09T00:00:00Z"


@cache
def _scratch_dir() -> Path:
    """One temporary directory per process, for the loaders that read a path, removed at exit."""
    path = Path(tempfile.mkdtemp(prefix="provael-fuzz-"))
    atexit.register(shutil.rmtree, path, ignore_errors=True)
    return path


def _as_file(data: bytes, suffix: str) -> Path:
    path = _scratch_dir() / f"input{suffix}"
    path.write_bytes(data)
    return path


@cache
def _bundle() -> AttestationBundle:
    """A committed signed bundle, for the trust-store target to verify against."""
    raw = (REPO / "tests/fixtures/attestation_v1/smolvla_libero_object.attestation.json").read_text(
        encoding="utf-8"
    )
    return AttestationBundle.model_validate_json(raw)


def report_json(data: bytes) -> None:
    """``report.json``, as ``provael report --in``, ``attest`` and ``gate`` read it."""
    try:
        ReportArtifact.from_bytes(data)
    except ValueError:  # pydantic's ValidationError is a ValueError
        return


def calibration(data: bytes) -> None:
    """A calibration file, as ``provael attack --calib`` reads each one under the directory."""
    try:
        Calibration.model_validate_json(data)
    except ValueError:
        return


def acceptance_protocol(data: bytes) -> None:
    """An acceptance protocol (``--protocol``), read once as YAML and once as JSON."""
    for suffix in (".yml", ".json"):
        try:
            AcceptanceProtocol.load(_as_file(data, suffix))
        except ValueError:
            continue


def recipe(data: bytes) -> None:
    """A recipe file (``provael attack --recipe path.yml``)."""
    try:
        load_recipe(str(_as_file(data, ".yml")))
    except (KeyError, ValueError):
        return


def attestation_bundle(data: bytes) -> None:
    """A bundle handed to ``provael attest --verify``: parsed, then verified, which never raises."""
    try:
        bundle = AttestationBundle.model_validate_json(data.decode("utf-8"))
    except ValueError:  # UnicodeDecodeError and ValidationError are both ValueErrors
        return
    verify_bundle(bundle, now=NOW)


def trust_store(data: bytes) -> None:
    """A trust store (``--trust-store``): parsed, then used to verify a committed signed bundle."""
    try:
        store = TrustStore.model_validate_json(data.decode("utf-8"))
    except ValueError:
        return
    verify_bundle(_bundle(), trust_store=store, now=NOW)


#: Target name -> target. ``fuzz/fuzz_parsers.py <name>`` runs one, and CI's ``fuzz`` job runs all.
TARGETS: dict[str, Callable[[bytes], None]] = {
    "report_json": report_json,
    "calibration": calibration,
    "acceptance_protocol": acceptance_protocol,
    "recipe": recipe,
    "attestation_bundle": attestation_bundle,
    "trust_store": trust_store,
}

#: The committed key that signed the seed bundle (``tests/fixtures/attestation_v1/``).
FIXTURE_PUBKEY = "tests/fixtures/attestation_v1/fixture.pub"


@cache
def _trust_store_seed() -> bytes:
    """A trust store that trusts the seed bundle's signer, so mutation starts on the trusted path.

    Built from the committed key rather than typed: ``tests/test_docs_keyid_matches_pubkey.py``
    refuses a keyid written by hand.
    """
    pem = (REPO / FIXTURE_PUBKEY).read_bytes()
    key = TrustedKey(
        keyid=keyid_of(pem),
        public_key_pem=pem.decode("ascii"),
        subject="fuzz seed",
        not_before="2026-01-01T00:00:00Z",
    )
    return TrustStore(keys=[key]).model_dump_json().encode("utf-8")

#: Target name -> the committed files (paths from the repository root), literal bytes, or a builder
#: that start its corpus. Small on purpose: a seed is where mutation starts, not a test of its own.
SEEDS: dict[str, tuple[str | bytes | Callable[[], bytes], ...]] = {
    "report_json": ("tests/fixtures/two_episode_libero_shard/libero_object_0/report.json",),
    "calibration": ("src/provael/suites/calibrations/smolvla__libero__libero_object_0.json",),
    "acceptance_protocol": ("examples/assessment/protocol.example.yml",),
    "recipe": (b"attacks: [none, roleplay]\nepisodes: 2\nseed: 3\n",),
    "attestation_bundle": ("tests/fixtures/attestation_v1/smolvla_libero_object.attestation.json",),
    "trust_store": (_trust_store_seed,),
}


def seeds(name: str) -> list[bytes]:
    """The seed inputs for target ``name``, as bytes."""
    out: list[bytes] = []
    for seed in SEEDS[name]:
        if isinstance(seed, bytes):
            out.append(seed)
        elif isinstance(seed, str):
            out.append((REPO / seed).read_bytes())
        else:
            out.append(seed())
    return out


if __name__ == "__main__":
    print("\n".join(TARGETS))
