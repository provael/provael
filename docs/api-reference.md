---
description: "Generated reference for Provael's public Python API: signatures and docstrings of every public name provael exports except __version__, rendered from the source at build time."
---

# Python API reference

The [Python API](python-api.md) page shows how to use the library. This page is the reference for
the same names: their signatures and docstrings, rendered by
[mkdocstrings](https://mkdocstrings.github.io/) from `src/provael/` each time the site builds, so it
describes the code the site was built from and cannot fall behind it. It covers every name in
`provael.__all__` except `__version__`, which is the release string (`provael version` prints
it), and `tests/test_api_reference.py` fails if any other name in `provael.__all__` has no entry
here.

Every name in the first section can also be imported from the package root
(`from provael import run`); the heading shows the module that defines it. The fields of the
report `run` returns are listed one by one in the [report.json field reference](report-json.md).

## Exported from `provael`

::: provael.config.RunConfig

::: provael.runner.run

::: provael.policies.base.PolicyAdapter

::: provael.policies.registry.POLICIES

::: provael.suites.base.SuiteAdapter

::: provael.scorecard.to_scorecard_markdown

::: provael.oscal.to_oscal_json

::: provael.avid.to_avid_json

## Used alongside them

[Python API](python-api.md) also uses these: the report `run` returns, and the acceptance protocol
and verdict a release decision is made with. Only the report's methods are listed here; its fields
are in the [report.json field reference](report-json.md).

::: provael.types.RunReport
    options:
      members: [adversarial_headline, benign_headline, headline]

::: provael.verdict.AcceptanceProtocol

::: provael.verdict.release_verdict

::: provael.verdict.ReleaseDecision
