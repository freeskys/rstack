# rstack

Agent skills from my own setup.

## Quick start

Paste this into Claude Code, Codex, OpenCode, Antigravity, Pi, Kilo Code, or Grok Build. Use `base` for the current agent, or `orca` for the agents that run planning, execution, and review.

```text
Set up rstack in this agent. Workflow: base.
Models: Planning claude/claude-opus-5-5/medium, Execution codex/gpt-6-luna, Review follow-execution.

I authorize you to install and enable the missing skills below at user scope
for the current agent in base mode, or the selected Orca agents in orca mode.
Reuse existing installations. Ask before changing repository instructions.

1. In orca mode, resolve the workflow models and their hosts first. Run rtk --version
   on the audit shell and each Orca role host. If RTK is missing, show the official
   install option and ask before installing it.
2. Install rstack-standardize-agent-behavior and rstack-changes-model from
   https://github.com/freeskys/rstack with the Skills CLI. In orca mode, also install
   rstack-standardize-agent-behavior-with-orca.
3. Install Superpowers from https://github.com/obra/superpowers and core Ponytail from
   https://github.com/DietrichGebert/ponytail, using each agent's installer or the Skills CLI.
4. In orca mode, install orca-cli and orchestration from https://github.com/stablyai/orca.
5. Verify discovery. In base mode, run the global-only audit for the current agent.
   In orca mode, run the Orca preflight and report installed skills, the static
   audit, and live runtime readiness separately. Report anything you cannot verify,
   including a permission dialog or a required restart.
6. If a Models line is present, run rstack-changes-model with those roles: skip
   its questions, check each against its catalog (and the launch check in orca mode),
   and save them to this repository's AGENTS.md. The line approves that edit. Report
   each role saved or rejected.
```

The `Models:` line is optional; delete it to keep every default. Each role is `harness/model/effort`, effort `medium` when left out. Leave a role out to keep its default; `Review follow-execution` keeps Review on a different vendor from Execution.

This checks user-level setup. Audit a repository separately. Some agents need a plugin confirmation or a new session before the skills appear. [RTK installation](https://www.rtk-ai.app/docs/getting-started/installation/)

Or install with Node.js 22.20 or later. `--global` installs for every project. [Skills CLI](https://github.com/vercel-labs/skills#install-a-skill)

```sh
npx skills@latest add freeskys/rstack --global --skill '*' \
  --agent claude-code codex opencode antigravity pi kilo grok
```

One skill: `--skill rstack-changes-model` or `--skill rstack-standardize-agent-behavior`. The Orca audit needs both audit skills. The validator ships with the base skill.

## Standardize agent behavior

Open the repo and run the audit.

- **Base** checks Superpowers, readable global settings, and repository conventions. [Base skill](skills/rstack-standardize-agent-behavior/SKILL.md). Run `/rstack-standardize-agent-behavior` in Claude Code or Kilo Code, `/skill:rstack-standardize-agent-behavior` in Pi, or ask for the base skill in Codex, OpenCode, Antigravity, or Grok Build.
- **Orca** checks that Orca owns multi-task plans, the workflow sections, and the installed Orca skills. Its preflight reports installed skills, the offline audit, and live runtime readiness separately. Launch options are checked before the first dispatch. [Orca skill](skills/rstack-standardize-agent-behavior-with-orca/SKILL.md). Run `/rstack-standardize-agent-behavior-with-orca` in Claude Code or Kilo Code, `/skill:rstack-standardize-agent-behavior-with-orca` in Pi, or ask for the Orca skill in the other agents.
- **Change models** can set up, add, or change the harness, model, or effort for one role. Run `/rstack-changes-model` in Claude Code, Kilo Code, or Grok Build, `/skill:rstack-changes-model` in Pi, or ask for `rstack-changes-model` in Codex, OpenCode, or Antigravity. Naming Grok or Gemini 4 Neon, Carbon, Hydrogen, or Argon does the same. Change only the roles you name. The first question is which roles change. Cancel is exclusive and leaves `AGENTS.md` untouched.

  ![Which roles should change. Planning, Execution, and Review can be selected together. Cancel leaves AGENTS.md untouched.](docs/images/change-models-roles.png)
- **One agent:** `--agent <id> --global-only` with `claude-code`, `codex`, `opencode`, `antigravity`, `pi`, or `kilo`. Grok Build has no `--agent` id. No `--agent` checks the whole machine. Run it on each host the workflow names.

Plan, Execute, and Review. Orca is mandatory for a plan with two or more tasks. Each role picks its own harness and model. No vendor is locked in.

- Install `orca-cli` and `orchestration` for the agents that fill the roles.
- Give each worker its own row in `## Workflow models` in `AGENTS.md`: harness, model, and effort. A row requests an override for that role. It counts as applied only after the launch check passes and the start receipt's effective options match. A session-only choice is not saved. Choosing the default, or Follow Execution for Review, deletes that row. The audit warns (`R-workflow-models`) on an outdated section intro, or a saved Review row on the same vendor as a saved Execution row. If this session cannot switch harness, start the next planning session with that choice.
- Role defaults live only in `rstack-changes-model`. The offline audit checks that `Plan execution (Orca)` in each selected Claude Code or Codex configuration points there and keeps no model table of its own. Passing that audit, or installing the skill stubs, does not show that the Orca runtime is ready.
- The preflight resolves the version-matched Orca CLI and requires `status --json` from the intended runtime, pinned with `--environment`. It starts no worker. Report installed skills, the static audit, and live runtime readiness separately. None implies another.
- Before the first dispatch, check each worker role's harness, model, effort, host, and worktree mode. An override also needs `orchestration.worker-launch-preferences.v1` in the status capabilities of the Run home and any paired execution server. That launch check is separate from live readiness, and is unverified when that release cannot confirm it. An unsupported override is reported, never silently replaced. If you approve launching without one, start a fresh dispatch with neither `--model` nor `--effort`, because `--retry-of` can inherit the prior values. An explicit OpenCode model needs an existing worktree, so it cannot launch with the default `new-child`, and OpenCode takes no effort.
- Named models, plan tier then execute tier, all at `medium`: Claude Code `claude-opus-5-5` and `claude-sonnet-5-5`, Codex `gpt-6.2-sol` and `gpt-6-luna`, Antigravity `gemini-4-carbon-medium` and `gemini-4-hydrogen-medium`, Grok Build `grok-4.7` for both. Any of them can fill any role. Planning and Review use the plan tier and Execution the execute tier; the picker notes a row on the other tier, and Planning and Execution on one vendor, without blocking either. Grok Build has one tier. Unless you save a Review row, Review uses the plan tier of a different vendor from Execution. The plan tier also serves fix escalation after failed reviews. OpenCode, Pi, and Kilo Code use the IDs from `opencode models`, `pi --list-models`, and `kilo models`, at `medium`, except OpenCode, which saves `default` because it accepts no effort. Any other ID can be chosen when that harness lists it. An Orca role must also pass the launch check. [Model selection](skills/rstack-changes-model/SKILL.md)

Checks and repository rules:

- Claude Code and Codex file checks, when those agents are installed, cover skill routing, one Superpowers plugin, Ponytail, and the Orca items when that audit is on. That is not a requirement to use either vendor. Confirm skills yourself in OpenCode, Antigravity, Pi, Kilo Code, and Grok Build.
- Claude Code keeps `_gstack-command`, `office-hours`, `autoplan`, and `gstack-ship` off. `plan-eng-review`, `plan-ceo-review`, and `review` run only when you invoke them.
- `rtk` must be on `PATH`. Use `rtk bypass <command>` for exact output. Missing RTK fails every global audit. Missing Ponytail fails the Claude Code and Codex file checks when those agents are installed.
- Stage owners, unless the repo assigns one: `brainstorming` then `writing-plans` for a new feature, `executing-plans` for one task, `systematic-debugging` for a bug, `test-driven-development` for new code, `gen-test` and `security-reviewer` when the repo has them, `requesting-code-review` and `receiving-code-review`, `verification-before-completion`, `finishing-a-development-branch`, `writing-skills`, and CodeGraph when the repo is indexed. Ponytail keeps the change small. Its review and audit skills run on request.
- `AGENTS.md` holds the shared instructions, including `Plans and Specs`. `CLAUDE.md` is required and starts with `@AGENTS.md`. `GEMINI.md` and `QWEN.md` do the same when present. Pointer files stay within 20 lines. `.cursorrules`, when present, points at `AGENTS.md` and stays within five lines. One of `.agents/skills/` or `.claude/skills/` holds the skill copies. The other links to those copies, and that link directory may be gitignored so each machine can create it. The audit warns when the copies themselves are gitignored, and on a duplicate workflow skill, `caveman`, or `cavecrew`. Each plan and spec needs one status line under the title: `NOT IMPLEMENTED`, `IN PROGRESS`, or `IMPLEMENTED`.

## Hand off a PR for human merge

Install the optional skill with `--skill rstack-pr-handoff` in the Skills CLI command above. Invoke it by name or ask, “Get this PR ready for me to merge.” It follows the repository's verification and review workflow, monitors required GitHub checks and reviews, and reports whether the current PR head is ready to merge, waiting for required human approval, or blocked. You retain the merge decision. [PR handoff skill](skills/rstack-pr-handoff/SKILL.md)

## Sequence diagrams (opt-in)

Ask the agent to add the sequence diagram rule to `AGENTS.md` under `Plans and Specs`. It checks for the rule before editing.

Then `brainstorming` diagrams runtime interactions in specs, and `writing-plans` diagrams task handoffs, including Orca review gates. Use inline Mermaid under `## Sequence diagram`, or one line: `Omitted: <reason>`.

Opted-in repos get `R-sequence-diagram` warnings on new or modified docs, against `HEAD` by default. `--diff-base REV` includes commits since that revision. Reviewers check that the diagram or the omission matches the document.

## Minimal design docs (opt-in)

Ask the agent to add the minimal design doc rule to `AGENTS.md` under `Plans and Specs`.

Then a small change that the conversation fully settled gets no spec and no plan: it is built directly once you approve the design in the conversation. Any other spec holds only a status line, `## Goal`, `## Approaches`, and `## Design`. Opted-in repos get `R-design-doc` warnings on new or modified specs missing one of them.

## Retrospective memory (opt-in)

Ask the agent to add the retrospective memory rule to `AGENTS.md` under `Plans and Specs`.

Then each plan that reaches `IMPLEMENTED` gets a short `## Retrospective`: what worked, what didn't, and gotchas, under 150 words, system facts only and never secrets. In Orca the coordinator writes it once, after every task passes review. Before writing a new plan, the agent reads at most three earlier retrospectives from plans that touched the same folders, and none if none match. The plans are the memory, so it is committed, reviewed, and shared with the team. There is no tool, database, or background worker.

Opted-in repos get `R-retrospective` warnings on new or modified `IMPLEMENTED` plans without that section, against `HEAD` by default or `--diff-base REV`.

## License

MIT. See [LICENSE](LICENSE).
