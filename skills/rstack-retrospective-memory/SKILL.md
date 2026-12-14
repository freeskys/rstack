---
name: rstack-retrospective-memory
description: Use when the user invokes rstack-retrospective-memory to toggle the repository's retrospective memory rule.
---

# Toggle retrospective memory

The invocation authorizes toggling this rule in the current repository's `AGENTS.md`. Read the file first. If it is missing, report the blocker without creating it. Look for the exact standalone marker below, including inside code fences. If a marker occurs inside a code fence, stop and ask the user to resolve it: the audit also treats that marker as enabled.

- **Marker absent:** If an unmarked or differently marked instruction already covers this rule, report the conflict and ask the user how to proceed; do not duplicate it. Otherwise add the following block under the existing heading whose title starts `Plans and Specs`, or create `## Plans and Specs` at the end. Report **enabled**.
- **Marker present once:** If another instruction also covers this rule, stop and ask the user how to proceed; removing this block alone would not disable it. Otherwise remove the marker and the single rule paragraph immediately following it only if the block exactly matches the canonical block below; preserve all other content. If the block differs or is ambiguous, stop and ask the user how to handle the modified rule. Report **disabled**.
- **Multiple markers:** Stop and report the ambiguity; do not edit.

```markdown
<!-- rstack:superpowers-retrospectives -->
When a plan's Status becomes IMPLEMENTED, append `## Retrospective` to the plan: what worked, what didn't work (required; write "Nothing notable" only if true), and gotchas, in under 150 words. Record facts about the system only; personal preferences and local-machine quirks belong in your own harness memory. Never include secrets, tokens, or customer data. In Orca, the coordinator writes it once, after every task passes review. Before writing a new plan, search `docs/superpowers/plans/` for `## Retrospective` sections whose plan's `Files:` touch the same service or folder first, then folders that changed together with it in past plans, then shared folders such as `libs/` or `infra/`. Read at most three, and none if none match. Note each one's date; older advice may be stale.
```

After editing, read back `AGENTS.md` and confirm the marker is present exactly once when enabled, absent when disabled, and unrelated text is preserved. Report the resulting state and file path. Do not change other files or commit unless asked.
