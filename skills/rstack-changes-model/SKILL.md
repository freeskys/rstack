---
name: rstack-changes-model
description: Use when the user invokes /rstack-changes-model or asks to set up, add, or change the harness, model, or reasoning effort for planning, execution, or review, including Grok or Antigravity Gemini 4 Neon, Carbon, Hydrogen, or Argon.
---

# Change workflow models

Let the user choose the planning, execution, and review models independently. Run discovery from the target repository on the machine that will run each role.

## Resolve current choices

Read the repository's `AGENTS.md` and the applicable workflow instructions. Resolve each role from an explicit per-run choice, then its saved `Workflow models` row, then these defaults:

| Role | Harness | Model | Effort |
| --- | --- | --- | --- |
| Planning | Codex | `gpt-6.2-sol` | `medium` |
| Execution | Claude Code | `claude-sonnet-5-6` | `medium` |

The default effort is `medium` for every role.

Review follows Execution unless it has its own saved row or per-run choice: it uses the plan tier of the first harness in this order that is in the snapshot and is a different vendor from the resolved Execution model: Codex, Claude Code, Antigravity, then Grok Build. With the defaults that is Codex `gpt-6.2-sol`; with Codex execution it is Claude Code `claude-opus-5-6`. When none qualifies, or Execution's vendor is unknown, ask the user. Per-task review, whole-branch review, and the review half of every vendor check use this resolved Review.

This skill is the single source for these defaults. Workflow instructions point here instead of keeping their own model table. To resolve roles without reading this file, run:

```bash
python3 "<directory-of-this-skill>/scripts/catalog.py" --defaults
```

It prints the role defaults, the tier table, and the Review rule from this file as JSON and queries no harness.

## Models this skill can assign

A user-selected same-vendor reviewer can still review in a fresh context; it offers a separate review but not a different vendor perspective. Honor the active workflow’s independent-vendor rule when one applies, and record any explicitly authorized exception.

Any vendor can fill any role: Planning, Execution, or Review. These are the models the skill names itself. Every other ID comes from that harness's live catalog, and an Orca launch must also accept it.

| Harness | Plan tier | Execute tier | Effort |
| --- | --- | --- | --- |
| Claude Code | `claude-opus-5-6` | `claude-sonnet-5-6` | `medium` |
| Codex | `gpt-6.2-sol` | `gpt-6-luna` | `medium` |
| Antigravity | `gemini-4-carbon-medium` | `gemini-4-hydrogen-medium` | `medium` when the listed ID has that suffix |
| Grok Build | `grok-4.7` | `grok-4.7` | `medium` |

Planning and Review use the stronger plan tier; Execution uses the lighter execute tier, except for a [high-risk](../rstack-standardize-agent-behavior/SKILL.md#settle-risk-cases-before-coding) task. That one uses the plan tier of the Execution harness, or, when that harness has no tier, of the first harness in the Review order whose vendor is not the reviewer's. Grok Build has one tier, so `grok-4.7` serves every role; do not substitute a fast variant. For Antigravity, take the exact Gemini 4 ID from `agy models`, including any effort suffix.

OpenCode, Pi, and Kilo Code have no named tier. Any role can use an ID from `opencode models`, `pi --list-models`, or `kilo models`, at `medium`, except OpenCode, which saves `default` because it accepts no effort.

Quick options are ready rows the chooser offers whenever the snapshot lists that harness as installed and the model in its catalog. The DeepSeek quick option is `opencode` / `opencode-go/deepseek-v4.1-flash` / `default` (DeepSeek V4.1 Flash 1214). It has no plan or execute tier, so it can serve Planning, Execution, or Review.

## Discover models

Before asking which role, harness, or model to use, load every option once:

```bash
python3 "<directory-of-this-skill>/scripts/catalog.py"
```

The script checks each supported harness executable and queries the installed catalogs in parallel. It prints one compact JSON snapshot: the defaults above, then each harness's installed status and models. A model is listed by ID alone when it supports `medium` or lists no efforts; otherwise its efforts follow. An Orca agent whose list matches its harness shows `same as harness`. Read every later choice from that snapshot. Do not query a catalog again while the user is choosing. Picking a harness, model, or effort is a lookup in the snapshot. The snapshot is cached locally at `~/.cache/rstack/harness-catalog.json`; treat that saved list as authoritative until it expires or the user asks to refresh it. Model list updates are made by updating the local catalog/cache data, not by asking users to type model IDs.

The script caches successful listings at `~/.cache/rstack/harness-catalog.json`. The next run reuses each entry for 24 hours when that executable's path and mtime are unchanged, so detecting the available harnesses and models is a read. A harness that appeared, disappeared, or whose executable changed is the only one queried. Pass `--refresh` when the user asks to reload the catalogs or names a model the snapshot does not list.

Claude models come from Claude Code's local model catalog. The script does not start Claude. If that catalog file is missing, the snapshot marks Claude installed and leaves the model list empty; use the interactive `/model` picker for Claude only. An Orca agent with a note that it does not support `--model` has no list to choose from; save no model override for it.

The script runs the catalog commands below from the account, provider settings, and project directory for the eventual launch. Do not run those commands yourself while a snapshot is in hand.

| Harness | Executable | Catalog |
| --- | --- | --- |
| Claude Code | `claude` | Claude Agent SDK `supportedModels()` against the detected CLI. Use the interactive `/model` picker when SDK discovery is unavailable. [SDK reference](https://code.claude.com/docs/en/agent-sdk/typescript) |
| Codex | `codex` | `codex app-server` JSON-RPC `model/list` after initialization. The interactive `/model` picker is the manual fallback. [App-server reference](https://learn.chatgpt.com/docs/app-server) |
| Antigravity | `agy` | `agy models`. Preserve the listed ID, including any effort suffix. [CLI reference](https://antigravity.google/docs/cli/reference) |
| OpenCode | `opencode` | `opencode models`. Use the full `provider/model` ID. [Model selection](https://opencode.ai/docs/models/) |
| Pi | `pi` | `pi --list-models`. Keep both the provider and exact model ID. [CLI reference](https://docs.pi.dev/latest/cli) |
| Kilo Code | `kilo` | `kilo models`. Use the full `provider/model` ID. [CLI reference](https://github.com/Kilo-Org/kilocode/blob/main/packages/kilo-docs/pages/code-with-ai/platforms/cli-reference.md) |
| Grok Build | `grok` | `grok models`. Keep the listed ID. Launch with `grok --model <id>` and `--effort` when Effort is not `default`. [CLI reference](https://docs.grok.com/build/cli/reference) |

For direct launches use the native catalogs above.

### Orca launch check

Check the saved combinations with one command, naming every role launched through Orca. These checks are read-only, start no worker, and need neither Orca guide. The script runs them, so do not run the Orca status, agent, or help commands yourself. Load `ORCA skills get orchestration` and `ORCA skills get orca-cli` only before the first `worker-start`, once per session.

```bash
python3 "<directory-of-this-skill>/scripts/catalog.py" --check execution=claude:claude-sonnet-5-6:medium review=codex:gpt-6.2-sol:medium
```

Write a role as `role=agent:model:effort`, with effort `default` to omit the override, or `role=agent` when it has no model override. Add:

- `--orca <executable>` for a workflow-pinned executable. Otherwise the script takes `ORCA_CLI_COMMAND`, then `orca-dev` in a dev checkout (`ORCA_DEV_REPO_ROOT`), then `orca-ide` on Linux outside an Orca terminal, then `orca`.
- `--environment <id>` for a paired server, once per execution host; the default is `local`. To start a worker there, the Run home uses `worker-start --on <id>` instead, where `--worktree current` is invalid.
- `--worktree <selector>` for an existing workspace.

A Docker sandbox (see `rstack-sandbox`) is its own execution host and needs its own check, since each sandbox holds one harness.

The output names the executable to use as `ORCA` in later commands, and gives each role a verdict. `ok` means the harness is installed, the model is listed with that effort, and, for `start: worker-start`, that `worker-start` accepts the override and `orchestration.worker-launch-preferences.v1` is present on the Run home and the execution host. `fail` and `unverified` list their problems. Run the script with no roles after `--check` to read only the runtime state. If the executable cannot run, report its error and do not try another.

A catalog entry alone, from Orca or the standalone CLI, does not show that the launch works. [Orca orchestration](https://orca.dev/docs/cli/orchestration)

- A role with `start: session` needs an existing worktree, so create one before the start. Follow [Start and recover workers](#start-and-recover-workers).
- An agent that `worker-start` gives no model override launches with the model from its own config.
- When an override is unsupported, unlisted, or cannot be verified, report the role and the reason, then ask the user to choose: another combination, no override, or a different worktree mode if the workflow allows it. Do not apply any of these without that choice. An approved no-override launch is a fresh dispatch that omits both `--model` and `--effort`. `worker-start --retry-of` can inherit the retried Dispatch's model and effort.
- After a launch, compare `launch.requested` with `launch.effective` in the `worker-start --full --json` receipt. Report a missing or different value.

When `orchestration send` reopens a worker with `start: session`, read the receipt for a model carry-over warning. If resume preferences are unverified, check the reopened Dispatch's actual provider/model through its reply or terminal status and confirm the task started. Keep the live Dispatch if its model matches. If the model differs or remains unknown, report the uncertainty and follow Orca's recovery before relying on the worker.

Distinguish missing harnesses, failed discovery, and successful listings. Mark saved selections you cannot verify. When a catalog is only available interactively, ask the user to confirm the exact picker entry. A successful listing establishes that the harness advertises a model. A short successful turn establishes live access with those credentials. Neither shows that an Orca launch will apply the choice.

### Start and recover workers

Start every worker with one command, whatever its harness and model:

```bash
python3 "<directory-of-this-skill>/scripts/start_worker.py" --agent <harness> --model <model> --effort <effort> --worktree <selector> -- --run <run-id> --from <terminal> --spec-file <brief> --task-title <title>
```

A task brief needs the lines `Start: <full start commit>`, `Files: <glob>, <glob>`, and `Priority: Launch` or `Priority: Later`, a line `Risk sheet: <path>` or `Not high-risk: <reason>`, and a `## Done when` list of 1 to 7 results someone can check. It also lists under `## Checks` how the reviewer will try to break the work, as 1 to 10 items `- C1: <attack and the result that must hold>`, or has a line `No checks: <reason>`; [Agree on the review before coding](../rstack-standardize-agent-behavior/SKILL.md#agree-on-the-review-before-coding) says who writes them. A high-risk task always has checks and starts only on a plan-tier model from the table above; for another one, add the user's words in a line `Model chosen by user: <words>`. Set a limit on speed, size, or cost as what people would notice, such as "the page still opens within a second", not as a percentage or a number of test requests. [Settle risk cases before coding](../rstack-standardize-agent-behavior/SKILL.md#settle-risk-cases-before-coding) says which tasks are high-risk and what the sheet holds. `Files:` lists every path the task may change, tests included. A `Later` task also needs `User chose: <their words>`. A brief that changes nothing starts with `# Read-only` instead.

The command keeps what the executor was told in `<brief>.sent`, next to the brief. When you change the checks after the start, send the new brief to the worker and run `--check` on it, which saves the new text. Do the same once before inline work without a worker.

Let the command write the review brief, then fill in the empty lines:

```bash
python3 "<directory-of-this-skill>/scripts/start_worker.py" --review <task-brief> <findings-N.json> <full commit> > <review-brief>
```

| Line | Holds |
| --- | --- |
| `Base: <commit>` | Filled in: the `Start:` of the task, where the reviewed range begins |
| `Evidence: <file>` | One line `C1: <command>` for each check; the command fails when the check does not hold |
| `Receipt: <file>` | The `merge_gates.py` receipt of that file on the reviewed commit |
| `No evidence C2: <reason>` | For a check that no command can show |
| `Worktree: <path>` | The checkout to review, when it is not the current directory |

A review brief whose `## Done when` or `## Checks` differ from the `.sent` file is refused, and so is any other text that says what to look at. Something you thought of later goes under `## Added after the work started` as `- A1: ...`, where it counts as a gap in the plan; when the executor can still take it, send it there first. `## How to review` is fixed text that ties the brief to `superpowers:requesting-code-review`; do not paste that skill's template into the brief as well. `## Working rules` holds how to work, such as limits of the machine, never what to look for. A review on the lighter model of a harness is refused without `Model chosen by user:`.

Number the findings files of one task `<task>-1.json`, `<task>-2.json`, and so on, and keep them: the command counts the rounds from them, not from the title.

Check a fix brief that you `send` to a running worker with `start_worker.py --check <brief>` first. It applies the same rules and starts nothing.

It refuses a fix brief whose `## Fix` items differ from the [triage](../rstack-triage/SKILL.md) of the findings file it names or that lacks a line `Rule <ID>: <the rule it broke, and every other place that can break it>` for one of them, a review brief without the triage questions or a `## Done when` list, and a later round that does not name the earlier findings file. The first review names the output of one real run in a line `Real run: <file>`, or `No real run: <reason>`: run the reviewed commit yourself through its normal entry point, with the real programs it calls and a safe stand-in only for what must not be changed, such as production data. Tests with stubs accept a command that the real program refuses. A review after fixes also names the full commit in a line `Commit: <sha>`, and for every finding that was due a line `Proof <ID>: <receipt>` from [prove_fix.py](../rstack-proof/SKILL.md) or `No proof <ID>: <reason>`. A receipt that is not `PROVED`, is for another commit, or repeats another finding's test command is refused. From fix round 2 and review 3 the brief needs a line `User chose: <their words>`, and that fix brief also the lines `Last round failed because:` and `Different now:`. For a harness that needs a session first, it also submits a brief that was left in the input box; `"submitted": false` means the worker exists but is not working, so look at its terminal.

Everything after `--` goes to `worker-start` unchanged. Add `--orca <executable>` for a workflow-pinned one.

- **`start: worker-start`** in the launch check: the harness takes its model from `worker-start`, and the command passes it on.
- **`start: session`**: the harness can open on another model while the receipt still matches. Create the worktree first and pass `path:<worktree>`. The command creates a session on the chosen model, opens it in a terminal, and sends the brief only after the screen shows that model. On another model it closes its terminal and sends nothing. Give effort `default`. Close the terminal yourself when the worker is done, because Orca does not close a terminal you created.

The session steps for each harness are the `SESSION_HARNESSES` table in `scripts/catalog.py`. Models need no entry. Add a harness only after a live start proved each of its values.

If the command reports `"started": false`:

- `no session on <model>` with an error such as a region or privacy restriction means the model is unavailable to this account. Report it and ask the user for another model.
- `the screen shows …` or `the harness screen did not appear`: retry once, then report it. Do not start the worker on another model.
- An error after a `terminal` was printed comes from `worker-start`. Check with `worker-show` whether it took effect before you retry.

A successful start shows the right model, not a working one. Verify the first reply or task progress separately.

Never send a brief to a terminal without a running agent: it types the brief into the shell.

Workers run unattended, so prevent and clear prompts:

1. Harnesses can ask a person before some actions, such as reading `.env` files, examples included. Forbid those actions in the brief and state the values the worker needs, without secrets.
2. When a worker stops at a prompt, deny it with a safer way if the message gives an approval ID. Without an ID, read the worktree's status, add the missing rule to the brief, close that terminal, and start a new worker in the same worktree. Do not approve the prompt or type into the worker's terminal.
3. When a worker ended its turn without `worker_done`, read the last output. For a temporary service error, such as `The inference service is overloaded`, check the worktree and send a short "continue from where you stopped" message to the same Dispatch. If it fails again, tell the user.


## Present and save choices

When the request already names a role's harness and model, such as the `Models:` line of the rstack setup prompt, skip steps 1 and 2 for that role and treat it as the selection; an unnamed effort means `medium`, and `follow-execution` means `Follow Execution`. Resolve each name against the snapshot, then run the step 2 checks. Ask only about a role whose harness or model is not listed or whose set fails a check.

1. Run the catalog script above when this session has no snapshot yet. Resolve the current harness, model, and effort for Planning, Execution, and Review before opening the chooser, and show each current harness in the `existing` value. Ask in one question-tool call, or one numbered message when that tool is unavailable. The options are exactly these four, with the resolved values in place of the example:

```text
Change Planning (existing: codex / `gpt-6.2-sol` / medium)
Change Execution (existing: claude / `claude-sonnet-5-6` / medium)
Change Review (existing: codex / `gpt-6.2-sol` / medium)
Cancel
```

The three Change lines can be selected together. Cancel is exclusive. Choosing Cancel leaves the files untouched. A selection runs no command, catalog read, or launch check.
2. For only the roles selected above, ask once more from the snapshot. Each option is a finished row: harness, model, and effort. Offer only supported harnesses marked installed in the snapshot, and identify the current harness in the list. Do not ask the user to type a harness name; let them choose from the listed installed harnesses. Offer models only from the locally cached model list for that harness; do not ask users to type model IDs. Include the OpenCode DeepSeek quick option (`opencode` / `opencode-go/deepseek-v4.1-flash` / `default`) as a finished row for any role when the snapshot lists it. Use `medium` for every row. OpenCode stays `default` because it accepts no effort. If a model does not list `medium`, say so and use the first effort it does list. List the plan tier first for Planning and Review and the execute tier first for Execution. When a chosen row uses the other tier, add one line saying so. When Planning and Execution share a vendor, add one line: "Planning and Execution share a vendor; a different vendor gives the plan a second perspective," and list a cross-vendor option first. Either note does not block the choice. For Review, also offer `Follow Execution`, which shows the Review it would resolve to and removes a saved Review row. A selection runs no command, catalog read, or launch check. Then confirm ambiguous names against the snapshot. If the active workflow requires independent-vendor review, validate the execution and review pair once. Compare the underlying model vendors, including models reached through aggregators. Ask once, in the same way, for a different pair if both models come from the same vendor or a vendor is unknown. Check launch compatibility for the changed roles together, not after each selection. Save only when the set satisfies the active workflow and its launch paths. If a check fails, name the affected roles and offer a compatible set from the snapshot.
3. After an explicit selection, save only the requested overrides in a `## Workflow models` section of the repository root's `AGENTS.md`. If the file does not exist, create it there. Keep other instructions intact. Respect a session-only request by keeping the choices in the current conversation. Remove a role's override when the user selects its default, or `Follow Execution` for Review. Leave the files untouched if the user cancels or keeps every role.

When saving, replace an older intro with the one below. If a saved Review row matches what `Follow Execution` resolves to, say that it pins Review and offer to remove it in the same question.

Use this table shape. A row's absence means the role uses this skill's default, and Review follows Execution. Use `claude`, `codex`, `antigravity`, `opencode`, `pi`, `kilo`, and `grok` as the saved harness IDs. Use `agy` to launch Antigravity directly and `grok` to launch Grok Build directly. Keep the provider qualifier for OpenCode, Pi, and Kilo Code. `default` in the Effort column means the launch should omit an explicit effort override.

```markdown
## Workflow models

Use these repository model overrides for the corresponding roles. Roles without a row use the `rstack-changes-model` defaults. A Review without a row follows Execution: the plan tier of a different vendor. Resolve them before starting or delegating work.

| Role | Harness | Model | Effort |
| --- | --- | --- | --- |
| Execution | codex | `gpt-6-luna` | `medium` |
```

Read back the saved section and report the effective three roles. When Execution changed and Review has no row, say which Review it now follows. If the current coordinator cannot switch to the chosen planning harness or model, state what to select when starting the next planning session. Use the execution choice for implementation workers and the review choice for per-task and final review. Keep the workflow's existing dispatch, dependency, and review rules. Model selection itself does not start a plan or dispatch workers.
