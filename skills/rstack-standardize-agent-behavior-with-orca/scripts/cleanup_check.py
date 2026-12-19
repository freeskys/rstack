#!/usr/bin/env python3
"""Check whether a local Orca worker worktree is eligible for cleanup."""
import argparse
import json
from pathlib import Path
import subprocess
import sys


def run(command):
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"{command[0]} check failed")
    return result.stdout.strip()


def git(path, *args):
    return run(["git", "-C", str(path), *args])


def orca(executable, *args):
    result = json.loads(run([executable, *args, "--environment", "local", "--json"]))
    if result.get("ok") is not True:
        raise ValueError("Orca did not confirm the check")
    return result["result"]


def check_git(args, path):
    if Path(git(path, "rev-parse", "--show-toplevel")).resolve() != path:
        raise ValueError("use the exact worktree root")
    head = git(path, "rev-parse", "HEAD")
    if head != git(path, "rev-parse", "--verify", "--end-of-options", f"{args.commit}^{{commit}}"):
        raise ValueError("worktree HEAD differs from the reported commit")
    if git(path, "status", "--porcelain", "--untracked-files=all", "--ignore-submodules=none"):
        raise ValueError("worktree contains uncommitted or untracked changes")
    for report in args.report:
        evidence = report.resolve()
        if evidence.is_relative_to(path) or not evidence.is_file():
            raise ValueError(f"copy the report outside the worktree first: {report}")

    if not args.into.startswith("refs/heads/"):
        raise ValueError("--into must name a full branch ref under refs/heads/")
    git(path, "check-ref-format", args.into)
    if args.remote:
        refs = git(path, "ls-remote", "--exit-code", "--refs", "--", args.remote, args.into)
        target, sep, ref = refs.partition("\t")
        if not sep or ref != args.into:
            raise ValueError("remote did not return exactly the requested branch")
    else:
        current = subprocess.run(
            ["git", "-C", str(path), "symbolic-ref", "--quiet", "HEAD"],
            capture_output=True, text=True, check=False, timeout=30,
        )
        if current.returncode not in (0, 1):
            raise ValueError("could not determine the worker branch")
        if current.stdout.strip() == args.into:
            raise ValueError("the worker's own branch is not an integration target")
        target = git(path, "rev-parse", "--verify", f"{args.into}^{{commit}}")
    try:
        git(path, "merge-base", "--is-ancestor", head, target)
    except ValueError as exc:
        raise ValueError("reported commit is not reachable from the target; fetch if its tip is unknown") from exc
    return head


def check_workers(args, path):
    tree = orca(args.orca, "worktree", "show", "--worktree", f"path:{path}")["worktree"]
    if (tree["hostId"] != "local" or tree["isMainWorktree"] is not False
            or Path(tree["path"]).resolve() != path or tree.get("isPinned")):
        raise ValueError("Orca did not identify an unpinned local worker worktree")
    workspace = tree["id"]
    cursor = None
    seen = set()
    reported = None
    while True:
        command = ["orchestration", "worker-list", "--run", args.run, "--limit", "100"]
        if cursor:
            command.extend(["--cursor", cursor])
        page = orca(args.orca, *command)
        if page["scope"]["run"] != args.run:
            raise ValueError("Orca listed workers for a different Run")
        for worker in page["workers"]:
            dispatch = worker["dispatchId"]
            if dispatch == args.dispatch:
                reported = worker
            settled = worker["state"] in {"succeeded", "failed"}
            stopped = worker["state"] == "stopped" and worker.get("liveness") == "exited"
            if worker.get("workspace") == workspace and not (settled or stopped):
                raise ValueError(f"worker {dispatch} in this worktree is still unsettled")
        cursor = page.get("nextCursor")
        if not cursor:
            break
        if cursor in seen:
            raise ValueError("Orca repeated its worker list cursor")
        seen.add(cursor)
    if not reported or reported.get("workspace") != workspace or reported["state"] != "succeeded":
        raise ValueError("no successful reported dispatch belongs to this worktree in the specified Run")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--commit", required=True, help="commit named in the worker's report")
    parser.add_argument("--into", required=True, help="full integration or published branch ref")
    parser.add_argument("--remote", help="query this remote's current branch tip")
    parser.add_argument("--run", required=True)
    parser.add_argument("--dispatch", required=True)
    parser.add_argument("--report", action="append", type=Path, default=[])
    parser.add_argument("--orca", default="orca")
    args = parser.parse_args()
    path = args.worktree.resolve()
    try:
        head = check_git(args, path)
        check_workers(args, path)
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    print(f"eligible in {args.run}: {path} at {head}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
