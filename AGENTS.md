# AGENTS.md

rstack is a set of agent skills that standardize coding-agent behavior across harnesses. Skills live in `skills/`, their tests in `tests/`, and plans and specs in `docs/superpowers/`.

## Task completion

- Establish the goal, scope, and observable acceptance criteria from the request and repository context. Use the feature's normal entry point to verify the requested behavior when feasible.
- Once the spec is approved and execution is authorized, own implementation, verification, one round of blocking review fixes, and its re-review through delivery without routine human approvals. Progress updates do not pause execution.
- Run the [Docker Sandbox preflight](skills/rstack-sandbox/SKILL.md) before execution to select the execution environment.
- Resolve reversible implementation choices using existing conventions or a small experiment. Escalate unresolved decisions that materially change the user-facing outcome, scope, or authorization. Follow the repository's approval and review requirements.
- Work through in-scope failures and [blocking review findings](skills/rstack-triage/SKILL.md). Defer advisory findings. Stop when the acceptance criteria and required checks and reviews pass. Keep cleanup tied to a concrete need in the requested change.
- Report the evidence, consequential assumptions, and any checks you could not complete. If a blocker remains after reasonable in-scope recovery, state what remains and what would unblock it.

Use the [required Matt Pocock skills](README.md#required-matt-pocock-skills) when their listed triggers apply. Follow the existing stage owners and approval requirements.

## Testing

Run `python3 -m unittest discover -s tests`.

## Plans and Specs — Status Tags

Every plan and spec in `docs/superpowers/` has `> **Status: NOT IMPLEMENTED.**`, `> **Status: IN PROGRESS.**` or `> **Status: IMPLEMENTED.**` directly under its title.

<!-- rstack:superpowers-sequence-diagrams -->
For every written spec and plan, include a `## Sequence diagram` section. During `brainstorming`, show relevant runtime interactions before presenting the spec for approval. During `writing-plans`, show execution dependencies or handoffs before plan self-review. Orca plans derive handoffs from each task's `Consumes` and `Produces` interfaces and include applicable review gates. Use a fenced `mermaid` block that starts with `sequenceDiagram`. When a sequence would add no information, keep the section and add a specific one-line `Omitted: <reason>` beneath it. For example, use `Omitted: Documentation-only change with no runtime interactions.` or `Omitted: Single-task plan with no dependencies or handoffs.` The diagram is part of the Markdown document and requires no extra skill or renderer.

<!-- rstack:superpowers-minimal-design-docs -->
For a small change fully settled in conversation, implement it directly as one task once the user approves the design. Run the applicable tests, verification, and review. For larger changes, write a spec with a status line, `## Goal`, `## Approaches`, and `## Design`. Add sections where the work needs them.

<!-- rstack:superpowers-retrospectives -->
When a plan's Status becomes IMPLEMENTED, append `## Retrospective` to the plan: what worked, what didn't work (required; write "Nothing notable" only if true), and gotchas, in under 150 words. Record facts about the system only; personal preferences and local-machine quirks belong in your own harness memory. Never include secrets, tokens, or customer data. In Orca, the coordinator writes it once, after every task passes review. Before writing a new plan, search `docs/superpowers/plans/` for `## Retrospective` sections whose plan's `Files:` touch the same service or folder first, then folders that changed together with it in past plans, then shared folders such as `libs/` or `infra/`. Read at most three, and none if none match. Note each one's date; older advice may be stale.
