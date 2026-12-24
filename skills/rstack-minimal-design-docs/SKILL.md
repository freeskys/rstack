---
name: rstack-minimal-design-docs
description: Use when a repository's AGENTS.md lacks the required minimal design docs rule, the audit reports it missing, or the user invokes rstack-minimal-design-docs.
---

# Add the minimal design docs rule

Every repository that uses rstack carries this rule. The invocation authorizes adding it to the current repository's `AGENTS.md`; when the audit led here instead, show the text and ask first. Read the file first. If it is missing, report the blocker without creating it. Look for the exact standalone marker below, including inside code fences. If a marker occurs inside a code fence, stop and ask the user to resolve it: the audit also treats that marker as present.

- **Marker absent:** If an unmarked or differently marked instruction already covers this rule, report the conflict and ask the user how to proceed; do not duplicate it. Otherwise add the following block under the existing heading whose title starts `Plans and Specs`, or create `## Plans and Specs` at the end. Report **added**.
- **Marker present once:** Change nothing. Report **in place**, and any difference from the block below.
- **Multiple markers:** Stop and report the ambiguity; do not edit.

```markdown
<!-- rstack:superpowers-minimal-design-docs -->
During `brainstorming`, a small change that the conversation fully settled gets no spec and no plan: once the user approves the design in the conversation, build it directly with the usual tests, verification, and review. Any other spec contains only a status line, `## Goal` (what and why), `## Approaches` (the chosen one, plus one line for each rejected one), and `## Design`. Add other sections only when the work needs them.
```

After editing, read back `AGENTS.md` and confirm the marker is present exactly once and unrelated text is preserved. Report the resulting state and file path. Do not change other files or commit unless asked.
