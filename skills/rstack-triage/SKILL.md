---
name: rstack-triage
description: Use when findings from a review, test, scan, or bug report need a severity, a verdict, or a decision about what to fix now, including re-reviews and reviewers who disagree.
---

# Triage findings

Nobody types a severity. The reviewer answers what harm a finding does, what triggers it, and what proves it. `scripts/triage.py` works out the severity and the verdict from those answers. A security problem or known vulnerability (CVE) is always Critical.

What blocks is a problem that exposes or loses something, charges or sends it wrongly, or that stops a user in ordinary use. A failure that needs an extreme size is deferred only by measurement: the reviewer gives the size it needs and the largest one in at least ten real examples, and the script defers it when the first is ten times the second. Without real examples it blocks. Nobody declares a failure unlikely. For such a failure, prefer one place that stops and tells the user over a check for each strange input.

Judge a slowdown, a size, or a cost by whether people would notice it, not by its percentage: 10 ms that became 20 ms is +100% and nobody sees it. If people would not notice, tell the user in one line, with the numbers, and go on; do not stop, ask, or optimize. If they would notice, handle it like any other finding.

1. Put the output of `python3 "<skill-directory>/scripts/triage.py" --questions` in every reviewer brief, with the path of the findings file to write. For a later review, add the earlier findings file.
2. Run `python3 "<skill-directory>/scripts/triage.py" <findings.json>`, with `--previous <earlier.json>` for a later review. Its verdict is the review's verdict.
3. Act on its sections:

| Section | What it holds | Action |
| --- | --- | --- |
| Fix | Critical and High, and any finding the user chose | Fix before the task is accepted |
| Decide | Severe harm that nobody has shown to happen, and a Critical or High problem that a later review found but no fix caused | For the first kind, run a focused check first. If a decision, capability, or authorization still blocks delivery and requires human input, ask the user |
| Deferred | Medium and Low | Leave it, however small the fix is |
| Outside | Any severity, when a run shows the same failure without this change | Leave it, and report it in one line |

## Where a finding comes from

The script also prints `## Origin`. It follows from the facts in the finding, and it never changes a severity or the verdict.

| Origin | Meaning | What you do besides the fix |
| --- | --- | --- |
| `contract` | It breaks `## Done when` or an item of `## Checks` | Nothing |
| `repo-rule` | It breaks the repository's `AGENTS.md` | Turn a rule that is broken again into a lint or a gate |
| `plan-gap` | Nobody told the executor | Add it as a check to the open tasks it can also hit |
| `fix-caused` | The last fix broke it | Change the design instead of patching again |

When a finding under Fix is a `plan-gap`, is `fix-caused`, or breaks a repository rule that was broken before, use [5-why](../5-why/SKILL.md) to find what let it through. Do it once for findings with the same cause, while the fix is being made.

Fix the rule, not the line: the fix brief names for each finding the rule it broke and every other place that can break it. When a fix needs a new mechanism, such as a lock, a cache, or a cleanup handler, settle its design and its checks first.

`python3 "<skill-directory>/scripts/triage.py" --stats <folder>` counts over the saved findings files how many first reviews passed, how many would have passed without the plan gaps, the reviews per task, and the origins. Many plan gaps mean better checks are needed; many `contract` findings mean a stronger executor or better evidence. Findings written before `check` existed count as plan gaps.

## Stay in scope

A problem that was there before the change belongs to other work, even when it is Critical and even when nobody wrote a finding for it: an audit warning, a failing check, or a bug you notice on the way. Check it on the revision the change started from. If it fails there too, name it in one line of the report with its severity and the fact that it is older. Add that line to the known bugs of the [feature record](../rstack-record/SKILL.md) too. Do not fix it, plan it, start a branch for it, or end the report by offering to. It comes into scope when the user asks for it, or when the requested work cannot be finished without it; then say which.

## Later reviews

A task gets one full review, one fix round, and one review of those fixes. The second review checks the fixes and what they changed; it does not search the rest again. If it does not pass, stop. For each cause that survived the fix or came from it, use [5-why](../5-why/SKILL.md) once to find why the fix did not hold, and continue an earlier chain instead of starting a new one. This adds no fix round. When the evidence does not explain a failure in the code, say so, and recommend finding it by debugging before another fix.

Then ask the user once, with every open finding, what it costs in practice, and your recommendation, which names the cause and whether it is proven:

| Choice | What you do |
| --- | --- |
| Ship | Put the user's words in the finding's `accepted`. It becomes a known bug in the [feature record](../rstack-record/SKILL.md) |
| Fix again | Put them in `approved`. Keep the same model, change the design that failed instead of patching it again, then review only that |
| Postpone | Take the unfinished part out of this delivery and record it as a decision |

A security problem still blocks whenever it is found, unless the user accepts it. Aim for work that does what `Done when` says, not for a review with no findings.

A rating holds through later reviews. It changes only when a fact does, and the reviewer names that fact in `changed`. The script refuses a later review that drops an earlier finding or its proof; a finding closes only with a `fixed` run. If you disagree with an answer, show the reviewer evidence; do not edit the findings file. The implementer's reasons do not change a finding.

The last findings file is the one deferred list; do not copy it by hand. Continue delivery and report new entries together in the completion report. Put the user's words in `approved` or `accepted` only after they choose it. When the whole goal is done, [rstack-finish](../rstack-finish/SKILL.md) turns the deferred and outside findings into the feature's known bugs.

Triage a deferred finding again when later work touches that code.

`.rstack-triage.json` in the repository root raises severities for that project, for example `[{"paths": "src/payments/*", "minimum": "High"}, {"harm": "money", "minimum": "Critical"}]`. The user owns it: propose a change, but do not make one unasked.
