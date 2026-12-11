---
description: "provael report --format junit puts the release gate's checks in a CI system's test view; --format html writes report.md as one self-contained page."
---

# Test reports and an HTML page

!!! note "Not yet in a release"
    `report --format junit` and `report --format html` are on `main` and not yet in a release:
    0.50.0 and earlier have neither, and the templates in `examples/ci/`, which install 0.50.0,
    do not use them yet.

Both are views of a finished run. Neither runs anything or measures anything: they read
`report.json` and, when the run was decided under a protocol, `report.decision.json`.

## JUnit XML: the gate's checks as test results

```bash
provael report --in run --format junit --out provael.junit.xml
provael gate --in run
```

`--format junit` writes [`provael gate`](ci.md)'s rule as three test cases, in the order the gate
checks them:

| Test case | Fails when | Skipped when |
| --- | --- | --- |
| `adversarial-asr` | Nothing adversarial was measured, or the pooled adversarial ASR is above `--threshold` | Never |
| `regression` | The run regressed against `--baseline` | No `--baseline` was given, or it regressed and `--no-fail-on-regression` was set |
| `release-decision` | The release decision is `fail`; with `--release-mode`, also `incomplete` or no protocol | The decision is `incomplete` or there is no protocol, and `--release-mode` is off |

It takes the gate's options (`--threshold`, `--baseline`, `--regression-tolerance`,
`--no-fail-on-regression`, `--protocol`, `--release-mode`) and reads them the way the gate does, so
the file holds a `<failure>` exactly where `provael gate` with the same options reports one, with
the gate's own sentence as its message. A test holds the two together case by case.

What the file does not do:

- **It does not pass what was not measured.** Nothing measured fails `adversarial-asr`, as it fails
  the gate. A check with nothing to judge is `<skipped>`, and the skip says why.
- **It does not turn the arms into tests.** The gate judges no arm on its own, so no arm is a test
  case, and the benign control and the harmless-variation controls are never failures. Every arm's
  rate, beside its counts, its 95% Wilson interval and the benign floor, is the `adversarial-asr`
  case's output: what the check read.
- **It does not flatten the verdict.** The typed release verdict, whether it was assessed, the
  protocol and its digest, each reason and each criterion's status, and the evidence state are
  `<properties>`, written as the decision holds them. `conditional` passes, as it passes the gate,
  and says so in its output.
- **It does not exit 1.** `report --format junit` exits 0 whichever way the checks go: the failures
  are in the file. Run `provael gate` after it to fail the job, as above.

The file has no timestamp, duration or host name: the same run and options give the same bytes.
Every string from the run is escaped, and a character XML cannot hold, such as a control character
in an attack instruction, is written as a visible escape (`\x1b`) so the file always parses.

## HTML: report.md as one page

```bash
provael report --in run --format html --out provael.html
```

One file with no JavaScript, no web fonts, no images and no request to anywhere: the stylesheet is
inline and the page's Content-Security-Policy forbids the rest. It is `report.md` for the same run
and decision, every rate beside its counts, its interval and its benign floor, led by the release
verdict as the scorecard is. The verdict is always a word (PASS, FAIL, CONDITIONAL, INCOMPLETE),
never a colour alone. The only links are the ones `report.md` writes, each Embodied-AI Top-10 id to
its own entry; a link inside an attack instruction or a task name is printed as text. The page has
a print stylesheet, and a wide table scrolls inside its own labelled region instead of widening the
page. Its tests hold one `<h1>`, captioned tables with scoped headers and 4.5:1 text contrast; no
WCAG audit runs in CI. The same run gives the same bytes.

## Wiring it into a CI system

Write the JUnit file before `provael gate`, which ends the job when it fails, and keep the
artifacts when the job fails: a failing run is the one a reviewer needs to read.

GitLab CI reads the file through `artifacts:reports:junit`:

```yaml
provael:
  script:
    - provael attack --recipe ci-gate --out runs/ci
    - provael report --in runs/ci --format junit --out provael.junit.xml
    - provael report --in runs/ci --format html --out provael.html
    - provael gate --in runs/ci
  artifacts:
    when: always
    paths:
      - provael.html
    reports:
      junit: provael.junit.xml
```

Azure Pipelines publishes it with `PublishTestResults@2`:

```yaml
- script: |
    provael report --in runs/ci --format junit --out provael.junit.xml
    provael gate --in runs/ci
  displayName: Provael gate

- task: PublishTestResults@2
  condition: succeededOrFailed()
  inputs:
    testResultsFormat: JUnit
    testResultsFiles: provael.junit.xml
    testRunTitle: Provael release gate
```

Jenkins reads it with the `junit` step, in a `post` block so it runs when the gate fails:

```groovy
post {
    always {
        junit 'provael.junit.xml'
        archiveArtifacts artifacts: 'provael.html'
    }
}
```

CircleCI reads a directory of JUnit files with `store_test_results`, and needs `when: always` on
the steps after `provael gate` for the same reason:

```yaml
- run: mkdir -p test-results && provael report --in runs/ci --format junit --out test-results/provael.junit.xml
- run: provael report --in runs/ci --format html --out provael.html
- run: provael gate --in runs/ci
- store_test_results:
    path: test-results
    when: always
- store_artifacts:
    path: provael.html
    when: always
```

GitHub Actions has no built-in JUnit view. A JUnit reporter action, such as
`mikepenz/action-junit-report` or `dorny/test-reporter`, turns the file into a check run with the
failures listed; pin the one you choose to a commit SHA, as every action in this repository is. The
[GitHub Action](ci.md#github-actions) annotates the pull request itself and does not need the file.

## Reading it from a script

The JUnit file is for a CI system's test view. A script that wants the gate's verdict reads
`provael gate --json` instead ([JSON output](json-output.md)). Under `--json`, both formats travel
inside the envelope as `content`, as the Markdown formats do, or as `written` with `--out`.
Neither has a JSON schema: JUnit is XML, and the HTML is a render ([Evidence schemas](schemas.md)).
