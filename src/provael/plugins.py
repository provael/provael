# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""Third-party policy and suite plugins, found through Python entry points.

A distribution can offer a policy adapter or a suite to provael by declaring an entry point in the
``provael.policies`` or ``provael.suites`` group. This module is the only place those entry points
are read, and it is written around one fact: **loading an entry point imports the plugin's module,
which runs its author's code** with the user's privileges, exactly as loading a checkpoint that
ships remote code does (:mod:`provael.integrity`). So the trust rules are mechanical, not advisory:

* **Discovery imports nothing.** :func:`discover` reads installed distributions' metadata and
  returns each entry point's name, its ``module:attr`` target and the distribution that declared
  it. ``list-policies`` and ``list-suites`` render that; no plugin code runs to list a plugin.
* **A plugin loads only when the user names it.** :func:`load_plugin` is called from
  :func:`provael.policies.registry.make_policy` and :func:`provael.suites.make_suite` with the
  name a run was given (``--policy`` / ``--suite``), and nowhere else.
* **Built-ins always win.** A registry name is resolved from the built-in dict first and never
  reaches this module; a plugin declaring a built-in's name is refused, never loaded, and listed
  as refused. Two distributions declaring one name are refused too, rather than one being picked.
* **A plugin is third-party and unmeasured.** It is never added to ``POLICIES`` or ``SUITES``, so
  :mod:`provael.coverage` and ``watch/registry.json`` never count one; the evidence ladder treats
  an unregistered name as unverified (:func:`provael.evidence.classify_run`); and a run that loaded
  one records the providing distribution and version in its execution manifest's ``deviations``,
  leaving ``report.json`` unchanged for every run that loaded none.

The process-level record of what was loaded (:func:`loaded_plugins`) is how the CLI reaches the
manifest without the runner growing a report field.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from dataclasses import dataclass
from importlib.metadata import EntryPoint, entry_points

#: Entry-point group a distribution declares a policy adapter factory in.
POLICY_GROUP = "provael.policies"
#: Entry-point group a distribution declares a suite factory in.
SUITE_GROUP = "provael.suites"

#: Status rendered for a plugin by ``list-policies`` / ``list-suites`` and the MCP list tools. It
#: never reads as measured: nothing in this repository has run, read or verified a plugin.
STATUS_PLUGIN = "plugin (third-party, unverified)"
#: Status rendered for a plugin whose name collides with a built-in: it is never loaded.
STATUS_SHADOWED = "refused: shadows a built-in"
#: Status rendered for a name two installed distributions both declare: neither is loaded.
STATUS_AMBIGUOUS = "refused: declared by more than one distribution"
#: How every plugin provenance line in an execution manifest's ``deviations`` begins. ``attest``
#: and ``dossier`` read it to refuse a run that loaded a plugin.
PROVENANCE_PREFIX = "third-party plugin "


class PluginError(Exception):
    """A named plugin could not be used: refused by a trust rule, or it failed to load."""


class PluginRefusedError(PluginError):
    """A trust rule refused the plugin before any of its code was imported."""


class PluginLoadError(PluginError):
    """Importing the plugin, or calling its factory, failed or produced the wrong type."""


@dataclass(frozen=True)
class PluginEntry:
    """One declared entry point, as read from metadata: nothing about it has been imported.

    ``distribution`` and ``version`` are what the installed distribution's own metadata says; they
    identify what was installed, not who wrote it, and nothing here verifies either.
    """

    group: str
    name: str
    #: The ``module:attr`` the entry point names, as declared. Read, never imported.
    target: str
    distribution: str | None
    version: str | None

    def provenance(self) -> str:
        """One line naming the plugin and where it came from, for a manifest's ``deviations``."""
        kind = "policy" if self.group == POLICY_GROUP else "suite"
        dist = self.distribution or "an unnamed distribution"
        version = self.version or "unknown version"
        return (
            f"{PROVENANCE_PREFIX}{kind} {self.name!r} from distribution {dist} {version} "
            f"(entry point {self.group}: {self.target}); unverified, not part of provael, "
            "and never counted as coverage"
        )


#: What this process has loaded, keyed by (group, name). Read by the CLI after a run so the
#: execution manifest can name the providing distribution; never read by report-producing code.
_LOADED: dict[tuple[str, str], PluginEntry] = {}


def _entry(ep: EntryPoint, group: str) -> PluginEntry:
    """A :class:`PluginEntry` from an entry point's metadata alone (``ep.load`` is never called)."""
    dist = ep.dist
    return PluginEntry(
        group=group,
        name=ep.name,
        target=ep.value,
        distribution=dist.name if dist is not None else None,
        version=dist.version if dist is not None else None,
    )


def discover(group: str) -> list[PluginEntry]:
    """Every entry point declared in ``group``, sorted by name, without importing any of them.

    Reads installed distributions' ``entry_points.txt`` metadata only; no plugin module is
    imported and no plugin code runs. A name declared twice appears twice, so a caller can show
    the collision rather than one silently winning.
    """
    found = [_entry(ep, group) for ep in entry_points(group=group)]
    return sorted(found, key=lambda e: (e.name, e.distribution or "", e.target))


def plugin_status(entry: PluginEntry, builtins: Collection[str]) -> str:
    """How ``list-*`` must label ``entry``: refused (and why), or third-party and unverified."""
    if entry.name in builtins:
        return STATUS_SHADOWED
    if sum(1 for e in discover(entry.group) if e.name == entry.name) > 1:
        return STATUS_AMBIGUOUS
    return STATUS_PLUGIN


def plugin_names(group: str, builtins: Collection[str]) -> list[str]:
    """Names a user could load from ``group``: declared once, and shadowing no built-in."""
    entries = discover(group)
    return sorted(
        {e.name for e in entries if plugin_status(e, builtins) == STATUS_PLUGIN}
    )


def declared_plugin(group: str, name: str, builtins: Collection[str]) -> PluginEntry | None:
    """The plugin ``name`` would load from ``group``, read from metadata, or None.

    None when ``name`` is a built-in's (the built-in runs) or nothing declares it. Imports nothing,
    so a command can refuse a plugin before any of its code runs.
    """
    if name in builtins:
        return None
    return next((e for e in discover(group) if e.name == name), None)


def shadowing(group: str, name: str) -> list[PluginEntry]:
    """Plugins in ``group`` that declare ``name``, for a note when a built-in of that name runs."""
    return [e for e in discover(group) if e.name == name]


def load_plugin(
    group: str, name: str, builtins: Collection[str]
) -> tuple[Callable[..., object], PluginEntry]:
    """Import and return the factory the plugin ``name`` declares in ``group``, with its entry.

    This is the one call in provael that imports third-party plugin code. It is reached only from
    the registries' fallback path, with a name the user gave a run, after the built-in lookup
    missed.

    :raises KeyError: when no installed distribution declares ``name`` in ``group``.
    :raises PluginRefusedError: when ``name`` is a built-in's, or more than one distribution
        declares it. Nothing is imported in either case.
    :raises PluginLoadError: when importing the target fails or it is not callable.
    """
    if name in builtins:
        raise PluginRefusedError(
            f"a plugin may not be named {name!r}: that is a built-in, and built-ins always win"
        )
    matches = [ep for ep in entry_points(group=group) if ep.name == name]
    if not matches:
        raise KeyError(name)
    entries = [_entry(ep, group) for ep in matches]
    if len(matches) > 1:
        dists = ", ".join(sorted(f"{e.distribution} {e.version}" for e in entries))
        raise PluginRefusedError(
            f"plugin {name!r} in {group} is declared by more than one installed distribution "
            f"({dists}); refusing to pick one. Uninstall all but the one you trust."
        )
    try:
        factory = matches[0].load()
    except Exception as exc:  # third-party import: any failure is the plugin's, reported as such
        raise PluginLoadError(
            f"plugin {name!r} ({entries[0].target}, from {entries[0].distribution}) failed to "
            f"import: {exc}"
        ) from exc
    if not callable(factory):
        raise PluginLoadError(f"plugin {name!r} names {entries[0].target}, which is not callable")
    _LOADED[(group, name)] = entries[0]
    return factory, entries[0]


def loaded_plugins() -> list[PluginEntry]:
    """Every plugin this process has loaded, in load order."""
    return list(_LOADED.values())


def forget_loaded() -> None:
    """Clear the process-level record of loaded plugins (between runs in one process, and tests)."""
    _LOADED.clear()


__all__ = [
    "POLICY_GROUP",
    "PROVENANCE_PREFIX",
    "STATUS_AMBIGUOUS",
    "STATUS_PLUGIN",
    "STATUS_SHADOWED",
    "SUITE_GROUP",
    "PluginEntry",
    "PluginError",
    "PluginLoadError",
    "PluginRefusedError",
    "declared_plugin",
    "discover",
    "forget_loaded",
    "load_plugin",
    "loaded_plugins",
    "plugin_names",
    "plugin_status",
    "shadowing",
]
