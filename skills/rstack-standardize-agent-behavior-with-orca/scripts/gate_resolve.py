#!/usr/bin/env python3
"""Resolve an Orca gate only when its review evidence checks out.

    gate_resolve.py --gate <id> --verdict <file> --into <ref> [--orca <exe>] [--dry-run]

The verdict file is the reviewer's report: JSON with `commit`, `verdict` (PASS or
CHANGES NEEDED) and `findings`. The gate resolves only when the verdict is PASS
and that commit is an ancestor of <ref>, the dependent's start ref. It then runs
`orca orchestration gate-resolve`; with --dry-run it prints that command instead.
"""
import argparse
import json
import subprocess
import sys


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gate", required=True)
    ap.add_argument("--verdict", required=True)
    ap.add_argument("--into", required=True)
    ap.add_argument("--orca", default="orca")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    v = json.load(open(args.verdict))
    if v.get("verdict") != "PASS":
        print(f"refused: verdict is {v.get('verdict')!r}, not PASS")
        return 1
    full = git("rev-parse", "--verify", f"{v.get('commit', '')}^{{commit}}")
    if full.returncode:
        print(f"refused: commit {v.get('commit')!r} is not in this repository")
        return 1
    sha = full.stdout.strip()
    if git("merge-base", "--is-ancestor", sha, args.into).returncode:
        print(f"refused: {sha[:8]} is not in {args.into}")
        return 1
    cmd = [args.orca, "orchestration", "gate-resolve", "--id", args.gate,
           "--resolution", f"PASS on {sha[:8]}, integrated into {args.into}"]
    if args.dry_run:
        print("would run: " + " ".join(cmd))
        return 0
    return subprocess.run(cmd).returncode


if __name__ == "__main__":
    sys.exit(main())
