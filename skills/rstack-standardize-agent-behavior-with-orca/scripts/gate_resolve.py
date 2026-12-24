#!/usr/bin/env python3
"""Resolve an Orca gate only when the review of its commit passes the triage.

    gate_resolve.py --gate <id> --findings <file> [--previous <file>] --commit <sha> --into <ref> [--orca <exe>] [--dry-run]

The findings file is the reviewer's, and `triage.py` of the rstack-triage skill works out the verdict from it.
The gate resolves only when that verdict is PASS and the reviewed commit is an ancestor of <ref>, the
dependent's start ref. It then runs `orca orchestration gate-resolve`; with --dry-run it prints that command instead.
"""
import argparse
import subprocess
import sys
from pathlib import Path

TRIAGE = Path(__file__).resolve().parents[2] / "rstack-triage/scripts/triage.py"


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gate", required=True)
    ap.add_argument("--findings", required=True)
    ap.add_argument("--previous")
    ap.add_argument("--commit", required=True)
    ap.add_argument("--into", required=True)
    ap.add_argument("--orca", default="orca")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    triage = subprocess.run([sys.executable, str(TRIAGE), args.findings, *(["--previous", args.previous] if args.previous else [])],
                            capture_output=True, text=True)
    if triage.returncode or triage.stdout.splitlines()[0] != "Verdict: PASS":
        print(f"refused: {(triage.stdout or triage.stderr).strip()}")
        return 1
    full = git("rev-parse", "--verify", f"{args.commit}^{{commit}}")
    if full.returncode:
        print(f"refused: commit {args.commit!r} is not in this repository")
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
