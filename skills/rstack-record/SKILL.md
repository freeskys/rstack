---
name: rstack-record
description: Use when something about a feature must outlive the conversation, such as a decision and its reason, a bug left unfixed, a problem older than the change, a step only a person can do, or something nobody checked, in planning, execution, review, debugging, or a pull request.
---

# Keep a feature record

One file per feature holds what is true now: `docs/features/<feature>.md`, or where the repository keeps such documents. Specs and plans say what was intended, and this record says what was decided, left, and not checked. Add an entry when it happens, because it is lost once the conversation ends.

```bash
python3 "<skill-directory>/scripts/feature_record.py" docs/features/<feature>.md --add "<section>" "<entry>"
```

The script starts the file when there is none, adds the date and the checkbox, skips an entry that is already there, and refuses one in the wrong form. Repeat `--add` for more entries.

| Section | What belongs in it | Entry |
| --- | --- | --- |
| Decisions | A choice that someone could question later, a risk the user accepted, work the user chose to skip | `<user or agent>: <decision>. Why: <reason>.` |
| Known bugs | A bug that stays, when no review findings file holds it | `[<severity>] <bug> (<path>)`, ending with `, there before this change` when it is older. A security problem or CVE is always `[Critical]` |
| Your checklist | What only a person can do: accounts, servers, payments, approvals, tests on real devices | `<action and place>. Done when: <what they can see>.` |
| Not checked | What no test or run has shown | One sentence |

- Take each decision from what the user said or a document says. If you do not know the reason, write `Why: not recorded.`
- Never put a secret in the record; name the place where it is kept.
- Leave the text between the `rstack:` markers to the script. Findings of a review reach the known bugs from their findings file when the record is closed, so do not add them by hand.
- With several agents, only the coordinator writes the record. A worker reports its entries.
- Correct or remove an entry in the file itself when it stops being true.

The record says `In progress` until the whole goal is done and [rstack-finish](../rstack-finish/SKILL.md) closes it.
