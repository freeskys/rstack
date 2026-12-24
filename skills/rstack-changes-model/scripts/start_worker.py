#!/usr/bin/env python3
"""Start one Orca worker on the chosen harness and model.

Most harnesses take the model from `worker-start`. Those in catalog.SESSION_HARNESSES can open on another
model, so for them this creates a session on the model, opens it in a terminal, and sends the brief only
after the screen shows that model. Everything after `--` goes to `worker-start` unchanged.
A fix brief that carries a deferred finding the user did not approve is refused before anything starts.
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

CREATE_SECONDS = 120
SCREEN_READS = 10
FIX_BRIEF = re.compile(r"^#+ Fix(?:$| round\b| these\b| findings\b)", re.MULTILINE)
FIX_ITEM = re.compile(r"\[(?:Critical|High|(?:Medium|Low), user approved)\] ")


class StartError(Exception):
    pass


def run(argv: list[str], **options) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(argv, capture_output=True, text=True, stdin=subprocess.DEVNULL, **options)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise StartError(f"{argv[0]}: {error}") from error


def check_fix_brief(rest: list[str]) -> None:
    path = Path(rest[rest.index("--spec-file") + 1]) if "--spec-file" in rest[:-1] else None
    text = path.read_text() if path and path.is_file() else ""
    if not FIX_BRIEF.search(text):
        return
    section = re.search(r"^## Fix\b.*\n((?:(?!## ).*\n?)*)", text, re.MULTILINE)
    items = re.findall(r"^(?:\d+\.|[-*]) +(.+)", section.group(1), re.MULTILINE) if section else []
    if not items:
        raise StartError("a fix brief lists its findings as items under '## Fix'")
    refused = [item[:80] for item in items if not FIX_ITEM.match(item)]
    if refused:
        raise StartError("start each item with [Critical], [High], or, only when the user chose it, "
                         f"[Medium, user approved] or [Low, user approved]; defer the rest: {'; '.join(refused)}")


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
        check_fix_brief(rest)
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
    print(json.dumps({**started, "started": done.returncode == 0}))
    sys.stdout.write(done.stdout)
    sys.stderr.write(done.stderr)
    return done.returncode


if __name__ == "__main__":
    sys.exit(main())
