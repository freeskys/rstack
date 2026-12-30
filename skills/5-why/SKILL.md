---
name: 5-why
description: Use when a problem got past the plan, the checks, or a review, when the same kind of mistake comes back after a fix, or when the user asks why something was missed, for a post-mortem, or for a 5 whys analysis. For why code misbehaves, use the debugging workflow instead.
---

# Ask why it got through

Fixing a problem repairs one place. This skill finds the step that let it through and one change that stops the next one. Finish or hand off the fix itself first; do not hold it up for this.

1. State the problem in one sentence: what happened, where, and which step should have caught it.
2. Ask why that step did not catch it, then ask why of each answer. Point each answer to something a reader can open: a file and line, a run, a commit, or a line of the plan.
3. When an answer has two causes, follow both.
4. Stop at the first cause that a check, a rule, or a design change can remove, or where the evidence ends. Five is a habit, not a target: two proven answers beat five guesses.
5. Read the chain backwards: with the last cause gone, would the problem still have got through? If it would, a link is wrong or missing.

"The agent missed it", "the plan forgot it", and "be more careful" are answers to ask why of, not causes. Ask what let the mistake pass unseen.

## What to write

```markdown
**Problem:** <one sentence>
1. Why? <answer> (<evidence>)
2. Why? <answer> (<evidence>)
**Cause:** <the last proven answer, or "not proven past 2: <what would show it>">
**Here:** <what changes in this work and in open work with the same cause>
**Next time:** <one change that would have caught it without anyone remembering, and where it goes>
```

For `Next time`, take the first that works: a design in which the mistake cannot be made, a test, lint, or gate that fails on it, a required field that asks for the evidence, a written rule. If it lies outside the files this work may change, propose it to the user instead of making it.

## Example

```markdown
**Problem:** The nightly job sent every reminder twice, and the review of the retry change passed it.
1. Why? The retry sends again after a timeout, even when the first send worked (`jobs/remind.py:52`).
2. Why did no test fail? The fake mail server never times out (`tests/fake_mail.py:10`).
3. Why was that not noticed? The plan says "retries: covered by existing tests" and names no test (plan, task 4).
**Cause:** The plan accepts "covered" without the name of a test.
**Here:** Add a timeout to the fake mail server and a test that expects one reminder.
**Next time:** The plan check refuses "covered by" without a test name. Proposed, because the check is outside this task.
```

Keep it as short as the example. Put it in the note to the user, and in the plan's `## Retrospective` when there is one.
