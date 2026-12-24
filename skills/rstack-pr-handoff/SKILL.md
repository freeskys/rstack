---
name: rstack-pr-handoff
description: Use when a finished change is ready to be delivered through a GitHub pull request, when explicitly invoked, or when the user asks you to implement work and open a GitHub pull request, or get a pull request ready for them to merge.
---

# PR handoff

Own the work through verification, review, and required CI. Leave the merge to the user.

## Scope and publication

- This is the required delivery stage in a repository that takes PRs. When the user has not asked for a PR or a push yet, finish the verification and review, then ask before publishing.
- Apply the repository's workflow and permissions. An explicit handoff request covers committing the requested change, a normal push to its task branch, and creating or updating its PR where repository rules allow. Follow repository rules for force-push and get separate authorization before changing existing auto-merge or merge queue settings unless already authorized. Never merge, enable auto-merge, enqueue the PR, push to the default branch, or bypass branch protection.
- Identify the repository, PR or task branch, and intended base. For an existing PR, check live state, auto-merge, and queue membership when taking ownership, before each push or transition to ready for review, and at handoff. If auto-merge is active, the PR is queued, or either state cannot be confirmed, pause pushes and transitions to ready for review. Clear active settings only with authorization and verify the result. If someone else closes or merges the PR, report its observed state and stop.
- If the user requests changes that withdraw readiness, clear the ready status by converting the open PR to draft as soon as permissions allow. Use `gh pr ready <PR> --undo` or the GitHub integration. If the transition fails or is disallowed, report that the PR is still ready for review and treat the failed transition as a blocker. Restore ready-for-review status after resolving the request and verifying and reviewing the revised head. Then wait for any checks or reviews that run only on ready PRs.

## Implement and submit

For new implementation, start from the user's approved Superpowers design and its self-reviewed plan. A small change settled in the conversation has neither, and an existing PR handoff need not create them. If the design is approved and the user authorized delivery through a PR, self-review the plan and start execution without a second plan-approval question when it introduces no material decision outside that design. Follow the repository's execution workflow. Pause for an unresolved material decision, a conflicting repository rule, or an unavailable required capability; explain the blocker.

Use the repository's verification and review workflow. Before pushing or opening a PR, obtain an explicit passing verdict from an independent reviewer on the exact final changes, including integration across tasks. Fix blocking findings, rerun affected checks, and obtain a passing re-review, within the [limit of one fix round](../rstack-triage/SKILL.md#later-reviews). If independent review is unavailable, report the blocker and do not submit the PR. Record the reviewed base and commit or exact working tree and checks. The committed tree must match what passed review. The one exception is a later commit that `git diff --name-only <reviewed-commit> HEAD` shows to change only the plan, the spec, and the feature record. If the base moves, follow [rstack-modernize](../rstack-modernize/SKILL.md). If the changes move, refresh affected checks and review before submission.

The user has already selected PR delivery: follow the branch-finishing stage without asking its branch-choice menu again. Reuse a recorded passing full-suite result when it covers the same unchanged tree and relevant environment, which a [receipt](../rstack-proof/SKILL.md) can show; rerun it when they change or repository rules require it. Commit and push the reviewed changes and open or update the PR with a short summary, verification evidence, and a link to the [feature record](../rstack-record/SKILL.md) when there is one. Never treat a successful reviewer dispatch as a passing verdict.

## Verify and follow through

1. Record the base and exact head covered by local checks and review.
2. Monitor required CI and required reviewers, including configured review bots the repo requires. Use one PR watcher for check and review events when available. Otherwise use a single `gh pr checks <PR> --required --watch` for CI, then use the repository's review notification path or spaced status reads for outstanding reviews. Inspect new findings and failing checks when they arrive. Fix actionable blockers in scope. Advisory feedback alone does not make a pending review a requirement. Re-verify and re-review affected changes when fixes, rebases, or concurrent pushes change the diff. The limit of one fix round holds here too. Refresh evidence against the new head and preserve collaborators' commits.
3. Before handoff, refresh the live PR and compare its head and base with the evidence. For example, use `gh pr view <PR> --json url,state,isDraft,headRefOid,baseRefOid,mergeable,mergeStateStatus,reviewDecision,autoMergeRequest` and read `PullRequest.isInMergeQueue` via [GitHub GraphQL](https://docs.github.com/en/graphql/reference/pulls). Confirm mergeability, applicable branch rules, and current required checks and reviews for the PR head. Re-read the head and base after gathering check and review evidence. If either moved, refresh affected evidence before deciding. Resolve pending or unknown required state as far as possible.

A head comparison followed by a separate ready-for-review transition is not atomic: another push can land between them or after promotion. When the host supports a conditional transition, bind it to the reviewed commit. Otherwise do not claim the transition proves the live head was reviewed; follow the repository’s publication policy, keep the PR in draft when the guarantee is required, and ask for human action if necessary. Re-read the head after the transition and before handoff; if it moved, return to draft when authorized, refresh checks and review, and report any failed transition. For merge, use repository protections or a commit-bound check and a conditional merge where available; a human comparison alone cannot prevent a later push.

## Hand back the PR

- **Ready to merge** — The PR is open, ready for review, and eligible for the user's merge action under the repo's rules. Verification, required checks, and required reviews cover the live head, and auto-merge and queue membership are both off. If the branch requires a queue, confirm the PR is eligible to enter it. Tell the user to enqueue it and identify any checks that run only after enqueueing.
- **Waiting for required human approval** — The PR is open and ready for review, with required human approval confirmed as the sole remaining condition.
- **Blocked** — Give the observed blocker, what you tried, and the next action needed. Include unknown required state, unresolved requests for changes, or any inability to confirm the PR is safe to hand back.

Stop any watcher before the final report or asking for a decision you need from the user. Include the PR link, final head SHA, verdict or observed terminal state, verification and review results, and whether the PR is open, unmerged, and in draft.
