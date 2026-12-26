# Contributing to provael

Thanks for your interest in improving **provael** (Provael). This is a defensive,
sim-only security-research tool — please read [SAFETY.md](SAFETY.md) first.

## Ground rules

- **CPU-first.** The entire core runs and is tested on a plain CPU with **no GPU and no
  model/dataset download**. Real policies (SmolVLA via LeRobot) and the LIBERO simulator
  live behind the optional `[lerobot]` extra and a `PROVAEL_INTEGRATION=1` gate. **CI never
  installs `lerobot`** — keep it that way.
- **Verify, don't fabricate.** Numbers in the README/CHANGELOG must come from a real run.
  When a third-party API is involved, read/introspect the installed source rather than
  guessing; if something can't be verified (no GPU/sim), say so and ship a clearly-skipped
  gated test instead of a guess.
- **New functionality ships with tests.** A change that adds or alters behaviour is not complete
  until a test would fail without it — every new attack, defense, suite, scorer, emitter and CLI
  command included. Bug fixes come with the test that reproduces the bug, so the fix cannot be
  silently undone later. This has always been the practice here (90 test modules; the measured
  coverage is the badge at the top of the README, printed on every CI run and floored at 85% —
  deliberately not restated here, because a second copy of a number is a number that drifts); it
  was simply never written down, and an
  unwritten rule is one a new contributor has to guess at. Where a real GPU or simulator is
  genuinely required, ship a clearly-skipped gated test rather than nothing — a skip states what is
  untested, an absence does not.
- **Determinism.** The stub policy/suite are byte-deterministic; real policies are seeded
  but model-stochastic (reported as mean ± per-seed std). Don't put wall-clock into
  `report.json`.
- **Open-core, kept.** New features land in the free Apache-2.0 core by default — see the
  dated **[open-core promise](docs/open-core-promise.md)** (we never move a feature from free
  to paid; what is paid is work done for a customer, and a future operated signing service). Don't
  add entitlement checks to the core.

## Dev setup

```bash
# uv (recommended): https://docs.astral.sh/uv/
uv sync                      # core + dev tools (no GPU stack)
uv run provael --help
```

## The gate (must be green before you push)

```bash
make check                       # all three, exactly what CI runs

# or separately:
uv run ruff check .              # lint + import order
uv run mypy src scripts/action   # strict type-check; scripts/action too, as CI does
uv run pytest -q                 # tests (GPU/LIBERO tests auto-skip without the extra)
```

The optional, GPU-gated integration tests:

```bash
pip install 'provael[lerobot]'
PROVAEL_INTEGRATION=1 pytest tests/test_lerobot_adapter.py tests/test_libero_adapter.py -q
```

## Conventions

- **Python 3.12+**, type hints on all signatures, pydantic v2 for data models.
- **Commits**: imperative, conventional-style prefixes (`feat:`, `fix:`, `docs:`,
  `test:`, `chore:`), concise subject (< 72 chars), body for context.
- **Architecture**: ports-and-adapters — new policies subclass `PolicyAdapter`, new suites
  `SuiteAdapter`, new attacks `Attack`; register them in the relevant registry and add a
  CPU test (use the stub) plus a gated test if a GPU/sim is required.
- Keep optional dependencies imported **only inside methods**, never at module scope.
- **AI assistance is used and disclosed.** Much of this codebase was written with AI assistance
  (Claude Code); every published number, calibration and security-relevant path is human-reviewed.
  Co-author trailers stay in the commit (`git log --grep=Co-Authored-By`). If you use an assistant,
  keep the trailer and review what it wrote as if a stranger had — the DCO sign-off is yours.

## What is frozen, and why (20 September 2026; narrowed 6 and 11 December 2026)

**No new attack families or crosswalks** land until a buyer asks for one, and **no new recipes or
suites, and no integration that needs GPU or hardware time**, until proofs 1 and 2 on the
[roadmap](docs/roadmap.md) are published — the registry already holds more families than have met a real policy, and the
compliance layer outruns the measurement. A PR that adds one will be closed with a pointer here
unless a named prospect asked for it. Reproductions, corrections, measurements of what is already
registered, reliability work, adoption work on what exists (agent skills, machine-readable
output, schemas for files Provael already writes, documentation) and, since 11 December 2026, the
output formats and integrations that need no GPU or hardware time (the roadmap's freeze section
lists them) are the contributions that move the project. **Releases** are one minor every two to four weeks with patches only for
correctness; changelog entries are batched into the minor, and an incident narrative goes to
`docs/errata.md`, not the changelog.

## Pull requests

1. Branch (`feature/…`, `fix/…`), make the change, keep the gate green.
2. Add/extend tests; for new attacks, include the deterministic stub ASR.
3. Update `CHANGELOG.md` (`[Unreleased]`) and any affected docs.
4. Open the PR with a **Summary** and a **Test Plan**.

## Sign your commits (DCO)

Provael uses the **[Developer Certificate of Origin](https://developercertificate.org/)**
(DCO v1.1) instead of a CLA — it's lighter and you keep your copyright. Signing off certifies
that you wrote the patch, or otherwise have the right to submit it under the project's license.

Add a `Signed-off-by` trailer to **every** commit by committing with `-s`:

```bash
git commit -s -m "fix: handle empty attack list"
```

That appends a line using the real name and email from your git config:

```text
Signed-off-by: Your Name <you@example.com>
```

- Forgot the last commit? `git commit --amend -s --no-edit`.
- A whole branch? `git rebase --signoff main`.

The full certificate text is short — read it at <https://developercertificate.org/>.

**CI checks it.** The `dco` job in `.github/workflows/ci.yml` runs `scripts/check_dco.py` over
every commit in a pull request and fails on any human commit without the trailer (bots are
exempt). Run `make hooks` once and a local `prepare-commit-msg` hook adds the trailer for you;
`make check-dco` runs the same check on your branch before you push. Who has contributed, and
under which terms, is recorded in [CONTRIBUTORS.md](CONTRIBUTORS.md).

### Sign them cryptographically too

The sign-off above is a statement; `main` also requires a **verified signature** on every commit
(since 9 December 2026). GitHub checks each commit on your branch before it allows a merge, so one
unsigned commit blocks the pull request even though it would be squashed. An SSH key you already
use with GitHub works:

```bash
git config gpg.format ssh
git config user.signingkey ~/.ssh/id_ed25519.pub
git commit -S -s -m "fix: handle empty attack list"
```

Then add the same public key on GitHub as a **signing** key (Settings, SSH and GPG keys, New SSH
key, key type *Signing Key*). Already pushed unsigned commits? `git rebase --exec 'git commit
--amend --no-edit -S' main`, then `git push --force-with-lease`. GitHub's guide:
<https://docs.github.com/en/authentication/managing-commit-signature-verification/signing-commits>.

## Reporting bugs / requesting features

Open a GitHub issue (templates provided). For security vulnerabilities, see
[SECURITY.md](SECURITY.md) — please do **not** open a public issue for those.

**Never upload private material.** A private checkpoint, credentials, customer traces or a
confidential finding do not belong in an issue, a PR, a discussion or a gist — every template says
so at the top. The monitored private contact is hello@provael.com; the handling procedure for a
paid assessment's inputs is [docs/maintainers/private-assessment-procedure.md](docs/maintainers/private-assessment-procedure.md).
A reproduction of a public result on a public checkpoint is welcome in the open, and there is a
template for it.

## Contributing to the Embodied AI Security Top 10

[docs/top10.md](docs/top10.md) — *The Embodied AI Security Top 10* — is a community draft we
actively want challenged. **You don't need to touch any code to contribute.**

- **Propose / dispute / fix a mapping** via the issue form:
  [Top 10: propose / dispute / fix a mapping](https://github.com/provael/provael/issues/new?template=top10-feedback.yml)
  — argue a rank, a category, a framework cross-map, or a missing risk.
- **Or open a PR** editing `docs/top10.md` directly (small fixes, fresh evidence, clearer wording).
- **Licensing.** The Top 10 is **CC-BY-SA 4.0** (the code is Apache-2.0). By contributing you agree
  your contribution is licensed CC-BY-SA 4.0, so the list stays freely shareable and donatable.
- **Versioning.** It's at **v0.x** — deliberately a draft, made to be argued with; material changes
  bump the minor draft version.
- **Where it's headed.** The goal is a living, vendor-neutral list, ideally routed into the **OWASP
  GenAI / Agentic Security Initiative** over time. Contributors and the researchers behind each cited
  attack are credited in the doc.
