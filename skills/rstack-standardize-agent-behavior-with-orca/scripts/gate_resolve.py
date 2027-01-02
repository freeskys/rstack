#!/usr/bin/env python3
"""Verify a reviewed commit and optionally resolve its Orca gate.

    gate_resolve.py (--gate <id> | --verify-only) --findings <file> [--previous <file>] --commit <sha> --into <ref>
                    --brief <file> --gates <file> --receipt <file> [--orca <exe>] [--dry-run]

The findings file is the reviewer's, and `triage.py` of the rstack-triage skill works out the verdict from it.
The gate resolves only when that verdict is PASS, the commit changes no file outside the `Files:` line of the task
brief since its `Start:` commit, the `merge_gates.py` receipt is current for the commit, and the commit is an ancestor
of <ref>, the dependent's start ref. With --verify-only it reports success without invoking Orca.
Otherwise it runs `orca orchestration gate-resolve`; with --dry-run it prints that command instead.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
TRIAGE = SKILLS / "rstack-triage/scripts/triage.py"
SCOPE = Path(__file__).resolve().parent / "scope_check.py"
CHECKS = SKILLS / "rstack-proof/scripts/merge_gates.py"


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True)


def refusal(script, *args):
    """What the script reports when it does not pass, else nothing."""
    done = subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True)
    return (done.stdout + done.stderr).strip() or "no output" if done.returncode else ""


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gate")
    ap.add_argument("--verify-only", action="store_true")
    ap.add_argument("--findings", required=True)
    ap.add_argument("--previous")
    ap.add_argument("--commit", required=True)
    ap.add_argument("--into", required=True)
    for name in ("--brief", "--gates", "--receipt"):
        ap.add_argument(name, required=True)
    ap.add_argument("--orca", default="orca")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    if not args.gate and not args.verify_only:
        ap.error("--gate is required unless --verify-only is used")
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
    lines = dict(re.findall(r"^(Start|Files):[ \t]*(\S.*?)[ \t]*$", Path(args.brief).read_text(), re.MULTILINE))
    if len(lines) < 2:
        print(f"refused: {args.brief} needs the lines 'Start: <commit>' and 'Files: <glob>, <glob>'")
        return 1
    allowed = [part for glob in lines["Files"].split(",") if glob.strip() for part in ("--allow", glob.strip())]
    problem = refusal(SCOPE, "--base", lines["Start"], "--head", sha, *allowed) \
        or refusal(CHECKS, args.gates, "--check", args.receipt, "--commit", sha)
    if problem:
        print(f"refused: {problem}")
        return 1
    if args.verify_only:
        print(f"PASS on {sha}, integrated into {args.into}")
        return 0
    cmd = [args.orca, "orchestration", "gate-resolve", "--id", args.gate,
           "--resolution", f"PASS on {sha[:8]}, integrated into {args.into}"]
    if args.dry_run:
        print("would run: " + " ".join(cmd))
        return 0
    return subprocess.run(cmd).returncode


if __name__ == "__main__":
    sys.exit(main())
