---
name: rstack-finish
description: Use when a whole feature or goal is done, not a single task of it, or when the user asks what was decided, skipped, left broken, or is still theirs to do for a feature.
---

# Finish a feature

Close the [feature record](../rstack-record/SKILL.md), so that someone can read it in a year without the plan, the reviews, or this conversation. That skill says what each section holds and how to add an entry.

1. Name the inputs: the last findings file of every review that belongs to the goal, its plans, and any checklist or runbook with steps for a person.
2. Close the record. Repeat an option for each file:

   ```bash
   python3 "<skill-directory>/../rstack-record/scripts/feature_record.py" docs/features/<feature>.md --findings "<area>=<file>" --plan <file> --checklist <file>
   ```

   The script starts the record when there is none, writes the commit, the known bugs from the findings, and the checklist links, then prints what is left for you. It refuses while the goal is not done: a finding still has to be fixed or decided, a plan is not `IMPLEMENTED`, or a findings file has a newer round.
3. Add what it prints as missing. Write `What it does` in the file: what a user can do now, where the code starts, and whether it is live. Write `None.` in a section with nothing to say. Keep the finding's name in a decision the script wrote or asks for.
4. Read the conversation and the plan again for decisions, skipped work, and older problems that are not in the record. The script cannot tell that one is missing.
5. Run the same command with `--check` until it prints `COMPLETE`.
6. Commit the record with the feature. Give the user its path, and the open steps in the message.

When later work changes the feature, run the command again and correct the other sections. A bug leaves the list once its finding is `fixed`. Give every file each time, because the script replaces what it generated.
