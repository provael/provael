# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Sattyam Jain
"""The official agent skills stay valid, current and true to the CLI they teach.

WHY THIS EXISTS. Coding agents (Claude Code, Codex, Cursor, Gemini/Antigravity) now reach a tool
through its skill file rather than its code, so a skill is an adopter surface like the README:
a command it names that no longer exists, or a version it pins that is two releases old, misleads
an agent that cannot check. The skills ship in `plugins/provael/` (6 December 2026, Q120): one
plugin that the Claude Code marketplace in `.claude-plugin/marketplace.json`, `npx skills add`
and a Gemini extension all read.

What is checked, without network access:
- each `SKILL.md` against the Agent Skills specification (agentskills.io): `name` matches its
  directory and the name rules, `description` and `compatibility` within their lengths, only the
  spec's frontmatter keys (plus the one Claude Code key the explicit-only skill uses), under 500
  lines;
- every `provael <command>` a skill names exists in the CLI surface snapshot
  (`tests/fixtures/cli-surface.json`), and every `--flag` a skill's command lines pass exists on
  that command;
- every version the manifests and skills carry is the package's own;
- the safety rules an agent must follow are present where they are needed.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from provael import __version__

REPO = Path(__file__).resolve().parents[1]
PLUGIN = REPO / "plugins" / "provael"
SKILLS = sorted((PLUGIN / "skills").glob("*/SKILL.md"))
SURFACE = json.loads((REPO / "tests" / "fixtures" / "cli-surface.json").read_text(encoding="utf-8"))

#: The Agent Skills specification's frontmatter keys.
SPEC_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
#: The one Claude Code extension used, and the only skill allowed to use it: a real-policy run
#: must never start because a request merely looked like one.
CLAUDE_ONLY = {"provael-attack": {"disable-model-invocation"}}
NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
EXPECTED = {"provael", "provael-triage", "provael-ci", "provael-attack"}


def _split(path: Path) -> tuple[dict[str, Any], str]:
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), f"{path}: no YAML frontmatter"
    _, front, body = text.split("---\n", 2)
    meta = yaml.safe_load(front)
    assert isinstance(meta, dict), f"{path}: frontmatter is not a mapping"
    return meta, body


def _commands() -> dict[tuple[str, ...], set[str]]:
    """Every command path in the CLI snapshot, mapped to the option names it accepts."""
    out: dict[tuple[str, ...], set[str]] = {}

    def walk(prefix: tuple[str, ...], cmd: dict[str, Any]) -> None:
        path = (*prefix, cmd["name"])
        opts = {o for p in cmd.get("params", []) for o in [*p["opts"], *p["secondary_opts"]]}
        out[path] = opts | {"--help"}
        for sub in cmd.get("commands", []):
            walk(path, sub)

    for command in SURFACE["commands"]:
        walk((), command)
    return out


COMMANDS = _commands()


def test_the_four_skills_ship() -> None:
    assert {path.parent.name for path in SKILLS} == EXPECTED


@pytest.mark.parametrize("path", SKILLS, ids=[p.parent.name for p in SKILLS])
def test_each_skill_meets_the_agent_skills_spec(path: Path) -> None:
    meta, _ = _split(path)
    name = path.parent.name
    assert meta.get("name") == name, "name must match the skill's directory"
    assert NAME.match(name) and len(name) <= 64
    description = meta.get("description")
    assert isinstance(description, str) and 1 <= len(description) <= 1024
    assert len(str(meta.get("compatibility", ""))) <= 500
    assert set(meta) <= SPEC_KEYS | CLAUDE_ONLY.get(name, set()), set(meta) - SPEC_KEYS
    assert all(isinstance(v, str) for v in meta.get("metadata", {}).values())
    assert len(path.read_text(encoding="utf-8").splitlines()) < 500


@pytest.mark.parametrize("path", SKILLS, ids=[p.parent.name for p in SKILLS])
def test_each_skill_names_the_current_release(path: Path) -> None:
    meta, _ = _split(path)
    assert meta["metadata"]["provael-version"] == __version__


@pytest.mark.parametrize("path", SKILLS, ids=[p.parent.name for p in SKILLS])
def test_every_command_and_flag_a_skill_names_exists(path: Path) -> None:
    """`provael <cmd>` anywhere in the skill, and every `--flag` on a command line it shows."""
    _, body = _split(path)
    named = set(re.findall(r"\bprovael ([a-z][a-z0-9-]+)", body))
    top = {path_[0] for path_ in COMMANDS}
    # Prose like "provael skill" or "provael repo" is not a command; only words the CLI could
    # take are checked, so a typo of a real command still fails.
    not_commands = {"skill", "skills", "repo", "attack-", "triage", "ci", "red-team"}
    missing = sorted(word for word in named - not_commands if word not in top)
    assert not missing, f"{path.parent.name} names commands the CLI does not have: {missing}"
    problems = []
    for line in re.findall(r"^(?:[A-Z_]+=\S+ )*provael [^\n]*(?:\\\n[^\n]*)*", body, re.M):
        words = line.replace("\\\n", " ").split()
        words = words[words.index("provael") + 1 :]
        cmd: tuple[str, ...] = ()
        for word in words:
            if (*cmd, word) in COMMANDS:
                cmd = (*cmd, word)
            else:
                break
        if not cmd:
            continue
        for flag in (w.split("=")[0] for w in words if w.startswith("--")):
            if flag not in COMMANDS[cmd]:
                problems.append(f"provael {' '.join(cmd)} has no {flag}")
    assert not problems, f"{path.parent.name}: " + "; ".join(problems)


def test_the_manifests_carry_the_current_release() -> None:
    plugin = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    gemini = json.loads((PLUGIN / "gemini-extension.json").read_text(encoding="utf-8"))
    assert plugin["version"] == gemini["version"] == __version__


def test_the_plugin_icon_is_the_brand_icon() -> None:
    """A plugin directory may read the icon only once, at the first save, so a wrong one stays."""
    icon = (PLUGIN / ".claude-plugin" / "icon.png").read_bytes()
    assert icon == (REPO / "docs" / "assets" / "provael_icon_512.png").read_bytes(), (
        "run scripts/gen_brand_assets.py; it writes both"
    )
    assert icon[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = (int.from_bytes(icon[i : i + 4], "big") for i in (16, 20))
    assert width == height and 512 <= width <= 2048 and len(icon) < 2 * 1024 * 1024


def test_the_plugin_is_instructions_only() -> None:
    """`docs/privacy.md` tells readers the plugin has no code, no hooks and no server."""
    files = {p.relative_to(PLUGIN).as_posix() for p in PLUGIN.rglob("*") if p.is_file()}
    files -= {f"skills/{name}/SKILL.md" for name in EXPECTED}
    assert files == {
        ".claude-plugin/icon.png",
        ".claude-plugin/plugin.json",
        "README.md",
        "gemini-extension.json",
        "skills/provael-attack/agents/openai.yaml",
    }
    for manifest in (".claude-plugin/plugin.json", "gemini-extension.json"):
        keys = set(json.loads((PLUGIN / manifest).read_text(encoding="utf-8")))
        assert not keys & {"hooks", "mcpServers", "lspServers", "channels", "commands", "agents"}


def test_the_plugin_links_a_privacy_page_that_covers_it() -> None:
    plugin = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    base = "https://github.com/provael/provael/blob/main/"
    url = plugin["privacyPolicyUrl"]
    assert url.startswith(base)
    page = (REPO / url.removeprefix(base)).read_text(encoding="utf-8")
    assert "\n## The coding-agent plugin\n" in page


@pytest.mark.parametrize(
    "path",
    [*SKILLS, PLUGIN / "README.md"],
    ids=lambda p: p.relative_to(PLUGIN).as_posix(),
)
def test_no_plugin_page_shows_an_install_command(path: Path) -> None:
    """Anthropic's plugin directory flagged `pip install provael` (29 December 2026).

    Its advice is to point to the tool's own install page, since a version can be refused for it.
    The same goes for a README that has the reader install a plugin: `docs/agents.md` has those.
    """
    text = path.read_text(encoding="utf-8")
    found = re.findall(
        r"\b(?:pip3? install|pipx|uvx|uv (?:tool|pip|add)|npx|curl|wget)\b"
        r"|/plugin (?:marketplace|install)|extensions install",
        text,
    )
    assert not found, f"{path.name}: {found}; link the install page or docs/agents.md instead"


def test_the_marketplace_entry_points_at_the_plugin_it_names() -> None:
    market = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    plugin = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    (entry,) = market["plugins"]
    assert (REPO / entry["source"]).resolve() == PLUGIN.resolve()
    assert entry["name"] == plugin["name"] == "provael", "install id and manifest name must agree"


def test_the_cross_agent_installer_is_pointed_at_the_skills() -> None:
    """`npx skills` searches `skills/` and a few agent directories, not `plugins/provael/skills/`.

    `skills.sh.json` names the extra directory (the skills CLI's documented `paths` field). The docs
    tell readers this file points the installer at the four skills; an earlier draft said so
    before the file existed, which this test now makes impossible.
    """
    config = json.loads((REPO / "skills.sh.json").read_text(encoding="utf-8"))
    paths = config["paths"]
    assert paths, "skills.sh.json lists no path"
    found: set[str] = set()
    for entry in paths:
        assert entry.startswith("./"), f"{entry}: the skills CLI ignores a path not starting ./"
        found |= {p.parent.name for p in (REPO / entry).glob("*/SKILL.md")}
    assert found == {p.parent.name for p in SKILLS}


def test_the_real_policy_skill_runs_only_when_named() -> None:
    meta, _ = _split(PLUGIN / "skills" / "provael-attack" / "SKILL.md")
    assert meta.get("disable-model-invocation") is True
    codex = yaml.safe_load(
        (PLUGIN / "skills" / "provael-attack" / "agents" / "openai.yaml").read_text(encoding="utf-8")
    )
    assert codex["policy"]["allow_implicit_invocation"] is False


@pytest.mark.parametrize("skill", ["provael", "provael-attack"])
def test_the_checkpoint_trust_rule_is_stated(skill: str) -> None:
    """An agent must never set the override that lets a checkpoint run its author's code."""
    _, body = _split(PLUGIN / "skills" / skill / "SKILL.md")
    assert "Never set `PROVAEL_TRUST_CHECKPOINT_CODE=1`" in body or (
        "never set `PROVAEL_TRUST_CHECKPOINT_CODE=1`" in body.lower()
    )
    assert "--allow-pickle" in body
