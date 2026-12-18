#!/usr/bin/env python3
"""Fail when a commit range touches a path the worker may not edit.

    scope_check.py --base <rev> --head <rev> --forbid <glob> [--forbid <glob> ...]

Lists the changed files of base..head and exits 1 naming each one that matches a
forbidden glob. Run it as a pre-commit or CI check on worker branches.
"""
import argparse
import fnmatch
import subprocess
import sys


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--forbid", action="append", required=True, metavar="GLOB")
    args = ap.parse_args()
    out = subprocess.run(["git", "diff", "--name-only", f"{args.base}..{args.head}"],
                         capture_output=True, text=True, check=True).stdout.split()
    hits = [f for f in out if any(fnmatch.fnmatch(f, g) for g in args.forbid)]
    for f in hits:
        print(f"FORBIDDEN {f}")
    print(f"{len(hits)} forbidden of {len(out)} changed")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
