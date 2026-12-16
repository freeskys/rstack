# Opt-in repository rules

## Opt-in sequence diagram rule

Offer this optional addition to the repository's `AGENTS.md` when its `Plans and Specs` guidance does not already include it. Show the proposed text and ask for approval before editing. Insert it under the existing heading whose title begins `Plans and Specs` (including a qualified title such as `## Plans and Specs — Status Tags`), or create `## Plans and Specs` if no such heading exists. If a standalone marker is already present, skip adding the rule again.

````markdown
<!-- rstack:superpowers-sequence-diagrams -->
For every written spec and plan, include a `## Sequence diagram` section. During `brainstorming`, show relevant runtime interactions before presenting the spec for approval. During `writing-plans`, show execution dependencies or handoffs before plan self-review. Orca plans derive handoffs from each task's `Consumes` and `Produces` interfaces and include applicable review gates. Use a fenced `mermaid` block that starts with `sequenceDiagram`. When a sequence would add no information, keep the section and add a specific one-line `Omitted: <reason>` beneath it. For example, use `Omitted: Documentation-only change with no runtime interactions.` or `Omitted: Single-task plan with no dependencies or handoffs.` The diagram is part of the Markdown document and requires no extra skill or renderer.
````

Example spec

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant Store
    Client->>API: request
    API->>Store: read
    Store-->>API: result
    API-->>Client: response
```

Example Orca plan

```mermaid
sequenceDiagram
    participant A as Task A
    participant Review as Review gate
    participant B as Task B
    A->>Review: produces interface A
    Review->>B: approved handoff
```

The rule is opt-in and applies only after the user approves adding it to the repository instructions. It preserves the existing choice of when to write a document and the approval handoffs owned by `brainstorming` and `writing-plans`.

## Opt-in minimal design doc rule

Offer this optional addition the same way as the sequence diagram rule: under the `Plans and Specs` heading, after showing the text and getting approval, and skipped when the marker is already present.

````markdown
<!-- rstack:superpowers-minimal-design-docs -->
During `brainstorming`, a small change that the conversation fully settled gets no spec and no plan: once the user approves the design in the conversation, build it directly with the usual tests, verification, and review. Any other spec contains only a status line, `## Goal` (what and why), `## Approaches` (the chosen one, plus one line for each rejected one), and `## Design`. Add other sections only when the work needs them.
````

Opted-in repos get `R-design-doc` warnings on new or modified specs that lack one of the three sections. Brainstorming still lays out the approaches and asks for approval before anything is built. With both rules, a spec that is written also needs `## Sequence diagram`.

## Opt-in retrospective memory rule

Offer this optional addition the same way as the sequence diagram rule: under the `Plans and Specs` heading, after showing the text and getting approval, and skipped when the marker is already present.

````markdown
<!-- rstack:superpowers-retrospectives -->
When a plan's Status becomes IMPLEMENTED, append `## Retrospective` to the plan: what worked, what didn't work (required; write "Nothing notable" only if true), and gotchas, in under 150 words. Record facts about the system only; personal preferences and local-machine quirks belong in your own harness memory. Never include secrets, tokens, or customer data. In Orca, the coordinator writes it once, after every task passes review. Before writing a new plan, search `docs/superpowers/plans/` for `## Retrospective` sections whose plan's `Files:` touch the same service or folder first, then folders that changed together with it in past plans, then shared folders such as `libs/` or `infra/`. Read at most three, and none if none match. Note each one's date; older advice may be stale.
````

Opted-in repos get `R-retrospective` warnings on new or modified plans marked IMPLEMENTED that lack `## Retrospective`. The check looks for the heading only; read the first few retrospectives yourself to judge their quality. Recall needs no tool: the agent searches the plans itself.
