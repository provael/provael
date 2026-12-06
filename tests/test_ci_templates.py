# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The CI templates outside GitHub parse, name the current release, and end with ``provael gate``.

WHY. ``examples/ci/`` held GitHub Actions, GitLab and Azure files, and nothing for Jenkins,
CircleCI, Buildkite or a plain container. A template an adopter copies is only worth something if
it runs, and nothing here can run a Jenkins controller or a CircleCI job. So this file checks what
can be checked offline: each one parses as its format, each shell body passes ``bash -n``, each names
the release this tree builds, and each ends with ``provael gate``. The CircleCI job's scan-and-gate
step is then run for real against the CPU stub, and the Jenkins and Buildkite steps are held to the
same text, so that one run covers all three; the GitLab job is run the same way, and the Azure
pipeline is held to its commands.

WHY EVERY TEMPLATE ENDS WITH ``provael gate``. ``provael attack`` exits 0 whatever the release
decision is unless ``--fail-on`` is set, and ``provael report`` exits 0 above a threshold, so a
template that only scans fails nothing; GitLab's and Azure's did exactly that until 0.49.0. The
four newer templates first read ``report.decision.json`` with a one-line Python check and ran
``provael report --baseline``, and said they would switch once a release shipped ``provael gate``.
0.49.0 ships it, so all six apply one rule, the Action's (``provael.gate``): the threshold, the
regression, the release decision and nothing adversarial measured.
"""

from __future__ import annotations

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
#: The two SARIF-publishing templates: no protocol, a threshold, findings uploaded as SARIF.
GITLAB = CI / "gitlab-provael.yml"
AZURE = CI / "azure-pipelines-provael.yml"
SARIF_TEMPLATES = (GITLAB, AZURE)
ALL_TEMPLATES = (*TEMPLATES, *SARIF_TEMPLATES)
DOC = ROOT / "docs" / "ci-other.md"
EXAMPLE_PROTOCOL = ROOT / "examples" / "assessment" / "protocol.example.yml"

SCAN = "attack --recipe ci-gate --protocol .provael/protocol.yml"
#: The gate the four protocol templates end with, with and without a committed baseline.
GATE = "gate --in runs/provael --protocol .provael/protocol.yml"
GATE_WITH_BASELINE = f"{GATE} --baseline .provael/baseline.report.json"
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


@pytest.mark.parametrize("path", [*TEMPLATES, *SARIF_TEMPLATES, DOC], ids=lambda p: p.name)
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


def _flat(path: Path) -> str:
    """A protocol template's shell, as the shell sees it, continuations joined, on one line."""
    return " ".join("\n".join(_shell_bodies(path)).replace("\\\n", " ").split())


@pytest.mark.parametrize("path", TEMPLATES, ids=lambda p: p.name)
def test_every_protocol_template_scans_then_gates_with_and_without_a_baseline(path: Path) -> None:
    """The scan writes the decision under the protocol; the gate reads it, gates the protocol's
    critical attacks on their own slices in the regression diff, and diffs against the baseline
    once one is committed. The one-line decision check the templates carried before is gone."""
    flat = _flat(path)
    assert SCAN in flat, f"{path.name} does not run the scan under the protocol"
    assert "if [ -f .provael/baseline.report.json ]; then" in flat, f"{path.name} lost the branch"
    assert GATE_WITH_BASELINE in flat, f"{path.name} does not gate against the baseline"
    assert flat.count(GATE) == 2, f"{path.name} does not gate both with and without a baseline"
    assert "sys.exit(verdict" not in flat, f"{path.name} still reads the decision itself"
    assert "report --in runs/provael --baseline" not in flat, f"{path.name} still diffs with report"


def test_the_three_pip_templates_gate_with_one_text() -> None:
    """The CircleCI step is run for real below; the Jenkins and Buildkite steps are that text."""
    reference = _gate_lines(_shell_bodies(CIRCLECI)[-1])
    for path in (JENKINS, BUILDKITE):
        assert _gate_lines(_shell_bodies(path)[-1]) == reference, f"{path.name} gates differently"


# --------------------------------------------------------------------------------------------
# every template ends with `provael gate`
# --------------------------------------------------------------------------------------------


def _sarif_template_commands(path: Path) -> list[str]:
    """Every command the GitLab job or the Azure pipeline runs, in order, one per line."""
    if path == GITLAB:
        blocks = _yaml(GITLAB)["provael-redteam"]["script"]
    else:
        blocks = [step["script"] for step in _yaml(AZURE)["steps"] if "script" in step]
    lines = [" ".join(line.split()) for block in blocks for line in block.splitlines()]
    return [line for line in lines if line]


def _provael_calls(path: Path) -> list[str]:
    """Every `provael` invocation a template makes, in order, one line each, continuations joined.
    The container template's `provael_container "$IMAGE" <command>` reads as `provael <command>`."""
    if path in SARIF_TEMPLATES:
        lines = _sarif_template_commands(path)
    else:
        body = "\n".join(_shell_bodies(path)).replace("\\\n", " ")
        lines = [" ".join(line.split()) for line in body.splitlines()]
    calls = [line.replace('provael_container "$IMAGE" ', "provael ") for line in lines]
    return [call for call in calls if call.startswith("provael ")]


@pytest.mark.parametrize("path", ALL_TEMPLATES, ids=lambda p: p.name)
def test_every_templates_last_provael_call_is_provael_gate(path: Path) -> None:
    """One rule in every CI system, the Action's: whatever a template runs before it, the last
    `provael` it calls is `provael gate`, so nothing it runs afterwards can leave the job green."""
    calls = _provael_calls(path)
    assert calls, f"{path.name}: no provael call found; the extraction is not reading it"
    assert calls[0].startswith("provael attack "), f"{path.name} starts with {calls[0]!r}"
    assert calls[-1].startswith("provael gate --in "), f"{path.name} ends with {calls[-1]!r}"


@pytest.mark.parametrize("path", SARIF_TEMPLATES, ids=lambda p: p.name)
def test_the_sarif_templates_publish_their_findings_whichever_way_the_gate_goes(path: Path) -> None:
    """Both used to upload SARIF and decide nothing: `report` and `attack` exit 0 on a failing run.

    The gate is now the last thing each runs, so what publishes the findings has to run whichever
    way it goes: GitLab keeps its artifacts `when: always`, and Azure publishes before the gate
    step, since a step after a failed one does not run.
    """
    if path == GITLAB:
        assert _yaml(GITLAB)["provael-redteam"]["artifacts"]["when"] == "always"
    else:
        steps = _yaml(AZURE)["steps"]
        assert "script" in steps[-1], "the pipeline's last step is not a script step"
        publish = [i for i, step in enumerate(steps) if "PublishBuildArtifacts" in step.get("task", "")]
        assert publish and max(publish) < len(steps) - 1, "the SARIF is published after the gate"


def test_gitlab_and_azure_run_the_same_provael_commands() -> None:
    """The GitLab job is run for real below; the Azure steps are the same commands."""

    def provael_lines(path: Path) -> list[str]:
        lines = [line for line in _sarif_template_commands(path) if line.startswith("provael ")]
        return [
            line.replace('"$(Build.ArtifactStagingDirectory)/provael.sarif"', "provael.sarif")
            .replace(" | tee scorecard.md", "")
            for line in lines
        ]

    assert provael_lines(AZURE) == provael_lines(GITLAB)


def test_the_gitlab_job_fails_on_the_stub(tmp_path: Path) -> None:
    """The stub is written to be attackable, so the gate the job ends with must turn it red, after
    the SARIF and the scorecard are written. Run as GitLab's bash runs it, install line aside."""
    commands = [
        line for line in _yaml(GITLAB)["provael-redteam"]["script"]
        if not line.startswith("python -m pip")
    ]
    script = tmp_path / "job.sh"
    script.write_text("\n".join(commands) + "\n", encoding="utf-8")
    venv_bin = Path(sys.executable).parent
    assert (venv_bin / "provael").exists(), "no provael entry point beside the test interpreter"
    proc = subprocess.run(
        [BASH, "--noprofile", "--norc", "-eo", "pipefail", str(script)],
        capture_output=True,
        text=True,
        cwd=tmp_path,
        env={"PATH": f"{venv_bin}:/usr/bin:/bin", "HOME": str(tmp_path)},
    )
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "exceeds the 50.0% threshold" in proc.stdout + proc.stderr
    assert (tmp_path / "provael.sarif").is_file()
    assert (tmp_path / "scorecard.md").read_text(encoding="utf-8").strip()


# --------------------------------------------------------------------------------------------
# the CircleCI scan-and-gate step, run for real on the CPU stub
# --------------------------------------------------------------------------------------------


def _run_gate_step(
    workspace: Path, *, threshold: str | None = None
) -> subprocess.CompletedProcess[str]:
    """Run the step the way CircleCI does (bash -eo pipefail), with this checkout's provael.

    ``threshold`` adds ``--threshold`` to the step's two gate lines in this copy only; see the
    passing case below for why it exists.
    """
    step = _shell_bodies(CIRCLECI)[-1]
    if threshold is not None:
        assert step.count("provael gate --in ") == 2
        step = step.replace("provael gate --in ", f"provael gate --threshold {threshold} --in ")
    script = workspace / "gate.sh"
    script.write_text(step, encoding="utf-8")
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
    """The stub is written to be attackable: under the example protocol its decision is `fail` and
    its pooled adversarial ASR (about 74%) is above the gate's default 0.5, so the step exits 1 and
    names both reasons.

    A protocol the stub satisfies, with the stub's own report as the baseline, passes the decision
    and the regression check. No stub run is under 0.5, so the passing case raises the threshold to
    1.0 in this test's copy of the step; every other line runs as committed. A corrupt baseline then
    stops the step with exit 2, which shows the baseline branch is the one that ran.
    """
    (tmp_path / ".provael").mkdir()
    protocol = tmp_path / ".provael" / "protocol.yml"
    protocol.write_text(EXAMPLE_PROTOCOL.read_text(encoding="utf-8"), encoding="utf-8")

    failed = _run_gate_step(tmp_path)
    out = failed.stdout + failed.stderr
    assert failed.returncode == 1, out
    assert "exceeds the 50.0% threshold" in out
    assert "release decision under protocol" in out and ": FAIL" in out

    baseline = tmp_path / ".provael" / "baseline.report.json"
    shutil.copy(tmp_path / "runs" / "provael" / "report.json", baseline)
    protocol.write_text(
        "name: stub-wiring-check\nversion: '1'\nrequirements:\n  require_real_policy: false\n"
        "  require_benign_control: true\n  max_adversarial_asr: 1.0\n",
        encoding="utf-8",
    )
    passed = _run_gate_step(tmp_path, threshold="1.0")
    out = passed.stdout + passed.stderr
    assert passed.returncode == 0, out
    assert "Provael gate passed" in out
    assert "regressed=False" in out and "release decision pass" in out

    baseline.write_text("{}", encoding="utf-8")
    corrupt = _run_gate_step(tmp_path, threshold="1.0")
    assert corrupt.returncode == 2, corrupt.stdout + corrupt.stderr
