#!/usr/bin/env python3
"""Start one Orca worker on the chosen harness and model.

Most harnesses take the model from `worker-start`. Those in catalog.SESSION_HARNESSES can open on another
model, so for them this creates a session on the model, opens it in a terminal, and sends the brief only
after the screen shows that model. Everything after `--` goes to `worker-start` unchanged.
A fix brief whose items differ from the triage of its findings file is refused before anything starts, and so is
a later review of a fix that has neither a `prove_fix.py` receipt nor a reason for having none. A first review
needs the output of one real run, or a reason for having none. A task brief needs
its goal, start commit, allowed files, priority, and a risk sheet or the reason for having none. The findings files already saved show which round is next.
`start_worker.py --check <brief>` applies the same rules and starts nothing.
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
from catalog import SESSION_HARNESSES, resolve_orca_cli  # noqa: E402

TRIAGE = Path(__file__).resolve().parents[2] / "rstack-triage/scripts/triage.py"

CREATE_SECONDS = 120
SCREEN_READS = 10
MOST_GOALS = 7
SHEET_PARTS = ("Never", "Access", "Stores", "Events", "Open decisions")
REVIEW_BRIEF = re.compile(r"\A# Review\b")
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


def check_goals(text: str) -> None:
    part = re.search(r"^## Done when\b.*\n((?:\s*\n|[ \t]+\S.*\n?|(?:\d+\.|[-*]) +\S.*\n?)*)", text, re.MULTILINE)
    goals = re.findall(r"^(?:\d+\.|[-*]) ", part.group(1), re.MULTILINE) if part else []
    if not 1 <= len(goals) <= MOST_GOALS:
        raise StartError(f"a brief lists what the task must do under '## Done when', in 1 to {MOST_GOALS} items; it has {len(goals)}")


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


def check_proofs(text: str, previous: str) -> None:
    """Each fix of the round before has a receipt for the reviewed commit, or a reason for having none."""
    done = run([sys.executable, str(TRIAGE), previous])
    if done.returncode:
        raise StartError(done.stderr.strip())
    due = {item.rsplit("] ", 1)[-1] for item in fix_items(done.stdout)}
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


def check_brief(rest: list[str]) -> None:
    path = Path(rest[rest.index("--spec-file") + 1]) if "--spec-file" in rest[:-1] else None
    text = path.read_text() if path and path.is_file() else ""
    review = REVIEW_BRIEF.search(text)
    if not text or text.startswith("# Read-only"):
        return
    if not review and not FIX_BRIEF.search(text):
        check_task(text)
        return
    files = dict(re.findall(r"^(Findings|Previous): *(.+?) *$", text, re.MULTILINE))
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
        if number == 1:
            check_real_run(text)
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
        except (OSError, StartError) as error:
            print(f"refused: {error}")
            return 1
        print("accepted")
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
        check_brief(rest)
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
