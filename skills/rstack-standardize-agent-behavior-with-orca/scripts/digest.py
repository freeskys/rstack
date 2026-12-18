#!/usr/bin/env python3
"""Condense `orca orchestration check` output to one line per message.

Reads the check output on stdin and prints, for each message, its kind, task,
dispatch, outcome, reviewed commit and verdict. For a worker stopped at an
approval prompt it prints the command and whether every path in it stays inside
the worker's own scratchpad, so the coordinator can tell a routine prompt from
one that needs a look. Nothing is sent to Orca and no state is changed.
"""
import re
import sys

BOX = re.compile(r"[│╌─┌┐└┘├┤┬┴┼╭╮╯╰]+")
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
HEAD = re.compile(r"^(msg_\w+)\s+(\w+)\s+from\s+(\S+)(?:\s+\[(\w+)\])?\s*$")
KV = re.compile(r'(\w[\w.]*)=("(?:[^"\\]|\\.)*"|\S+)')
VERDICT = re.compile(r"\b(PASS|CHANGES NEEDED)\b", re.I)
ACTION = re.compile(r"((?:Coordinator action|Left for you|You need to|Left:)[^.]*\.)")
SHA = re.compile(r"\b(?:commit(?:ted)?|at|reviewed|exact SHA|SHA)\s+([0-9a-f]{7,40})\b", re.I)
PATH = re.compile(r"(/(?:private|var|tmp|Users)/[^\s;\"'|&<>)]*)")
RISKS = (
    ("recursive delete", r"\brm\s+-[a-zA-Z]*r|recursive delete"),
    ("SQL drop", r"\bDROP\s+(DATABASE|SCHEMA|TABLE)|SQL DROP"),
    ("container force-remove", r"docker\s+(rm\s+-f|system\s+prune)|Docker force-remove"),
    ("discards changes", r"git\s+(checkout|restore|reset\s+--hard|stash)|discards uncommitted"),
    ("delete through a variable", r"through a variable"),
)


def clean(text):
    text = ANSI.sub("", text)
    text = BOX.sub(" ", text)
    return re.sub(r"[ \t]+", " ", text)


def split_messages(text):
    messages, current = [], None
    for line in clean(text).splitlines():
        match = HEAD.match(line.strip())
        if match:
            current = {"id": match.group(1), "kind": match.group(2), "from": match.group(3),
                       "severity": match.group(4) or "", "lines": []}
            messages.append(current)
        elif current is not None and line.strip():
            current["lines"].append(line.strip())
    return messages


def payload(lines):
    fields = {}
    for line in lines:
        if line.startswith("payload:"):
            for key, value in KV.findall(line):
                fields[key] = value.strip('"')
    return fields


def risk(text):
    for name, pattern in RISKS:
        if re.search(pattern, text, re.I):
            return name
    return "other"


def inside_scratchpad(command):
    paths = PATH.findall(command)
    return bool(paths) and all("/scratchpad" in p for p in paths)


def prompt_line(lines, fields):
    command = fields.get("approval.summary.detail", "")
    if not command:  # a "Last output" screen: the command sits between its title and the hook notice
        shown = [l for l in lines if not l.startswith("Hook ")]
        start = next((i for i, l in enumerate(shown) if l == "Run shell command"), -1) + 1
        end = next((i for i, l in enumerate(lines) if l.startswith("Hook ")), len(lines))
        command = " ".join(lines[start:end]) if start and end > start else ""
    reason = fields.get("approval.summary.reason", "") or " ".join(l for l in lines if "[careful]" in l)
    where = "scratchpad-only" if inside_scratchpad(command) else "check paths"
    return f'approval={fields.get("approval.approvalId", "?")} {risk(reason + " " + command)} ({where}): {command[:170]}'


def describe(message):
    lines = message["lines"]
    fields = payload(lines)
    body = " ".join(l for l in lines if not l.startswith("payload:"))
    parts = [message["kind"], fields.get("taskId", "-"), fields.get("dispatchId", "-")]
    state = fields.get("approval.state")
    stop = fields.get("stopReason") or fields.get("kind")
    if message["kind"] == "worker_done":
        parts.append("outcome=" + fields.get("outcome", "?"))
        verdict = VERDICT.search(body)
        sha = SHA.search(body)
        if verdict:
            parts.append("verdict=" + verdict.group(1).upper())
        if sha:
            parts.append("commit=" + sha.group(1)[:8])
        parts.append(lines[0][:90] if lines else "")
        action = ACTION.search(body)
        if action:
            parts.append("ACTION: " + action.group(1)[:160])
    elif state == "open" or "waiting for permission" in body or stop == "needs-input":
        parts.append("PROMPT " + prompt_line(lines, fields))
    elif state:
        parts.append(f"approval {state} ({lines[0][:60] if lines else ''})")
    else:
        parts.append((stop + ": " if stop else "") + (lines[0][:100] if lines else ""))
    return " | ".join(parts)


def digest(text):
    messages = split_messages(text)
    if not messages:
        return "no messages"
    return "\n".join(f'{m["id"][:16]} {describe(m)}' for m in messages)


if __name__ == "__main__":
    print(digest(sys.stdin.read()))
