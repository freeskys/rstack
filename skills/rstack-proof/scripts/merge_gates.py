#!/usr/bin/env python3
"""Run a repository's checks, and tell later whether their results still hold for the current code.

    merge_gates.py <gates-file> [--jobs <n>] [--receipt <file>]
    merge_gates.py <gates-file> --check <file> [--commit <rev>]

The gates file holds one `name: command` per line; blank lines and `#` comments are skipped. Every gate
runs even after a failure. `--jobs` runs independent gates at the same time. `--receipt` records each command,
its exit code, and the git tree it ran on, but no output. `--check` runs nothing: a gate is CURRENT only when it
passed with the same command on the current tree, or on the tree of --commit. Exits 1 when a gate failed or is not current, 2 when the
checkout has uncommitted changes, because a result then belongs to no commit.
"""
import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def git(*args):
    done = subprocess.run(["git", *args], capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(f"git {args[0]}: {done.stderr.strip()}")
    return done.stdout


def tree(*ignored):
    """The tree of HEAD. Uncommitted changes, other than to the ignored files, stop the script."""
    root = Path(git("rev-parse", "--show-toplevel").strip())
    skip = {Path(name).resolve() for name in ignored}
    entries = [line for line in git("status", "--porcelain", "-uall", "-z").split("\0") if line]
    dirty = [line[3:] for line in entries if (root / line[3:]).resolve() not in skip]
    if dirty:
        print("uncommitted changes: " + ", ".join(dirty[:5]))
        raise SystemExit(2)
    return git("rev-parse", "HEAD^{tree}").strip()


def run(gate):
    start = time.time()
    done = subprocess.run(gate[1], shell=True, capture_output=True, text=True)
    return done.returncode, round(time.time() - start), done.stdout + done.stderr


def state(command, record, current):
    if not record:
        return "MISSING"
    if record["command"] != command:
        return "OTHER COMMAND"
    if record["tree"] != current:
        return "OUT OF DATE"
    return "FAILED" if record["exit"] else "CURRENT"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("gates")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--receipt")
    ap.add_argument("--check")
    ap.add_argument("--commit", help="with --check: the commit the results must belong to, instead of the checkout")
    args = ap.parse_args()
    lines = [line.strip() for line in Path(args.gates).read_text().splitlines()]
    gates = [tuple(part.strip() for part in line.split(":", 1)) for line in lines if line and not line.startswith("#")]
    if args.check:
        records = json.loads(Path(args.check).read_text())
        current = git("rev-parse", f"{args.commit}^{{tree}}").strip() if args.commit else tree(args.gates, args.check)
        states = [(state(command, records.get(name), current), name) for name, command in gates]
        for found, name in states:
            print(found, name)
        return 0 if states and all(found == "CURRENT" for found, _ in states) else 1
    before = tree(args.gates, args.receipt) if args.receipt else None
    failed, records = 0, {}
    with ThreadPoolExecutor(max(1, args.jobs)) as pool:
        for (name, command), (code, seconds, output) in zip(gates, pool.map(run, gates)):
            print(f"{'FAIL' if code else 'PASS'} {name} ({seconds}s)", flush=True)
            if code:
                failed = 1
                print("\n".join(output.splitlines()[-8:]))
            records[name] = {"command": command, "exit": code, "seconds": seconds, "tree": before}
    if args.receipt:
        if tree(args.gates, args.receipt) != before:
            print("the code changed while the gates ran: no receipt")
            return 2
        Path(args.receipt).write_text(json.dumps(records, indent=1) + "\n")
    return failed


if __name__ == "__main__":
    sys.exit(main())
