#!/bin/sh
# Prints one line: "sbx=ready", "sbx=inside <name>", "sbx=unusable <reason>" or "sbx=absent". Exit 0 only when ready.
# Orca's sandbox integration needs Docker Sandboxes 0.37.0 or later and a Docker login.
# Docker sets both variables in a local sandbox. IS_SANDBOX alone is also set by hand on ordinary hosts.
[ "${IS_SANDBOX:-}" = 1 ] && [ -n "${SANDBOX_NAME:-}" ] && { echo "sbx=inside $SANDBOX_NAME"; exit 1; }
command -v sbx >/dev/null 2>&1 || { echo "sbx=absent"; exit 1; }
version_output=$(sbx --version 2>/dev/null) || { echo "sbx=unusable cannot read version"; exit 1; }
v=$(printf '%s\n' "$version_output" | sed -n 's/^[^0-9]*\([0-9][0-9.]*\).*/\1/p' | head -n1)
[ -n "$v" ] || { echo "sbx=unusable cannot read version"; exit 1; }
[ "$(printf '%s\n0.37.0\n' "$v" | sort -V | head -n1)" = "0.37.0" ] || { echo "sbx=unusable version $v is older than 0.37.0"; exit 1; }
if ! readiness=$(sbx --no-input ls --quiet 2>&1); then
    reason=$(printf '%s\n' "$readiness" | sed -n '1p')
    printf 'sbx=unusable %s\n' "${reason:-sandbox list failed}"
    exit 1
fi
echo "sbx=ready"
