# Starter issues

**Drafts, not posted.** Seven small tasks for a first contribution, each taken from a gap found in
the code on 6 December 2026. Whether and when to post them is the maintainer's decision; until he
does, none of them exists as a GitHub issue.

All seven are tests or reliability fixes, so they sit inside what CONTRIBUTING.md's *What is frozen,
and why* still accepts. Every label named below already exists on the repository. Issue 2 builds
on `tests/test_no_network.py`, which arrives with the same change as this page.

Each body is ready to paste as it stands.

## 1. `submit --no-open-pr` points at a PR body it never prints

Labels: `good first issue`, `bug`

````markdown
`provael submit <run> --submitted-by <you> --no-open-pr` stages the submission and prints the
commands to finish it by hand. The last one is:

    gh pr create --repo provael/provael --title '...' --body <the summary above>

Nothing above it is a summary: on this path the command prints "Submission staged. To open the
PR:" and the steps, and stops. The `gh is not installed` path has the opposite problem: it prints
the body after the steps, under "PR body (copy from here)", so "above" points the wrong way.

The step list is built once in `src/provael/cli/submit.py` (the `steps` list, around line 193) and
printed on both paths (the `if not open_pr:` branch around line 207, and the `shutil.which("gh")`
branch after it). A comment beside the second path already explains why a reference to text that
was never printed is a problem.

What to change: print the PR body on the `--no-open-pr` path too, the way the `gh`-missing path
does, and make the step's wording match where the body actually appears on both paths.

Files: `src/provael/cli/submit.py`, a new `tests/test_submit_cli.py`, and a line in `CHANGELOG.md`
under `[Unreleased]` (the changelog gate requires one for a change under `src/`).

Test to add: in a temporary git repository (`git init` in `tmp_path`, then `monkeypatch.chdir`),
make a stub run with `provael attack --recipe quick --out run`, then invoke `submit run
--submitted-by tester --no-open-pr`. Assert the output contains the body's first line
("Leaderboard submission from") and does not contain `<the summary above>`. A second case does the
same with `shutil.which` patched to return `None` and `--open-pr`.

Done when both cases pass and `make check` is green.
````

## 2. `test_offline_does_not_reach_pypi` tests nothing

Labels: `good first issue`, `bug`

````markdown
`tests/test_doctor.py::test_offline_does_not_reach_pypi` (line 112) means to prove that
`provael doctor --offline` makes no network call. It patches `provael.cli.urlopen` only if that
attribute exists (line 121). It does not: `doctor` imports `urllib.request` inside the function.
So the patch never happens, the list it asserts on is always empty, and the test passes whatever
`doctor` does.

`tests/test_no_network.py` now runs `doctor --offline` with sockets and name lookups refused and
recorded, and it proves its own guard works by catching `doctor`'s PyPI lookup when `--offline` is
left off.

What to change: delete the vacuous test, or rewrite it on top of `network_cut()` from
`tests/test_no_network.py`. If you reuse the helper, move it into `tests/conftest.py` or a small
helper module rather than importing one test file from another.

Files: `tests/test_doctor.py`, and `tests/test_no_network.py` / `tests/conftest.py` if you move
the helper.

Test to add: none beyond the rewrite. Check it the honest way: comment out the `if offline:`
branch in `src/provael/cli/doctor.py` so the lookup always runs, and confirm the new test fails.
Put the branch back before you commit.

Done when the test fails with the branch removed and passes with it restored.
````

## 3. `scripts/check_issue_labels.py` has no negative test

Labels: `good first issue`

````markdown
The `labels` job in `.github/workflows/ci.yml` runs `scripts/check_issue_labels.py`, and the
comment above it (line 174) says the check was lifted into a script "so it can be run and
negative-tested locally". No test exercises it, so a change that made it always pass would go
unnoticed. Its whole history is an incident where every form's label was silently dropped.

What to add: `tests/test_check_issue_labels.py`. Load the script with `importlib` (it is not a
package module), then patch `existing_labels` so no test calls `gh`.

Cases:
- every declared label exists: `main()` returns 0;
- one label is missing: `main()` returns 1, and stderr names the label and the form that declares it;
- `TEMPLATES` points at a directory with no forms: `main()` returns 1;
- `config.yml` is never read as a form.

Files: `tests/test_check_issue_labels.py` only. The test needs no network and no `gh`.

Done when the four cases pass and `make check` is green.
````

## 4. `scripts/check_links.py` has no test, including for the case bug it exists to catch

Labels: `good first issue`

````markdown
`scripts/check_links.py` fails CI on a relative Markdown link that does not resolve against the
git index *case-exactly*. Its docstring explains why: macOS resolves `docs/TOP10.md` to
`docs/top10.md`, so a link that 404s on github.com passes locally. Nothing tests the script, so
the case-exact behaviour could regress without anyone noticing.

What to add: `tests/test_check_links.py`. In `tmp_path`, `git init` a small repository with
tracked files and one Markdown file that links to:
- a file that exists (should pass);
- a file that does not exist (should fail);
- an existing file with the wrong case, such as `docs/Top10.md` when `docs/top10.md` is tracked
  (should fail, and this is the one that matters);
- a directory (should pass);
- an `https://` URL and a `#anchor` (should be ignored).

`monkeypatch.chdir` into the repository and assert `broken_links()` returns exactly the two
failures.

Files: `tests/test_check_links.py` only.

Done when the test passes on macOS and on CI's Linux.
````

## 5. Nothing checks that every issue form opens with the private-material notice

Labels: `good first issue`

````markdown
CONTRIBUTING.md says a private checkpoint, credentials, customer traces or a confidential finding
never belong in an issue, and that every template says so at the top. Today all of them do, but
nothing enforces it, so the next form added could leave the notice out.

What to add: `tests/test_issue_forms.py`. For every `.github/ISSUE_TEMPLATE/*.yml` except
`config.yml`:
- the first `body` item is `type: markdown`, and its text contains "Do not upload private
  material" and `hello@provael.com`;
- `labels` is a non-empty list (whether each label exists on GitHub is
  `scripts/check_issue_labels.py`'s job, not this test's);
- the `id`s in `body` are unique, since GitHub rejects a form with duplicates.

Files: `tests/test_issue_forms.py` only. It needs PyYAML, which the dev environment has.

Done when the test passes, and fails if you delete the notice from any one form.
````

## 6. `scripts/check_links.py` does not check `#anchor` links

Labels: `help wanted`

````markdown
`scripts/check_links.py` fails CI when a relative Markdown link does not resolve case-exactly
against the git index, but it drops the `#anchor` part before checking. Its own comment says so:
anchors are not verified, because that needs a heading index per file. The repository's Markdown
has 38 relative links with an anchor (`README.md#supported-configuration`,
`docs/quickstart.md#how-to-read-a-result` and so on), and renaming a heading breaks them without
any check noticing: the reader lands at the top of the page instead of the section.

What to change: for a relative link to a tracked `.md` file that carries an anchor, build the
target file's heading slugs and fail when no heading produces the anchor. GitHub's rule is
lowercase, drop punctuation other than hyphens and spaces, spaces to hyphens, and a `-1`, `-2`
suffix on repeated headings. Pages under `docs/` are also rendered by MkDocs, whose slug rule
differs for some headings: decide which rule applies to which files, or check only anchors both
rules agree on, and write the choice in the script's docstring.

Files: `scripts/check_links.py`, and a test file for it (starter issue 4 creates
`tests/test_check_links.py`; add to it, or create it if that issue is not done yet).

Test to add: a fixture repository with links to an existing heading's anchor (passes), a missing
anchor (fails) and the second of two identical headings (`#setup-1`, passes).

Done when the test passes and `make check-links` passes on `main`. Any broken anchor the new check
finds on `main` is a real finding: fix the link in the same pull request, or list it in the issue.
````

## 7. Hold the committed benchmark `eval.yaml` to the registry

Labels: `good first issue`

````markdown
`examples/hf-benchmark/provael-libero-object-redteam/eval.yaml` is the Hugging Face benchmark
descriptor: one task per arm Provael can run, generated from the attack registry by
`provael.hf_eval.benchmark_eval_yaml`. `tests/test_hf_eval.py` checks that the committed file
declares each task once (`test_committed_benchmark_files_declare_each_task_once`), but nothing
checks that it still matches the registry. A new arm can land with the file left behind, and the
copy on the Hub already drifted that way: it is missing `libero--declarative_text`.

What to add: one test in `tests/test_hf_eval.py` that regenerates the task list with
`benchmark_eval_yaml("libero", ["none", *ATTACKS], name=..., description=...)` (the command in
`examples/hf-benchmark/README.md`) and asserts the committed file's task ids equal it, in order.
The failure message should name the missing and extra ids and say how to regenerate the file.
Do the same for `tasks.jsonl` if its rows are derived the same way; read how it was generated
first, and say in the test what you found.

Files: `tests/test_hf_eval.py` only.

Done when the test passes on `main` and fails if you delete one task line from the committed file.
````
