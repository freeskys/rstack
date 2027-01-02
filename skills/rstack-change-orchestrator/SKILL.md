---
name: rstack-change-orchestrator
description: Use when the user wants to choose or switch between Orca and T3 Code for multi-task plan execution in a repository.
---

# Change orchestrator

Read the target repository's root `AGENTS.md`. The setting is a single line under `## Workflow orchestrator` with exactly one value: `Orca` or `T3 Code`. Show the saved value first. Without a saved value, report the current multi-task owner from the repository or inherited routing, or say it is unset.

Offer **Orca** and **T3 Code** using the agent's question tool when available. If the user already named a choice, use it directly. The choice authorizes updating this repository's instructions. Record it as follows:

```markdown
## Workflow orchestrator

T3 Code

For a plan with 2+ tasks, use the selected orchestrator's rstack skill:
`rstack-standardize-agent-behavior-with-orca` for Orca or
`rstack-standardize-agent-behavior-with-t3-code` for T3 Code.
```

Update any existing multi-task owner row in the same file to refer to `## Workflow orchestrator`. Preserve the remaining instructions and provider-specific sections. The setting selects the multi-task owner for this repository and takes effect for the next run. Keep the current orchestrator for an active run.

Re-read the file to confirm the value and report the selection. Check whether the selected skill and CLI are discoverable, and report missing prerequisites separately from the saved choice. For T3 Code, use the [T3 Code workflow](../rstack-standardize-agent-behavior-with-t3-code/SKILL.md) preflight. For Orca, use the [Orca workflow](../rstack-standardize-agent-behavior-with-orca/SKILL.md) preflight. Switching the setting does not launch workers.
