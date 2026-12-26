#!/usr/bin/env python3
"""Start one Orca worker on the chosen harness and model.

Most harnesses take the model from `worker-start`. Those in catalog.SESSION_HARNESSES can open on another
model, so for them this creates a session on the model, opens it in a terminal, and sends the brief only
after the screen shows that model. Everything after `--` goes to `worker-start` unchanged.
A fix brief whose items differ from the triage of its findings file is refused before anything starts, and so is
a later review of a fix that has neither a `prove_fix.py` receipt nor a reason for having none. A first review
needs the output of one real run, or a reason for having none. A task brief needs
its goal, checks, start commit, allowed files, priority, and a risk sheet or the reason for having none. The findings files already saved show which round is next.
`start_worker.py --check <brief>` applies the same rules and starts nothing.

An accepted task brief is saved as `<brief>.sent`: what the executor was told. A review brief that asks for anything else is refused.
`start_worker.py --review <task-brief> <findings-N.json> <commit>` prints a review brief from it, with the lines to fill in left empty.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog import SESSION_HARNESSES, read_defaults, resolve_orca_cli  # noqa: E402

TRIAGE = Path(__file__).resolve().parents[2] / "rstack-triage/scripts/triage.py"
GATES = Path(__file__).resolve().parents[2] / "rstack-proof/scripts/merge_gates.py"

CREATE_SECONDS = 120
SCREEN_READS = 10
MOST_GOALS, MOST_CHECKS = 7, 10
SHEET_PARTS = ("Never", "Access", "Stores", "Events", "Open decisions")
REVIEW_BRIEF = re.compile(r"\A# Review\b")
REVIEW_LINE = re.compile(r"(?:Findings|Previous|Task|Base|Commit|Worktree|Evidence|Receipt|Real run|No real run|User chose|Model chosen by user"
                         r"|Proof \S+|No proof \S+|No evidence C\d+):")
LATE = "Added after the work started"
# What holds of the reviewer template of Superpowers, and what the triage replaces.
HOW = """## How to review
Use superpowers:requesting-code-review for what to check, with its template code-reviewer.md. The questions below replace the
template's severity labels, output format, and verdict: a script works those out from your answers. The rest of it holds:
- Change nothing in this checkout, and start no other agent.
- Judge the range from Base to Commit. In a later review, judge only the fixes and what they changed.
- The spec's silence is not permission: what a reasonable person would expect is a requirement, whether or not a check names it.
- End your report with `Declined to judge`: each behavior you set aside as outside the task, with the reason, or `none`."""
# shortcut: nothing reads what stands under Working rules; compare it with a fixed text when private checks turn up there
FREE = "Working rules"
FIX_BRIEF = re.compile(r"^#+ Fix(?:$| round\b| these\b| findings\b)", re.MULTILINE)


class StartError(Exception):
    pass


def run(argv: list[str], **options) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(argv, capture_output=True, text=True, stdin=subprocess.DEVNULL, **options)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise StartError(f"{argv[0]}: {error}") from error


def fix_items(text: str) -> set[str]:
    part = re.search(r"^## Fix\b.*\n((?:(?!## ).*\n?)*)", text, re.MULTILINE)
    items = re.findall(r"^(?:\d+\.|[-*]) +(.+)", part.group(1), re.MULTILINE) if part else []
    return {re.split(r":| \(", item, maxsplit=1)[0].strip() for item in items}


def listed(text: str, name: str) -> list[str]:
    """The items of the list under a heading, without their marks and line breaks."""
    part = re.search(rf"^## {name}\b.*\n((?:\s*\n|[ \t]+\S.*\n?|(?:\d+\.|[-*]) +\S.*\n?)*)", text, re.MULTILINE)
    return [" ".join(item.split()) for item in re.split(r"^(?:\d+\.|[-*]) +", part.group(1), flags=re.MULTILINE)[1:]] if part else []


def check_goals(text: str) -> None:
    goals = listed(text, "Done when")
    if not 1 <= len(goals) <= MOST_GOALS:
        raise StartError(f"a brief lists what the task must do under '## Done when', in 1 to {MOST_GOALS} items; it has {len(goals)}")


def numbered(items: list[str], letter: str, name: str) -> list[str]:
    ids = [found.group(1) if (found := re.match(rf"({letter}\d+): \S", item)) else "" for item in items]
    if "" in ids or len(set(ids)) < len(ids):
        raise StartError(f"each item under '## {name}' starts with its own number, such as '{letter}1: '; found {[item[:40] for item in items]}")
    return ids


def check_checks(text: str) -> None:
    """How the reviewer will try to break the task, told to the executor before the work starts."""
    checks = numbered(listed(text, "Checks"), "C", "Checks")
    if len(checks) > MOST_CHECKS:
        raise StartError(f"'## Checks' holds at most {MOST_CHECKS} items, it has {len(checks)}: keep the most harmful, or split the task")
    risky = re.search(r"^Risk sheet:", text, re.MULTILINE)
    if not checks and (risky or not re.search(r"^No checks:[ \t]*\S", text, re.MULTILINE)):
        raise StartError("a task brief lists under '## Checks' how the reviewer will try to break the work"
                         + ("; a high-risk task always has some" if risky else ", or has a line 'No checks: <reason>'"))


def check_tier(text: str, model: str | None, review: bool) -> None:
    """A high-risk task is built, and every task is reviewed, by a model that is not the lighter one of its harness."""
    if re.search(r"^Model chosen by user:[ \t]*\S", text, re.MULTILINE):
        return
    tiers = read_defaults()["tiers"]
    plan, light = ({row[name].strip("`") for row in tiers} for name in ("Plan tier", "Execute tier"))
    name = (model or "").rsplit("/", 1)[-1]
    if review and name in light - plan:
        raise StartError(f"{model} is the lighter model of its harness: review with a plan-tier model, or add their words in a line "
                         "'Model chosen by user: <words>'")
    if not review and re.search(r"^Risk sheet:", text, re.MULTILINE) and name not in plan:
        raise StartError(f"a high-risk task is built by a plan-tier model ({', '.join(sorted(plan))}), not {model}: choose one, or add the "
                         "user's words in a line 'Model chosen by user: <words>'")


def check_task(text: str) -> None:
    check_goals(text)
    for line, value in (("Start: <full commit>", r"[0-9a-f]{40}"), ("Files: <glob>, <glob>", r"\S.*"),
                        ("Priority: Launch' or 'Priority: Later", r"(?:Launch|Later)")):
        if not re.search(rf"^{line.split(':')[0]}:[ \t]*{value}[ \t]*$", text, re.MULTILINE):
            raise StartError(f"a task brief needs a line '{line}'")
    sheet = re.search(r"^Risk sheet:[ \t]*(\S.*?)[ \t]*$", text, re.MULTILINE)
    if sheet:
        path = Path(sheet.group(1))
        if not path.is_file():
            raise StartError(f"no risk sheet at {path}")
        empty = [part for part in SHEET_PARTS if not re.search(rf"^## {part}\b.*\n\s*(?!#)\S", path.read_text(), re.MULTILINE)]
        if empty:
            raise StartError(f"the risk sheet has nothing under: {', '.join(empty)}; write a '## <part>' for each, or 'none' and why")
    if not sheet and not re.search(r"^Not high-risk:[ \t]*\S", text, re.MULTILINE):
        raise StartError("a task brief needs a line 'Risk sheet: <path>' or 'Not high-risk: <reason>'")
    if re.search(r"^Priority:[ \t]*Later", text, re.MULTILINE) and not re.search(r"^User chose:[ \t]*\S", text, re.MULTILINE):
        raise StartError("this task is for later: ask the user, and add their words in a line 'User chose: <words>'")
    check_checks(text)


def check_round(files: dict[str, str], number: int, review: bool) -> None:
    """The saved findings files say which round this is, so that a new title cannot start the count again."""
    path = Path(files["Findings"])
    name = re.fullmatch(r"(.*?)(\d+)", path.stem)
    if not name or int(name.group(2)) != number:
        raise StartError(f"round {number} uses a findings file that ends in its number, such as <task>-{number}.json, not {path.name}")
    pattern = re.compile(rf"{re.escape(name.group(1))}(\d+){re.escape(path.suffix)}")
    saved = [int(found.group(1)) for item in (path.parent.iterdir() if path.parent.is_dir() else ())
             if (found := pattern.fullmatch(item.name))]
    last = max(saved, default=0)
    if review and last >= number:
        raise StartError(f"the findings of review {last} are already saved: the next review is round {last + 1}")
    if last > number:
        raise StartError(f"a later review is saved in {name.group(1)}{last}{path.suffix}: write the fix brief from that one")
    before = path.with_name(f"{name.group(1)}{number - 1}{path.suffix}")
    if number > 1 and Path(files["Previous"]).resolve() != before.resolve():
        raise StartError(f"the review before round {number} is in {before}, not {files['Previous']}")


def due_fixes(findings: str) -> list[str]:
    done = run([sys.executable, str(TRIAGE), findings])
    if done.returncode:
        raise StartError(done.stderr.strip())
    return sorted(item.rsplit("] ", 1)[-1] for item in fix_items(done.stdout))


def check_proofs(text: str, previous: str) -> None:
    """Each fix of the round before has a receipt for the reviewed commit, or a reason for having none."""
    due = set(due_fixes(previous))
    if not due:
        return
    commit = re.search(r"^Commit: *([0-9a-f]{40}) *$", text, re.MULTILINE)
    if not commit:
        raise StartError("a review of fixes names the full reviewed commit in a line 'Commit: <sha>'")
    receipts = dict(re.findall(r"^Proof (\S+): *(\S.*?) *$", text, re.MULTILINE))
    missing = due - receipts.keys() - set(re.findall(r"^No proof (\S+): *\S", text, re.MULTILINE))
    if missing:
        raise StartError(f"no proof for {sorted(missing)}: add a line 'Proof <ID>: <receipt of prove_fix.py>' or 'No proof <ID>: <reason>'")
    commands = {}
    for name, path in receipts.items():
        try:
            receipt = json.loads(Path(path).read_text())
            result, head, command = receipt["result"], receipt["head"], tuple(receipt["command"])
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise StartError(f"no receipt for {name} at {path}: {error}") from error
        if result != "PROVED":
            raise StartError(f"the receipt for {name} says {result}")
        if head != commit.group(1):
            raise StartError(f"the receipt for {name} is for commit {head}, not the reviewed one: run prove_fix.py again")
        if command in commands:
            raise StartError(f"{commands[command]} and {name} share one test command; each fix needs its own test")
        commands[command] = name


def check_real_run(text: str) -> None:
    """Stubs accept a command that the real program refuses, so the first review starts from one real run."""
    found = re.search(r"^Real run: *(\S.*?) *$", text, re.MULTILINE)
    if found:
        path = Path(found.group(1))
        if not path.is_file() or not path.stat().st_size:
            raise StartError(f"no output of a real run at {path}")
    elif not re.search(r"^No real run: *\S", text, re.MULTILINE):
        raise StartError("run the change once for real before its first review: add a line 'Real run: <file with the command and its output>' "
                         "or 'No real run: <reason>'")


def sent_copy(task: Path) -> Path:
    return task.with_name(f"{task.name}.sent")


def told(task: str) -> str:
    path = sent_copy(Path(task))
    if not path.is_file():
        raise StartError(f"the task brief {task} was never sent: start its worker with this command, or run --check on it before the work "
                         "starts when no worker is used")
    return path.read_text()


def check_same_exam(text: str, files: dict[str, str], questions: str) -> list[str]:
    """The reviewer checks what the executor was told; anything thought of later is marked as such."""
    if "Task" not in files:
        raise StartError("a review brief names the task brief in a line 'Task: <path>'")
    sent = told(files["Task"])
    if HOW not in text:
        raise StartError("a review brief contains the unchanged '## How to review' part: write the brief with start_worker.py --review")
    section, seen = None, set()
    for line in text.replace(questions, "## Questions").replace(HOW, "").splitlines()[1:]:
        if line.startswith("## "):
            section = line[3:].strip()
            known = section in {"Done when", "Checks", "Questions", LATE, FREE} - seen
            seen.add(section)
        else:
            item = section in ("Done when", "Checks", LATE) and re.match(r"(?:\d+\.|[-*]) +\S|[ \t]+\S", line)
            known = not line.strip() or section == FREE or item or section is None and REVIEW_LINE.match(line)
        if not known:
            raise StartError(f"the executor was never told this: {line.strip()[:120]!r}. Put a check into the task's '## Checks' before the work "
                             f"starts, or under '## {LATE}'; how to work goes under '## {FREE}'")
    for name in ("Done when", "Checks"):
        if listed(sent, name) != listed(text, name):
            raise StartError(f"'## {name}' differs from what the executor was sent in {sent_copy(Path(files['Task']))}; "
                             f"put an item that came later under '## {LATE}', numbered A1, A2")
    numbered(listed(text, LATE), "A", LATE)
    return numbered(listed(sent, "Checks"), "C", "Checks")


def check_evidence(text: str, files: dict[str, str], checks: list[str]) -> None:
    """Each check has a command that passed on the reviewed commit, or a reason for having none."""
    due = [name for name in checks if not re.search(rf"^No evidence {name}: *\S", text, re.MULTILINE)]
    if not due:
        return
    if "Commit" not in files:
        raise StartError("a review names the full reviewed commit in a line 'Commit: <sha>'")
    if not {"Evidence", "Receipt"} <= files.keys():
        raise StartError(f"no evidence for {', '.join(due)}: name a file with a line '<ID>: <command>' for each in 'Evidence: <file>' and its "
                         "merge_gates.py receipt in 'Receipt: <file>', or add 'No evidence <ID>: <reason>'")
    where = {"cwd": files["Worktree"]} if "Worktree" in files else {}
    done = run([sys.executable, str(GATES), str(Path(files["Evidence"]).resolve()), "--check", str(Path(files["Receipt"]).resolve()),
                "--commit", files["Commit"]], **where)
    passed = re.findall(r"^CURRENT (.+)$", done.stdout, re.MULTILINE)
    missing = [name for name in due if name not in passed]
    if missing:
        raise StartError(f"no passing evidence for {', '.join(missing)} on {files['Commit']}: {(done.stdout or done.stderr).strip()[-300:]}")


def review_brief(task: str, findings: str, commit: str) -> str:
    sent, path = told(task), Path(findings).resolve()
    name = re.fullmatch(r"(.*?)(\d+)", path.stem)
    if not name:
        raise StartError(f"the findings file ends in the number of its review, such as <task>-1.json, not {path.name}")
    number, checks = int(name.group(2)), listed(sent, "Checks")
    lines = [f"# Review {number}", f"Findings: {path}", f"Task: {Path(task).resolve()}",
             *(f"Base: {start}" for start in re.findall(r"^Start:[ \t]*([0-9a-f]{40})[ \t]*$", sent, re.MULTILINE)[:1]), f"Commit: {commit}"]
    if number == 1:
        lines += ["Real run:", *(["Evidence:", "Receipt:"] if checks else [])]
    else:
        previous = path.with_name(f"{name.group(1)}{number - 1}{path.suffix}")
        lines += [f"Previous: {previous}", *(f"Proof {item}:" for item in due_fixes(str(previous)))]
    for title, items in (("Done when", listed(sent, "Done when")), ("Checks", checks)):
        lines += ["", f"## {title}", *(f"- {item}" for item in items)] if items else []
    return "\n".join([*lines, "", HOW, "", run([sys.executable, str(TRIAGE), "--questions"]).stdout.strip()])


def check_brief(rest: list[str], model: str | None = None, starts: bool = False) -> None:
    path = Path(rest[rest.index("--spec-file") + 1]) if "--spec-file" in rest[:-1] else None
    text = path.read_text() if path and path.is_file() else ""
    review = REVIEW_BRIEF.search(text)
    if not text or text.startswith("# Read-only"):
        return
    task = not review and not FIX_BRIEF.search(text)
    if task:
        check_task(text)
    if starts and (task or review):
        check_tier(text, model, bool(review))
    if task:
        return
    files = dict(re.findall(r"^(Findings|Previous|Task|Commit|Worktree|Evidence|Receipt): *(\S.*?) *$", text, re.MULTILINE))
    if "Findings" not in files:
        raise StartError("a review or fix brief names its findings file in a line 'Findings: <path>'")
    later = re.search(r"\A# (?:Review|Fix round) (\d+)", text)
    if not later:
        raise StartError("the first line is '# Review <number>' or '# Fix round <number>'")
    number = int(later.group(1))
    if number > 1 and "Previous" not in files:
        raise StartError("a later round names the findings file of the review before it in a line 'Previous: <path>'")
    check_round(files, number, bool(review))
    if number > (2 if review else 1) and not re.search(r"^User chose: *\S", text, re.MULTILINE):
        raise StartError("the one fix round and its review are used up: ask the user to ship, fix, or postpone, "
                         "and add their words in a line 'User chose: <words>'")
    if review:
        check_goals(text)
        questions = run([sys.executable, str(TRIAGE), "--questions"]).stdout.strip()
        if not questions or questions not in text:
            raise StartError(f"a review brief contains the output of: python3 {TRIAGE} --questions")
        checks = check_same_exam(text, files, questions)
        if number == 1:
            check_real_run(text)
            check_evidence(text, files, checks)
        if "Previous" in files and not Path(files["Previous"]).is_file():
            raise StartError(f"no findings file at {files['Previous']}")
        if "Previous" in files:
            check_proofs(text, files["Previous"])
        return
    if number > 1:
        for line in ("Last round failed because:", "Different now:"):
            if not re.search(rf"^{line} *\S", text, re.MULTILINE):
                raise StartError(f"the last fix did not settle this: from round 2 a line '{line} <reason>' is needed")
    done = run([sys.executable, str(TRIAGE), files["Findings"], *(["--previous", files["Previous"]] if "Previous" in files else [])])
    if done.returncode:
        raise StartError(done.stderr.strip())
    due, asked = fix_items(done.stdout), fix_items(text)
    if due != asked:
        raise StartError(f"'## Fix' differs from the triage of {files['Findings']}: "
                         f"missing {sorted(due - asked)}, not allowed {sorted(asked - due)}")
    ids = {item.rsplit("] ", 1)[-1] for item in due}
    unruled = ids - set(re.findall(r"^Rule (\S+): *\S", text, re.MULTILINE))
    if unruled:
        raise StartError(f"no rule for {sorted(unruled)}: add a line 'Rule <ID>: <the rule it broke, and every other place that can break it>', "
                         "so that the fix covers the whole kind of failure")


def record_task(rest: list[str]) -> None:
    """Keep what the executor was told, so that a later edit of the brief cannot change it."""
    path = Path(rest[rest.index("--spec-file") + 1]) if "--spec-file" in rest[:-1] else None
    text = path.read_text() if path and path.is_file() else ""
    if text and not text.startswith("# Read-only") and not REVIEW_BRIEF.search(text) and not FIX_BRIEF.search(text):
        sent_copy(path).write_text(text)


def create_session(harness: dict, model: str, worktree: Path) -> str:
    done = run([part.format(model=model) for part in harness["create"]], cwd=worktree, timeout=CREATE_SECONDS)
    found = re.search(harness["session"], done.stdout)
    if done.returncode or not found:
        raise StartError(f"no session on {model}: {(done.stdout + done.stderr).strip()[-600:]}")
    return found.group(1)


def shows_model(name: str, model: str) -> bool:
    """`vendor/some-model-1.2` matches the screen name `Some Model 1.2 (build 7)`."""
    shown = re.findall(r"[a-z0-9.]+", name.lower())
    return all(part in shown for part in re.findall(r"[a-z0-9.]+", model.rsplit("/", 1)[-1].lower()))


def open_session(orca: str, harness: dict, session: str, model: str, worktree: Path, pause: float) -> str:
    done = run([orca, "terminal", "create", "--worktree", f"path:{worktree}", "--command",
                harness["attach"].format(session=session), "--keep-open", "--json"])
    found = re.search(r"term_[A-Za-z0-9-]+", done.stdout)
    if done.returncode or not found:
        raise StartError(f"terminal create: {(done.stdout + done.stderr).strip()[-600:]}")
    terminal, name = found.group(0), None
    for _ in range(SCREEN_READS):
        time.sleep(pause)
        names = re.findall(harness["status"], run([orca, "terminal", "read", "--terminal", terminal]).stdout)
        name = names[-1].strip() if names else None
        if name and shows_model(name, model):
            return terminal
    run([orca, "terminal", "close", "--terminal", terminal])
    raise StartError(f"the screen shows {name!r}, not {model}" if name else "the harness screen did not appear")


def submitted(orca: str, harness: dict, terminal: str, pause: float) -> bool:
    for _ in range(SCREEN_READS):
        time.sleep(pause)
        screen = run([orca, "terminal", "read", "--terminal", terminal]).stdout
        if harness["working"] in screen:
            return True
        if harness["unsent"] in screen:
            run([orca, "terminal", "send", "--terminal", terminal, "--enter"])
    return False


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--check"] and len(argv) == 2:  # a brief that is sent to a running worker
        try:
            Path(argv[1]).read_text()
            check_brief(["--spec-file", argv[1]])
            record_task(["--spec-file", argv[1]])
        except (OSError, StartError) as error:
            print(f"refused: {error}")
            return 1
        print("accepted")
        return 0
    if argv[:1] == ["--review"] and len(argv) == 4:
        try:
            print(review_brief(*argv[1:]))
        except (OSError, StartError) as error:
            print(f"refused: {error}", file=sys.stderr)
            return 1
        return 0
    split = argv.index("--") if "--" in argv else len(argv)
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agent", required=True)
    parser.add_argument("--model")
    parser.add_argument("--effort", default="default")
    parser.add_argument("--worktree", required=True, help="a worker-start selector; path:<worktree> for a session harness")
    parser.add_argument("--orca", help="a workflow-pinned Orca executable")
    parser.add_argument("--pause", type=float, default=2.0, help="seconds between screen reads")
    args, rest = parser.parse_args(argv[:split]), argv[split + 1:]
    orca = args.orca or resolve_orca_cli()
    harness = SESSION_HARNESSES.get(args.agent) if args.model else None
    started: dict = {}
    try:
        check_brief(rest, args.model, starts=True)
        if harness:
            worktree = Path(args.worktree.removeprefix("path:"))
            if not worktree.is_dir():
                raise StartError(f"{args.agent} needs an existing worktree: create it, then pass path:<worktree>")
            if args.effort != "default":
                raise StartError(f"{args.agent} accepts no effort; use default")
            args.worktree = f"path:{worktree}"
            started["session"] = create_session(harness, args.model, worktree)
            started["terminal"] = open_session(orca, harness, started["session"], args.model, worktree, args.pause)
            choice = ["--terminal", started["terminal"]]
        else:
            choice = ["--agent", args.agent, *(["--model", args.model] if args.model else []),
                      *(["--effort", args.effort] if args.effort != "default" else [])]
        done = run([orca, "orchestration", "worker-start", "--worktree", args.worktree, *choice, *rest])
    except StartError as error:
        print(json.dumps({**started, "started": False, "error": str(error)}))
        return 1
    code = done.returncode
    if not code:
        record_task(rest)
    if harness and not code:
        started["submitted"] = submitted(orca, harness, started["terminal"], args.pause)
        if not started["submitted"]:
            started["error"] = "the worker does not show that it is working: look at its terminal, do not start another worker"
            code = 1
    print(json.dumps({**started, "started": done.returncode == 0}))
    sys.stdout.write(done.stdout)
    sys.stderr.write(done.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
