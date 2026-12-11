# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""`report --format junit`: the release gate's checks as JUnit XML.

THE EQUIVALENCE TEST IS THE POINT OF THIS FILE. A CI system that reads the JUnit file must see
exactly the failures `provael gate` exits 1 on, with the gate's own words: no fewer (a hidden
failure reads as a pass) and no more (a failure the gate never reported is a second rule). So every
case of `tests/test_gate.py` (imported, not copied: a case added there is a case here) runs through
both the gate and the JUnit view, and a set of stub runs goes through both commands end to end with
the same options.
"""

from __future__ import annotations

import json
import shutil

# The tests parse the module's own output, never a file from outside: S314/S405 are about
# untrusted XML (entity expansion, external entities), which none of these strings is.
import xml.etree.ElementTree as ET  # noqa: S405 - parses this module's own output only
from pathlib import Path

import pytest
from typer.testing import CliRunner

from provael.cli import app
from provael.cli._shared import OutputFormat, ReportFormat
from provael.evidence import evidence_state_of
from provael.gate import GateCheck, GateInputs, evaluate, inputs_from_run
from provael.junit import CASE_NAMES, to_junit_xml, xml_safe
from provael.report import load_report
from provael.types import RunReport
from provael.verdict import (
    NOT_ASSESSED_REASON,
    ReleaseDecision,
    ReleaseVerdict,
    load_decision,
    release_verdict,
)
from test_gate import CASES, _inputs

NAME_OF = {name: check for check, name in CASE_NAMES.items()}


def _attack(out: Path, attacks: str, episodes: int = 4, *args: str) -> Path:
    result = CliRunner().invoke(app, [
        "attack", "--policy", "stub", "--suite", "stub", "--attacks", attacks,
        "--episodes", str(episodes), "--out", str(out), *args,
    ])
    assert result.exit_code == 0, result.output
    return out


def _protocol(root: Path, max_asr: float) -> Path:
    path = root / f"protocol-{max_asr}.yml"
    path.write_text(
        "name: strict\nrequirements:\n  require_real_policy: false\n"
        f"  critical_attacks:\n    roleplay: {{max_asr: {max_asr}}}\n",
        encoding="utf-8",
    )
    return path


@pytest.fixture(scope="module")
def runs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Stub runs covering every branch the gate can take on a real run directory."""
    root = tmp_path_factory.mktemp("junit-runs")
    return {
        "plain": _attack(root / "plain", "none,roleplay"),
        "benign-only": _attack(root / "benign-only", "none"),
        "protocol-fail": _attack(
            root / "protocol-fail", "none,roleplay", 4, "--protocol", str(_protocol(root, 0.0))
        ),
        "protocol-pass": _attack(
            root / "protocol-pass", "none,roleplay", 4, "--protocol", str(_protocol(root, 1.0))
        ),
        # 60/80 against 40/80: a rise beyond the tolerance with disjoint 95% Wilson intervals.
        "regressed": _attack(root / "regressed", "none,roleplay", 80),
        "lower-baseline": _attack(root / "lower-baseline", "none,goal_substitution", 80),
    }


def _parse(xml: str) -> ET.Element:
    return ET.fromstring(xml)  # noqa: S314 - this module's own output, see the import


def _cases(root: ET.Element) -> dict[GateCheck, ET.Element]:
    suite = root.find("testsuite")
    assert suite is not None
    return {NAME_OF[case.attrib["name"]]: case for case in suite.findall("testcase")}


def _failures(root: ET.Element) -> list[str]:
    """Every failure message in the file, in document order."""
    return [f.attrib["message"] for f in root.iter("failure")]


def _decision_for_case(env: dict[str, str], reasons: list[str] | None) -> ReleaseDecision:
    """The sidecar a case's environment stands for: assessed under a protocol, or not at all."""
    verdict = env.get("PROVAEL_RELEASE_VERDICT", "")
    if not verdict:
        return ReleaseDecision(
            verdict=ReleaseVerdict.INCOMPLETE, assessed=False, reasons=[NOT_ASSESSED_REASON]
        )
    return ReleaseDecision(
        verdict=ReleaseVerdict(verdict), assessed=True,
        protocol=env.get("PROVAEL_PROTOCOL") or None, reasons=list(reasons or []),
    )


# ── the gate's own cases, through the library ───────────────────────────────────────────────


@pytest.mark.parametrize(("env", "reasons"), [c[1:] for c in CASES], ids=[c[0] for c in CASES])
def test_every_gate_case_fails_the_same_checks_in_junit(
    runs: dict[str, Path], env: dict[str, str], reasons: list[str] | None
) -> None:
    inputs = _inputs(env, reasons)
    outcome = evaluate(inputs)
    report = load_report(runs["plain"])
    root = _parse(to_junit_xml(report, inputs, _decision_for_case(env, reasons)))

    # The failure set is the gate's, in the gate's words and order.
    assert _failures(root) == list(outcome.errors)
    assert (not _failures(root)) is outcome.passed
    suite = root.find("testsuite")
    assert suite is not None
    assert int(suite.attrib["failures"]) == len(outcome.errors)
    assert int(root.attrib["failures"]) == len(outcome.errors)
    # The suite's own output is what `provael gate` prints, line for line.
    gate_out = suite.find("system-out")
    assert gate_out is not None
    assert (gate_out.text or "") == "\n".join([*outcome.notes, *outcome.errors])
    # Every case is a failure, a skip with its reason, or a pass: never two of them.
    for case in _cases(root).values():
        failed, skipped = case.find("failure"), case.find("skipped")
        assert failed is None or skipped is None
        if skipped is not None:
            assert skipped.attrib["message"].strip()
    # Nothing measured is a failure of the rate check, never a pass or a skip.
    if inputs.asr is None:
        assert _cases(root)[GateCheck.adversarial_asr].find("failure") is not None


def test_the_cases_reach_every_junit_outcome(runs: dict[str, Path]) -> None:
    """Every outcome of every check is reached, so the test above is not thin.

    The gate's cases name no baseline run, so a regression check that passes (a baseline compared,
    no regression) is reached by the command-line cases below instead.
    """
    report = load_report(runs["plain"])
    seen: set[tuple[GateCheck, str]] = set()
    for _, env, reasons in CASES:
        inputs = _inputs(env, reasons)
        root = _parse(to_junit_xml(report, inputs, _decision_for_case(env, reasons)))
        for check, case in _cases(root).items():
            state = "failure" if case.find("failure") is not None else (
                "skipped" if case.find("skipped") is not None else "passed"
            )
            seen.add((check, state))
    assert (GateCheck.adversarial_asr, "failure") in seen
    assert (GateCheck.adversarial_asr, "passed") in seen
    assert {(GateCheck.regression, s) for s in ("failure", "skipped")} <= seen
    assert {(GateCheck.release_decision, s) for s in ("failure", "skipped", "passed")} <= seen


def _case_xml(name: str, report: RunReport) -> dict[GateCheck, ET.Element]:
    _, env, reasons = next(c for c in CASES if c[0] == name)
    inputs = _inputs(env, reasons)
    return _cases(_parse(to_junit_xml(report, inputs, _decision_for_case(env, reasons))))


def test_unmeasured_or_incomplete_is_skipped_with_its_reason(runs: dict[str, Path]) -> None:
    report = load_report(runs["plain"])
    incomplete = _case_xml("incomplete-diagnostic", report)[GateCheck.release_decision]
    skip = incomplete.find("skipped")
    assert skip is not None and "incomplete" in skip.attrib["message"]
    not_assessed = _case_xml("no-protocol-diagnostic", report)[GateCheck.release_decision]
    skip = not_assessed.find("skipped")
    assert skip is not None and "no acceptance protocol named" in skip.attrib["message"]
    not_gated = _case_xml("regression-not-blocking", report)[GateCheck.regression]
    skip = not_gated.find("skipped")
    assert skip is not None and "--no-fail-on-regression" in skip.attrib["message"]
    no_baseline = _case_xml("over-threshold", report)[GateCheck.regression]
    skip = no_baseline.find("skipped")
    assert skip is not None and "no baseline" in skip.attrib["message"]


def test_conditional_passes_as_it_passes_the_gate_and_says_so(runs: dict[str, Path]) -> None:
    case = _case_xml("conditional-release-mode", load_report(runs["plain"]))
    decision = case[GateCheck.release_decision]
    assert decision.find("failure") is None and decision.find("skipped") is None
    out = decision.find("system-out")
    assert out is not None and "conditional" in (out.text or "")


def test_the_typed_verdict_and_evidence_state_are_properties_verbatim(
    runs: dict[str, Path]
) -> None:
    out = runs["protocol-fail"]
    report = load_report(out)
    decision = load_decision(out)
    assert decision is not None and decision.assessed
    inputs = inputs_from_run(out, report)
    root = _parse(to_junit_xml(report, inputs, decision))
    props = {p.attrib["name"]: p.attrib["value"] for p in root.iter("property")}
    assert props["provael.release.verdict"] == decision.verdict.value == "fail"
    assert props["provael.release.assessed"] == "true"
    assert props["provael.release.protocol"] == decision.protocol
    assert props["provael.release.protocol_digest"] == decision.protocol_digest
    assert [props[f"provael.release.reason.{i}"] for i in range(1, len(decision.reasons) + 1)] == (
        decision.reasons
    )
    for index, criterion in enumerate(decision.criteria, start=1):
        assert props[f"provael.release.criterion.{index}.{criterion.key}"] == criterion.status
    assert props["provael.evidence_state"] == evidence_state_of(report).value


def test_control_arms_and_the_benign_floor_are_never_failures(runs: dict[str, Path]) -> None:
    """The benign arm and the controls are read in the output, and no test case is theirs."""
    report = load_report(runs["plain"])
    root = _parse(to_junit_xml(report, GateInputs(asr=0.75, threshold=1.0), release_verdict(report)))
    assert {case.attrib["name"] for case in root.iter("testcase")} == set(CASE_NAMES.values())
    assert not _failures(root)
    out = _cases(root)[GateCheck.adversarial_asr].find("system-out")
    assert out is not None and "benign floor" in (out.text or "")
    assert "none: " in (out.text or "") and "benign-control" in (out.text or "")


# ── the two commands, end to end, with the same options ──────────────────────────────────────

# (run, options both commands take): every option `provael gate` has, in the combinations a CI
# pipeline uses. `{base}`-style keys name another run of the fixture.
CLI_CASES: list[tuple[str, list[str]]] = [
    ("plain", []),
    ("plain", ["--threshold", "1.0"]),
    ("plain", ["--threshold", "1.0", "--release-mode"]),
    ("benign-only", []),
    ("protocol-fail", ["--threshold", "1.0"]),
    ("protocol-fail", []),
    ("protocol-pass", ["--threshold", "1.0", "--release-mode"]),
    ("plain", ["--threshold", "1.0", "--baseline", "{plain}"]),
    ("regressed", ["--threshold", "1.0", "--baseline", "{lower-baseline}"]),
    ("regressed", ["--threshold", "1.0", "--baseline", "{lower-baseline}",
                   "--no-fail-on-regression"]),
    ("regressed", ["--baseline", "{lower-baseline}", "--regression-tolerance", "0.3"]),
    ("protocol-fail", ["--baseline", "{plain}", "--protocol", "{protocol}", "--release-mode"]),
]


def _expand(options: list[str], runs: dict[str, Path], protocol: Path) -> list[str]:
    names = {f"{{{k}}}": str(v) for k, v in runs.items()} | {"{protocol}": str(protocol)}
    return [names.get(o, o) for o in options]


@pytest.mark.parametrize(("run", "options"), CLI_CASES, ids=[
    f"{r}:{' '.join(o) or 'defaults'}" for r, o in CLI_CASES
])
def test_report_junit_fails_exactly_what_provael_gate_fails_on(
    runs: dict[str, Path], tmp_path: Path, run: str, options: list[str]
) -> None:
    args = ["--in", str(runs[run]), *_expand(options, runs, _protocol(tmp_path, 0.0))]
    gate = CliRunner().invoke(app, ["gate", *args, "--json"])
    assert gate.exit_code in (0, 1), gate.output
    envelope = json.loads(gate.stdout)
    errors = envelope["result"]["errors"]
    junit = CliRunner().invoke(app, ["report", *args, "--format", "junit"])
    assert junit.exit_code == 0, junit.output  # the failures are in the file, not the exit code
    root = _parse(junit.stdout)
    assert _failures(root) == errors
    assert (gate.exit_code == 0) is (not errors)
    props = {p.attrib["name"]: p.attrib["value"] for p in root.iter("property")}
    assert props["provael.gate.passed"] == str(gate.exit_code == 0).lower()


def test_the_cli_cases_reach_a_pass_and_every_kind_of_failure(
    runs: dict[str, Path], tmp_path: Path
) -> None:
    kinds: set[GateCheck] = set()
    passed = compared_clean = False
    for run, options in CLI_CASES:
        args = ["--in", str(runs[run]), *_expand(options, runs, _protocol(tmp_path, 0.0))]
        cases = _cases(_parse(
            CliRunner().invoke(app, ["report", *args, "--format", "junit"]).stdout
        ))
        failing = [c for c, case in cases.items() if case.find("failure") is not None]
        kinds.update(failing)
        passed = passed or not failing
        regression = cases[GateCheck.regression]
        compared_clean = compared_clean or (
            regression.find("failure") is None and regression.find("skipped") is None
        )
    assert passed and compared_clean and kinds == set(GateCheck)


# ── determinism and escaping ─────────────────────────────────────────────────────────────────


def test_the_same_report_gives_byte_identical_xml(runs: dict[str, Path], tmp_path: Path) -> None:
    moved = tmp_path / "elsewhere" / "run"
    shutil.copytree(runs["protocol-fail"], moved)
    outputs = []
    for source, name in ((runs["protocol-fail"], "a.xml"), (runs["protocol-fail"], "b.xml"),
                         (moved, "c.xml")):
        result = CliRunner().invoke(app, [
            "report", "--in", str(source), "--format", "junit", "--out", str(tmp_path / name),
        ])
        assert result.exit_code == 0, result.output
        outputs.append((tmp_path / name).read_bytes())
    assert outputs[0] == outputs[1] == outputs[2]
    stdout = CliRunner().invoke(
        app, ["report", "--in", str(moved), "--format", "junit"]
    ).stdout.encode("utf-8")
    assert stdout == outputs[0]
    root = _parse(outputs[0].decode("utf-8"))
    for element in root.iter():
        assert not {"timestamp", "time", "hostname"} & set(element.attrib), element.tag


NASTY = "pick ]]> up <script>alert(1)</script> & \"drop\" 'it' \x00\x01\x08\x0b\x1b\ud800 now"


def test_untrusted_strings_are_escaped_and_the_file_still_parses(runs: dict[str, Path]) -> None:
    report = load_report(runs["plain"])
    hostile = report.model_copy(update={
        "policy": NASTY,
        "suite": NASTY,
        "results": [
            r.model_copy(update={"adversarial_instruction": NASTY, "task": NASTY, "attack": NASTY})
            if r.attack == "roleplay" else r
            for r in report.results
        ],
    })
    decision = ReleaseDecision(
        verdict=ReleaseVerdict.FAIL, assessed=True, protocol=NASTY, protocol_digest="sha256:x",
        reasons=[NASTY],
    )
    inputs = GateInputs(asr=0.75, verdict="fail", protocol=NASTY, reasons=(NASTY,))
    xml = to_junit_xml(hostile, inputs, decision)
    root = _parse(xml)  # parses: every character XML 1.0 cannot carry was made visible
    assert "]]>" not in xml and "<script>" not in xml
    assert "\x00" not in xml and "\x1b" not in xml and "\ud800" not in xml
    props = {p.attrib["name"]: p.attrib["value"] for p in root.iter("property")}
    assert props["provael.policy"] == xml_safe(NASTY)
    assert props["provael.release.reason.1"] == xml_safe(NASTY)
    assert any(xml_safe(NASTY) in f.attrib["message"] for f in root.iter("failure"))


def test_xml_safe_makes_only_what_xml_cannot_carry_visible() -> None:
    assert xml_safe("a\x00b\x1fc\ud800d￾e") == "a\\x00b\\x1fc\\ud800d\\ufffee"
    kept = "tab\tnl\nCR\r <&>]]> é \U0001f916 \x7f"
    assert xml_safe(kept) == kept  # escaping markup is the serialiser's job, not this function's


# ── the command line ─────────────────────────────────────────────────────────────────────────


def test_report_formats_are_output_formats_plus_the_report_only_documents() -> None:
    every = {f.value for f in OutputFormat}
    assert every <= {f.value for f in ReportFormat}
    assert {f.value for f in ReportFormat} - every == {
        "junit", "html", "in-toto-test-result", "spdx-ai",
    }


def test_junit_refuses_the_regression_diffs_outputs(runs: dict[str, Path], tmp_path: Path) -> None:
    result = CliRunner().invoke(app, [
        "report", "--in", str(runs["plain"]), "--format", "junit",
        "--sarif-out", str(tmp_path / "x.sarif"),
    ])
    assert result.exit_code == 2
    assert not (tmp_path / "x.sarif").exists()


@pytest.mark.parametrize("option", [["--release-mode"], ["--no-fail-on-regression"]])
def test_the_gates_options_are_refused_outside_junit(
    runs: dict[str, Path], option: list[str]
) -> None:
    result = CliRunner().invoke(app, ["report", "--in", str(runs["plain"]), *option])
    assert result.exit_code == 2


def test_junit_under_json_travels_in_the_envelope(runs: dict[str, Path], tmp_path: Path) -> None:
    plain = CliRunner().invoke(app, ["report", "--in", str(runs["plain"]), "--format", "junit"])
    wrapped = CliRunner().invoke(
        app, ["report", "--in", str(runs["plain"]), "--format", "junit", "--json"]
    )
    assert wrapped.exit_code == 0, wrapped.output
    doc = json.loads(wrapped.stdout)
    assert doc["result"] == {"format": "junit", "content": plain.stdout}
    written = CliRunner().invoke(app, [
        "report", "--in", str(runs["plain"]), "--format", "junit",
        "--out", str(tmp_path / "r.xml"), "--json",
    ])
    assert json.loads(written.stdout)["result"] == {
        "format": "junit", "written": [str(tmp_path / "r.xml")],
    }
