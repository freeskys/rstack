#!/usr/bin/env python3
"""List every workflow harness and its models, reusing a local cache.

Usage: python3 catalog.py [--cache PATH] [--refresh] [--ttl SECONDS] [--defaults]
       python3 catalog.py --check [ROLE=AGENT[:MODEL:EFFORT] ...] [--environment TARGET]
           [--worktree SELECTOR] [--orca EXECUTABLE]
Prints one compact JSON snapshot. A later run skips catalog commands whose executable
path and mtime are unchanged and whose cached entry is younger than the TTL.
--defaults prints only the role defaults and tiers read from SKILL.md, querying nothing.
--check runs the read-only Orca launch check and prints one verdict per role (ok, fail or
unverified), uncached. It exits 1 unless the runtime is ready and every role is ok.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

TIMEOUT_SECONDS = 20
DEFAULT_TTL_SECONDS = 24 * 60 * 60
SKIP_LINE_PREFIXES = ("available", "default model", "you are", "usage", "models:")
SKILL = Path(__file__).resolve().parents[1] / "SKILL.md"
ROLE_EFFORT = "medium"  # every role's effort; efforts are printed only for models without it
LAUNCH_CAPABILITY = "orchestration.worker-launch-preferences.v1"
# Harnesses whose model is fixed by creating a session on it first. start_worker.py runs these steps;
# add a harness here only after a live start proved each value.
#   create: makes a session on {model} without a screen; session: finds its ID in that output;
#   attach: opens it in a terminal; status: the model name shown on that screen;
#   working: text shown while it runs a turn; unsent: text shown while a pasted brief waits in its input box.
SESSION_HARNESSES = {
    "opencode": {
        "create": ("opencode", "run", "-m", "{model}", "--format", "json",
                   "Reply with the single word ok. Do nothing else."),
        "session": r'"sessionID":\s*"(ses_[A-Za-z0-9]+)"',
        "attach": "opencode --standalone -s {session}",
        "status": r"Build\s+·\s+([^\n]+)",
        "working": "esc interrupt",
        "unsent": "[Pasted ",
    },
}


@dataclass(frozen=True)
class HarnessSpec:
    id: str
    executable: str
    args: tuple[str, ...]
    kind: str


HARNESSES = (
    HarnessSpec("claude", "claude", (), "claude"),
    HarnessSpec("codex", "codex", ("debug", "models"), "codex"),
    HarnessSpec("antigravity", "agy", ("models",), "lines"),
    HarnessSpec("opencode", "opencode", ("models",), "lines"),
    HarnessSpec("pi", "pi", ("--list-models",), "lines"),
    HarnessSpec("kilo", "kilo", ("models",), "lines"),
    HarnessSpec("grok", "grok", ("models",), "bullet"),
)


def default_cache_path() -> Path:
    return Path.home() / ".cache" / "rstack" / "harness-catalog.json"


def model_option(
    model_id: str,
    efforts: list[str] | None = None,
    default_effort: str | None = None,
    is_default: bool = False,
) -> dict:
    return {
        "id": model_id,
        "efforts": list(efforts or []),
        "default_effort": default_effort,
        "default": is_default,
    }


def parse_bullets(text: str) -> list[dict]:
    options = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith(("*", "-")):
            continue
        body = stripped.lstrip("*- ").strip()
        is_default = body.endswith("(default)")
        model_id = body.removesuffix("(default)").strip()
        if model_id:
            options.append(model_option(model_id, is_default=is_default))
    return options


def parse_lines(text: str) -> list[dict]:
    options = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.lower().startswith(SKIP_LINE_PREFIXES):
            continue
        options.append(model_option(stripped))
    return options


def parse_codex(text: str) -> list[dict]:
    payload = json.loads(text)
    options = []
    for item in payload.get("models", []):
        model_id = item.get("slug") or item.get("id")
        if not model_id:
            continue
        efforts = [
            level["effort"]
            for level in item.get("supported_reasoning_levels", [])
            if level.get("effort")
        ]
        options.append(model_option(model_id, efforts, item.get("default_reasoning_level")))
    return options


def parse_claude(path: Path) -> list[dict]:
    payload = json.loads(path.read_text())
    raw_models = payload.get("catalog", {}).get("config", {}).get("models", [])
    options = []
    for item in raw_models:
        model_id = item.get("id")
        if not model_id:
            continue
        thinking = item.get("thinking") or {}
        efforts = [option["id"] for option in thinking.get("effort_options", []) if option.get("id")]
        options.append(model_option(model_id, efforts))
    return options


def parse_orca_agents(text: str) -> list[str]:
    payload = json.loads(text)
    result = payload.get("result", payload)
    return [agent["id"] for agent in result.get("agents", []) if agent.get("id")]


def interpret_orca_models(text: str) -> dict:
    payload = json.loads(text)
    if payload.get("ok") is False:
        error = payload.get("error") or {}
        if error.get("code") == "capability_unsupported":
            return {"models": [], "error": None, "note": error.get("message")}
        return {"models": [], "error": error.get("message") or "catalog failed"}
    result = payload.get("result", payload)
    options = []
    for item in result.get("models") or []:
        model_id = item.get("id")
        if not model_id:
            continue
        efforts = [effort["value"] for effort in item.get("efforts") or [] if effort.get("value")]
        options.append(model_option(model_id, efforts, item.get("defaultEffort")))
    return {"models": options, "error": None}


def compact_models(models: list[dict]) -> list:
    """An ID alone when the model takes the role effort or lists none; else the ID with what differs."""
    compact = []
    for model in models:
        extra = {}
        if model["efforts"] and ROLE_EFFORT not in model["efforts"]:
            extra["efforts"] = model["efforts"]
        if model["default"]:
            extra["default"] = True
        compact.append({"id": model["id"], **extra} if extra else model["id"])
    return compact


def skill_tables(text: str) -> dict[str, list[dict]]:
    """Map each table's header to its rows, as header-to-cell dicts. The first table with a header wins;
    tables inside code fences are examples and are skipped."""
    tables, header, fenced = {}, None, False
    for line in text.splitlines():
        fenced ^= line.startswith("```")
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")] if line.startswith("|") and not fenced else None
        if cells is None:
            header = None
        elif header is None:
            header, key = cells, " | ".join(cells)
            rows = [] if key in tables else tables.setdefault(key, [])  # a later duplicate is ignored
        elif not set("".join(cells)) <= set("-: "):
            rows.append(dict(zip(header, cells)))
    return tables


def read_defaults() -> dict:
    text = SKILL.read_text()
    tables = skill_tables(text)
    review = next((line for line in text.splitlines() if line.startswith("Review follows Execution")), None)
    return {
        "roles": tables.get("Role | Harness | Model | Effort", []),
        "tiers": tables.get("Harness | Plan tier | Execute tier | Effort", []),
        "review": review,
    }


def fingerprint(path: Path) -> str:
    return f"{path}|{path.stat().st_mtime_ns}"


def claude_catalog_file() -> Path | None:
    directory = Path.home() / ".claude" / "cache" / "model-catalog"
    if not directory.is_dir():
        return None
    candidates = [
        path for path in directory.glob("*.json")
        if "headless-failed" not in path.name and not path.name.endswith(".badges.json")
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda path: path.stat().st_mtime_ns)


def harness_fingerprint(spec: HarnessSpec, executable: str) -> str:
    parts = [fingerprint(Path(executable))]
    if spec.kind == "claude":
        catalog = claude_catalog_file()
        if catalog is not None:
            parts.append(fingerprint(catalog))
    return "|".join(parts)


def read_cache(path: Path) -> dict:
    if not path.is_file():
        return {"version": 1, "entries": {}}
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError:
        return {"version": 1, "entries": {}}
    if not isinstance(data, dict) or not isinstance(data.get("entries"), dict):
        return {"version": 1, "entries": {}}
    return {"version": 1, "entries": dict(data["entries"])}


def write_cache(path: Path, entries: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps({"version": 1, "entries": entries}, indent=2) + "\n")
    temporary.replace(path)


def fresh(entry: dict | None, current: str, now: float, ttl: int, refresh: bool) -> bool:
    if refresh or not entry or entry.get("error") or entry.get("fingerprint") != current:
        return False
    return now - float(entry.get("fetched_at", 0)) < ttl


def command_error(completed: subprocess.CompletedProcess[str]) -> str | None:
    if completed.returncode == 0:
        return None
    detail = (completed.stderr or completed.stdout).strip().splitlines()
    return detail[0] if detail else f"exit {completed.returncode}"


def run_command(argv: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, capture_output=True, text=True, timeout=TIMEOUT_SECONDS, check=False)


def query_text_catalog(executable: str, args: tuple[str, ...], kind: str) -> dict:
    try:
        completed = run_command([executable, *args])
    except subprocess.TimeoutExpired:
        return {"models": [], "error": "timed out"}
    error = command_error(completed)
    if error:
        return {"models": [], "error": error}
    try:
        if kind == "bullet":
            models = parse_bullets(completed.stdout)
        elif kind == "codex":
            models = parse_codex(completed.stdout)
        else:
            models = parse_lines(completed.stdout)
    except json.JSONDecodeError as error:
        return {"models": [], "error": f"unreadable catalog: {error}"}
    return {"models": models, "error": None}


def query_claude() -> dict:
    catalog = claude_catalog_file()
    if catalog is None:
        return {"models": [], "error": "no local model catalog"}
    try:
        return {"models": parse_claude(catalog), "error": None}
    except (OSError, json.JSONDecodeError, ValueError) as error:
        return {"models": [], "error": f"unreadable catalog: {error}"}


def query_harness(spec: HarnessSpec, executable: str) -> dict:
    if spec.kind == "claude":
        return query_claude()
    return query_text_catalog(executable, spec.args, spec.kind)


def stored_entry(current: str, now: float, executable: str, queried: dict, extra: dict) -> dict | None:
    if queried.get("error"):
        return None
    return {
        "fingerprint": current,
        "fetched_at": now,
        "installed": True,
        "executable": executable,
        "error": None,
        **extra,
    }


def public_harness(spec_id: str, executable: str | None, models: list[dict], error: str | None, cached: bool) -> dict:
    return {
        "id": spec_id,
        "installed": executable is not None,
        "executable": executable,
        "models": models,
        "error": error,
        "cached": cached,
    }


def absent_harness(spec_id: str) -> dict:
    return public_harness(spec_id, None, [], None, False)


def query_orca_agent(executable: str, agent_id: str) -> dict:
    try:
        completed = run_command([executable, "agent", "models", "--agent", agent_id, "--json"])
    except subprocess.TimeoutExpired:
        return {"id": agent_id, "models": [], "error": "timed out"}
    try:
        interpreted = interpret_orca_models(completed.stdout)
    except json.JSONDecodeError:
        return {"id": agent_id, "models": [], "error": command_error(completed) or "unreadable catalog"}
    return {"id": agent_id, **interpreted}


def query_orca_installed(executable: str) -> dict:
    try:
        completed = run_command([executable, "agent", "installed", "--json"])
    except subprocess.TimeoutExpired:
        return {"agent_ids": [], "error": "timed out"}
    error = command_error(completed)
    if error:
        return {"agent_ids": [], "error": error}
    try:
        return {"agent_ids": parse_orca_agents(completed.stdout), "error": None}
    except json.JSONDecodeError as error:
        return {"agent_ids": [], "error": f"unreadable catalog: {error}"}


def public_orca(executable: str | None, agents: list[dict], error: str | None, cached: bool) -> dict:
    visible = []
    for agent in agents:
        row = {"id": agent["id"], "models": compact_models(agent.get("models", [])), "error": agent.get("error")}
        if agent.get("note"):
            row["note"] = agent["note"]
        visible.append(row)
    return {
        "installed": executable is not None,
        "executable": executable,
        "agents": visible,
        "error": error,
        "cached": cached,
    }


def reusable_agents(saved: dict | None, current: str, moment: float, ttl: int, refresh: bool) -> dict[str, dict]:
    if refresh or not saved or saved.get("fingerprint") != current:
        return {}
    reusable = {}
    for agent in saved.get("agents", []):
        if agent.get("error"):
            continue
        if moment - float(agent.get("fetched_at", saved.get("fetched_at", 0))) >= ttl:
            continue
        reusable[agent["id"]] = agent
    return reusable


def resolve_orca(executable: str | None, saved: dict | None, moment: float, ttl: int, refresh: bool) -> tuple[dict, dict | None]:
    if executable is None:
        return public_orca(None, [], None, False), None
    current = fingerprint(Path(executable))
    installed_is_fresh = fresh(saved, current, moment, ttl, refresh)
    if installed_is_fresh and saved is not None:
        agent_ids = list(saved.get("agent_ids") or [agent["id"] for agent in saved.get("agents", [])])
    else:
        installed = query_orca_installed(executable)
        agent_ids = installed["agent_ids"]
        if installed["error"]:
            return public_orca(executable, [], installed["error"], False), None
    cached_agents = reusable_agents(saved, current, moment, ttl, refresh)
    pending = [agent_id for agent_id in agent_ids if agent_id not in cached_agents]
    queried = query_pending_agents(executable, pending)
    agents = [
        cached_agents[agent_id] if agent_id in cached_agents else {**queried[agent_id], "fetched_at": moment}
        for agent_id in agent_ids
    ]
    stored = {
        "fingerprint": current,
        "fetched_at": saved.get("fetched_at", moment) if installed_is_fresh and saved else moment,
        "installed": True,
        "executable": executable,
        "agent_ids": agent_ids,
        "agents": [agent for agent in agents if not agent.get("error")],
        "error": None,
    }
    return public_orca(executable, agents, None, not pending and installed_is_fresh), stored


def query_pending_agents(executable: str, agent_ids: list[str]) -> dict[str, dict]:
    if not agent_ids:
        return {}
    with ThreadPoolExecutor(max_workers=len(agent_ids)) as pool:
        results = pool.map(lambda agent_id: query_orca_agent(executable, agent_id), agent_ids)
    return dict(zip(agent_ids, results))


def build_snapshot(cache_path: Path, refresh: bool, ttl: int, now: float | None = None) -> dict:
    moment = time.time() if now is None else now
    saved = read_cache(cache_path)
    entries = dict(saved["entries"])
    pending: list[tuple[HarnessSpec, str, str]] = []
    rows: dict[str, dict] = {}

    for spec in HARNESSES:
        executable = shutil.which(spec.executable)
        if executable is None:
            rows[spec.id] = absent_harness(spec.id)
            continue
        current = harness_fingerprint(spec, executable)
        entry = entries.get(spec.id)
        if fresh(entry, current, moment, ttl, refresh):
            rows[spec.id] = public_harness(spec.id, executable, entry["models"], None, True)
            continue
        pending.append((spec, executable, current))

    with ThreadPoolExecutor(max_workers=max(1, len(pending))) as pool:
        harness_results = {
            spec.id: pool.submit(query_harness, spec, executable)
            for spec, executable, _current in pending
        }
    for spec, executable, current in pending:
        queried = harness_results[spec.id].result()
        rows[spec.id] = public_harness(spec.id, executable, queried["models"], queried["error"], False)
        stored = stored_entry(current, moment, executable, queried, {"models": queried["models"]})
        entries = without_or_with(entries, spec.id, stored)

    orca, stored_orca = resolve_orca(shutil.which("orca"), entries.get("orca"), moment, ttl, refresh)
    entries = without_or_with(entries, "orca", stored_orca)
    write_cache(cache_path, entries)
    harnesses = [{**rows[spec.id], "models": compact_models(rows[spec.id]["models"])} for spec in HARNESSES]
    listed = {row["id"]: row["models"] for row in harnesses if row["models"]}
    for agent in orca["agents"]:
        if agent["models"] and agent["models"] == listed.get(agent["id"]):
            agent["models"] = "same as harness"
    return {"defaults": read_defaults(), "harnesses": harnesses, "orca": orca}


def without_or_with(entries: dict, key: str, stored: dict | None) -> dict:
    updated = dict(entries)
    if stored is None:
        updated.pop(key, None)
    else:
        updated[key] = stored
    return updated


def resolve_orca_cli() -> str:
    """The order in SKILL.md's Orca launch check. A choice that cannot run is not replaced."""
    if os.environ.get("ORCA_CLI_COMMAND"):
        return os.environ["ORCA_CLI_COMMAND"]
    if os.environ.get("ORCA_DEV_REPO_ROOT"):
        return "orca-dev"
    if sys.platform.startswith("linux") and not os.environ.get("ORCA_TERMINAL_HANDLE"):
        return "orca-ide"
    return "orca"


def orca_result(argv: list[str]) -> tuple[dict, str | None]:
    """The `result` of one `--json` Orca command, or why there is none."""
    try:
        completed = run_command([*argv, "--json"])
        payload = json.loads(completed.stdout)
    except subprocess.TimeoutExpired:
        return {}, "timed out"
    except OSError as error:
        return {}, str(error)
    except json.JSONDecodeError:
        return {}, command_error(completed) or "unreadable output"
    if payload.get("ok") is False:
        return {}, (payload.get("error") or {}).get("message") or "command failed"
    return payload.get("result", payload), None


def model_flag_help(executable: str) -> str:
    """The sentences naming the agents that accept --model, or "" when the help cannot say."""
    try:
        completed = run_command([executable, "orchestration", "worker-start", "--help"])
    except (OSError, subprocess.TimeoutExpired):
        return ""
    line = next((line for line in completed.stdout.splitlines() if "--model supports" in line), "")
    return line.split("Other agents", 1)[0]


def judge_role(agent: str, model: str | None, effort: str, installed: dict, models: tuple,
               flag_help: str, capability: str) -> tuple[str, list[str]]:
    listing, listing_error = installed
    if listing_error:
        return "unverified", [f"installed agents: {listing_error}"]
    if agent not in listing:
        return "fail", [f"{agent} is not installed on this host"]
    if model is None:
        return ("ok", []) if effort == "default" else ("fail", ["--effort requires --model"])
    failed, unknown = [], []
    pinned = agent in SESSION_HARNESSES  # start_worker.py sets the model, not worker-start
    if capability != "ok" and not pinned:
        (failed if capability.startswith("missing") else unknown).append(f"{LAUNCH_CAPABILITY} is {capability}")
    result, error = models
    option = next((item for item in result.get("models") or [] if item.get("id") == model), None)
    if error:
        unknown.append(f"model list: {error}")
    elif option is None:
        failed.append("model is not listed")
    elif effort != "default" and not pinned:
        efforts = [level.get("value") for level in option.get("efforts") or []]
        if not efforts:
            unknown.append("the model lists no efforts")
        elif effort not in efforts:
            failed.append(f"model does not support effort {effort}")
    if pinned:
        if effort != "default":
            failed.append(f"{listing[agent]} accepts no effort; save default")
    elif not flag_help:
        unknown.append("worker-start help does not say which agents accept --model")
    elif not any(re.search(rf"\b{re.escape(name)}\b", flag_help, re.I) for name in (agent, listing[agent])):
        failed.append(f"worker-start does not accept --model for {agent}")
    if effort != "default" and not pinned and flag_help:
        if "--effort" not in flag_help:
            unknown.append("worker-start help does not say that it accepts --effort")
        elif agent == "dsh":
            unknown.append("worker-start takes --effort for dsh in Chat mode only")
    if failed:
        return "fail", failed + unknown
    return ("unverified", unknown) if unknown else ("ok", [])


def parse_role(text: str) -> tuple[str, str, str | None, str]:
    """ROLE=AGENT or ROLE=AGENT:MODEL:EFFORT; a model ID may itself hold colons."""
    role, _, choice = text.partition("=")
    agent, _, rest = choice.partition(":")
    model, _, effort = rest.rpartition(":")
    if not role or not agent or (rest and not (model and effort)):
        raise ValueError(f"expected ROLE=AGENT or ROLE=AGENT:MODEL:EFFORT, got {text!r}")
    return role, agent, model or None, effort or "default"


def launch_check(executable: str, roles: list, environment: str, worktree: str | None) -> dict:
    def status(target: str) -> tuple[dict, str | None]:
        result, error = orca_result([executable, "status", "--environment", target])
        return result.get("runtime") or {}, error

    runtime, error = status(environment)
    ready = runtime.get("reachable") is True and runtime.get("state") == "ready"
    report = {"orca": executable, "environment": environment,
              "runtime": "ready" if ready else error or f"not ready: {runtime.get('state')}", "roles": []}
    if not roles:
        return report
    capability = "ok"
    hosts = {environment: (runtime, ready)}
    if environment != "local":
        home, error = status("local")  # the Run home
        hosts["local"] = (home, not error and home.get("reachable") is True and home.get("state") == "ready")
    unconfirmed = [host for host, (_found, up) in hosts.items() if not up]
    missing = [host for host, (found, up) in hosts.items()
               if up and LAUNCH_CAPABILITY not in (found.get("capabilities") or [])]
    if missing:
        capability = f"missing on {' and '.join(missing)}"
    elif unconfirmed:
        capability = f"unconfirmed on {' and '.join(unconfirmed)}"
    report["launch_preferences"] = capability
    if not ready:
        report["roles"] = [{"role": role[0], "verdict": "unverified", "problems": ["runtime is not ready"]}
                           for role in roles]
        return report
    scope = ["--environment", environment, *(["--worktree", worktree] if worktree else [])]
    result, error = orca_result([executable, "agent", "installed", *scope])
    installed = ({item["id"]: item.get("name") or item["id"] for item in result.get("agents") or []}, error)
    wanted = sorted({agent for _role, agent, model, _effort in roles if model and agent in installed[0]})
    listed = {agent: orca_result([executable, "agent", "models", "--agent", agent, *scope]) for agent in wanted}
    flag_help = model_flag_help(executable) if wanted else ""
    for role, agent, model, effort in roles:
        verdict, problems = judge_role(agent, model, effort, installed, listed.get(agent, ({}, None)),
                                       flag_help, capability)
        row = {"role": role, "agent": agent, "model": model, "effort": effort, "verdict": verdict,
               "start": "session" if model and agent in SESSION_HARNESSES else "worker-start"}
        report["roles"].append({**row, "problems": problems} if problems else row)
    return report


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="List harnesses and models, using a local cache.")
    parser.add_argument("--cache", type=Path, default=default_cache_path())
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--ttl", type=int, default=DEFAULT_TTL_SECONDS)
    parser.add_argument("--defaults", action="store_true", help="print only the defaults from SKILL.md")
    parser.add_argument("--check", nargs="*", action="extend", type=parse_role, metavar="ROLE=AGENT[:MODEL:EFFORT]")
    parser.add_argument("--environment", default="local")
    parser.add_argument("--worktree")
    parser.add_argument("--orca", help="a workflow-pinned Orca executable")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.check is not None:
        report = launch_check(args.orca or resolve_orca_cli(), args.check, args.environment,
                              args.worktree)
        json.dump(report, sys.stdout, separators=(",", ":"))
        sys.stdout.write("\n")
        return int(report["runtime"] != "ready" or any(row["verdict"] != "ok" for row in report["roles"]))
    snapshot = {"defaults": read_defaults()} if args.defaults else build_snapshot(args.cache, args.refresh, args.ttl)
    json.dump(snapshot, sys.stdout, separators=(",", ":"))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
