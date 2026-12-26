---
name: rstack-proof
description: Use when a claim needs evidence a script can check, such as a fix with its tests, a failing test that may be older than the change, or a passing check result that someone wants to reuse.
---

# Prove it with a run

Run the scripts of this skill with `python3` from the repository.

Use the smallest check that answers the question, and stop when it is answered. To measure speed, try the action about ten times before and after. Measure more only when the result is close to what people would notice.

## A fix and its tests

```bash
python3 "<skill-directory>/scripts/prove_fix.py" --base <rev-before-the-fix> --tests '<test-file-glob>' -- <test command>
```

It runs the command on the fix, then on the old code with the new test files, in temporary clones.

| Result | Meaning | Do |
| --- | --- | --- |
| `PROVED` | The tests fail without the fix and pass with it | Read the printed failure: it must be the reported problem, not a missing name or a build error |
| `NOT PROVED` | The tests pass without the fix too | Write a test that shows the problem |
| `BROKEN` | The tests fail with the fix | `CAUSED HERE`: repair the change. `ALSO RED ON THE BASE`: compare both outputs before you blame or excuse the change |
| `NO RESULT` | The command could not run | Repair the setup; this is no proof either way |

A clone holds only tracked files. Prepare it with `--setup`, for example to link installed dependencies. Name one focused test command, so that the run stays short.

Add `--receipt <file>` to record the result with the exact commits and command. Prove each finding with its own test command on the final commit. The [start command](../rstack-changes-model/SKILL.md#start-and-recover-workers) asks for these receipts before a review of fixes.

The script compares exit codes, so the same code, command, and environment give the same result unless the test itself is unstable. It cannot tell whether the test covers the right problem: that stays with the reviewer.

## A check result someone wants to reuse

Keep the repository's checks in a file, one `name: command` per line.

```bash
python3 "<skill-directory>/scripts/merge_gates.py" <gates-file> --receipt <file>
python3 "<skill-directory>/scripts/merge_gates.py" <gates-file> --check <file>
```

The first runs every gate and records it for the committed code. The second runs nothing: it reports each gate as `CURRENT`, or why its result no longer counts. Run a gate again unless it is `CURRENT`. Use `--jobs <n>` only for gates that share no database, port, or build output.

A receipt shows that a command passed on this code. It does not show that the command checks the right thing, and it does not record the environment.
