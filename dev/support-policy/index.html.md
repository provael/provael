# Versioning, deprecation and support

!!! warning "Draft for the maintainer's review"
    A support commitment is the maintainer's to make. The maintainer must read and approve this
    page before it is published as policy. Until then it records what the project has already
    written and done, each with the file it comes from, and makes no promise of its own. New
    promises appear only under [Proposals (not yet policy)](https://docs.provael.com/latest/support-policy/#proposals-not-yet-policy), for the
    maintainer to accept or reject.

Provael is maintained by one natural person, with no legal entity behind it
([`SECURITY.md`](https://github.com/provael/provael/blob/main/SECURITY.md), "Regulatory
context"). Every commitment below depends on that one person's time.

## Versioning

[`CHANGELOG.md`](https://github.com/provael/provael/blob/main/CHANGELOG.md) states in its header
that it follows [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/) and that the
project adheres to [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html). Its
`[Unreleased]` section holds what is merged to `main` and not yet in a release; every other heading
is a release. From 0.2.0 on, each of those releases has a git tag; 0.1.0 has none.

Every release so far is a `0.y.z` version, from 0.1.0 (27 June 2026) to 0.50.0 (8 December 2026).
Semantic Versioning's clause 4 says a major version zero is for initial development: anything may
change at any time, and the public API should not be considered stable. No file in the repository
names a date or a condition for 1.0.

`pyproject.toml` declares `Development Status :: 4 - Beta`. Its comment gives the reasons: not
Alpha, because "Alpha" tells an evaluator not to depend on the package; not Production/Stable,
because the real-model path is measured on one policy and one suite. The same comment says the API
"has been stable across the release series". The record below shows caller-visible changes in
several minors, so read that sentence as the comment's own assessment, not as a commitment.

### Minor and patch in practice

The written rule is in the [roadmap](https://docs.provael.com/latest/roadmap/) ("The freeze (20 September 2026)") and in
[`CONTRIBUTING.md`](https://github.com/provael/provael/blob/main/CONTRIBUTING.md) ("What is
frozen, and why"): one minor release every two to four weeks, patch releases only for
correctness, and changelog entries batched into the minor.

Since that rule was written, every release has been a minor: 0.44.0 (20 September), 0.45.0
(28 September), 0.46.0 (21 October), 0.47.0 (7 November), 0.48.0 (12 November), 0.49.0
(7 December) and 0.50.0 (8 December 2026). Three of the six gaps between them, 8 days, 5 days and
1 day, were shorter than two weeks.

Before the rule, a patch number did not mean fixes only. The changelog entries for 0.41.1, 0.41.2
and 0.42.1, among others, carry `Added` sections, and 0.39.3 folded in a prepared 0.39.2 that was
never tagged.

Two minors state why they are minors. 0.43.0 is "a minor rather than a patch because the wheel's
behaviour changes" (a release verdict is made only under a named acceptance protocol). 0.44.0 was
"cut as one minor because three behaviours change for a caller" (`--recipe full-sweep` narrows on a
real policy, `certify` becomes `dossier`, and the compliance rows and the signed regulatory clock
frame the machinery route differently).

Every format version bump landed in a minor release. The changelog names these; the two marked
with an asterisk it does not name, and the git history places them (the first tag containing the
commit that set the version):

| format | version and release |
| --- | --- |
| `report.json` schema | 2 in 0.25.0, 3 in 0.35.0, 4 in 0.36.0, 5 in 0.38.0, 6 in 0.42.0, 7 in 0.45.0, 8 in 0.47.0, 9 in 0.48.0 |
| `leaderboard.json` schema | 3 in 0.27.0, 4 in 0.32.0\*, 5 in 0.34.0, 6 in 0.38.0, 7 in 0.48.0 |
| execution manifest | 2 in 0.26.0, 3 in 0.43.0\*, 4 in 0.48.0 |
| evidence manifest | format v2 in 0.43.0 |
| attestation | `provael-attestation/v2` in 0.45.0 |

The same holds for the caller-visible behaviour changes the changelog calls out: the release
verdict (0.43.0), `full-sweep` and the `dossier` rename (0.44.0), and in 0.48.0 the benign arm and
the control family added to any instruction-channel run unless `--no-controls`, and SARIF levels
taken from intervals instead of the point rate.

Two mechanisms keep the changelog complete. `release.yml` refuses to cut a tag that `CHANGELOG.md`
does not document (`scripts/check_changelog.py`). `changelog.yml` refuses a pull request that
touches `src/`, `results/` or `README.md` without a changelog line, unless a maintainer applies
the `no-changelog` label (`scripts/check_changelog_entry.py`).

## Deprecation as practised

### `certify` to `dossier`, end to end

This is the one CLI command the project has deprecated.

- Deprecated in 0.44.0 (20 September 2026). `provael dossier` was added, and the changelog says
  `certify` "is a hidden, deprecated alias until 0.46.0". The reason, in
  [`src/provael/cli/certify.py`](https://github.com/provael/provael/blob/main/src/provael/cli/certify.py):
  the old name implied a certification the tool does not issue.
- The window was stated in the same docstring: the alias stays "so a pinned CI job keeps working
  for two minor versions while it is renamed".
- What the old name did until its removal: `provael certify` was registered with `hidden=True`
  and `deprecated=True`, so it was left out of `--help`; it took the same options, wrote the same
  output, and printed a deprecation warning on stderr.
- The announced removal was missed. 0.46.0, 0.47.0 and 0.48.0 all shipped with the alias, and none
  of their changelog entries mentions it. 0.49.0 ships it too, and is the first release to say so:
  its warning says the alias "was due to go in 0.46.0 and did not. New schedule: removed in
  0.50.0", and its changelog says the same. A general rule for a missed removal is a proposal
  below, not policy.
- Removed in 0.50.0 (8 December 2026), as 0.49.0's warning said: `provael certify` now exits 2 as
  an unknown command, and the changelog says so. The internal `provael.certify` module, which
  builds the dossier, keeps its name.

### Python names

[Migration: report schema v2](https://docs.provael.com/latest/migration-v2/) lists the names renamed in 0.25.0. What the record
shows for the ones that are aliases or routes:

- `VerifyResult.ok` is kept as a deprecated alias of `overall_strict_ok`. Its meaning changed in
  the same release: it used to pass an unsigned bundle and now fails closed. Its docstring marks it
  deprecated; it raises no runtime warning, and no removal version has been named.
- `transfer_status` is kept as a derived view of `evidence_state`, described as deprecated in
  `provael.evidence`, with no removal version.
- `POST /insurer-report` on the experimental reference server was renamed `POST /assurance-report`
  with no alias kept. The server answers only the new route. The server is off by default.

Old `report.json` files still load: each schema bump so far has been additive with defaults
(the description inside each published schema says so), and a schema-1 report is recomputed on
read rather than reinterpreted (migration-v2.md). What each later version added, and what a
reader of an older report has to do, is in [Migration: report schema v3 to v9](https://docs.provael.com/latest/migration-v3-v9/).

So far the practice has been: keep the old name working, warn on the CLI, mark a Python alias in
its docstring, and rename an experimental route outright. The one announced removal date was
missed. No written minimum deprecation window exists beyond the `certify` docstring's "two minor
versions".

## Surfaces the project holds, and how

A test on each surface below makes a change deliberate and visible in review. None of them
prevents a change.

### Python API

`provael.__all__` is `__version__` plus `RunConfig`, `run`, `PolicyAdapter`, `POLICIES`,
`SuiteAdapter`, `to_scorecard_markdown`, `to_oscal_json` and `to_avid_json`
([`src/provael/__init__.py`](https://github.com/provael/provael/blob/main/src/provael/__init__.py)).
[Python API](https://docs.provael.com/latest/python-api/) documents them, and
[`tests/test_public_api.py`](https://github.com/provael/provael/blob/main/tests/test_public_api.py),
added in 0.39.4, fails if a name is documented but not exported or exported but not documented,
if a name does not resolve, or if `import provael` stops being lazy.

The [Python API reference](https://docs.provael.com/latest/api-reference/) renders the signature and docstring of each name in
`__all__` but `__version__` from the source at every docs build, and
[`tests/test_api_reference.py`](https://github.com/provael/provael/blob/main/tests/test_api_reference.py)
fails if one of those names has no entry there or an entry names something that no longer
resolves.

What neither holds: signatures and behaviour. A changed signature re-renders in the reference and
fails nothing, and removing a name from both pages and `__all__` passes. The Python API page also
shows `provael.verdict` imports (`AcceptanceProtocol`, `release_verdict`) that are not in
`__all__`; `tests/test_public_api.py` does not read them, and the API reference lists them, where
the only check is that each still resolves.

### CLI

`scripts/gen_cli_surface.py` records the command list in registration order and, per command, its
help text, parameter names, flags and whether each is required, in
`tests/fixtures/cli-surface.json`.
[`tests/test_cli_surface.py`](https://github.com/provael/provael/blob/main/tests/test_cli_surface.py),
added in 0.41.0, fails on any difference. A deliberate change is `make gen-cli-surface`, committed
with a message that says what changed about `provael --help`.

What it does not hold: default values and output formats. A changed default passes the snapshot
unless the help text changes with it.

The GitHub Action's inputs and the pre-commit hook's arguments have no snapshot.
`tests/test_version_consistency.py` holds the version pins adopters copy (the Action ref, the
pre-commit `rev:`, the Action's install range) to the current release.

### JSON schemas

`schemas/` publishes `report.v4` to `report.v9` and `leaderboard.v5` to `leaderboard.v7`, first
published in 0.37.0. They are generated from the pydantic models (`scripts/gen_schemas.py`), so
they describe the contract rather than a sample artifact. A `vN` schema accepts an artifact that
declares version N or lower and refuses a higher one. The same models generate the
[report.json field reference](https://docs.provael.com/latest/report-json/), which `tests/test_report_json_reference.py` holds to
them.

Pinning a schema means validating against one file: an artifact from a newer tool fails
validation instead of passing silently. Each schema's `$id` is a raw.githubusercontent.com URL on
`main`.

[`tests/test_published_schemas.py`](https://github.com/provael/provael/blob/main/tests/test_published_schemas.py)
validates every committed `report.json` and `leaderboard.json` against the current schemas, checks
that each superseded schema still accepts the committed artifacts at or below its version, and
checks that its filename, `$id` and version ceiling agree and sit below the current version.
Superseded schemas stay committed because deleting one would break a consumer that pinned it. The
test does not pin a superseded schema's bytes.

Signed artifacts follow the same pattern. A digest over a report goes through
`attest.report_projection`, which strips fields added after the report's declared schema version,
so an attestation issued under an earlier schema keeps verifying (changelog, 0.36.1 and 0.42.0). A
0.44.0 verifier cannot check a v2 attestation, and v1 attestations keep verifying; the 0.45.0
entry says to upgrade verifiers before issuers.

## How long a release gets fixes

`SECURITY.md`, "Supported versions": the latest release on PyPI is supported, and no earlier
release is. Fixes land in the latest release, and a reporter is asked to reproduce on it. The table
names no version on purpose, so it cannot go stale between releases.

The same file says the project aims to acknowledge a vulnerability report within 3 business days
and follows a 90-day coordinated-disclosure window.

The changelog's release dates rise with the version numbers from 0.1.0 to 0.50.0: no release has
fixed an older minor line after a newer minor shipped.

`pyproject.toml` sets `requires-python = ">=3.12"` with no upper bound, and its comment explains
why: a cap is baked into every published wheel. The trove classifiers name Python 3.12 and 3.13,
one per interpreter a CI lane runs. 3.14 is absent because the locked numpy publishes no cp314
wheel for the CI runner. No file says when a Python version will be dropped.

The [open-core promise](https://docs.provael.com/latest/open-core-promise/) (v1.0, 23 July 2026) says nothing about versions or
fix windows. Its commitment is that a capability free today stays free, and that the free list
only grows.

## Proposals (not yet policy)

Each item below is a proposal for the maintainer to accept or reject. None is in force until this
page is approved with it.

1. Proposal: a minimum deprecation window. A deprecated CLI command or option, or a name in
   `provael.__all__`, keeps working with a warning for at least two minor releases after the
   release that deprecates it, and the changelog entry that deprecates it names the removal
   release. This is the window the `certify` docstring already stated. Experimental surfaces that
   are off by default, such as the reference server, would be excluded, as the
   `/insurer-report` rename already treated them.
2. Proposal: a missed removal is called missed. When a release reaches an announced removal
   version and the name still exists, that release's changelog either removes it or names a new
   removal version and says the first one was missed. A test could fail when
   `provael.__version__` reaches a removal version written in a deprecation warning while the
   alias is still registered, the way `tests/test_roadmap_honesty.py` treats a passed target date.
   The first case is `certify`, announced for removal at 0.46.0 and still present in 0.49.0, which
   did what this proposal asks: it names 0.50.0 as the new removal release in the warning and the
   changelog, and says 0.46.0 was missed. 0.50.0 then removed it.
3. Proposal: Python deprecations warn at runtime. `VerifyResult.ok` and the `transfer_status`
   view raise a `DeprecationWarning` and carry a removal version, as the `certify` alias already
   warns.
4. Proposal: write down what a patch may not contain. A patch adds or removes no CLI command or
   option, changes no default, moves no report, leaderboard or manifest schema version, changes no
   name in `provael.__all__`, and changes no output a consumer parses. The cadence rule says
   "patches only for correctness" but does not list these.
5. Proposal: the CLI snapshot records defaults. `scripts/gen_cli_surface.py` records each
   option's default, so a changed default shows as a surface diff.
6. Proposal: a pinned schema cannot change. Either publish each schema's `$id` at a tag URL, or
   have `tests/test_published_schemas.py` hold each superseded schema to a recorded digest, so a
   consumer's pinned schema cannot change on `main`.
7. Proposal: choose a support window. Option A writes down the status quo: only the latest
   release gets fixes, security fixes included. Option B gives the previous minor security fixes
   for a stated number of days after a newer minor ships. Option B means keeping a maintenance
   branch, which this project has never done, for one maintainer.
8. Proposal: state the condition for 1.0. Name what a 1.0 release would hold stable within a
   major version (the surfaces on this page) and what would trigger it. `pyproject.toml` already
   ties Production/Stable to measurement beyond one policy and one suite; the maintainer could
   adopt that condition, choose API stability alone, or say no 1.0 is planned.
9. Proposal: drop a Python version in a minor, announced one minor ahead. Today a classifier is
   added when its CI lane lands, and nothing governs removal.
10. Proposal: reconcile the `pyproject.toml` comment. Either reword "the API has been stable
    across the release series" or define "the API" there as `provael.__all__`, since the CLI and
    the report formats changed in the minors listed above.
