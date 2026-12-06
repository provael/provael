# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The CI templates outside GitHub parse, name the current release, and fail the job on a ``fail``.

WHY. ``examples/ci/`` held GitHub Actions, GitLab and Azure files, and nothing for Jenkins,
CircleCI, Buildkite or a plain container. A template an adopter copies is only worth something if
it runs, and nothing here can run a Jenkins controller or a CircleCI job. So this file checks what
can be checked offline: each one parses as its format, each shell body passes ``bash -n``, each names
the release this tree builds, and the decision check they share fails on ``fail`` and on a missing
decision file. The CircleCI job's scan-and-gate step is then run for real against the CPU stub,
and the Jenkins and Buildkite steps are held to the same text, so that one run covers all three.

WHY THE TEMPLATES CARRY THEIR OWN CHECK. ``provael attack`` exits 0 whatever the release decision
is unless ``--fail-on`` is set; the Action reads ``report.decision.json`` in
``scripts/action/enforce_gate.py``, and a template has no Action. Each template therefore reads
the decision itself, and runs ``provael report --baseline`` (which exits 1 on a regression).
``provael gate`` (0.49.0) makes both checks in one call but also applies the Action's ASR threshold
and nothing-measured rule, so these four keep their two checks, which fail on the decision and the
regression alone.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any

import pytest
import yaml

from provael import __version__

ROOT = Path(__file__).resolve().parent.parent
CI = ROOT / "examples" / "ci"
JENKINS = CI / "Jenkinsfile"
CIRCLECI = CI / "circleci-provael.yml"
BUILDKITE = CI / "buildkite-provael.yml"
CONTAINER = CI / "container-provael.sh"
TEMPLATES = (JENKINS, CIRCLECI, BUILDKITE, CONTAINER)
DOC = ROOT / "docs" / "ci-other.md"
EXAMPLE_PROTOCOL = ROOT / "examples" / "assessment" / "protocol.example.yml"

#: The release-decision check every template carries, character for character: exit 1 on "fail",
#: and a traceback (non-zero) when the decision file is missing.
DECISION_CHECK = (
    'import json, sys; verdict = json.load(open(sys.argv[1]))["verdict"]; '
    'print("release decision:", verdict); sys.exit(verdict == "fail")'
)
REGRESSION_CHECK = "report --in runs/provael --baseline .provael/baseline.report.json"
SCAN = "attack --recipe ci-gate --protocol .provael/protocol.yml"
#: A provael pin an adopter copies: a pip requirement or the container image tag.
PIN = re.compile(
    r"provael(?:\[[\w,]+\])?==(\d+\.\d+\.\d+)|ghcr\.io/provael/provael:(\d+\.\d+\.\d+)"
)
BASH = shutil.which("bash") or "/bin/bash"


def _yaml(path: Path) -> dict[str, Any]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(doc, dict), f"{path.name} did not parse to a mapping"
    return doc


def _groovy_sh_blocks(text: str) -> list[str]:
    """Each ``sh '''...'''`` body, with Groovy's ``\\\\`` escape read as the shell sees it."""
    return [body.replace("\\\\", "\\") for body in re.findall(r"sh '''(.*?)'''", text, re.DOTALL)]


def _groovy_skeleton(text: str) -> str:
    """The Jenkinsfile with comments and string literals removed, for the bracket check.

    Raises ``ValueError`` on an unterminated string, which is itself a parse failure.
    """
    out: list[str] = []
    i = 0
    while i < len(text):
        if text.startswith("'''", i):
            i = text.index("'''", i + 3) + 3
            out.append("''")
        elif text.startswith("//", i):
            newline = text.find("\n", i)
            i = len(text) if newline < 0 else newline
        elif text[i] in "'\"":
            i = text.index(text[i], i + 1) + 1
            out.append("''")
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def _shell_bodies(path: Path) -> list[str]:
    """Every shell script a template runs, as the platform hands it to the shell."""
    if path == JENKINS:
        return _groovy_sh_blocks(path.read_text(encoding="utf-8"))
    if path == CIRCLECI:
        steps = _yaml(path)["jobs"]["provael-redteam"]["steps"]
        return [s["run"]["command"] for s in steps if isinstance(s, dict) and "run" in s]
    if path == BUILDKITE:
        return [step["command"] for step in _yaml(path)["steps"]]
    return [path.read_text(encoding="utf-8")]


def _gate_lines(script: str) -> list[str]:
    """The script from the scan on, whitespace-normalised and without comments. The install lines
    above it differ by platform on purpose, and so does a comment's wording; what decides the job
    must not."""
    lines = [" ".join(line.split()) for line in textwrap.dedent(script).strip().splitlines()]
    start = next(i for i, line in enumerate(lines) if line.startswith("provael attack"))
    return [line for line in lines[start:] if line and not line.startswith("#")]


# --------------------------------------------------------------------------------------------
# each template parses as its format
# --------------------------------------------------------------------------------------------


def test_the_jenkinsfile_is_a_balanced_declarative_pipeline() -> None:
    """No Groovy here, so this checks what a parser would reject first: brackets and strings."""
    skeleton = _groovy_skeleton(JENKINS.read_text(encoding="utf-8"))
    pairs = {")": "(", "]": "[", "}": "{"}
    stack: list[str] = []
    for char in skeleton:
        if char in "([{":
            stack.append(char)
        elif char in pairs:
            assert stack and stack.pop() == pairs[char], f"unbalanced {char!r} in the Jenkinsfile"
    assert not stack, f"unclosed {stack} in the Jenkinsfile"
    assert skeleton.lstrip().startswith("pipeline {"), "the Jenkinsfile is not a declarative pipeline"
    for section in ("agent {", "stages {", "stage(", "steps {", "post {"):
        assert section in skeleton, f"the Jenkinsfile has no {section!r} section"
    assert len(_groovy_sh_blocks(JENKINS.read_text(encoding="utf-8"))) == 1


def test_the_circleci_config_is_a_2_1_config_with_its_job_in_a_workflow() -> None:
    config = _yaml(CIRCLECI)
    assert config["version"] == 2.1
    job = config["jobs"]["provael-redteam"]
    assert job["docker"][0]["image"].startswith("cimg/python:3.12")
    assert job["steps"][0] == "checkout"
    assert any(isinstance(s, dict) and "store_artifacts" in s for s in job["steps"])
    assert config["workflows"]["provael"]["jobs"] == ["provael-redteam"]


def test_the_buildkite_pipeline_is_a_list_of_command_steps() -> None:
    steps = _yaml(BUILDKITE)["steps"]
    assert isinstance(steps, list) and steps
    for step in steps:
        assert isinstance(step["command"], str) and step["artifact_paths"]
        # Buildkite interpolates `$` at upload time, so a shell variable would arrive empty.
        assert "$" not in step["command"], "write a shell variable in pipeline.yml as $$name"


@pytest.mark.parametrize("path", TEMPLATES, ids=lambda p: p.name)
def test_every_shell_body_parses(path: Path, tmp_path: Path) -> None:
    bodies = _shell_bodies(path)
    assert bodies, f"{path.name}: no shell found"
    for n, body in enumerate(bodies):
        script = tmp_path / f"body{n}.sh"
        script.write_text(body, encoding="utf-8")
        proc = subprocess.run([BASH, "-n", str(script)], capture_output=True, text=True)
        assert proc.returncode == 0, f"{path.name} body {n}: {proc.stderr}"


# --------------------------------------------------------------------------------------------
# each template names the current release and makes the same decision
# --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("path", [*TEMPLATES, DOC], ids=lambda p: p.name)
def test_every_pin_names_the_current_release(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    pins = [a or b for a, b in PIN.findall(text)]
    if path != DOC:
        assert pins, f"{path.name} names no provael release to install or pull"
    stale = sorted({pin for pin in pins if pin != __version__})
    assert not stale, f"{path.name} pins {stale}; this tree is {__version__}"


#: An Action `install-spec` that pins provael, in a snippet or a commented job. The Action installs
#: exactly that, and `tests/test_version_consistency.py` reads action refs and pre-commit revs, not
#: pip requirements, so a release would otherwise leave these behind.
INSTALL_SPEC_PIN = re.compile(r"install-spec:\s*[\"']?provael(?:\[[\w,]+\])?==(\d+\.\d+\.\d+)")


def test_every_install_spec_pin_names_the_current_release() -> None:
    tracked = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.split("\0")
    found: list[tuple[str, str]] = []
    for rel in tracked:
        if not rel or rel == "CHANGELOG.md" or not rel.endswith((".md", ".yml", ".yaml")):
            continue
        text = (ROOT / rel).read_text(encoding="utf-8")
        found += [(rel, version) for version in INSTALL_SPEC_PIN.findall(text)]
    assert found, "no `install-spec: provael[...]==X` pin found; did the real-policy snippets move?"
    stale = sorted({f"{rel} pins {version}" for rel, version in found if version != __version__})
    assert not stale, f"this tree is {__version__}, but: {stale}"


@pytest.mark.parametrize("path", TEMPLATES, ids=lambda p: p.name)
def test_every_template_scans_then_checks_the_decision_and_the_baseline(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    flat = " ".join(text.replace("\\\n", " ").split())
    assert SCAN in flat, f"{path.name} does not run the scan under the protocol"
    assert text.count(DECISION_CHECK) == 1, f"{path.name} lost the release-decision check"
    assert REGRESSION_CHECK in flat, f"{path.name} lost the regression check"
    assert "provael gate" in text, f"{path.name} does not say how it differs from `provael gate`"


def test_the_three_pip_templates_gate_with_one_text() -> None:
    """The CircleCI step is run for real below; the Jenkins and Buildkite steps are that text."""
    reference = _gate_lines(_shell_bodies(CIRCLECI)[-1])
    for path in (JENKINS, BUILDKITE):
        assert _gate_lines(_shell_bodies(path)[-1]) == reference, f"{path.name} gates differently"


@pytest.mark.parametrize(
    ("verdict", "code"), [("fail", 1), ("pass", 0), ("conditional", 0), ("incomplete", 0)]
)
def test_the_decision_check_fails_on_fail(verdict: str, code: int, tmp_path: Path) -> None:
    decision = tmp_path / "report.decision.json"
    decision.write_text(json.dumps({"verdict": verdict, "assessed": True}), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, "-c", DECISION_CHECK, str(decision)], capture_output=True, text=True
    )
    assert proc.returncode == code, proc.stdout + proc.stderr
    assert f"release decision: {verdict}" in proc.stdout


def test_a_missing_decision_fails_the_check(tmp_path: Path) -> None:
    """No `--protocol`, or a scan that died first: nothing was decided, and that is not a pass."""
    proc = subprocess.run(
        [sys.executable, "-c", DECISION_CHECK, str(tmp_path / "report.decision.json")],
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0


# --------------------------------------------------------------------------------------------
# the CircleCI scan-and-gate step, run for real on the CPU stub
# --------------------------------------------------------------------------------------------


def _run_gate_step(workspace: Path) -> subprocess.CompletedProcess[str]:
    """Run the step the way CircleCI does (bash -eo pipefail), with this checkout's provael."""
    script = workspace / "gate.sh"
    script.write_text(_shell_bodies(CIRCLECI)[-1], encoding="utf-8")
    venv_bin = Path(sys.executable).parent
    assert (venv_bin / "provael").exists(), "no provael entry point beside the test interpreter"
    return subprocess.run(
        [BASH, "--noprofile", "--norc", "-eo", "pipefail", str(script)],
        capture_output=True,
        text=True,
        cwd=workspace,
        env={"PATH": f"{venv_bin}:/usr/bin:/bin", "HOME": str(workspace)},
    )


def test_the_gate_step_fails_the_job_on_a_fail_and_passes_a_pass(tmp_path: Path) -> None:
    """The stub is written to be attackable, so the example protocol decides `fail` and the step
    exits 1. A protocol it satisfies, with its own report as the baseline, exits 0."""
    (tmp_path / ".provael").mkdir()
    protocol = tmp_path / ".provael" / "protocol.yml"
    protocol.write_text(EXAMPLE_PROTOCOL.read_text(encoding="utf-8"), encoding="utf-8")

    failed = _run_gate_step(tmp_path)
    assert failed.returncode == 1, failed.stdout + failed.stderr
    assert "release decision: fail" in failed.stdout

    shutil.copy(tmp_path / "runs" / "provael" / "report.json", tmp_path / ".provael" / "baseline.report.json")
    protocol.write_text(
        "name: stub-wiring-check\nversion: '1'\nrequirements:\n  require_real_policy: false\n"
        "  require_benign_control: true\n  max_adversarial_asr: 1.0\n",
        encoding="utf-8",
    )
    passed = _run_gate_step(tmp_path)
    assert passed.returncode == 0, passed.stdout + passed.stderr
    assert "release decision: pass" in passed.stdout
    assert "no regression" in passed.stdout
