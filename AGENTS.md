# AGENTS.md

Instructions for AI coding agents working in this repository (Codex, Copilot, Cursor, Gemini and
others; Claude Code reads `CLAUDE.md`, which says the same in more depth). To use Provael from an
agent in your own project, install the skills instead: see `docs/agents.md`.

## The gate

Run it before every push. CI runs the same commands on a CPU.

```bash
uv sync --locked
uv run ruff check .
uv run mypy src scripts/action
uv run pytest -q
make check-docs
uv run --group docs mkdocs build --strict
```

Run the CLI and the tests from this directory only, never from a parent directory.

## Rules that are enforced

- Every commit carries a DCO sign-off (`git commit -s`); the `dco` CI job refuses a PR without it.
- Every commit is also cryptographically signed (`git commit -S -s`): `main`'s ruleset blocks a PR
  that has an unsigned commit, even when it would be squashed.
- Every new `.py` or `.sh` file under `src/`, `scripts/`, `tests/` or `examples/` starts with
  `# SPDX-License-Identifier: Apache-2.0` (`tests/test_spdx_headers.py`).
- A change to published behaviour needs a `CHANGELOG.md` line under `[Unreleased]`.
- Python 3.12+, `from __future__ import annotations`, full type hints, mypy strict on `src/`.
  Optional heavy dependencies (torch, lerobot, transformers, cryptography) are imported lazily.
- Reports are deterministic: no wall-clock time or unseeded randomness in report-producing code.
- `uv.lock` is written with the uv version CI uses, never an older local one.

## Honesty rules

- Every number in a doc traces to a committed artifact under `results/`, `watch/` or a test.
  Never type a count that `coverage.py` or `watch/registry.json` computes.
- Stub results describe a CPU fixture; never present them as real-policy results.
- Unmeasured is `None`, never `0.0`; not applicable is excluded, never counted as a pass.
- A correction to a published claim gets an entry in `docs/errata.md` and a guard test.
- No "first" or "only" claims about Provael, and no "certified", "compliant" or "safe".

## What is frozen

Some kinds of addition are frozen while the roadmap's proofs are outstanding. Read
`CONTRIBUTING.md` ("What is frozen, and why") before adding an attack family, a crosswalk, an output
format, a recipe or a suite; it is the one place that says what is frozen.

## Never do these unasked

- Set `PROVAEL_TRUST_CHECKPOINT_CODE=1` or `PROVAEL_OVERRIDE_PREFLIGHT=1`, pass
  `--allow-pickle`, or run `provael serve --allow-remote` or `provael vla-eval-proxy --allow-remote`.
- Start a GPU or cloud run (`modal run`, `gh workflow run`, any real-policy `provael attack`).
- Push to `main`, push a tag, merge a pull request, or post on another project's issue tracker.
