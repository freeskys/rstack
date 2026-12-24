#!/usr/bin/env python3
"""Fail when a commit range touches a path the worker may not edit.

    scope_check.py --base <rev> --head <rev> [--allow <glob> ...] [--forbid <glob> ...]

Lists the changed files of base..head and exits 1 naming each one that matches a
forbidden glob, or no allowed glob when --allow is given. Run it as a pre-commit or CI check on worker branches.
"""
import argparse
import fnmatch
import subprocess
import sys


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--allow", action="append", default=[], metavar="GLOB")
    ap.add_argument("--forbid", action="append", default=[], metavar="GLOB")
    args = ap.parse_args()
    if not args.allow and not args.forbid:
        ap.error("name at least one --allow or --forbid glob")
    out = subprocess.run(["git", "diff", "--name-only", f"{args.base}..{args.head}"],
                         capture_output=True, text=True, check=True).stdout.split()
    hits = [f for f in out if any(fnmatch.fnmatch(f, g) for g in args.forbid)]
    for f in hits:
        print(f"FORBIDDEN {f}")
    outside = [f for f in out if args.allow and not any(fnmatch.fnmatch(f, g) for g in args.allow)]
    for f in outside:
        print(f"NOT ALLOWED {f}")
    print(f"{len(hits)} forbidden, {len(outside)} not allowed, of {len(out)} changed")
    return 1 if hits or outside else 0


if __name__ == "__main__":
    sys.exit(main())
