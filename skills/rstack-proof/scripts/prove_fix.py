#!/usr/bin/env python3
"""Show that a fix's tests fail without the fix and pass with it.

    prove_fix.py --base <rev> [--head <rev>] --tests <glob> [--tests <glob> ...] [--setup <shell>] -- <command>

Runs the command in temporary clones, so the checkout is not touched: on head, and on the base's code with
head's changed test files. The first line of the output is the result:

    PROVED      fails without the fix, passes with it
    NOT PROVED  passes without the fix too
    BROKEN      fails with the fix; CAUSED HERE when the base passes, else ALSO RED ON THE BASE
    NO RESULT   the command could not run: not found, timed out, setup failed, or no changed test file

A test can also fail for the wrong reason, such as a name the old code does not have: read the printed output.
`--setup` prepares each clone, for example by linking installed dependencies. Exits 0, 1, 1, and 2.
"""
import argparse
import os
import signal
import subprocess
import sys
import tempfile
from fnmatch import fnmatch
from pathlib import Path


class NoResult(Exception):
    pass


def git(*args, cwd=None):
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if done.returncode:
        raise NoResult(f"git {args[0]}: {done.stderr.strip()}")
    return done.stdout


def clone(root, where, rev, setup, head=None, tests=()):
    git("clone", "-q", "--shared", "--no-checkout", root, str(where))
    git("checkout", "-q", "--detach", rev, cwd=where)
    if tests:
        git("checkout", "-q", head, "--", *tests, cwd=where)
    if setup:
        done = subprocess.run(setup, shell=True, cwd=where, capture_output=True, text=True)
        if done.returncode:
            raise NoResult(f"setup failed with exit {done.returncode}\n{done.stdout}{done.stderr}")
    return where


def attempt(command, where, timeout):
    """Return (exit code, last lines of output)."""
    try:
        process = subprocess.Popen(command, cwd=where, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                   stdin=subprocess.DEVNULL, start_new_session=True)
    except OSError as error:
        raise NoResult(f"exit 127: {error}") from error
    try:
        output = process.communicate(timeout=timeout)[0]
    except subprocess.TimeoutExpired as error:
        os.killpg(process.pid, signal.SIGKILL)
        process.communicate()
        raise NoResult(f"no end after {timeout} s") from error
    if process.returncode in (126, 127):
        raise NoResult(f"exit {process.returncode}\n{output}")
    return process.returncode, "\n".join(output.splitlines()[-15:])


def main():
    split = sys.argv.index("--") if "--" in sys.argv else len(sys.argv)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--tests", action="append", required=True, metavar="GLOB")
    ap.add_argument("--setup")
    ap.add_argument("--timeout", type=float, default=600)
    args, command = ap.parse_args(sys.argv[1:split]), sys.argv[split + 1:]
    if not command:
        ap.error("give the test command after --")
    try:
        root = git("rev-parse", "--show-toplevel").strip()
        base, head = (git("rev-parse", "--verify", f"{rev}^{{commit}}").strip() for rev in (args.base, args.head))
        changed = git("diff", "--name-only", "-z", "--no-renames", "--diff-filter=AM", base, head, cwd=root).split("\0")
        tests = [name for name in changed if name and any(fnmatch(name, glob) for glob in args.tests)]
        if not tests:
            raise NoResult(f"no test file changed that matches {', '.join(args.tests)}")
        with tempfile.TemporaryDirectory() as tmp:
            code, output = attempt(command, clone(root, Path(tmp, "head"), head, args.setup), args.timeout)
            if code:
                old, before = attempt(command, clone(root, Path(tmp, "base"), base, args.setup), args.timeout)
                print(f"BROKEN\n{f'ALSO RED ON THE BASE, exit {old}:{chr(10)}{before}' if old else 'CAUSED HERE'}\n"
                      f"with the fix, exit {code}:\n{output}")
                return 1
            code, output = attempt(command, clone(root, Path(tmp, "old"), base, args.setup, head, tests), args.timeout)
    except NoResult as error:
        print(f"NO RESULT\n{error}")
        return 2
    if not code:
        print(f"NOT PROVED\nthe tests pass without the fix: {', '.join(tests)}")
        return 1
    print(f"PROVED\n{base[:8]}..{head[:8]}, {', '.join(tests)}\nwithout the fix, exit {code}:\n{output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
