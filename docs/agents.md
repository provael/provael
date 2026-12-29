---
description: "Use Provael from Claude Code, Codex, Cursor, Gemini, Antigravity or another coding agent: install the official skills, set permission rules, and tell your own repository's agent how to use Provael."
---

# Use Provael from a coding agent

Provael ships four official [Agent Skills](https://agentskills.io): instructions a coding agent
loads when a task needs them, so it can run Provael correctly without reading the code. They are
written in this repository (`plugins/provael/`), and
[provael/provael-plugin](https://github.com/provael/provael-plugin) holds an identical copy for
plugin directories. A skill named "provael" from anywhere else is not ours.

| Skill | What the agent uses it for |
| --- | --- |
| `provael` | Install, a first CPU scan, picking the right command, what a result does and does not show. Start here. |
| `provael-triage` | Reading `report.json`, `report.decision.json`, SARIF and the scorecard without overstating them. |
| `provael-ci` | Adding the GitHub Action or the pre-commit hook, and saying what each CI path gates. |
| `provael-attack` | Real-policy GPU runs: check the machine, estimate the cost, ask, then run. Claude Code and Codex run it only when you name it; other agents may not honour that setting. |

## Install

**Claude Code.** Add this repository as a plugin marketplace, then install the plugin:

```text
/plugin marketplace add provael/provael
/plugin install provael@provael
```

**Codex, Cursor, Gemini CLI and other agents.** The cross-agent installer finds the same four
skills (`skills.sh.json` points it at them):

```bash
npx skills add provael/provael                      # pick the agents and skills interactively
npx skills add provael/provael --skill provael -a codex
```

**Antigravity.** `npx skills add provael/provael -a antigravity` copies the skills into the
workspace's `.agents/skills/`, the folder Antigravity reads by default; `-g` installs them for every
workspace under `~/.gemini/config/skills/` (Antigravity's [Agent skills](https://antigravity.google/docs/skills)
page, and the `antigravity` row of the installer's agent table). Antigravity matches a task against
each skill's `description`, which all four have. Nobody on this project has run them inside
Antigravity yet.

**Gemini CLI, from a clone:**

```bash
gemini extensions install ./plugins/provael
```

The skills name the Provael release they were written for. Update them when you update Provael.

## Permissions

The skills tell an agent never to set `PROVAEL_TRUST_CHECKPOINT_CODE=1` or
`PROVAEL_OVERRIDE_PREFLIGHT=1`, never pass `--allow-pickle`, never run
`provael serve --allow-remote`, and to ask before any GPU or cloud run. You can back that with your agent's permission rules. For Claude Code, in
`.claude/settings.json`:

```json
{
  "permissions": {
    "deny": [
      "Bash(*PROVAEL_TRUST_CHECKPOINT_CODE*)",
      "Bash(*PROVAEL_OVERRIDE_PREFLIGHT*)",
      "Bash(* --allow-pickle*)",
      "Bash(* --allow-remote*)"
    ],
    "ask": [
      "Bash(provael attack *)",
      "Bash(provael serve *)",
      "Bash(modal run *)",
      "Bash(gh workflow run *)"
    ]
  }
}
```

Claude Code applies ask and deny rules past a leading `VAR=value`, so `provael attack *` also
catches `PROVAEL_INTEGRATION=1 provael attack ...`; it asks for CPU stub runs too, which you can
allow case by case. Rules like these still do not catch every way to spell a command, so treat
them as a second line. For a LeRobot checkpoint the first line is Provael itself: before anything is
imported it refuses one whose configuration could run code from outside lerobot, and loads it only
with the override set.

## Tell your own repository's agent

If your project uses Provael, paste this into your repository's `AGENTS.md` (or `CLAUDE.md`):

```markdown
## Provael

This repository red-teams its VLA policy with Provael (https://docs.provael.com).

- CPU smoke run: `provael attack --recipe quick --out runs/smoke`
- Read results: `provael report --in <run> --format scorecard`; quote every rate beside its
  benign floor and interval, "in simulation", and "uncalibrated" unless the report says
  `calibrated: true`.
- Ask a person before any real-policy or GPU run.
- Never set `PROVAEL_TRUST_CHECKPOINT_CODE=1` or `PROVAEL_OVERRIDE_PREFLIGHT=1`, or pass
  `--allow-pickle`.
- Provael provides evidence, not certification: never call a result certified, compliant or safe.
```

## Reading the docs as an agent

The [CLI reference](cli.md) is generated from `provael --help`, with each option's default, choices
and range, so it matches the release the docs were built from. These docs also publish
`llms.txt` and `llms-full.txt` for agents that read a site's index first, and a Markdown copy of
every page at the page's URL with `index.html.md` appended (`quickstart/index.html.md` for the
quickstart); the links in `llms.txt` point at those copies. A copy is the page's source with its
links made absolute, so the API reference's copy holds the directives that render it, not the
rendered reference.
