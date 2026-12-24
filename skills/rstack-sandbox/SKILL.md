---
name: rstack-sandbox
description: Check and prefer local Docker Sandboxes (sbx) before executing approved work, with or without Orca.
---

# Run agent work in a Docker sandbox

Docker Sandboxes (`sbx`) run an agent in a microVM. The workflow below works with or without Orca. Orca is only one way to reach the sandbox; the setup, the Git handoff, the guard rule and the cleanup are the same.

Before executing approved work, run `tools/detect-sbx.sh` on the intended execution host. It checks `sbx --version` and `sbx --no-input ls --quiet` (see Docker's [CLI](https://docs.docker.com/reference/cli/sbx/) and [list command](https://docs.docker.com/reference/cli/sbx/ls/) references). `sbx=ready` confirms the CLI and local list check, so prefer a private clone for supported harnesses. The sandbox still needs the task's launch prerequisites below. On `sbx=inside <name>`, this shell already runs in that sandbox ([Docker's markers](https://docs.docker.com/ai/sandboxes/faq/)): do the work here, report it as sandboxed, and skip creating a sandbox and the host fallback. On `sbx=absent` or `sbx=unusable <reason>`, report the status and continue on the host with the destructive command guard on when host execution is authorized. If the task requires sandbox isolation, report the blocker and keep work that requires isolation paused. This skill covers local sandboxes only.

## Create the sandbox

`sbx create` supports claude, codex, copilot, cursor, devin, docker-agent, droid, kiro, opencode and shell. Treat unsupported harnesses as unavailable and apply the authorized host fallback above. Create one sandbox per distinct harness, named `<run-name>-<harness>`. Work on the same harness shares it. Use a separate sandbox for a task that needs its own ports, services or packages, since worktrees in one sandbox share them. See Docker's [create command reference](https://docs.docker.com/reference/cli/sbx/create/).

1. From the repo root, run `sbx create --clone --name <run-name>-<harness> <harness> .`. `--cpus 0`, the default, gives a sandbox every host CPU, so parallel sandboxes compete. When more than one will run at once, ask the user for `--cpus` and `--memory` values to add; the docs give no concurrency limit or sizing advice, so propose none. The agent works on a private clone and the host repo is mounted read-only. Do not point a sandbox at a host Git worktree: it cannot resolve the `.git` pointer and has no Git access. Drop `--clone` only if the user asks; a direct mount is read-write and edits the host working tree in place.
2. Check `sbx secret ls` for the harness's credentials, and for any the tasks need such as a GitHub token. The sandbox proxy injects them into HTTP requests, so they never enter the sandbox. If one is missing, treat the sandbox as `unusable` and apply the authorized host fallback above. If isolation is required, report which credential setup blocks the task.
3. Network is deny-by-default. Ask which hosts the tasks need, such as package registries, and add them with `sbx policy allow network` scoped to this sandbox. Do not widen the global policy.
4. The sandbox mounts the shared skills store read-only. Check `sbx skills ls` for the skills the agent needs, such as the Superpowers skills and, with Orca, `orchestration` and `orca-cli`. Keep the default mode; `readwrite` lets one sandbox change the skills every other sandbox loads, and `--skills=off` leaves the agent without them. Run `rtk --version` in the sandbox as the preflight does for every role host.

## Destructive command guard

The destructive command guard (`careful`, `freeze`, or another) is off only for work whose execution host is a sandbox: a worker whose Orca receipt shows the sandbox host, or a command run with `sbx exec <name> -- <command>`. It stays on for the coordinator and for every worker or command outside a sandbox. Never turn it off from the detect output alone. The sandbox protects the rest of the host, not a directly mounted workspace, which is host data.

Brief each sandbox worker that it does not push or change remotes. Sandboxes forward the host SSH agent by default, and any process inside can ask it to sign, so a worker could otherwise push or sign with the user's key. Offer to run `sbx settings set ssh.agentForwardingEnabled false` and restart the daemon; the setting is global for local sandboxes, and a per-sandbox switch is not documented. Add that each sandbox has its own Docker Engine, so scratch containers run inside it and a database or service on the host is unreachable unless policy allows it. The worker must also leave `.git/hooks`, CI config and other files that run implicitly alone. If the worker needs a service reachable from the host, publish it with `sbx port publish` on a host port no other sandbox uses.

## With Orca workers

Orca treats the sandbox as an SSH host ([Connect Orca to a sandbox](https://docs.docker.com/ai/sandboxes/integrations/orca/)). Run `sbx setup ssh`, then `ssh <run-name>-<harness>.sbx true`. Do not use `sbx setup ssh --auto-create`; it makes workspace-less sandboxes. Add `<run-name>-<harness>.sbx` in Orca (Settings → SSH, username `_default_user_`).

Treat each sandbox as its own execution host. Run the Orca launch check from `rstack-changes-model` against it. That check lists installed agents for the host, so it also confirms the sandbox has the harness. Launch each worker's worktree with Run on set to its sandbox, and confirm from the receipt that it landed there; if it did not, tell the user and ask before running it on the host. Before dispatching more than the first sandbox worker, confirm three things that the Docker docs do not establish:

- `worker_done` reaches the coordinator. A sandbox reaches a host service only as `host.docker.internal`, and the host port must be allowed with `sbx policy allow network localhost:<port>`. If the report does not arrive, ask the user for the Orca runtime's port and allow it for this sandbox only.
- Orca's first connection installs a relay in the sandbox. The docs name no hosts for it. If the connection fails or hangs under the default policy, report it and ask the user which host to allow.
- The agent discovers the skills from step 4 when Orca launches it over SSH instead of `sbx run`, and Orca's `new-child` worktrees work on a `--clone` sandbox.

## Without Orca

Run the agent with `sbx run --name <run-name>-<harness>` or run commands with `sbx exec <name> -- <command>`. A running agent cannot move itself into a sandbox: the user starts it, or the agent runs only the commands it sends through `sbx exec`.

## Bring commits back

Commits made in a sandbox reach the host only by fetch. Keep the sandbox running, since fetching fails on a stopped one and does not start it. Check `sbx ls` before each dispatch and before each fetch, and restart a stopped sandbox with `sbx run --detach --name <run-name>-<harness>`. The docs do not say whether an open SSH session keeps a sandbox running or whether SSH starts one. After the first commit, run `git fetch sandbox-<run-name>-<harness>` on the host and confirm that exact commit with `git cat-file -e <sha>`. Review and integrate from `sandbox-<run-name>-<harness>/<branch>`. The docs do not say whether commits in Orca's worktrees appear in the sandbox remote. If the commit is not visible from the host, stop and tell the user: a review gate cannot use commits that stay in the sandbox. In direct-mount mode, also inspect `.git/hooks`, CI config, `Makefile`, package scripts and IDE or AI settings before running modified code; they do not appear in `git diff`.

Findings files and receipts written in a sandbox are not commits, so a fetch does not bring them. Copy each one to the host path its brief names before a script reads it.

## Clean up

At the finish step, offer to remove each sandbox with `sbx rm` and its Orca SSH target, only after every approved commit from it is integrated on the host. `sbx rm` deletes the VM and the `sandbox-<name>` remote, so unfetched commits are lost. Remove only after the user agrees.
