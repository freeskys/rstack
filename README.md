# rstack

Agent skills from my own setup.

## Quick start

Paste this into Claude Code, Codex, OpenCode, Antigravity, Pi, Kilo Code, or Grok Build. Use `base` for the current agent, or `orca` for the agents that run planning, execution, and review.

```text
Set up rstack in this agent. Workflow: base.
Models: Planning claude/claude-opus-5-6/medium, Execution codex/gpt-6-luna, Review follow-execution.

I authorize you to install and enable the missing skills below at user scope
for the current agent in base mode, or the selected Orca agents in orca mode.
Reuse existing installations. Ask before changing repository instructions.

1. In orca mode, resolve the workflow models and their hosts first. Run rtk --version
   on the audit shell and each Orca role host. If RTK is missing, show the official
   install option and ask before installing it.
2. Install rstack-standardize-agent-behavior, rstack-changes-model,
   rstack-pr-handoff, rstack-sequence-diagram, rstack-minimal-design-docs, and
   rstack-retrospective-memory, rstack-sandbox, rstack-triage, rstack-proof, rstack-record, and rstack-finish from https://github.com/freeskys/rstack
   with the Skills CLI. In orca mode, also install rstack-standardize-agent-behavior-with-orca.
3. Install Superpowers from https://github.com/obra/superpowers and core Ponytail from
   https://github.com/DietrichGebert/ponytail, using each agent's installer or the Skills CLI.
   Install the required domain-modeling, codebase-design, retro, and writing-for-agents
   skills from https://github.com/mattpocock/skills with their bundled references.
4. In orca mode, install orca-cli and orchestration from https://github.com/stablyai/orca.
5. Verify the current agent or selected Orca agents can discover the installed skills.
   In base mode, run the global-only audit for the current agent.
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

One skill: `--skill rstack-changes-model` or `--skill rstack-standardize-agent-behavior`. The Orca audit needs both audit skills. Reviews and worker starts use `rstack-triage`, fixes and merge gates use `rstack-proof`, and `rstack-finish` needs `rstack-record`. The validator ships with the base skill.

## Install for OpenCode

Install all rstack skills for the current project from that project's directory:

```sh
npx skills@latest add freeskys/rstack --project --agent opencode --skill '*'
```

For all projects, use user-level scope instead:

```sh
npx skills@latest add freeskys/rstack --global --agent opencode --skill '*'
```

The Skills CLI may use the shared `.agents/skills` location, which OpenCode discovers alongside its own `.opencode/skills` directory. Global equivalents are `~/.agents/skills` and `~/.config/opencode/skills`. Ask OpenCode to use a skill by name; check its available skill list in a new session if discovery is unclear. To install from a local checkout, replace `freeskys/rstack` with the checkout's path.

## Standardize agent behavior

After installing the skills, use `/name` in Claude Code or Kilo Code, `$name` in Codex, and `/skill:name` in Pi. In OpenCode, Antigravity, or Grok Build, ask the agent to use the skill by name. The same conventions apply to the optional skills below.

| Claude Code / Kilo Code | Codex | What happens |
| --- | --- | --- |
| [`/rstack-standardize-agent-behavior`](skills/rstack-standardize-agent-behavior/SKILL.md) | `$rstack-standardize-agent-behavior` | Audits the agent setup and repository conventions, and reports what needs attention. |
| [`/rstack-standardize-agent-behavior-with-orca`](skills/rstack-standardize-agent-behavior-with-orca/SKILL.md) | `$rstack-standardize-agent-behavior-with-orca` | Audits the base setup and Orca workflow, including runtime readiness for coordinating multi-task plans. |
| [`/rstack-changes-model`](skills/rstack-changes-model/SKILL.md) | `$rstack-changes-model` | Lets you set up or change the harness, model, and effort for planning, execution, and review. |

## How a goal is delivered

The aim is to deliver what the goal asks for, not a review without findings.

1. **Plan:** each task gets a `Done when` list of 1 to 7 results and a priority. `Launch` tasks are built now. `Later` tasks wait until you choose them.
2. **Build:** one worker per task, inside the files its brief allows.
3. **Review:** a fresh reviewer answers fixed questions, and a script works out the severity and the verdict. Critical and High findings block. Medium and Low go on one deferred list. Problems older than the change stay outside it.
4. **Fix once:** each fix needs a receipt that its test fails without it, or a reason for having none. The second review checks those fixes. After that you choose: ship, fix again, or postpone.
5. **Accept:** the task counts as done when its review, changed files, and checks all pass for the same commit.
6. **Finish:** decisions, deferred bugs, and your own steps go into one record for the feature.

The skills hold the guidance, and scripts check the mechanical facts. A script cannot judge a design, or tell whether you really said the words quoted in a brief.

## Independent execution

Once the spec is approved and execution is authorized, the agent owns implementation, verification, one round of blocking review fixes, and its re-review through the authorized delivery point. If something still blocks after that, the agent asks you to choose: ship, fix again, or postpone. The agent resolves reversible decisions and recoverable failures without routine approvals. If a material decision, required capability, or authorization is missing, the agent preserves the evidence, continues any independent work, and reports the blocker. Publication follows the authorization given with the task.

### Background or queued work

Opt in from the task prompt or the target repository's `AGENTS.md`. An approved GitHub issue can serve as the spec and plan if the repository chooses it.

| Define | What to include |
| --- | --- |
| Approval and queue | Who approves, how the agent verifies approval, and how work is queued. A label or completed form alone is not approval. |
| Task | Goal, design, scope, steps, acceptance criteria, checks, and resolved blockers. |
| Boundaries | Allowed actions and how to handle untrusted issue content. A restricted write gate is optional. |
| Blockers and resume | Where to save progress and checks, how to report a blocker, and when to resume after a decision or quota reset. |

Use mechanisms your environment actually supports. If approval cannot be verified or a required decision is missing, stop and report the blocker. Rstack provides guidance; it does not create the scheduler, approval check, notifications, or write gate. See [standardize agent behavior](skills/rstack-standardize-agent-behavior/SKILL.md#optional-unattended-execution) for the profile.

Audit reports distinguish static checks from live discovery, launch compatibility, and end-to-end execution. [PR handoff](skills/rstack-pr-handoff/SKILL.md#verify-and-follow-through) explains the race between checking the reviewed commit and marking a PR ready.

## Docker sandboxes

Run the [`rstack-sandbox` preflight](skills/rstack-sandbox/SKILL.md) before execution, with or without Orca. Its `tools/detect-sbx.sh` checks `sbx --version` and `sbx --no-input ls --quiet`, then reports `sbx=ready`, `sbx=unusable <reason>`, or `sbx=absent`. Prefer a private `--clone` for supported tasks when the sandbox is ready. Use the host fallback only when authorized, with the destructive command guard on. This workflow uses [local Docker Sandboxes](https://docs.docker.com/sandboxes-cli/get-started/).

## Checks a script decides

These skills work alone and inside the other workflows. They need `python3` and `git`.

| Claude Code / Kilo Code | Codex | What it does |
| --- | --- | --- |
| [`/rstack-triage`](skills/rstack-triage/SKILL.md) | `$rstack-triage` | Works out the severity of findings and the verdict of a review from answered questions. |
| [`/rstack-proof`](skills/rstack-proof/SKILL.md) | `$rstack-proof` | Shows that a fix's tests fail without it, and whether an earlier check result still counts. |
| [`/rstack-record`](skills/rstack-record/SKILL.md) | `$rstack-record` | Keeps one record per feature while the work goes on: decisions, known bugs, your checklist, and what nobody checked. |
| [`/rstack-finish`](skills/rstack-finish/SKILL.md) | `$rstack-finish` | Closes the record when the whole goal is done, and refuses while something is still open. |

Two other skills bring scripts that rely on these. In Orca workflows they run at the start and the end of each task:

| Script | What it refuses |
| --- | --- |
| [`start_worker.py`](skills/rstack-changes-model/SKILL.md#start-and-recover-workers) | An incomplete brief, a fix list that differs from the triage, and a review round that starts the count again. |
| [`gate_resolve.py`](skills/rstack-standardize-agent-behavior-with-orca/SKILL.md) | Accepting a task whose review, changed files, or checks do not pass for the exact commit. |

## Optional workflow skills and rules

| Claude Code / Kilo Code | Codex | What it does |
| --- | --- | --- |
| [`/rstack-modernize`](skills/rstack-modernize/SKILL.md) | `$rstack-modernize` | Assesses an existing PR and updates its branch when it still fits. |
| [`/rstack-pr-handoff`](skills/rstack-pr-handoff/SKILL.md) | `$rstack-pr-handoff` | Implements an approved plan, gets independent review, and opens a PR for your merge. |
| [`/rstack-sequence-diagram`](skills/rstack-sequence-diagram/SKILL.md) | `$rstack-sequence-diagram` | Toggles sequence diagrams for specs and plans. |
| [`/rstack-minimal-design-docs`](skills/rstack-minimal-design-docs/SKILL.md) | `$rstack-minimal-design-docs` | Toggles minimal design docs for small changes. |
| [`/rstack-retrospective-memory`](skills/rstack-retrospective-memory/SKILL.md) | `$rstack-retrospective-memory` | Toggles retrospectives for completed plans. |

## Required Matt Pocock skills

Install these skills for both base and Orca workflows. Use each skill when its trigger applies within the existing workflow. Superpowers owns planning, execution, and review. Ponytail keeps changes scoped to the approved outcome, and RTK handles routine shell output. Keep decisions in the existing brief or plan and continue once the material uncertainty is resolved. Resolve reversible choices from the code, tests, or a small experiment. Ask only when an unresolved decision materially changes the outcome, scope, or authorization.

| Skill | When to use it and what to deliver |
| --- | --- |
| [`domain-modeling`](https://github.com/mattpocock/skills/tree/main/skills/engineering/domain-modeling) | Use within planning when a domain term, state, or invariant would change behavior or an acceptance check. Use concrete examples and code to settle it. Update the glossary or record an ADR only when the decision warrants a durable record and the edit is in scope. |
| [`codebase-design`](https://github.com/mattpocock/skills/tree/main/skills/engineering/codebase-design) | Use within planning for a material interface or module-boundary choice. Prefer the smallest design that covers the approved behavior and can be tested through its normal entry point. Keep unrelated refactoring outside the task. |
| [`retro`](https://github.com/mattpocock/skills/tree/main/skills/engineering/retro) | Use after delivery when asked to investigate friction in a session. Report evidence-backed suggestions for future runs and reuse existing checks or guidance when possible. The completed-plan retrospective follows the repository's own rule. |
| [`writing-for-agents`](https://github.com/mattpocock/skills/tree/main/skills/productivity/writing-for-agents) | Use as the writing reference called by `retro`. Superpowers writing-skills owns skill edits. |

For issue intake, keep using the repository's approval and queue rules. Verify the claim, reuse resolved answers, and carry observable acceptance criteria into the existing task brief. An agent-ready label alone does not authorize implementation.

## License

MIT. See [LICENSE](LICENSE).
