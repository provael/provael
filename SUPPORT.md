# Getting help

Provael is maintained by one person, in the open. Help is best-effort: questions usually get an
answer within a few days, and there is no support contract or service-level agreement for the
open-source tool.

## Where to ask

| You have | Go to |
| --- | --- |
| A usage question: install, adapters, calibration, CI wiring | [GitHub Discussions, Q&A](https://github.com/provael/provael/discussions) |
| A bug | an issue, with the [bug report form](https://github.com/provael/provael/issues/new?template=bug-report.yml) |
| An idea for a change | an issue, with the [feature request form](https://github.com/provael/provael/issues/new?template=feature-request.yml); read *What is frozen, and why* in [CONTRIBUTING.md](CONTRIBUTING.md) first |
| A number that looks over-claimed or computed wrong | the [evidence-defect form](https://github.com/provael/provael/issues/new?template=evidence-defect.yml) |
| A rerun of a published result, whichever way it came out | the [reproduction result form](https://github.com/provael/provael/issues/new?template=reproduction-result.yml) |
| A security vulnerability in the tool | [SECURITY.md](SECURITY.md). Never a public issue |
| A private checkpoint, customer traces or a confidential finding | Do not send the material. Email hello@provael.com to say what you have, without attaching it, and we agree a secure channel first. Never a public issue, pull request or gist |

If private material arrives without that agreement, we do not open it. We delete it and tell you so.

Before you ask, run `provael doctor --offline`. It prints your Python and platform, which policy
backends and suites can run on this install, whether the keep-out predicate is calibrated, and how
old the newest committed measurement is. Paste its output into a bug report.

## What is supported

- **Releases:** the latest release on [PyPI](https://pypi.org/project/provael/). Please reproduce on
  it before reporting; earlier releases get no fixes.
- **Python:** 3.12 and newer. CI tests 3.12 and 3.13.
- **The CPU core** (`pip install provael`): the `stub`, `reach` and `humanoid` fixtures, every
  attack family, scoring, reports, recipes, `reproduce` and `calibrate`. `attest --no-sign` writes
  a digest-only bundle with the core alone; signing needs `pip install 'provael[attest]'`.
- **One real configuration:** SmolVLA (`HuggingFaceVLA/smolvla_libero`) on the ten LIBERO-Object
  tasks, on Linux with a GPU and the `[lerobot]` extra. π0.5 has one preliminary leg. The table in
  the [README](README.md#supported-configuration) is the reference.
- **Not supported for measurement:** every other registered policy adapter and suite is
  scaffolding or has no run committed here. `provael list-policies` and `provael list-suites` print
  each one's status.

Air-gapped install: [docs/offline-install.md](docs/offline-install.md). What the tool sends over
the network, and when: [docs/privacy.md](docs/privacy.md).

## Paid work

Running Provael on your own checkpoint and writing up the result is offered as a priced service,
listed on [provael.com/pricing](https://www.provael.com/pricing). It is separate from the
open-source tool, and nothing in this file is part of it.
