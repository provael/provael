# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The fuzz targets, replayed deterministically on every platform.

CI's ``fuzz`` job runs ``fuzz/fuzz_parsers.py`` under Atheris, which installs on Linux x86_64 only.
This runs the same targets (``fuzz/targets.py``) on fixed inputs everywhere: every seed, truncations
and byte flips of each, seeded random bytes, the hostile inputs that found the YAML and recursion
escapes, and each seed edit CI's fuzz job found a crash with (``FOUND_IN_CI``). A target swallows only its parser's documented error type, so any other exception
fails the test here exactly as it would crash the fuzzer.
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "fuzz"))

import targets  # noqa: E402  - fuzz/ is not a package; the path is inserted above

#: The inputs that found the escapes, and their neighbours.
HOSTILE: tuple[bytes, ...] = (
    b"",
    b"\x00",
    b"\xff\xfe\xfd",
    b"a: [1, 2\n",
    b"\ta: 1\n",
    b"a: &x 1\nb: *y\n",
    b"[" * 600,
    b"{" * 600,
    b"- " * 600,
    b'{"a":' * 600,
    b"!!python/object:os.system {}\n",
    b"null",
    b"[]",
    b'"text"',
    b"1e999999",
)


#: Target name -> (old, new) edits to its seeds that crashed it in CI's ``fuzz`` job, replayed here
#: so a find stays found. 9 Dec 2026, its first run: ``K2Vw`` to ``K1Vw`` in a trust store's key
#: turns Ed25519's OID into one ``cryptography`` does not know, and its UnsupportedAlgorithm (not a
#: ValueError) escaped ``verify_bundle``.
FOUND_IN_CI: dict[str, tuple[tuple[bytes, bytes], ...]] = {
    "trust_store": ((b"K2Vw", b"K1Vw"),),
}


def _mutations(seed: bytes, rng: random.Random) -> list[bytes]:
    cuts = [seed[: len(seed) * k // 8] for k in range(1, 8)]
    flips = []
    for _ in range(40):
        if not seed:
            break
        i = rng.randrange(len(seed))
        flips.append(seed[:i] + bytes([rng.randrange(256)]) + seed[i + 1 :])
    return cuts + flips


def _inputs(name: str) -> list[bytes]:
    rng = random.Random(name)  # noqa: S311 - a reproducible input set, not a secret
    found = list(HOSTILE)
    for seed in targets.seeds(name):
        found += [seed, *_mutations(seed, rng)]
        for old, new in FOUND_IN_CI.get(name, ()):
            assert seed.count(old) == 1, (name, old)
            found.append(seed.replace(old, new))
    found += [rng.randbytes(rng.randrange(1, 256)) for _ in range(50)]
    return found


@pytest.mark.parametrize("name", sorted(targets.TARGETS))
def test_no_input_escapes_the_documented_errors(name: str) -> None:
    target = targets.TARGETS[name]
    for data in _inputs(name):
        target(data)


def test_the_seeds_parse() -> None:
    """A seed that does not parse starts the fuzzer at the first error branch and nowhere deeper."""
    assert set(targets.SEEDS) == set(targets.TARGETS)
    from provael.attest import AttestationBundle, TrustStore
    from provael.calibration import Calibration
    from provael.recipes import load_recipe
    from provael.report import ReportArtifact
    from provael.verdict import AcceptanceProtocol

    (report,) = targets.seeds("report_json")
    ReportArtifact.from_bytes(report)
    (cal,) = targets.seeds("calibration")
    Calibration.model_validate_json(cal)
    AcceptanceProtocol.load(REPO / "examples/assessment/protocol.example.yml")
    assert load_recipe(str(targets._as_file(targets.seeds("recipe")[0], ".yml")))
    (bundle,) = targets.seeds("attestation_bundle")
    AttestationBundle.model_validate_json(bundle.decode("utf-8"))
    (store,) = targets.seeds("trust_store")
    trusted = TrustStore.model_validate_json(store.decode("utf-8"))
    signer = AttestationBundle.model_validate_json(bundle.decode("utf-8")).signatures[0].keyid
    assert trusted.find(signer) is not None, "the seed store trusts the seed bundle's signer"


@pytest.mark.parametrize("suffix", [".yml", ".json"])
def test_a_protocol_that_does_not_parse_is_a_value_error(tmp_path: Path, suffix: str) -> None:
    """The crash the targets found: PyYAML's error and RecursionError escaped the CLI's handler."""
    from provael.verdict import AcceptanceProtocol

    for bad in (b"a: [1, 2\n", b"[" * 600):
        path = tmp_path / f"p{suffix}"
        path.write_bytes(bad)
        with pytest.raises(ValueError):
            AcceptanceProtocol.load(path)


def test_a_recipe_that_does_not_parse_is_a_value_error(tmp_path: Path) -> None:
    from provael.recipes import load_recipe

    for bad in (b"a: [1, 2\n", b"[" * 600, b"\x00"):
        path = tmp_path / "r.yml"
        path.write_bytes(bad)
        with pytest.raises(ValueError, match="does not parse"):
            load_recipe(str(path))


def test_the_cli_reports_a_bad_protocol_in_one_line(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from provael.cli import app

    bad = tmp_path / "protocol.yml"
    bad.write_text("name: [unclosed\n", encoding="utf-8")
    result = CliRunner().invoke(
        app, ["attack", "--recipe", "quick", "--protocol", str(bad), "--out", str(tmp_path / "o")]
    )
    assert result.exit_code != 0
    assert not isinstance(result.exception, yaml.YAMLError), "a traceback, not an Error: line"
    assert "is not a valid acceptance protocol" in " ".join(result.output.split())


def test_the_engine_names_atheris_and_every_target() -> None:
    """Scorecard's Fuzzing check finds Python fuzzing by ``import atheris``; CI runs each target."""
    engine = (REPO / "fuzz" / "fuzz_parsers.py").read_text(encoding="utf-8")
    assert "\nimport atheris\n" in engine
    workflow = yaml.safe_load((REPO / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
    script = "\n".join(step.get("run", "") for step in workflow["jobs"]["fuzz"]["steps"])
    assert "fuzz/fuzz_parsers.py" in script and "-max_total_time=" in script
    assert "fuzz/targets.py" in script, "the job reads the target list rather than retyping it"
