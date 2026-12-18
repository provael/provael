# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The MCP Registry listing: ``server.json``, the README's ``mcp-name`` marker and the release job.

The registry lists ``provael mcp`` only when three things agree, and each lives in a different
file. ``server.json`` names the server; PyPI's page for the version it names must carry
``mcp-name: <that name>`` in the README it was uploaded with; and ``release.yml``'s
``mcp-registry`` job publishes it with the provael org's GitHub OIDC token. Each disagreement fails
at publish time, after the version is already on PyPI, where nothing can be fixed but a new
release. So they are held together here, before a tag.

The versions are held to :data:`provael.__version__` because the release PR is a search-and-replace
that :mod:`tests.test_version_consistency` confirms everywhere else, and ``server.json`` is one more
place the version is restated.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from provael import __version__

REPO = Path(__file__).resolve().parent.parent
SERVER = json.loads((REPO / "server.json").read_text(encoding="utf-8"))
README = (REPO / "README.md").read_text(encoding="utf-8")
PYPROJECT = (REPO / "pyproject.toml").read_text(encoding="utf-8")


def _release_jobs() -> dict[str, Any]:
    doc = yaml.safe_load((REPO / ".github/workflows/release.yml").read_text(encoding="utf-8"))
    jobs: dict[str, Any] = doc["jobs"]
    return jobs


def _package() -> dict[str, Any]:
    packages = SERVER["packages"]
    assert len(packages) == 1, "server.json lists one package, provael on PyPI"
    package: dict[str, Any] = packages[0]
    return package


def test_the_readme_marker_names_the_server() -> None:
    """The registry reads the marker from PyPI's copy of the README and requires the exact name."""
    markers = re.findall(r"mcp-name:\s*(\S+?)\s*-->", README)
    assert markers == [SERVER["name"]], f"README markers {markers}; server.json says {SERVER['name']}"


def test_the_name_is_the_org_namespace_the_oidc_login_grants() -> None:
    """GitHub OIDC from a workflow in provael/provael grants io.github.provael/* and nothing else."""
    assert SERVER["name"].startswith("io.github.provael/")


def test_both_versions_are_the_package_version() -> None:
    assert SERVER["version"] == __version__
    assert _package()["version"] == __version__


def test_the_package_is_provael_on_pypi() -> None:
    package = _package()
    assert package["registryType"] == "pypi"
    assert package["identifier"] == "provael"
    assert package["transport"] == {"type": "stdio"}, "provael mcp speaks stdio only"


def test_the_command_starts_the_read_only_server_with_a_root() -> None:
    """A client runs ``provael mcp --root <dir>``; without --root the root is wherever it starts."""
    args = _package()["packageArguments"]
    assert args[0] == {"type": "positional", "value": "mcp"}
    root = next(a for a in args if a.get("name") == "--root")
    assert root["isRequired"] is True


def test_the_runtime_adds_exactly_what_the_mcp_extra_adds() -> None:
    """``uvx`` installs provael alone; ``--with`` must add the [mcp] extra's dependency, unchanged."""
    extra = re.search(r'^mcp = \["([^"]+)"\]$', PYPROJECT, re.MULTILINE)
    assert extra is not None, "pyproject.toml no longer declares the mcp extra as one line"
    runtime = _package()["runtimeArguments"]
    assert runtime == [
        {"type": "named", "name": "--with", "value": extra.group(1), "description": runtime[0]["description"]}
    ]


def test_the_registry_job_waits_for_the_release_and_holds_only_its_login() -> None:
    jobs = _release_jobs()
    job = jobs["mcp-registry"]
    assert job["needs"] == "github-release", "list only a version PyPI and GitHub both released"
    assert job["permissions"] == {"contents": "read", "id-token": "write"}
    assert "secrets" not in json.dumps(job), "the OIDC login needs no stored token"
    assert not any("mcp-registry" in json.dumps(other.get("needs", "")) for other in jobs.values()), (
        "nothing waits for the listing: its failure must not hold back the images"
    )


def test_the_publisher_is_pinned_and_verified_before_it_runs() -> None:
    job = _release_jobs()["mcp-registry"]
    assert re.fullmatch(r"v\d+\.\d+\.\d+", job["env"]["MCP_PUBLISHER_VERSION"])
    runs = [step.get("run", "") for step in job["steps"]]
    fetch = next(i for i, r in enumerate(runs) if "mcp-publisher_linux_amd64.tar.gz" in r)
    login = next(i for i, r in enumerate(runs) if "login github-oidc" in r)
    publish = next(i for i, r in enumerate(runs) if "mcp-publisher publish" in r)
    assert "cosign verify-blob" in runs[fetch] and runs[fetch].index("cosign verify-blob") < runs[
        fetch
    ].index("tar xzf")
    assert fetch < login < publish
    assert all("${{" not in r for r in runs), "values reach the scripts through env, not inline"


def test_the_job_checks_server_json_against_the_tag() -> None:
    runs = " ".join(step.get("run", "") for step in _release_jobs()["mcp-registry"]["steps"])
    assert 'version="${GITHUB_REF_NAME#v}"' in runs
    assert ".version" in runs and ".packages[0].version" in runs
