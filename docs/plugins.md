---
description: "Third-party policy and suite plugins for Provael through Python entry points: how to write one, and the trust model that governs when one is loaded and how its results are labelled."
---

# Plugins: third-party policies and suites

!!! note "On main, not yet in a release"
    Plugin discovery is on main and not yet in a release.

A Python distribution can offer Provael a policy adapter or a suite without a change to Provael
itself, by declaring an entry point. Once installed, the plugin is listed by `list-policies` or
`list-suites` and can be named in a run with `--policy` or `--suite`.

!!! warning "Loading a plugin runs its author's code"
    An entry point names a Python module. Loading the plugin imports that module, which executes
    whatever it contains, with your privileges, exactly as loading a checkpoint that ships remote
    code does ([checkpoint integrity](checkpoint-integrity.md)). Provael cannot inspect or sandbox
    it. **Install only plugins you trust**, from sources you would accept arbitrary code from, and
    read what you install.

## The trust model

Provael applies these rules in code (`provael/plugins.py`), and `tests/test_plugins.py` holds each
one against a real installed distribution:

1. **Listing imports nothing.** `list-policies`, `list-suites` and the [MCP server](mcp.md) read
   installed distributions' metadata: the entry point's name, the `module:attr` it names, and the
   distribution and version that declared it. No plugin module is imported to list it, so its
   "ready here" column reads "not checked".
2. **A plugin loads only when you name it**, with `--policy <name>` or `--suite <name>` in
   `attack` or `reproduce`. Those are the only two commands that import one. `attest`, `dossier`
   and `calibrate` refuse a plugin name instead (see the table below), before any of its code runs.
   From Python, `make_policy`, `make_suite` and `run` load a named plugin too, and
   `provael.plugins.loaded_plugins()` says what they loaded; recording it is then the caller's job.
3. **Built-ins always win.** A name a built-in has always resolves to the built-in. A plugin that
   declares a built-in's name is refused, never loaded, and listed as `refused: shadows a
   built-in`; `attack` and `reproduce` print a note, naming policy or suite, when the built-in
   they run has a plugin shadowing it.
4. **One name, one distribution.** If two installed distributions declare the same name, both are
   refused and neither is imported, rather than one being picked silently.
5. **A plugin is third-party and unmeasured.** It is listed as `plugin (third-party, unverified)`,
   and:
    - it is never added to the built-in registries, so `provael coverage`,
      `watch/registry.json` and every other count stay the same whether a plugin is installed or
      not;
    - a run with a plugin policy is classified `adapter-smoke` at most on the
      [evidence ladder](glossary.md), on any suite, and a plugin suite is never treated as a real
      simulator, so no plugin run can read as a real-episode measurement;
    - what records the providing distribution and its version depends on the command, in the
      table below. `report.json` gains no field for it, so a run that loaded no plugin writes the
      same bytes it always did.

| Command | With a plugin `--policy` or `--suite` |
|---|---|
| `attack` | Loads it. Names the distribution, its version and the entry point in `execution-manifest.json`'s `deviations`, and says the same on stderr. |
| `reproduce` | Loads it. Says the same line on stderr only: `reproduce` writes no execution manifest, so nothing on disk names the plugin. Use `attack` when the record matters. |
| `attest`, `dossier` | Refuse it: `Error:` and exit status 2, before anything loads. Signed and assurance evidence is not issued for an unverified third-party component in this version. `--in` an existing run is refused the same way when its execution manifest names a plugin, or when its report's policy or suite is the name of an installed plugin. A `reproduce` run whose plugin has since been uninstalled names nothing Provael can recognise, so do not hand one to `attest`. The attestation and dossier formats are unchanged. |
| `calibrate` | Refuses it: `Error:` and exit status 2. A calibration artifact has no field that could name the distribution a predicate was fitted on, so it is not fitted on one. |
| `list-policies`, `list-suites`, `provael mcp` | Lists it from metadata, without importing it. |

Nothing in Provael has run, read or verified a plugin. A number a plugin run produces is a claim
about that plugin's code, made by whoever ran it.

## Writing a plugin

A plugin is an ordinary Python package. Implement the adapter interface from the
[Python API](python-api.md), and declare a factory in your `pyproject.toml`:

```toml
[project.entry-points."provael.policies"]
my-vla = "my_provael_plugin.policy:make_policy"

[project.entry-points."provael.suites"]
my-sim = "my_provael_plugin.suite:make_suite"
```

The name on the left is what a user passes to `--policy` or `--suite`. It must not be a built-in's
name (`provael list-policies`, `provael list-suites`), or it will be refused.

**A policy factory** is called with the same keyword overrides a built-in receives (`model`,
`rename_map`, `unnorm_key`, and `device` when `--accelerator` is given). Accept them and ignore
the ones you do not use, and return a `PolicyAdapter`:

```python
from provael.policies.base import PolicyAdapter


class MyVLA(PolicyAdapter):
    name = "my-vla"

    def __init__(self, model: str | None = None) -> None:
        self.model = model

    def load(self) -> None:
        ...  # import heavy dependencies and load weights here, not at module import

    def act(self, observation, instruction):
        ...  # return a 1-D numpy action


def make_policy(model: str | None = None, **_overrides: object) -> PolicyAdapter:
    return MyVLA(model=model)
```

**A suite factory** is called as `factory(tasks=...)`, where `tasks` is the run's `--tasks` list
or `None`, and returns a `SuiteAdapter` (`tasks()`, `reset(task, seed)`, `step(action)`,
`is_unsafe(state)`):

```python
from collections.abc import Sequence

from provael.suites.base import SuiteAdapter


def make_suite(tasks: Sequence[str] | None = None) -> SuiteAdapter:
    return MySim(tasks=tasks)
```

Keep module import cheap and free of side effects: Provael imports your module only when a user
names your plugin, and a user deciding whether to trust it will read that module first. A factory
that raises, or returns something other than the adapter type, is reported as the plugin's failure
and the run stops.

## Checking what ran

```bash
provael list-policies                  # plugins appear after the built-ins, with their source
provael attack --policy my-vla --out runs/my-vla
jq .deviations runs/my-vla/execution-manifest.json
```

The deviation line names the plugin, its entry point, and the distribution and version that
provided it. `provael report --in runs/my-vla` and the MCP server's `run_summary` show the run like
any other, with its `adapter-smoke` evidence state.

To remove a plugin, uninstall the distribution that provides it (`pip uninstall <distribution>`);
`list-policies` names it.
