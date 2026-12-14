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

Orca is required for plans with two or more tasks. Plan, Execute, and Review can each use a different harness and model. Install `orca-cli` and `orchestration` for the agents filling those roles. Save role overrides in `## Workflow models` in `AGENTS.md`. Before dispatch, confirm that the launch check accepts each override. Session-only choices are not saved. See [model selection](skills/rstack-changes-model/SKILL.md) for role defaults, supported models, and launch requirements.

The Orca preflight reports installed skills, the offline audit, and live runtime readiness separately. It starts no worker. Passing the audit or installing skill stubs does not establish that the runtime is ready. See the [Orca skill](skills/rstack-standardize-agent-behavior-with-orca/SKILL.md) for preflight and dispatch procedures.

Checks and repository rules:

- Claude Code and Codex checks cover skill routing, Superpowers, Ponytail, and Orca configuration when enabled. Other harnesses need a direct skill discovery check. These checks do not require using Claude Code or Codex.
- Keep Claude Code's `_gstack-command`, `office-hours`, `autoplan`, and `gstack-ship` disabled. Invoke `plan-eng-review`, `plan-ceo-review`, and `review` only when needed.
- `rtk` must be on `PATH` for global audits. Use `rtk bypass <command>` when exact command output is needed. Claude Code and Codex checks also require Ponytail when those agents are installed.
- Follow the repository's stage owners. Otherwise use brainstorming and writing-plans for features, executing-plans for one-task plans, systematic-debugging for bugs, test-driven-development for new code, and the review and verification skills before finishing. Ponytail keeps changes small. Use CodeGraph when the repo is indexed.
- `AGENTS.md` holds the shared instructions, including `Plans and Specs`. `CLAUDE.md` is required and starts with `@AGENTS.md`. `GEMINI.md` and `QWEN.md` do the same when present. Pointer files stay within 20 lines. `.cursorrules`, when present, points at `AGENTS.md` and stays within five lines. One of `.agents/skills/` or `.claude/skills/` holds the skill copies. The other links to those copies, and that link directory may be gitignored so each machine can create it. The audit warns when the copies themselves are gitignored, and on a duplicate workflow skill, `caveman`, or `cavecrew`. Each plan and spec needs one status line under the title: `NOT IMPLEMENTED`, `IN PROGRESS`, or `IMPLEMENTED`.

## Optional workflow skills and rules

| Feature | Setup | Behavior |
| --- | --- | --- |
| Modernize an existing PR | Install the optional skill with `--skill rstack-modernize`. Invoke it by name or ask to modernize an existing PR. | It checks whether the PR still fits its current base before updating its branch, and reports whether it should be modernized, reworked, or considered for closure. [Modernize skill](skills/rstack-modernize/SKILL.md) |
| Hand off a PR for human merge | Install the optional skill with `--skill rstack-pr-handoff` in the Skills CLI command above. Invoke it by name or ask, “Get this PR ready for me to merge.” | It follows the repository's verification and review workflow, monitors required GitHub checks and reviews, and reports whether the current PR head is ready to merge, waiting for required human approval, or blocked. You retain the merge decision. [PR handoff skill](skills/rstack-pr-handoff/SKILL.md) |
| Sequence diagrams (opt-in) | Ask the agent to add the sequence diagram rule to `AGENTS.md` under `Plans and Specs`. It checks for the rule before editing. | `brainstorming` diagrams runtime interactions in specs, and `writing-plans` diagrams task handoffs, including Orca review gates. Use inline Mermaid under `## Sequence diagram`, or one line: `Omitted: <reason>`. Opted-in repos get `R-sequence-diagram` warnings on new or modified docs, against `HEAD` by default. `--diff-base REV` includes commits since that revision. Reviewers check that the diagram or the omission matches the document. |
| Minimal design docs (opt-in) | Ask the agent to add the minimal design doc rule to `AGENTS.md` under `Plans and Specs`. | A small change that the conversation fully settled gets no spec and no plan. It is built directly once you approve the design in the conversation. Any other spec holds only a status line, `## Goal`, `## Approaches`, and `## Design`. Opted-in repos get `R-design-doc` warnings on new or modified specs missing one of them. |
| Retrospective memory (opt-in) | Ask the agent to add the retrospective memory rule to `AGENTS.md` under `Plans and Specs`. | Each plan that reaches `IMPLEMENTED` gets a short `## Retrospective` covering what worked, what didn't, and gotchas, under 150 words, system facts only and never secrets. In Orca the coordinator writes it once, after every task passes review. Before writing a new plan, the agent reads at most three earlier retrospectives from plans that touched the same folders, and none if none match. The plans are the memory, so it is committed, reviewed, and shared with the team. There is no tool, database, or background worker. Opted-in repos get `R-retrospective` warnings on new or modified `IMPLEMENTED` plans without that section, against `HEAD` by default or `--diff-base REV`. |


## License

MIT. See [LICENSE](LICENSE).
