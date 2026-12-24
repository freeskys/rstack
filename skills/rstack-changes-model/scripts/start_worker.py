#!/usr/bin/env python3
"""Start one Orca worker on the chosen harness and model.

Most harnesses take the model from `worker-start`. Those in catalog.SESSION_HARNESSES can open on another
model, so for them this creates a session on the model, opens it in a terminal, and sends the brief only
after the screen shows that model. Everything after `--` goes to `worker-start` unchanged.
A fix brief whose items differ from the triage of its findings file is refused before anything starts.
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
REVIEW_BRIEF = re.compile(r"\A# Review\b")
FIX_BRIEF = re.compile(r"^#+ Fix(?:$| round\b| these\b| findings\b)", re.MULTILINE)


class StartError(Exception):
    pass


def run(argv: list[str], **options) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(argv, capture_output=True, text=True, stdin=subprocess.DEVNULL, **options)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise StartError(f"{argv[0]}: {error}") from error


def check_brief(rest: list[str]) -> None:
    path = Path(rest[rest.index("--spec-file") + 1]) if "--spec-file" in rest[:-1] else None
    text = path.read_text() if path and path.is_file() else ""
    review = REVIEW_BRIEF.search(text)
    if not review and not FIX_BRIEF.search(text):
        return
    files = dict(re.findall(r"^(Findings|Previous): *(.+?) *$", text, re.MULTILINE))
    if "Findings" not in files:
        raise StartError("a review or fix brief names its findings file in a line 'Findings: <path>'")
    later = re.search(r"\A# (?:Review|Fix round) (\d+)", text)
    if later and int(later.group(1)) > 1 and "Previous" not in files:
        raise StartError("a later round names the findings file of the review before it in a line 'Previous: <path>'")
    if review:
        questions = run([sys.executable, str(TRIAGE), "--questions"]).stdout.strip()
        if not questions or questions not in text:
            raise StartError(f"a review brief contains the output of: python3 {TRIAGE} --questions")
        if "Previous" in files and not Path(files["Previous"]).is_file():
            raise StartError(f"no findings file at {files['Previous']}")
        return
    if later and int(later.group(1)) > 2:
        for line in ("Last round failed because:", "Different now:"):
            if not re.search(rf"^{line} *\S", text, re.MULTILINE):
                raise StartError(f"two fix rounds did not settle this: from round 3 a line '{line} <reason>' is needed, or ask the user")
    done = run([sys.executable, str(TRIAGE), files["Findings"], *(["--previous", files["Previous"]] if "Previous" in files else [])])
    if done.returncode:
        raise StartError(done.stderr.strip())
    due, asked = (re.search(r"^## Fix\b.*\n((?:(?!## ).*\n?)*)", source, re.MULTILINE) for source in (done.stdout, text))
    due, asked = (re.findall(r"^(?:\d+\.|[-*]) +(.+)", part.group(1), re.MULTILINE) if part else [] for part in (due, asked))
    due, asked = ({re.split(r":| \(", item, maxsplit=1)[0].strip() for item in part} for part in (due, asked))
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
