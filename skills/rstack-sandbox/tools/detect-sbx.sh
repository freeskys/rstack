#!/bin/sh
# Prints one line: "sbx=ready", "sbx=unusable <reason>" or "sbx=absent". Exit 0 only when ready.
# Orca's sandbox integration needs Docker Sandboxes 0.37.0 or later and a Docker login.
command -v sbx >/dev/null 2>&1 || { echo "sbx=absent"; exit 1; }
v=$(sbx version 2>/dev/null | sed -n 's/^[^0-9]*\([0-9][0-9.]*\).*/\1/p' | head -n1)
[ -n "$v" ] || { echo "sbx=unusable cannot read version"; exit 1; }
[ "$(printf '%s\n0.37.0\n' "$v" | sort -V | head -n1)" = "0.37.0" ] || { echo "sbx=unusable version $v is older than 0.37.0"; exit 1; }
sbx ls >/dev/null 2>&1 || { echo "sbx=unusable not signed in or daemon down (run: sbx login)"; exit 1; }
echo "sbx=ready"
