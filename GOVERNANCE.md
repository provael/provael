# Governance

How decisions about Provael are made today, where they are written down, and what would change
them. Dated 6 December 2026.

## Who decides

One person. Provael is maintained by Sattyam Jain, a natural person, and there is no legal entity,
foundation or company behind it ([SECURITY.md](SECURITY.md) states the regulatory side of that).
He decides what merges, what is released and when, what the project claims, and how security
reports are handled. He is the only person with push access to the `provael` organisation and the
default owner of every path in [.github/CODEOWNERS](.github/CODEOWNERS).

Nobody else holds a role, and this file does not create one. A contributor's pull request is
reviewed and merged, or closed with a reason, by the maintainer.

## The checks on one person

A single maintainer can approve nothing of his own, so the checks are mechanical:

- `main` accepts changes only through a pull request whose required checks pass: lint, type-check
  and tests on Python 3.12 and 3.13, the package build, the dependency audit, the
  issue-form labels, the DCO sign-off, the changelog gate and the strict docs build. The ruleset
  applies to the maintainer too; its only bypass is the bot that refreshes generated files
  ([docs/maintainers/github-security-settings.md](docs/maintainers/github-security-settings.md)
  records each setting and who verified it).
- Published numbers come from committed artifacts under `results/`. Tests derive the restated
  counts from the registries and hold the paper draft's fractions to the committed results
  READMEs. A correction to a published number goes to [docs/errata.md](docs/errata.md), not into a
  quiet edit.
- Every change that alters published behaviour carries a changelog line that says why.
- `.github/CODEOWNERS` already names the evidence and signing paths that should not move on one
  person's say-so. With one owner it adds no review; the day a second qualified maintainer joins,
  it does.

## Where decisions are written down

| Decision | Where |
| --- | --- |
| What changed and why | [CHANGELOG.md](CHANGELOG.md), one "Why:" per entry |
| A published number that was wrong | [docs/errata.md](docs/errata.md) |
| What is planned, and what was missed | [docs/roadmap.md](docs/roadmap.md) |
| What contributions are accepted right now | [CONTRIBUTING.md](CONTRIBUTING.md), *What is frozen, and why* |
| What stays free | [docs/open-core-promise.md](docs/open-core-promise.md) |
| How a vulnerability is handled | [SECURITY.md](SECURITY.md) |
| The Embodied AI Security Top 10 | [docs/top10-rfc.md](docs/top10-rfc.md) |
| Use of the name | [TRADEMARKS.md](TRADEMARKS.md) |

## The freeze

Since 20 September 2026, [CONTRIBUTING.md](CONTRIBUTING.md) has frozen new attack families,
crosswalks, output formats, recipes and suites until the three proofs on the roadmap and a paid
engagement exist. A pull request that adds one is closed with a pointer to that section, unless a
named prospect asked for it. Reproductions, corrections, measurements of what is already
registered, and reliability work are open. The freeze changes only by an edit to that section of
CONTRIBUTING.md, in a pull request, like any other decision.

## The Top 10 is governed separately

The Embodied AI Security Top 10 is a separate CC-BY-SA 4.0 document. Its changes need the
maintainer and at least one reviewing contributor from a different organisation, under the RFC
process in [docs/top10-rfc.md](docs/top10-rfc.md), and its stated goal is community ownership.

## Code of conduct

[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) (Contributor Covenant 2.1) applies in every project
space, and the maintainer enforces it.

## What would change this file

- **A second maintainer.** CODEOWNERS gains a second owner for the evidence and signing paths, the
  ruleset turns on *Require review from code owners*, and this file names both people and what
  each may decide.
- **A legal entity.** If one is incorporated, this file and SECURITY.md change in the same pull
  request, after counsel is asked.

Neither has happened, and this file does not say either will.

## Proposed (maintainer to decide)

Nothing below is in force. Each item would be a new commitment; the maintainer accepts, changes or
deletes it.

- **How someone becomes a maintainer:** an invitation from the current maintainer after a record of
  merged, reviewed work in the repository, with the specific threshold written here when the first
  invitation is made.
- **Continuity:** a named person who can be given organisation access if the maintainer becomes
  unavailable, and the minimum they would do with it: keep the security contact answered, and
  archive the repository with a dated note rather than let it decay silently.
- **Disagreements:** a contributor who disagrees with a decision can ask for it to be reopened on a
  public issue, and the maintainer answers there in writing, so the reasoning stays on record.
