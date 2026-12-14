---
name: rstack-minimal-design-docs
description: Use when the user invokes rstack-minimal-design-docs to toggle the repository's minimal design docs rule.
---

# Toggle minimal design docs

The invocation authorizes toggling this rule in the current repository's `AGENTS.md`. Read the file first. If it is missing, report the blocker without creating it. Look for the exact standalone marker below, including inside code fences. If a marker occurs inside a code fence, stop and ask the user to resolve it: the audit also treats that marker as enabled.

- **Marker absent:** If an unmarked or differently marked instruction already covers this rule, report the conflict and ask the user how to proceed; do not duplicate it. Otherwise add the following block under the existing heading whose title starts `Plans and Specs`, or create `## Plans and Specs` at the end. Report **enabled**.
- **Marker present once:** If another instruction also covers this rule, stop and ask the user how to proceed; removing this block alone would not disable it. Otherwise remove the marker and the single rule paragraph immediately following it only if the block exactly matches the canonical block below; preserve all other content. If the block differs or is ambiguous, stop and ask the user how to handle the modified rule. Report **disabled**.
- **Multiple markers:** Stop and report the ambiguity; do not edit.

```markdown
<!-- rstack:superpowers-minimal-design-docs -->
During `brainstorming`, a small change that the conversation fully settled gets no spec and no plan: once the user approves the design in the conversation, build it directly with the usual tests, verification, and review. Any other spec contains only a status line, `## Goal` (what and why), `## Approaches` (the chosen one, plus one line for each rejected one), and `## Design`. Add other sections only when the work needs them.
```

After editing, read back `AGENTS.md` and confirm the marker is present exactly once when enabled, absent when disabled, and unrelated text is preserved. Report the resulting state and file path. Do not change other files or commit unless asked.
