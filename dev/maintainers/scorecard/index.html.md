# OpenSSF Scorecard: what is below 10, and why

`.github/workflows/scorecard.yml` runs OpenSSF Scorecard weekly (Monday 06:37 UTC), on every push
to `main` and on branch-protection changes, and publishes the result to the repository's Security
tab and to the public Scorecard API. **No result is committed to this repository**, so this page
cites the public API and dates the reading. For the current numbers, see the badge in the README or
the [Scorecard viewer](https://scorecard.dev/viewer/?uri=github.com/provael/provael).

**The reading this page explains.** `https://api.securityscorecards.dev/projects/github.com/provael/provael`,
read on 6 December 2026: a run dated 30 November 2026, Scorecard v5.7.0, against commit `18959c1`,
**7.1 / 10** overall over 18 checks. Every score and every "Scorecard read" line below is from that
run; the scoring rules are quoted from Scorecard's `docs/checks.md` and `checks/evaluation/` at the
commit that run names (`d7552fb`). A later run can differ, and the badge is the place to look.

**A later reading.** The same API, read on 11 December 2026: a run dated 11 December 2026 (02:25
UTC), Scorecard v5.7.0, against commit `29dde2f`, **7.6 / 10** over the same 18 checks. One check
moved: Fuzzing, from 0 to 10 ([below](https://docs.provael.com/latest/maintainers/scorecard/#fuzzing-0)). Every other check scored as on 30 November,
and with Fuzzing at 0 Scorecard's weighted average of those scores is 7.1, so Fuzzing is the whole
of the rise. Vulnerabilities read 0 again, now from 17 advisories; [its section](https://docs.provael.com/latest/maintainers/scorecard/#vulnerabilities-0)
gives that reading and the change made after it.

Ten checks scored 10 on that run: Binary-Artifacts, CI-Tests, Dangerous-Workflow,
Dependency-Update-Tool, License, Maintained, Packaging, SAST, Security-Policy and Token-Permissions.
`checks.md` also documents SBOM and Webhooks, which that run did not report. The other eight are
below.

| Check | Score | Moves with the supply-chain change of December 2026? |
| --- | --- | --- |
| Signed-Releases | 8 | Yes, gradually, from 0.49.0 |
| Pinned-Dependencies | 8 | No |
| CII-Best-Practices | 5 | No |
| Branch-Protection | 4 | No |
| Contributors | 3 | No |
| Code-Review | 0 | No |
| Fuzzing | 0 | No; fuzz targets were added separately, below (10 on 11 December) |
| Vulnerabilities | 0 | No; a change after the 11 December reading, below, should |

## Signed-Releases: 8

**Scorecard read:** "5 out of the last 5 releases have a total of 5 signed artifacts": a
`.sigstore.json` bundle on each of 0.44.0 to 0.48.0, and "release artifact vX does not have
provenance" on each of the five.

**How it scores:** per release, 8 for a signature file (`.sig`, `.sigstore.json` and others) and 10
for a `*.intoto.jsonl` SLSA provenance asset, or for a GitHub immutable release; the five releases are
averaged and the average rounded down.

**What changes it:** `release.yml` copies the build-provenance attestation it already makes into
the release as `provael-X.Y.Z.intoto.jsonl` ([Verify a release](https://docs.provael.com/latest/verify-release/)), from
0.49.0; 0.48.0 and every release before it have none. With the arithmetic
above, one such release among the last five gives (10 + 4 × 8) / 5 = 8.4, so 8; two give 8.8, so 8;
three give 9.2, so 9; four give 9.6, so 9; five give 10. The score stays 8 for 0.49.0 and the
release after it, and reaches 10 only once five consecutive releases carry the file, if nothing
else about them changes.

GitHub's immutable releases would also count as 10 per release. The setting has been on since
9 December 2026 (`gh api repos/provael/provael/immutable-releases`: `enabled: true`), so a release
cannot be amended after publication; releases from 0.50.1 on count 10 whether or not they carry the
provenance file.

## Pinned-Dependencies: 8

**Scorecard read:** 42 of 42 GitHub-owned and 24 of 24 third-party actions pinned, 2 of 2 container
images pinned, and 0 of 6 `pip install` commands pinned by hash: two each in `gpu-arm.yml` and
`gpu-scheduled.yml` (`modal==1.5.5`, and `-e .`, this checkout) and two in `readme-quickstart.yml`
(`provael` and `provael[attest]`).

**Why it stays:** `tests/test_workflow_pins.py` requires a version on everything a workflow fetches;
Scorecard requires a hash. Hash-pinning the `modal` install would need a requirements file installed
with `--require-hashes`, which no change has made. The two `readme-quickstart.yml` installs are
unpinned on purpose: that workflow runs the README's own quickstart, which tells a reader to install
the latest release, so a pin would test a sentence the README does not say. The December change
adds only actions to `docker-publish.yml`, each pinned to a commit with its release in a comment,
and no `pip install`.

## CII-Best-Practices: 5

**Scorecard read:** "badge detected: Passing".

**How it scores:** 5 for the passing badge, 7 for silver, 10 for gold. `checks.md` says gold
"requires multiple developers in the project". Silver is a further self-assessment at
bestpractices.dev. Not touched by this change.

## Branch-Protection: 4

**Scorecard read:** pull requests, status checks and up-to-date branches required, force pushes
and deletion blocked; warnings for no required approvers, no CODEOWNERS review, no stale-review
dismissal, no last-push approval, and "branch protection settings apply to administrators" off.

**Why it stays:** the four review rules need a second reviewer, and this is a one-maintainer project
whose `main` ruleset requires a pull request with zero approvals, because one maintainer cannot
approve his own ([GitHub security settings](https://docs.provael.com/latest/maintainers/github-security-settings/)). The administrators row is
how Scorecard reads a ruleset with any bypass actor (`checks.md` computes it as false whenever a
rule defines a bypass actor, admin or not), and the repository's bot App is the ruleset's one bypass
actor: it is how the six bot workflows push generated files to a protected `main`. No human role can
bypass the ruleset.

## Contributors: 3

**Scorecard read:** contributions from one organization, taken from the Company field of recent
commit authors' GitHub profiles. Full marks need at least three organizations, each with at least
five of the last 30 commits. A solo project scores what it is; nothing here changes it.

## Code-Review: 0

**Scorecard read:** "Found 0/22 approved changesets". Human changes land by pull request (the bot
App's generated-file commits push directly), and none is approved by a second person, because there
is no second person. It stays at 0 until a second
qualified maintainer exists, which is also when the review rows above can be switched on.

## Fuzzing: 0

**Scorecard read:** "no fuzzer integrations found". That run predates the fuzz targets below. The
11 December run reads 10, "project is fuzzed", from the Atheris integration in
`fuzz/fuzz_parsers.py` and `tests/test_fuzz_targets.py`.

Scorecard v5.7.0 does count Python fuzzing. Beside OSS-Fuzz, ClusterFuzzLite, Go fuzz functions and
the property-based testing libraries of several languages, its Fuzzing check looks for
`import atheris` in a `.py` file when Python is one of the repository's prominent languages
(`checks/raw/fuzzing.go`). This page said before that Python was not on its list, which was wrong.

**The targets.** `fuzz/targets.py` holds six, for parsers that read a file a user hands Provael:
`report.json`, a calibration, an acceptance protocol, a recipe, an attestation bundle and a
trust store. Each swallows only the error type its parser documents, so any other exception is a
crash. CI's `fuzz` job runs each under Atheris for five seconds (`fuzz/fuzz_parsers.py`) on Linux
x86_64, the only platform Atheris publishes wheels for, which is also why the `dev` group installs it
there alone. `tests/test_fuzz_targets.py` replays the same targets on fixed inputs in the main test
job on every platform, so a crash the fuzzer finds becomes a regression test. Writing the targets
found one class of crash: a protocol or recipe file that was not valid YAML, or nested past the
recursion limit, escaped the CLI as a traceback instead of an `Error:` line. Both loaders now raise
`ValueError` for it. Five seconds a target is a smoke test, not a fuzzing campaign; a longer run is
`uv run python fuzz/fuzz_parsers.py <target> -max_total_time=600` on a Linux x86_64 machine.

**Beside it, a reproducible wheel.** Scorecard has no check for this. CI's `reproducible-wheel` job,
and `make check-reproducible-wheel` locally, builds the wheel twice from the commit with
`SOURCE_DATE_EPOCH` set to the commit time, the second build in another time zone, and fails unless
the two sha256 digests match (`scripts/check_reproducible_wheel.py`). That shows the build is a
function of the source on one runner with one hatchling. A rebuild elsewhere, with another
build-backend version, is a separate question it does not answer.

## Vulnerabilities: 0

**Scorecard read (30 November):** 26 OSV advisories found in the repository's dependency manifests.
The score is 10 minus the count, floored at 0, so anything above nine reads 0
(`checks/evaluation/vulnerabilities.go`; the probe counts an advisory and its aliases once).

- **13 are the advisories on the reviewed allow-list** (`.github/pip-audit-extras-allowlist.toml`):
  11 under the id the list uses, plus PYSEC-2025-194 reported as GHSA-rrmf-rvhw-rf47 and
  PYSEC-2026-2290 reported as GHSA-fgcw-684q-jj6r (OSV records them as aliases). They are in
  dependencies of the optional extras, most held back by the `lerobot==0.5.1` pin, and each carries
  a reason, a reachability finding and a review date. The December change publishes that analysis
  as OpenVEX ([Verify a release](https://docs.provael.com/latest/verify-release/#openvex-provaels-own-dependency-advisories)).
  The lerobot 0.7.0 re-pin, after this read, cut the list to five entries, and the lock change
  below cut it to three; the 13 is Scorecard's count at the read.
- **13 are gradio advisories.** gradio appears in this repository only in the two Hugging Face Space
  requirement files, `leaderboard/requirements.txt` (`gradio>=5.50.0`) and
  `examples/hf-space/requirements.txt` (`gradio>=5`), which state a lower bound rather than a
  version. The leaderboard Space runs the gradio its `sdk_version` names, as that requirements file
  notes.

**Scorecard read (11 December):** "17 existing vulnerabilities detected", on commit `29dde2f`.
Scorecard's output names the advisories but not the files. osv-scanner 2.7.1, the version Scorecard
v5.7.0 pins, run over the same commit with Scorecard's plugin settings, finds the same 17 ids and
places them:

- **13 are gradio advisories.** osv-scanner reads a lower bound as the version installed:
  `gradio>=5` as gradio 5, which carries all 13, and `gradio>=5.50.0` as 5.50.0, which carries 7
  of them.
- **4 are on the reviewed allow-list**, all in `uv.lock`: fsspec PYSEC-2026-4217, setuptools
  GHSA-xmj3-9gf7-h52w, torch PYSEC-2026-139, and torch PYSEC-2025-194, reported as
  GHSA-rrmf-rvhw-rf47. The list's fifth entry, lerobot GHSA-f7vj-73pm-m822, is not among them: OSV
  does not map it to lerobot (`in_feed = false` on the list), so no scanner reports it.

**What the change after that reading does.** Each step removes a set of the 17:

- **The 13 gradio advisories.** Both requirement files now say `gradio>=6.23.1`, the version the
  leaderboard Space runs (its `sdk_version`), for which OSV lists no advisory.
  `tests/test_space_card.py` holds both floors to `sdk_version`, so a bump of the Space's gradio
  has to move them too.
- **fsspec and setuptools, 2.** `uv.lock` moves fsspec to 2026.6.0 and setuptools to 84.1.0, the
  fixed versions, and nothing else: both fit the bounds the lock already has (datasets 5.2.0 caps
  fsspec at 2026.9.0, lerobot 0.7.0 caps setuptools below 85). Their allow-list entries and
  OpenVEX statements are gone, because the audit no longer reports them.
- **torch, 2.** `osv-scanner.toml`, at the repository root beside `uv.lock`, ignores the three
  advisories still on the allow-list. torch stays at 2.10.0 on purpose: a different torch is a
  different measured stack, so it moves only with a GPU run on it. lerobot's entry is in the file
  as well and subtracts nothing, since Scorecard never counted it (osv-scanner reports it as an
  unused ignore). It is there so that both files list the same ids:
  `tests/test_osv_scanner_config.py` fails if their ids or dates differ, and its message says to
  update both.

**What it should read.** 17 − 13 − 2 − 2 = 0, so once Scorecard runs on a commit with this
change, Vulnerabilities should read 10. With every other check as on 11 December, Scorecard's
weighted average should then read 8.3 (its formula, `GetAggregateScore` in
`pkg/scorecard/scorecard_result.go`, gives 7.62 for the 11 December scores, published as 7.6, and
8.33 with Vulnerabilities at 10). The same local osv-scanner run on the change finds 2
advisories without `osv-scanner.toml`, the two torch ids, and 0 with it. These are predictions
from Scorecard's documented rules and a local run, not a Scorecard reading; this page records the
reading once one exists.

**What an ignore is, and is not.** Scorecard's documented way to discount an advisory is an
`osv-scanner.toml` beside the manifest (`checks.md`, Vulnerabilities); the OpenVEX document is
for downstream scanners and does not move this check. Every ignore in the file is a reviewed
allow-list entry: a reason that says what was found in the code, a reachability finding of "no",
the version that reason was written against, and a review date at most 60 days out. Each ignore
names that package and version, summarises the reason and points at the allow-list for the rest.
An ignore is not a fix: torch 2.10.0 still carries both advisories, and installing `[lerobot]`
still installs them. Each ignore expires on its entry's review date, 26 February 2027 for all five
today. osv-scanner reads a bare date as the start of that day, so the ignore lapses a day before
CI's allow-list check fails, and an overdue review puts the advisory back in Scorecard's count
rather than hiding it. An advisory nobody has reviewed is not in the file and counts from the
first run that sees it, and so does an allow-list entry reviewed as reachable "with consent" or
"not assessed": the test refuses an ignore for either.

## What the December change does not touch

None of the checks in `checks.md` at that commit reads a container image's signature, so the GHCR
image signing and attestations added to `docker-publish.yml` do not move the score; they exist for
the people who pull the image.
