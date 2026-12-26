---
name: rstack-standardize-agent-behavior-with-orca
description: Use when the user selects rstack-standardize-agent-behavior-with-orca or explicitly asks to include Orca orchestration in their Superpowers and repository workflow audit.
---

# Standardize agent behavior with Orca

From the directory containing this skill, look for `../rstack-standardize-agent-behavior/SKILL.md`. If the two skills are installed in different locations, find `rstack-standardize-agent-behavior` in the agent's skill list. Follow the base skill's workflow defaults, reporting, and installation guidance. If the base skill is missing, offer to install both variants from the rstack repository for the affected agent and wait for approval before installing.

From the current workspace, run the base skill's bundled validator with `--with-orca`.

```sh
python3 "<base-skill-directory>/scripts/validate.py" --repo . --with-orca
```

If the validator rejects `--with-orca`, ask the user to update both skills from the rstack repository and retry.

Run this command once for both sets of checks. The Orca workflow guidance applies when invoked from Claude Code, Codex, OpenCode, Antigravity, Pi, or Kilo Code. The automated Orca checks inspect the saved Claude Code and Codex setup for the multi-task plan execution owner, Orca plan execution sections, each of which must say role defaults come from `rstack-changes-model` and hold no model table of its own, and the `orca-cli` and `orchestration` skills. In OpenCode, Antigravity, Pi, and Kilo Code, confirm the skills through the affected agent's discovery when available and report that separately. Keep `--with-orca` when applying the base skill's scope options or rerunning after approved fixes.

## Apply model choices in Orca

Role defaults come from `rstack-changes-model`, the single source for harness, model, and effort. The static audit only checks that each Orca section points there. It does not check that any model can launch. The coordinator applies repository model overrides from `## Workflow models` in `AGENTS.md` when resolving the three roles. To set up, add, or change an override, invoke `rstack-changes-model` in the target repository. That skill asks for the whole set in one call. Do not re-check a role while the user is still choosing.

Use the resolved Planning model for the interactive coordinator. For implementation and review, pass each role's harness and model to the Orca worker launch, including the selected effort when explicit. Apply the Review choice to both per-task and whole-branch review, following any independent-vendor rule in the active workflow.

Check any fallback choices the user has already approved alongside the primary roles. Catalog presence and launch compatibility do not confirm remaining provider quota. If a launch cannot apply the approved model or the provider reports a usage limit, follow Orca's recovery receipt for that dispatch and retry the same task with the next approved compatible choice. Recheck the executor and reviewer vendor pairing together when either changes. If no approved pairing remains, report the blocker and ask once for the remaining choices. A same-vendor review needs an explicit exception if the workflow requires different vendors.

For an approved no-override launch, start a fresh dispatch that omits both `--model` and `--effort`. `--retry-of` can inherit the prior model and effort. For a retry with an approved replacement, pass the replacement options and record the active Task and Dispatch IDs from the new receipt.

Use the base skill's model-switch handoff in the replacement brief. Record the Run, Task, and old and replacement Dispatch IDs in `work_state`. Confirm the prior executor is settled before transferring its changes or letting the replacement write to a shared checkout or branch. A fresh worktree at the same commit needs any staged, unstaged, or untracked task changes accounted for before the replacement proceeds. A replacement reviewer receives the exact diff, acceptance criteria, available executor evidence, and any unresolved findings. Keep the review gate closed until the replacement gives an explicit passing verdict on the required commit.

## Resolve the Orca CLI

Keep an executable the active workflow already pins, such as `"$ORCA_CLI_BIN_DIR/orca"`. Otherwise the launch check script in `rstack-changes-model` resolves one and prints it: run `catalog.py --check` with no roles, adding `--orca <executable>` for a pinned one ([Orca CLI skills](https://orca.dev/docs/cli/skills)). Reuse that executable for every Orca command, and if it cannot run, report its exact error and do not try another. The preflight and launch checks are read-only and need neither Orca guide. Load the version-matched guides, `skills get orchestration` and `skills get orca-cli`, once per session before the first `worker-start`, and reuse them. In the commands below, `ORCA` stands for the resolved executable.

## Preflight paired Orca setup

The preflight is read-only: do not start workers, create worktrees, install anything, or run `ORCA open`. Report each result separately. None implies another.

| Result | Evidence |
| --- | --- |
| Installed skills | The agent discovers the `orca-cli` and `orchestration` stubs |
| Static audit | The validator's output. It runs offline and needs no Orca executable |
| Live runtime | `catalog.py --check --environment <target>` for the intended runtime reports `"runtime":"ready"` |
| Hook readiness | Check approval status for the intended harness and workspace if it is exposed. Otherwise report it as unverified. |

Pin every check: `<target>` is `local` for this machine, so `ORCA_ENVIRONMENT` or a pairing code cannot redirect it, or the paired server's `<id>`. Check each machine a role will run on.

Reading and starting use different flags. A local start takes `--environment local`. A worker on a paired server is started from the Run home with `worker-start --on <id>`, not `--environment <id>`, and `--worktree current` is invalid there: use `new-child` or `new-top-level` with `--repo`, or an exact selector for an existing workspace on that server. If status fails or targets a different runtime, report live readiness as not verified.

Resolve the effective Planning, Execution, and Review choices first. On each host used by those roles, run `rtk --version` and verify that the selected agents can discover the required skills. Run the bundled validator with `--with-orca --global-only` on a host that uses both Claude Code and Codex. For other pairings, or roles split across hosts, run `--with-orca --global-only --agent <id>` for the selected agents on their hosts. Report coverage gaps and check live skill discovery for any agent whose settings the validator cannot inspect.

Before each worker role's first dispatch, apply the Orca launch check in `rstack-changes-model` to its saved harness, model, effort, execution host, and worktree mode. Recheck when any of those change. Launch compatibility includes `orchestration.worker-launch-preferences.v1` on the Run home and any paired execution server. A ready runtime without it is still ready but cannot take an override. Report catalog availability, launch compatibility, and a successful launch separately.

After each `worker-start`, compare `launch.requested` with `launch.effective` in its receipt (`--full --json`). If an explicit model or effort is absent from the effective options or differs, report it and ask the user before relying on that worker or dispatching more with that choice. For an approved no-override launch, report the effective values; there is no requested value to match.

Start workers with `start_worker.py` as described in [Start and recover workers](../rstack-changes-model/SKILL.md#start-and-recover-workers). It verifies the model on screen for harnesses whose receipt alone does not show which model is running. Verify the worker's first reply or task progress before counting it as started or launching a batch with that setup.

If Orca reports a hook approval prompt, identify the blocked task and where the user can resolve it. Include the hook changes if the harness shows them. Follow Orca's receipt for the existing dispatch. Once the prompt is resolved, confirm that Orca delivered the brief before treating the worker as started. If the start expires, follow the documented recovery for that dispatch.

## Run workers in a Docker sandbox when `sbx` is installed

Before the first `worker-start` on each execution host, run `rstack-sandbox/tools/detect-sbx.sh`. On `sbx=ready`, prefer the sandbox for supported harnesses and follow the skill for setup and Git handoff. On `sbx=inside <name>`, that host is already a sandbox: start its workers there without creating another. Report unavailable sandbox prerequisites and use the host fallback only where authorized. The destructive command guard stays on for the coordinator and every worker outside a sandbox.

## Check the split before starting a Run

Create Tasks only for the plan's [`Launch` tasks](../rstack-standardize-agent-behavior/SKILL.md#deliver-the-goal-first).

Before `run-create`, read the plan's task dependencies. When the tasks form a single chain and only the last one delivers something a user or caller can use, each extra task adds an executor run and a review run with nothing to run in parallel. Tell the user and offer to merge them into one task, run inline with one review. Follow their choice.

## Brief workers and verify handoffs

Include the base skill's [diff check before final verification](../rstack-standardize-agent-behavior/SKILL.md#define-and-report-verification) in the executor's start brief.

Before dispatch, verify that the target worktree can access the task text, constraints, and acceptance checks, and that its resolved starting revision includes the reviewed prerequisites. Inline the relevant task text when its source exists only in the coordinator checkout. Apply the base skill's fresh-context briefing to new workers. Write the [lines the start command asks for](../rstack-changes-model/SKILL.md#start-and-recover-workers): starting commit, allowed files, priority, risk sheet, `## Done when`, and `## Checks`. Include the approved spec and task references, verification commands, and the worktree or ref containing prerequisites. Ask the executor for a `merge_gates.py` receipt of its final commit, which the gate needs. When the target checkout already has changes, record overlapping paths and preserve those edits during integration. Use the original Dispatch for follow-ups when the workflow calls for it and send the finding and current evidence.

Worker rules: workers load the repository's `AGENTS.md` but never this skill, so the rules for scratch resources, coordinator-only files, command-guard prompts and the `worker_done` report live there under `## Worker rules`, marked `<!-- rstack:orca-worker-rules -->`. The audit warns with `R-worker-rules` when the marker is missing. Brief a worker with the task and what differs for it: which files are coordinator-only for this task and which resources it needs. Do not paste the standing rules into each brief. A command guard may still stop a worker on a prompt that Orca can only deny and only a person can answer in the worker's terminal. When a worker raises one, tell the user which worker and what it wants to run, and carry on with other work.

Deterministic checks: do not rely on a worker following a prompt for what a script can verify. Run these through `python3`. `scripts/scope_check.py --base <rev> --head <rev> --allow <glob> --forbid <glob>` fails when a worker's commits touch a coordinator-only path or one outside the task; run it on each worker branch before merging, and offer it as a pre-commit or CI check. `merge_gates.py` and `prove_fix.py` of [rstack-proof](../rstack-proof/SKILL.md) run the same merge gates after every merge, check an executor's receipt, and show that a fix's tests fail without it. A reviewer passes its findings file as `--report-path` in `worker_done`; `scripts/gate_resolve.py --gate <id> --findings <file> --commit <sha> --into <ref> --brief <task-brief> --gates <gates-file> --receipt <file>` resolves the gate only when the triage says `PASS`, the commit stays within the brief's `Files:` since its `Start:`, the checks receipt is current for that commit, and the commit is in the dependent's start ref, and calls `orca orchestration gate-resolve` itself. Add `--previous <file>` for a later review. The scripts decide the mechanical facts; the reviewer's judgment stays with the reviewer.

Before removing a finished local worker's checkout, run `scripts/cleanup_check.py --worktree <absolute-path> --commit <reported-sha> --into refs/heads/<integration-branch> --run <run-id> --dispatch <dispatch-id> --orca <exe>`. For a published PR branch use `--remote origin --into refs/heads/<pr-branch>` to check its current remote tip. Pass `--report <path>` for each report file already saved outside the checkout. The check requires a clean checkout at the reported SHA, durable commit reachability, and a successful matching dispatch with no unsettled workers in that worktree in the named Run. It reads state without deleting anything.

The coordinator still confirms no other Run, review or follow-up needs the checkout and that any required artifacts, including ignored files, were saved. Recheck immediately before removing the worktree. Use Orca's normal worktree removal without force and keep the branch. If a check fails, keep the worktree and report the blocker.

Put every constraint in the start brief (`--spec-file`). A message sent to a worker that is already busy waits until its turn ends, so a correction sent right after the start can arrive after the work is done.

Unread follow-ups: a `send` to a worker can return `Queued` with a warning that Orca cannot verify the worker accepts input, and a later `held` escalation means the mail is still unread. Check once for a `worker_done` or an answered approval. If the mail is still unread, do not wait on the terminal or ask the user to type into it: launch the follow-up as a new Dispatch with `worker-start --task <task> --retry-of <dispatch>` from the worker's last commit (or its worktree, when the work is uncommitted), and put the fix list in the new brief. Use the replacement Dispatch for reports.

In `worker_done`, use the active Task and Dispatch IDs and report the exact resulting commit, the verification commands and outcomes, and checks that remain unverified. After a retry, use the replacement Dispatch ID for reports and follow-ups. A rejected completion report leaves the gate closed.

For a high-risk task, follow the base skill's [Settle risk cases before coding](../rstack-standardize-agent-behavior/SKILL.md#settle-risk-cases-before-coding). Dispatch the sheet to a fresh worker on the Review model, in a brief that starts with `# Read-only`, before the executor's `worker-start`. Name the corrected sheet in the executor's and the task reviewer's `--spec-file`.

Before the first executor starts, dispatch the plan to a fresh worker on the Review model, as [Agree on the review before coding](../rstack-standardize-agent-behavior/SKILL.md#agree-on-the-review-before-coding) says, and put its checks in the task briefs. For a high-risk task the same worker also compares the risk sheet.

Use a fresh reviewer thread for each initial task review. The brief that `start_worker.py --review` writes names the acceptance criteria, the checks, the base and head SHAs, and the executor's evidence; the constraints stand in the task brief it points to. Give the reviewer enough repository access to inspect the diff and trace callers. Keep planning and executor transcripts and full passing logs out of the initial brief. For re-review, include the new diff and each blocking finding with the check that verifies its fix and the result. Preserve the review gates and vendor pairing required by the active workflow.

Write the reviewer brief with `start_worker.py --review`. It holds the questions of [rstack-triage](../rstack-triage/SKILL.md), the findings file to write, and the checks the executor was sent. Do not add your own list of things to look at: the start command refuses it. The reviewer reports the exact commit and that file, without a severity or a verdict. Run the triage script on it: that result is the verdict. For re-review, ask only about outstanding blockers and regressions introduced by their fixes. Start the brief with `# Review <number>`, a `Findings: <path>` line for the file to write, and from review 2 a `Previous: <path>` line for the earlier findings file. Before review 1, run the change once for real and add the `Real run:` line the start command asks for. A problem that run shows goes back to the executor first. That review also carries the `Commit:` and proof lines the start command asks for: run `prove_fix.py` for each fix yourself before you start it. Later fix rounds carry the same `Previous:` line. Put the task's `## Done when` list in every review brief, and name the path of the task brief: the reviewer quotes requirements from it. After review 2, [the user chooses](../rstack-triage/SKILL.md#later-reviews): a further round carries their words, why the last fix failed, and what is different now, in the lines the start command asks for. Meanwhile continue with independent tasks.

Write the fix brief from the script's output. Send a follow-up fix list in the same form, after `start_worker.py --check` accepts it:

```markdown
# Fix round 1
Findings: <path of the findings file>
Rule F2: <the rule it broke, and every other place that can break it>
## Fix
1. [High] F2: <failure, location, and the check that proves the fix>
```

Start the worker with the [start command](../rstack-changes-model/SKILL.md#start-and-recover-workers). It refuses a review brief without the questions or these lines, and a fix brief whose items differ from the triage.

When a task depends on reviewed changes, create its gate with `gate-create` before dispatching the prerequisite workers. Require an explicit passing verdict on the exact commit; a succeeded review Task is not one. A completed review can still request changes. Integrate every approved prerequisite commit into the dependent's starting ref. Resolve its gate only after the passing verdict and that ref are both in place. Launch from that ref with `--base-branch` for a new worktree, or confirm the existing checkout already contains the commits.

## Close the review loop

Use Orca's wake delivery as the completion signal. Once the launch receipt is handled and no independent work remains, yield to Orca with the Run pending. Act on the delivered question, escalation, or completion. Run `check` when the wake instructs you to. For a headless coordinator without wake delivery, use one agent-owned `ORCA orchestration check --run <run_id> --wait --timeout-ms 60000 --json` if supported. A watcher that only observes mail must use `--peek`. On an expected wake that fails or a wait that times out, inspect the affected Dispatch once with `worker-show` and use bounded `worker-read` only if needed. Avoid parallel waiters and repeated snapshots of unchanged Runs.

Read each wake once and condense it: run the wake's `check` command and pipe it straight into `python3 "<directory-of-this-skill>/scripts/digest.py"` (plain `check` takes the mail, so never run it a second time to re-read). The digest prints one line per message: kind, Task, Dispatch, outcome, reviewed commit and verdict, or for a worker stopped at an approval prompt the command, its risk and whether every path stays inside the worker's scratchpad. Read the full message only for a verdict you must act on, a prompt marked `check paths`, or a message the digest cannot classify. Tell the user about a prompt only a person can answer in one line with the worker handle and the command.

Use the whole-branch review to check the approved overall outcome, integration across tasks, and the final working tree. When it passes, the coordinator closes the [feature record](../rstack-record/SKILL.md) with [rstack-finish](../rstack-finish/SKILL.md), from the last findings file of every review. While a blocker waits for the user's choice, keep affected gates closed and record the evidence and the decision needed in `work_state`. Resume affected work once new evidence or a decision gives the executor a different next step.

If a failed review is replaced under a different Task ID, record the old Task as superseded once Orca confirms its worker is settled, then link the replacement. Use the replacement's verdict to decide the gate. A superseded Task still displayed as blocked does not keep the run open.

## Resolve missing Orca skills

For `G-orca-skills`, repair a missing or broken link if a trusted local copy is already available. Otherwise, propose installing the missing skills from the Orca registry for the affected agent. Preview every missing skill before asking, then follow the base skill's approval instructions: one question for the whole set, and no install between selections.

Preview the installation with the resolved executable's `skills install --skill <missing-name> --agent <claude-code-or-codex> --dry-run` command. Substitute the reported skill and agent. Add `--skill` again when both skills are missing for that agent. If the CLI is unavailable, use Orca's Skills page or the registry fallback. [Orca skills registry](https://orca.dev/docs/cli/skills)
