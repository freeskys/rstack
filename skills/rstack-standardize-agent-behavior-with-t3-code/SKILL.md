---
name: rstack-standardize-agent-behavior-with-t3-code
description: Use when a repository selects T3 Code for multi-task execution or the user asks to coordinate a plan through T3 Code.
---

# Coordinate with T3 Code

Follow the [base workflow](../rstack-standardize-agent-behavior/SKILL.md) for planning, worker briefs, review, and delivery. Use the local T3 Code server and its documented [thread CLI](https://t3.codes/docs/outside-agents#host-scripts-t3-thread). The coordinator owns task dependencies and records the thread IDs and task status in the repository's usual working state.

## Preflight

Run the sandbox preflight before execution. A T3 Git worktree isolates edits only. Verify the actual execution environment and keep the destructive command guard on for host workers. Report a blocker when required isolation is unavailable.

From the coordinator host, run `t3 thread start --help` to check the flags below and `t3 thread list --project "$repo" --json` to check the registered project on the local server. Verify agent skill discovery and resolve the Planning, Execution, and Review roles from [rstack-changes-model](../rstack-changes-model/SKILL.md). Match each worker role to its T3 provider instance ID, exact model slug, and documented provider option for any explicit effort. Follow the repository's independent-vendor rule. If a configured choice is unavailable, get an approved replacement before starting that role.

Before dispatch, compare the model with the tiers in `rstack-changes-model`. Use a listed plan-tier model for high-risk executors. For both task and whole-branch reviewers, reject models listed only at the lighter execution tier. If the user approves an exception, record their words as `Model chosen by user: <words>` in the brief. The brief validator's `--check` mode checks the brief alone, so apply this rule to the actual launch flags.

The brief validator comes from `rstack-changes-model`. The shared commit gate script comes from `rstack-standardize-agent-behavior-with-orca`, which supplies the script even on a host without the Orca CLI. Keep both skills installed alongside this skill.

## Run a task

1. Choose the starting commit from the approved plan. Start independent tasks in separate worktrees and keep dependent tasks pending until every prerequisite passes the gate below. Use the plan's concurrency limit, or at most four when it leaves the limit open.
2. Validate the executor brief with `start_worker.py --check`. Name a unique branch per task and give the worker its allowed files, checks, and instructions to commit and report the full SHA. Start the worker using the project path on the server:

   ```sh
   t3 thread start --worktree "$start" --branch "$branch" --title "$title" \
     --provider "$provider" --model "$model" --wait --json "$repo" - < "$brief"
   ```

   Add `--option "$option"` for each approved explicit model option. Record the response's `threadId`, the branch, and the start commit. Use `t3 thread configure "$thread" --json` to compare the saved `instanceId`, `model`, and `options` against the launch choices before relying on the result. Exit 1 signals failure or stop. Exit 2 signals pending input. Inspect the existing thread with `t3 thread show "$thread" --json` and handle the prompt under the repository's approval rules. If a launch outcome is unclear, find the unique title and branch with `t3 thread list` before retrying.
3. Verify the executor's reported SHA matches its task branch, and run the repository's checks against that commit. Create the review brief with `start_worker.py --review`, fill in the evidence, and validate it with `--check`. Start a fresh reviewer using the same thread command with the exact executor SHA as `--worktree`, a separate branch, and the Review provider and model. Ask the reviewer to leave the checkout untouched and return findings in the brief's format. Record which thread reviewed the SHA and use only that thread's findings for it.
4. If triage requires fixes, validate the fix brief and use `t3 thread send --wait --json "$thread" - < "$fix_brief"` on the original executor thread. Review the resulting commit in a fresh thread. Follow the base workflow's stop rule when the re-review still blocks.

## Release a dependent task

Use the reviewed branch as `--into` to verify the candidate before integration. After integrating the approved prerequisites, run the same check for each one again with the dependent's starting ref as `--into`:

```sh
python3 "$gate_script" --verify-only --findings "$findings" --commit "$reviewed_sha" \
  --into "$start_ref" --brief "$task_brief" --gates "$gates" --receipt "$receipt"
```

Set `gate_script` to `scripts/gate_resolve.py` in the Orca workflow skill. Pass `--previous` with the prior findings for a re-review. A passing exit code requires passing triage, scope compliance, a current checks receipt, and Git ancestry. Keep dependents pending on failure. Resolve the dependent's starting ref to a full commit before launching it. Run full verification and the required independent whole-branch review before delivery.
