# Required repository rules

## Sequence diagram rule

Every repository that uses rstack carries this rule and the two after it. The audit fails with `R-required-rules` when a marker is missing. Propose this addition to the repository's `AGENTS.md` when its `Plans and Specs` guidance does not already include it. Show the proposed text and ask for approval before editing. Insert it under the existing heading whose title begins `Plans and Specs` (including a qualified title such as `## Plans and Specs — Status Tags`), or create `## Plans and Specs` if no such heading exists. If a standalone marker is already present, skip adding the rule again.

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

Editing the repository instructions still needs the user's approval. A changed spec or plan without the section fails `R-sequence-diagram`. The rule preserves the existing choice of when to write a document and the approval handoffs owned by `brainstorming` and `writing-plans`.

## Minimal design doc rule

Propose this addition the same way as the sequence diagram rule: under the `Plans and Specs` heading, after showing the text and getting approval, and skipped when the marker is already present.

````markdown
<!-- rstack:superpowers-minimal-design-docs -->
During `brainstorming`, a small change that the conversation fully settled gets no spec and no plan: once the user approves the design in the conversation, build it directly with the usual tests, verification, and review. Any other spec contains only a status line, `## Goal` (what and why), `## Approaches` (the chosen one, plus one line for each rejected one), and `## Design`. Add other sections only when the work needs them.
````

A new or modified spec that lacks one of the three sections fails `R-design-doc`. Brainstorming still lays out the approaches and asks for approval before anything is built. A spec that is written also needs `## Sequence diagram`.

## Retrospective memory rule

Propose this addition the same way as the sequence diagram rule: under the `Plans and Specs` heading, after showing the text and getting approval, and skipped when the marker is already present.

````markdown
<!-- rstack:superpowers-retrospectives -->
When a plan's Status becomes IMPLEMENTED, append `## Retrospective` to the plan: what worked, what didn't work (required; write "Nothing notable" only if true), and gotchas, in under 150 words. Record facts about the system only; personal preferences and local-machine quirks belong in your own harness memory. Never include secrets, tokens, or customer data. In Orca, the coordinator writes it once, after every task passes review. Before writing a new plan, search `docs/superpowers/plans/` for `## Retrospective` sections whose plan's `Files:` touch the same service or folder first, then folders that changed together with it in past plans, then shared folders such as `libs/` or `infra/`. Read at most three, and none if none match. Note each one's date; older advice may be stale.
````

A new or modified plan marked IMPLEMENTED that lacks `## Retrospective` fails `R-retrospective`. The check looks for the heading only; read the first few retrospectives yourself to judge their quality. Recall needs no tool: the agent searches the plans itself.

## Orca worker rules

The Orca audit (`--with-orca`) warns with `R-worker-rules` when `AGENTS.md` lacks this marker. Workers load `AGENTS.md` but never the coordinator's skill, so these rules reach them only from there. Offer the text the same way as the sequence diagram rule: after showing it and getting approval, under a `## Worker rules` heading, skipped when the marker is already present. Adjust the coordinator-only file list to the repository.

````markdown
<!-- rstack:orca-worker-rules -->
When you are a dispatched Orca worker, these rules apply on top of your task.
- Scratch resources: give each database or container a unique name, create it yourself, and touch only what you created. Use a new database name per run instead of drop and recreate, `docker run --rm`, and `docker stop <literal name>` to remove that container. A command guard stops `docker rm -f` for approval. Run mutation or revert checks on a copy outside the checkout, never with `git checkout`, `git restore`, or `git stash`. Leave your scratch files where they are and name their folder in `worker_done`: a command guard stops a cleanup that deletes folders or uses variables in paths, and nobody is there to approve it.
- Coordinator-only files: do not edit CI workflows, plan or spec status tags, ratchet or baseline files, or allowlists. Say in `worker_done` which of them need a change.
- Change files with your file-editing tool, not with a script or heredoc in a shell command. The command guard reads the whole command, so SQL or deletion text inside the edit stops it for approval.
- A command guard may stop you on a prompt only a person can answer. Raise it once with the command, then continue other work.
- `worker_done` states the exact commit, the checks you ran with their outcome, what you removed or retained, and what you did not verify. Keep the text `rm -rf` out of the body. For cross-repository work, report check scope and outcome for each repository.
````
