---
name: rstack-sequence-diagram
description: Use when the user invokes rstack-sequence-diagram to toggle the repository's sequence diagram rule.
---

# Toggle sequence diagram

The invocation authorizes toggling this rule in the current repository's `AGENTS.md`. Read the file first. If it is missing, report the blocker without creating it. Look for the exact standalone marker below, including inside code fences. If a marker occurs inside a code fence, stop and ask the user to resolve it: the audit also treats that marker as enabled.

- **Marker absent:** If an unmarked or differently marked instruction already covers this rule, report the conflict and ask the user how to proceed; do not duplicate it. Otherwise add the following block under the existing heading whose title starts `Plans and Specs`, or create `## Plans and Specs` at the end. Report **enabled**.
- **Marker present once:** If another instruction also covers this rule, stop and ask the user how to proceed; removing this block alone would not disable it. Otherwise remove the marker and the single rule paragraph immediately following it only if the block exactly matches the canonical block below; preserve all other content. If the block differs or is ambiguous, stop and ask the user how to handle the modified rule. Report **disabled**.
- **Multiple markers:** Stop and report the ambiguity; do not edit.

```markdown
<!-- rstack:superpowers-sequence-diagrams -->
For every written spec and plan, include a `## Sequence diagram` section. During `brainstorming`, show relevant runtime interactions before presenting the spec for approval. During `writing-plans`, show execution dependencies or handoffs before plan self-review. Orca plans derive handoffs from each task's `Consumes` and `Produces` interfaces and include applicable review gates. Use a fenced `mermaid` block that starts with `sequenceDiagram`. When a sequence would add no information, keep the section and add a specific one-line `Omitted: <reason>` beneath it. For example, use `Omitted: Documentation-only change with no runtime interactions.` or `Omitted: Single-task plan with no dependencies or handoffs.` The diagram is part of the Markdown document and requires no extra skill or renderer.
```

After editing, read back `AGENTS.md` and confirm the marker is present exactly once when enabled, absent when disabled, and unrelated text is preserved. Report the resulting state and file path. Do not change other files or commit unless asked.
