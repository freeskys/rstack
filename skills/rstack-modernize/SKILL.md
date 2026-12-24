---
name: rstack-modernize
description: Use when asked to modernize, update, or rebase an existing GitHub pull request against its current base, or when an open pull request you are delivering is behind its base.
---

# Modernize a PR

Assess whether the PR's idea still fits before updating its branch.

## Scope and safety

- Follow the repository's workflow, verification, review, and publication rules. This is a required stage for an open PR whose base has moved. When the user did not ask for the update, ask before rewriting or pushing the branch. A modernize request authorizes rebasing and pushing the existing PR head branch where those rules permit. It does not authorize merging, closing, retargeting, or posting a comment. Ask before doing any of those, or before a substantive rework outside the request.
- Treat checkout changes as user-owned. Use a disposable worktree if the checkout is dirty or in use; preserve existing commits and collaborators' work.
- Identify the PR's actual head repository and branch, including forks. Confirm the PR is open and check auto-merge and merge queue membership before work and again before pushing. If either is active or cannot be confirmed, pause the push; do not change those settings without authorization. If the PR closes or merges, stop and report.

## Assess intent and drift

Fetch the current base and PR head from their respective repositories. Record the PR URL, base and head repository and branch identities and SHAs, author, state, checks, and review status. Read the description, discussion, reviews, complete diff, and relevant base-branch changes and related PRs since divergence. Determine whether the problem was already solved, whether APIs or ownership changed, whether touched code moved or disappeared, and whether the PR would restore obsolete behavior or duplicate a solution. Separate evidence from judgment and identify anything that could not be checked.

Choose a disposition before changing the branch:

- **MODERNIZE:** The goal and implementation still fit. Continue below.
- **REWORK:** The goal remains useful but the design no longer fits. Explain the smallest necessary change and stop before reworking or pushing unless that rework was requested.
- **CLOSE:** The change is superseded or obsolete. Cite evidence and stop; leave closure to the user.

## Update and verify

1. Rebase the recorded PR head onto the fetched base. Resolve conflicts to preserve the PR's intent and current base invariants. If a conflict reveals an unresolved product or architecture decision, stop and reassess rather than guess.
2. Compare the original and rebased series with `git range-diff`, inspect the final diff, and check that intended behavior remains and obsolete behavior has not returned. Run the repository's applicable checks. When every commit is unchanged in the range-diff, the earlier review still counts. Otherwise review what changed, as review 1 with its own findings file, `<task>-update-1.json`: it is new code, not another round of the old review. Afterwards the task brief's `Start:` is the new base. In every case, distinguish failures from pre-existing or infrastructure problems.
3. Refresh the PR state, head and base repository and branch identities and SHAs, auto-merge, and queue membership. If any ref identity or SHA changed, fetch and reassess; refresh any affected checks and review. If the PR is no longer open, or publication is unsafe or prohibited, stop.
4. Push only to the actual PR head repository and branch with an explicit lease tied to the recorded pre-rebase head, for example `git push <head-remote> HEAD:refs/heads/<head-branch> --force-with-lease=refs/heads/<head-branch>:<recorded-head-sha>`. Never use an unqualified force push. If the lease fails, fetch and reassess; do not overwrite concurrent work.

## Report

Lead with **MODERNIZE**, **REWORK**, or **CLOSE** and the reason. Link the PR and report meaningful base changes and conceptual conflicts, the rebase and push result, checks and review results, and outstanding decisions or verification gaps. Do not imply that the PR was merged or closed.
