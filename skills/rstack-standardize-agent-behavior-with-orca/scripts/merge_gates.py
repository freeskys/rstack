#!/usr/bin/env python3
"""Run the repository's merge gates and print one PASS or FAIL line each.

    merge_gates.py <gates-file>

The file holds one `name: command` per line; blank lines and `#` comments are
skipped. Every gate runs even after a failure. Exits 1 when any gate fails.
"""
import subprocess
import sys
import time


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    failed = 0
    for line in open(sys.argv[1]).read().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, _, command = line.partition(":")
        start = time.time()
        r = subprocess.run(command.strip(), shell=True, capture_output=True, text=True)
        status = "PASS" if r.returncode == 0 else "FAIL"
        failed += r.returncode != 0
        print(f"{status} {name.strip()} ({time.time() - start:.0f}s)")
        if r.returncode:
            print("\n".join((r.stdout + r.stderr).splitlines()[-8:]))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
