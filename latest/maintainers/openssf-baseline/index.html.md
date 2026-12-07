# OpenSSF Baseline, Level 1: self-assessment

**Draft for the maintainer.** Nobody outside this project has checked it, and it is not a
certification or an attestation of anything. It is a working list: which Level 1 requirements
this repository meets today, which it meets only in part, and where the evidence is.

**Source.** Open Source Project Security Baseline (OSPS Baseline), version v2026.08.28, published
by the OpenSSF at <https://baseline.openssf.org/versions/2026-08-28.html>, read on
6 December 2026. That version lists 24 requirements whose applicability includes Maturity Level 1;
`OSPS-BR-01.02` is marked retired and is not among them. The requirement column below paraphrases
each one; read the source for the exact text.

**How the evidence was gathered.** On 6 December 2026, from a checkout of `main`, with read-only
`gh api` calls made as the organisation's owner for the settings that live in GitHub rather than
in the repository. A row that depends on such a setting names the call, so it can be re-run.

**Result: 21 met, 3 partly met, 0 not met.**

| ID | Requirement (paraphrased) | Status | Evidence |
| --- | --- | --- | --- |
| OSPS-AC-01.01 | Multi-factor authentication for anyone who can read or change sensitive resources | **partly** | The organisation's only member has 2FA on (`gh api user`: `two_factor_authentication: true`). The organisation does not *require* it (`gh api orgs/provael`: `two_factor_requirement_enabled: false`), so a future member could join without it |
| OSPS-AC-02.01 | New collaborators get the lowest privileges, or permissions assigned by hand | met | `gh api orgs/provael`: `default_repository_permission: read`; collaborators are added by hand, and today there is one |
| OSPS-AC-03.01 | Direct commits to the primary branch are blocked | met | Ruleset `main`, `pull_request` rule; its only bypass is the bot App ([GitHub security settings](https://docs.provael.com/latest/maintainers/github-security-settings/), *Branch protection*) |
| OSPS-AC-03.02 | Deleting the primary branch needs explicit confirmation | met | Ruleset `main`, `deletion` rule: deletion is blocked outright (same runbook) |
| OSPS-BR-01.01 | CI sanitises and validates untrusted metadata before using it | met | `ci.yml`'s `zizmor` job fails on template injection at any severity; `tests/test_workflow_zizmor.py` keeps the event fields an outsider writes out of every `run:` block, and `${{ }}` values reach scripts through `env:` (CHANGELOG, *Unreleased*, *Security*) |
| OSPS-BR-01.03 | CI runs on untrusted code get no privileged credentials | met | No workflow triggers on `pull_request_target`, `workflow_run` or `issue_comment`; pull requests run on `pull_request`, where GitHub withholds secrets from forks. Every checkout in a job that can run on a pull request (`ci.yml`, `changelog.yml`, the `build` job of `docs.yml`, the `validate` job of `leaderboard-submission.yml`) sets `persist-credentials: false`. Seven checkouts keep credentials (`coverage-badge.yml`, `freshness.yml`, `gpu-arm.yml`, `gpu-scheduled.yml`, `leaderboard-rebuild.yml`, `leaderboard-restamp.yml`, and `docs.yml`'s `deploy`), and none of those runs on a pull request: they run on push to `main` or a tag, on a schedule, or by hand. `tests/test_workflow_zizmor.py` |
| OSPS-BR-03.01 | Official project URLs are served only over encrypted channels | met | docs.provael.com: `gh api repos/provael/provael/pages`: `https_enforced: true`, and plain HTTP answers 301. www.provael.com, PyPI, GitHub and ghcr.io serve HTTPS |
| OSPS-BR-03.02 | Distribution channels use cryptographic authentication against tampering in transit | met | PyPI over TLS through OIDC trusted publishing, with PEP 740 attestations; GitHub Release assets with Sigstore bundles and SLSA build provenance ([SECURITY.md, *Verifying a release*](https://github.com/provael/provael/blob/main/SECURITY.md#verifying-a-release)). The container image is served by ghcr.io over TLS and carries no signature |
| OSPS-BR-07.01 | Secrets are not stored in version control by accident | met | `gh api repos/provael/provael`: secret scanning and push protection `enabled`; `.gitignore` excludes `*.pem` and `*.key`; the execution manifest redacts secret-looking variables (`provael.execution.ENV_ALLOWLIST`) |
| OSPS-DO-01.01 | User guides cover the basic functionality | met | [Quickstart](https://docs.provael.com/latest/quickstart/), the README, and the rest of docs.provael.com |
| OSPS-DO-02.01 | A guide explains how to report defects | met | CONTRIBUTING.md, *Reporting bugs / requesting features*; the issue forms in `.github/ISSUE_TEMPLATE/`; SUPPORT.md |
| OSPS-GV-02.01 | Public channels exist for proposed changes and usage problems | met | GitHub Issues and Discussions (`has_discussions: true`); [Community](https://docs.provael.com/latest/community/) |
| OSPS-GV-03.01 | The contribution process is documented | met | CONTRIBUTING.md (the gate, the DCO sign-off, the freeze) |
| OSPS-LE-02.01 | The source code licence is OSI- or FSF-approved | met | Apache-2.0, `LICENSE` |
| OSPS-LE-02.02 | The licence of released assets is OSI- or FSF-approved | met | `pyproject.toml` declares `license = "Apache-2.0"`; the wheel, the sdist and the container image are built from this source |
| OSPS-LE-03.01 | The licence sits in a standard licence file | met | `LICENSE` and `NOTICE` at the repository root |
| OSPS-LE-03.02 | The licence ships with released assets | met | `license-files = ["LICENSE", "NOTICE"]`; a wheel built from `main` on 6 December 2026 carries both under `provael-*.dist-info/licenses/` |
| OSPS-QA-01.01 | The source repository is publicly readable at a static URL | met | <https://github.com/provael/provael>, public |
| OSPS-QA-01.02 | Version control records every change, its author and its time, publicly | met | Git history on GitHub; linear history enforced by the ruleset; a DCO `Signed-off-by:` on each pull-request commit |
| OSPS-QA-02.01 | A dependency list covers the direct dependencies | met | `pyproject.toml` (dependencies, extras, groups) and `uv.lock`; each release also ships a CycloneDX SBOM |
| OSPS-QA-04.01 | A project with several repositories documents which ones make it up | met, by scope | The open-source project is this one repository. The organisation's public `.github` repository holds its profile page and no code. Its two private repositories, `provael/website` (the provael.com site) and `provael/provael-api` (the operated backend), are outside the open-source project and ship nothing in its releases |
| OSPS-QA-05.01 | No generated executable artifacts in version control | met | `git ls-files` holds no `.so`, `.dll`, `.dylib`, `.exe`, `.whl`, `.pyc`, `.jar` or `.bin` file |
| OSPS-QA-05.02 | No unreviewable binary artifacts in version control | **partly** | None is executable, but some are binary: five PDFs under `paper/`, built from the LaTeX committed beside them, and four MP4 recordings under `results/` (`rfm_submission_2026-11/`, `smolvla_libero_object_clip_2026-09-14/`), plus the site's images |
| OSPS-VM-02.01 | The documentation lists security contacts | **partly** | SECURITY.md names hello@provael.com and a GitHub private advisory as the preferred route, but private vulnerability reporting is off (`gh api repos/provael/provael/private-vulnerability-reporting`: `enabled: false`), so an outside reporter cannot open that route today. SECURITY.md says so in a dated line and sends outside reporters to the e-mail contact, which works |

## What would close the three partial rows

Each is the maintainer's decision; none is made by this page.

- **OSPS-AC-01.01:** turn on *Require two-factor authentication* in the organisation's settings.
  With one member who already uses 2FA, nobody loses access.
- **OSPS-VM-02.01:** turn on private vulnerability reporting for this repository, so the route
  SECURITY.md calls preferred exists for outside researchers. The runbook carries this as an
  unticked row ([GitHub security settings](https://docs.provael.com/latest/maintainers/github-security-settings/), *Scanning & alerts*).
- **OSPS-QA-05.02:** decide whether the built PDFs and the recordings stay in git. The PDFs can be
  rebuilt from their sources and attached to a release instead. `results/rfm_submission_2026-11/`
  already records a `SHA256SUMS` and the `compose.json` its videos were made from. The clip
  directory's README said `pair.mp4` was "kept on the workstation" while git tracks it; it now
  says the file is committed there, so the clip is one of the recordings this decision covers.

Level 2 and Level 3 add requirements this page does not assess.
