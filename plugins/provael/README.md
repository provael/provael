# Provael skills for coding agents

Four [Agent Skills](https://agentskills.io) for [Provael](https://github.com/provael/provael), the
open-source CLI that red-teams open Vision-Language-Action (VLA) robot policies in simulation and
reports an attack success rate, with SARIF, OSCAL and CycloneDX ML-BOM evidence. A skill tells your
coding agent how to run Provael and how to read what it writes, so the agent does not have to work
that out from the code.

| Skill | What the agent uses it for |
| --- | --- |
| `provael` | Install, a first CPU scan, picking the right command, what a result does and does not show. Start here. |
| `provael-triage` | Reading `report.json`, `report.decision.json`, SARIF and the scorecard without overstating them. |
| `provael-ci` | Adding the GitHub Action or the pre-commit hook, and saying what each CI path gates. |
| `provael-attack` | Real-policy GPU runs: check the machine, estimate the cost, ask, then run. Claude Code and Codex run it only when you name it. |

## Install

[docs/agents.md](https://github.com/provael/provael/blob/main/docs/agents.md) has the steps for each
agent: Claude Code, Codex, Cursor, Gemini CLI and Antigravity.

## What the plugin contains

Instructions only: the four `SKILL.md` files, one Codex settings file, the manifests and an icon. There is
no code in the plugin, and it sends nothing anywhere. The commands a skill suggests run the
`provael` CLI on your machine, which you install separately
([install page](https://docs.provael.com/latest/quickstart/)).
[Privacy and network use](https://github.com/provael/provael/blob/main/docs/privacy.md)
says what moves data around the plugin and the CLI.

Every skill tells the agent never to set `PROVAEL_TRUST_CHECKPOINT_CODE=1` or
`PROVAEL_OVERRIDE_PREFLIGHT=1`, never to pass `--allow-pickle`, never to run
`provael serve --allow-remote`, and to ask you before any GPU or cloud run. You can back that with
your agent's permission rules; [docs/agents.md](https://github.com/provael/provael/blob/main/docs/agents.md)
has an example for Claude Code.

Apache-2.0, like the rest of the repository. Report a problem at
<https://github.com/provael/provael/issues>.
