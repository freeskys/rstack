# PR handoff implementation plan

> **Status: IMPLEMENTED.**

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans for this single task.

**Goal** Give users an explicit way to hand off an open GitHub PR after verification, CI, and review.

**Approved design** Add a standalone skill at the branch-finishing stage. Reuse the repository's existing implementation, verification, and review workflows. Keep the merge with the user. The skill works with base and Orca workflows.

## Global Constraints

- Explicitly request PR handoff. Apply the repository's publication rules and keep force-push and changes to existing auto-merge or queue settings separately authorized.
- Use GitHub CLI or an equivalent GitHub integration. Reuse the repository's watcher when available.

## Review Focus

- A concurrent push invalidates evidence tied to an earlier head.
- An active merge queue or auto-merge blocks further pushes until it is cleared.
- A request that withdraws readiness returns the PR to draft.
- An advisory bot cannot hold up handoff just by being pending.
- A required human approval is reported separately only when it is the sole blocker.

### Task 1. Add and document the opt-in skill

**Files**

- Create `skills/rstack-pr-handoff/SKILL.md`.
- Add installation and invocation guidance to `README.md`.

**Interfaces** Consumes the repository's branch-finishing, review, and verification guidance. Produces the discoverable `rstack-pr-handoff` skill.

- [x] Run a baseline pressure scenario with stale evidence, active auto-merge, and a request for changes. Check that ordinary branch finishing leaves a gap in how readiness is withdrawn.
- [x] Write the skill and README entry. Define the scope, exact-head checks, draft transition, and terminal verdicts.
- [x] Repeat the scenario with the skill loaded. Exercise the sole-approval case separately and run `python3 -m unittest discover -s tests`. Review the entire change before marking the plan implemented.

## Retrospective

**Worked** The baseline left the PR ready for review after pushback. The revised skill gave the agent a draft transition and a blocked verdict while auto-merge was active.

**Didn't work** The first wording paused all readiness transitions and could be read to prohibit moving to draft. The first readiness rule also left queue-only checks ambiguous. Repeated scenarios confirmed the revised wording.

**Gotchas** Queue-required branches can be ready for the user to enqueue even when merge-group checks have yet to run. The scenarios simulated GitHub state.
