---
name: rstack-finish
description: Use when a whole feature or goal is done, not a single task of it, or when the user asks what was decided, skipped, left broken, or is still theirs to do for a feature.
---

# Finish a feature

Leave one record per feature that someone can read in a year without the plan, the reviews, or this conversation. Specs and plans say what was intended. The record says what is true now.

1. Name the inputs: the last findings file of every review that belongs to the goal, its plans, and any checklist or runbook with steps for a person.
2. Write the record in `docs/features/<feature>.md`, or where the repository keeps such documents. Repeat an option for each file:

   ```bash
   python3 "<skill-directory>/scripts/feature_record.py" docs/features/<feature>.md --findings "<area>=<file>" --plan <file> --checklist <file>
   ```

   The script writes the commit, the known bugs, the checklist links, and the user's decisions on findings, then prints what is left for you. It refuses while the goal is not done: a finding still has to be fixed or decided, a plan is not `IMPLEMENTED`, or a findings file has a newer round.
3. Fill in what it prints:

| Section | Content | Form |
| --- | --- | --- |
| What it does | What a user can do now, where the code starts, and whether it is live | A few sentences |
| Decisions | Every choice that someone could question later, including risks the user accepted and work the user chose to skip | `- <date>, <user or agent>: <decision>. Why: <reason>.` Keep the finding's name in an entry the script wrote |
| Known bugs | Add bugs from other sources below the end marker, including a problem you only noticed on the way that is older than the feature | One line per bug, `- [<severity>] <bug> (<path>)`. End it with `, there before this change` when it is older |
| Your checklist | What only a person can do and no linked checklist has: accounts, servers, payments, approvals, tests on real devices | `- [ ] <action and place>. Done when: <what they can see>.` |
| Not checked | What no test or run has shown | A list |

4. Run the same command with `--check` until it prints `COMPLETE`. Leave the text between the markers to the script.
5. Commit the record with the feature. Give the user its path, and the open steps in the message.

Take each decision from what the user said or a document says. If you do not know the reason, write `Why: not recorded.` Never put a secret in the record; name the place where it is kept.

When later work changes the feature, run the command again and correct the other sections. A bug leaves the list once its finding is `fixed`. Give every file each time, because the script replaces what it generated.

The script cannot tell whether a decision is missing: read the conversation and the plan again before you call the record complete.
