# rstack

Agent skills that plan, build, and review a goal until it is delivered. Skills hold the guidance; scripts check what a script can.

## Quick start

Paste this into your agent. Use `base` for the current agent or `orca` or `t3-code` to use separate agents for execution and review.

```text
Set up rstack in this agent. Workflow: base.
Models: Planning claude/claude-opus-5-6/medium, Execution codex/gpt-6-luna, Review follow-execution.

I authorize you to install and enable the missing skills below at user scope
for the current agent in base mode or the selected agents in orca or t3-code mode.
Reuse existing installations. Ask before changing repository instructions.

1. In orca or t3-code mode, resolve the workflow models and their hosts first. Run
   rtk --version on the audit shell and each role host. If RTK is missing, show the official
   install option and ask before installing it.
2. Install rstack-standardize-agent-behavior, rstack-changes-model,
   rstack-pr-handoff, rstack-sequence-diagram, rstack-minimal-design-docs,
   rstack-retrospective-memory, rstack-modernize, rstack-sandbox, rstack-triage, rstack-proof, rstack-record, rstack-finish, and 5-why from https://github.com/freeskys/rstack
   with the Skills CLI. Also install rstack-change-orchestrator. In orca and t3-code
   modes install rstack-standardize-agent-behavior-with-orca, which includes the shared gate script.
   In t3-code mode also install rstack-standardize-agent-behavior-with-t3-code.
3. Install Superpowers from https://github.com/obra/superpowers and core Ponytail from
   https://github.com/DietrichGebert/ponytail, using each agent's installer or the Skills CLI.
   Install the required domain-modeling, codebase-design, retro, and writing-for-agents
   skills from https://github.com/mattpocock/skills with their bundled references.
4. In orca mode, install orca-cli and orchestration from https://github.com/stablyai/orca.
   In t3-code mode, set up the local server and CLI using https://t3.codes/docs/install.
5. Verify that the current agent or selected worker agents can discover the installed skills.
   In base mode, run the global-only audit for the current agent.
   In orca mode, run the Orca preflight and report installed skills, the static
   audit, and live runtime readiness separately. Report anything you cannot verify,
   including a permission dialog or a required restart.
   In t3-code mode, run the T3 Code preflight and report project and provider readiness.
6. If a Models line is present, run rstack-changes-model with those roles: skip
   its questions, check each against its catalog (and the launch check in orca mode),
   and save them to this repository's AGENTS.md. The line approves that edit. Report
   each role saved or rejected.
7. In orca or t3-code mode, use rstack-change-orchestrator to save the selected
   choice if I have authorized editing the repository's instructions.
```

Delete the `Models:` line to keep the defaults. Each role is `harness/model/effort`.

Or install the skills yourself with Node.js 22.20 or later:

```sh
npx skills@latest add freeskys/rstack --global --skill '*' \
  --agent claude-code codex opencode antigravity pi kilo grok
```

Use `--project` instead of `--global` for one project. Start a new session if the skills do not appear.

## How a goal is delivered

Every change goes through all of these stages. A stage with nothing to act on is reported as omitted, with the reason.

| Stage | What happens | Skill |
| --- | --- | --- |
| Design | A short design doc. A small, settled change needs none. | [`rstack-minimal-design-docs`](skills/rstack-minimal-design-docs/SKILL.md) |
| Plan | Each task gets a `Done when` list and a priority: `Launch` now, or `Later` when you choose it. Every written spec and plan has a sequence diagram. | [`rstack-sequence-diagram`](skills/rstack-sequence-diagram/SKILL.md) |
| Build | One worker per task, or the agent itself, inside the files the task allows. | [`rstack-changes-model`](skills/rstack-changes-model/SKILL.md) |
| Agree on the review | Before coding, the review model lists how it will try to break each task. The executor and the reviewer get the same list, and a script refuses anything else in the review brief. | [`rstack-standardize-agent-behavior`](skills/rstack-standardize-agent-behavior/SKILL.md#agree-on-the-review-before-coding) |
| Review | A fresh reviewer answers fixed questions, and a script works out the verdict. Critical and High block. Medium and Low are deferred. | [`rstack-triage`](skills/rstack-triage/SKILL.md) |
| Fix once | A second review checks the fixes. If something still blocks, you choose: ship, fix again, or postpone. | [`rstack-proof`](skills/rstack-proof/SKILL.md) |
| Learn | Lessons go into the plan, and the feature record is closed. | [`rstack-retrospective-memory`](skills/rstack-retrospective-memory/SKILL.md), [`rstack-finish`](skills/rstack-finish/SKILL.md) |
| Update | An open PR whose base has moved is brought up to date. | [`rstack-modernize`](skills/rstack-modernize/SKILL.md) |
| Deliver | The reviewed change becomes a PR for you to merge. | [`rstack-pr-handoff`](skills/rstack-pr-handoff/SKILL.md) |

A task is accepted only when its review, changed files, and checks all pass for the same commit. Orca and T3 Code workflows use the same gate script. Nothing is pushed, opened, or merged without your authorization.

The agent works on its own between your approval and delivery. It asks only when a decision, a capability, or an authorization is missing. For queued work, see [unattended execution](skills/rstack-standardize-agent-behavior/SKILL.md#optional-unattended-execution).

## Standardize agent behavior

Call a skill with `/name` in Claude Code and Kilo Code, `$name` in Codex, and `/skill:name` in Pi. Elsewhere, ask for it by name.

| Skill | What it does |
| --- | --- |
| [`rstack-standardize-agent-behavior`](skills/rstack-standardize-agent-behavior/SKILL.md) | Audits the agent setup and repository rules. |
| [`rstack-standardize-agent-behavior-with-orca`](skills/rstack-standardize-agent-behavior-with-orca/SKILL.md) | Adds the Orca workflow to that audit. |
| [`rstack-change-orchestrator`](skills/rstack-change-orchestrator/SKILL.md) | Shows the current orchestrator and saves a choice of Orca or T3 Code for the repository. |
| [`rstack-standardize-agent-behavior-with-t3-code`](skills/rstack-standardize-agent-behavior-with-t3-code/SKILL.md) | Runs executors and reviewers in local T3 Code threads. |
| [`/rstack-changes-model`](skills/rstack-changes-model/SKILL.md) | Sets the model for planning, execution, and review, and starts workers. |
| [`rstack-sandbox`](skills/rstack-sandbox/SKILL.md) | Checks for a local Docker sandbox before work starts. |

## Checks a script decides

These need `python3` and `git`.

| Skill | What it does |
| --- | --- |
| [`rstack-triage`](skills/rstack-triage/SKILL.md) | Works out severity, verdict, and origin from the reviewer's answers, and counts over saved reviews how often the first one passed. |
| [`rstack-proof`](skills/rstack-proof/SKILL.md) | Shows that a fix's test fails without it, and whether a check result still counts. |
| [`rstack-record`](skills/rstack-record/SKILL.md) | Keeps decisions, known bugs, and your checklist in one record per feature. |
| [`rstack-finish`](skills/rstack-finish/SKILL.md) | Closes that record, and refuses while something is still open. |

## Learn from what got through

| Skill | What it does |
| --- | --- |
| [`5-why`](skills/5-why/SKILL.md) | Finds what let a problem past the plan, the checks, or a review, and one change that stops the next one. |

## Required Matt Pocock skills

Superpowers owns planning, execution, and review. Use these within it:

| Skill | When to use it |
| --- | --- |
| [`domain-modeling`](https://github.com/mattpocock/skills/tree/main/skills/engineering/domain-modeling) | A domain term, state, or invariant would change behavior or an acceptance check. |
| [`codebase-design`](https://github.com/mattpocock/skills/tree/main/skills/engineering/codebase-design) | Planning needs a material interface or module-boundary choice. |
| [`retro`](https://github.com/mattpocock/skills/tree/main/skills/engineering/retro) | You ask to look into friction in a session after delivery. |
| [`writing-for-agents`](https://github.com/mattpocock/skills/tree/main/skills/productivity/writing-for-agents) | `retro` calls it. Superpowers writing-skills owns skill edits. |

## License

MIT. See [LICENSE](LICENSE).
