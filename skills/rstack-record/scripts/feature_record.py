#!/usr/bin/env python3
"""Keep the record of a feature: add entries while the work goes on, then close and check it.

    feature_record.py <record.md> --add <section> "<entry>" ...
    feature_record.py <record.md> --findings <area>=<file> ... [--plan <file> ...] [--checklist <file> ...] [--check]

`--add` puts one entry in "Decisions", "Known bugs", "Your checklist", or "Not checked", starts the record when there is
none, and refuses an entry in the wrong form. The record says "In progress" until it is closed with `--findings`.

`--findings` is the last findings file of a review, `--plan` a plan the goal had, `--checklist` a document with
steps for a person. Without `--check` the script writes the parts it can work out: the commit, the known bugs (the
deferred findings), links to the checklists, and in a new record what the user approved. They stand between markers;
the rest of the file is left as it is. With `--check` it changes nothing and names every gap.

The goal is not finished, and nothing is written, while a Critical, High, approved, or undecided finding is open, a
plan's status is not IMPLEMENTED, or a findings file has a newer round beside it.
Exits 0 when written or complete, 1 when the check finds a gap, 2 when the input is wrong or the goal is not finished.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "rstack-triage/scripts"))
from triage import LEVELS, load  # noqa: E402

SECTIONS = ("What it does", "Decisions", "Known bugs", "Your checklist", "Not checked")
IN_PROGRESS = "> In progress: decisions and open points so far."


def block(name: str, body: str) -> str:
    return f"<!-- rstack:{name} -->\n{body}\n<!-- /rstack:{name} -->"


def newer_round(path: Path) -> Path | None:
    """`review-10.json` is newer than `review-9.json`."""
    this = re.fullmatch(r"(.*?)(\d+)(\.\w+)", path.name)
    if not this:
        return None
    rounds = {}
    for other in path.parent.iterdir():
        found = re.fullmatch(re.escape(this[1]) + r"(\d+)" + re.escape(this[3]), other.name)
        if found:
            rounds[int(found[1])] = other
    last = max(rounds, default=0)
    return rounds[last] if last > int(this[2]) else None


def read_findings(sources: list[str]) -> tuple[str, dict[str, str]]:
    """Return the list of known bugs, and what the user said about each finding."""
    bugs, approved = [], {}
    for source in sources:
        area, found, name = source.partition("=")
        if not found:
            raise ValueError(f"write --findings as <area>=<file>: {source}")
        path = Path(name)
        parts = load(path)
        newer = newer_round(path)
        if newer:
            raise ValueError(f"{path.name} is outdated: use {newer.name}")
        still_open = parts["Fix"] + parts["Decide"]
        if still_open:
            raise ValueError(f"{area} is not finished: " + "; ".join(still_open))
        parts["Deferred"] = [re.sub(r"^\[(\w+), user accepted\](.*)", r"[\1]\2, accepted by the user", " ".join(line.split()))
                             for line in parts["Deferred"]]
        bugs += [re.sub(r"^\[(\w+)\] ", rf"[\1] {area} ", " ".join(line.split())) for line in parts["Deferred"]
                 + [f"{line}, there before this change" for line in parts["Outside"]]]
        for item in json.loads(path.read_text()):
            words = item.get("approved") or item.get("accepted")
            if words:
                approved[f"{area} {item['id']}"] = f"{item['title']}. The user said: {str(words).rstrip('.')}."
    bugs.sort(key=lambda line: -LEVELS.index(line[1:line.index("]")]))
    return "\n".join(f"- {line}" for line in bugs or ["None known."]), approved


def check_plans(plans: list[Path]) -> None:
    for plan in plans:
        status = re.search(r"^> \*\*Status: ([A-Z ]+)\.", plan.read_text(), re.MULTILINE)
        if not status or status[1] != "IMPLEMENTED":
            raise ValueError(f"{plan} is not finished: its status is {status[1] if status else 'missing'}")


def checklist_links(checklists: list[Path], record: Path) -> str:
    lines = []
    for path in checklists:
        mark = " " if re.search(r"^\s*[-*] \[ \] ", path.read_text(), re.MULTILINE) else "x"
        where = os.path.relpath(path.resolve(), record.resolve().parent)
        lines.append(f"- [{mark}] Work through [{path.name}](<{where}>). Done when: it has no open step.")
    return "\n".join(lines)


def described_commit() -> str:
    done = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    return f"> Describes commit `{done.stdout.strip()}`, {date.today()}." if done.returncode == 0 else f"> Written {date.today()}."


def gaps(text: str, expected: list[str], approved: dict[str, str]) -> list[str]:
    parts = dict(re.findall(r"^## (.+?) *\n((?:(?!## ).*(?:\n|\Z))*)", text, re.MULTILINE))
    parts = {name: re.sub(r"<!--.*?-->", "", body).strip() for name, body in parts.items()}
    found = [f"{name}: missing section" for name in SECTIONS if name not in parts]
    found += [f"{name}: empty; write 'None.' when that is true" for name in SECTIONS if parts.get(name) == ""]
    found += ["in progress: close it by running this with --findings"] if IN_PROGRESS in text else []
    found += [f"{part.split()[1]}: out of date; run this without --check" for part in expected if part not in text]
    for name, needed in (("Decisions", "Why:"), ("Your checklist", "Done when:")):
        for entry in re.split(r"\n(?=- )", parts.get(name, "")):
            if not entry.startswith("- "):
                continue
            if name == "Your checklist" and not re.match(r"- \[[ x]\] ", entry):
                found.append(f"{name}: start with '- [ ]' or '- [x]': {entry[:60]}")
            if not re.search(rf"{needed}\s*\S", entry):
                found.append(f"{name}: nothing after '{needed}' in: {entry[:60]}")
    found += [f"Decisions: does not mention {name}, which the user decided: {words}" for name, words in approved.items()
              if not re.search(rf"\b{re.escape(name)}\b", parts.get("Decisions", ""))]
    found += [f"placeholder left: {word}" for word in sorted(set(re.findall(r"\b(?:TODO|TBD|FIXME)\b", text)))]
    return found


def entry_line(section: str, entry: str) -> str:
    entry = " ".join(entry.split())
    if not entry:
        raise ValueError(f"{section}: the entry is empty")
    if section == "Decisions":
        if not re.match(r"[\w -]{1,40}: ", entry) or not re.search(r"Why:\s*\S", entry):
            raise ValueError("Decisions: write '<who decided>: <decision>. Why: <reason>.'")
        return f"- {date.today()}, {entry}"
    if section == "Known bugs":
        if not re.match(rf"\[({'|'.join(LEVELS)})\] \S", entry):
            raise ValueError(f"Known bugs: start with the severity, one of {', '.join(f'[{level}]' for level in LEVELS)}")
    elif section == "Your checklist":
        if not re.search(r"Done when:\s*\S", entry):
            raise ValueError("Your checklist: write '<action and place>. Done when: <what they can see>.'")
        return f"- [ ] {entry}"
    elif section != "Not checked":
        raise ValueError(f"--add takes {', '.join(SECTIONS[1:])}, not {section}")
    return f"- {entry}"


def add(text: str, section: str, line: str) -> str:
    found = re.search(rf"^## {section} *\n((?:(?!## ).*(?:\n|\Z))*)", text, re.MULTILINE)
    if not found:
        raise ValueError(f"the record has no section {section}")
    body = found[1].strip()
    undated = [re.sub(r"^- \d{4}-\d\d-\d\d, ", "- ", old) for old in (*body.splitlines(), line)]
    if undated[-1] in undated[:-1]:
        return text
    body = re.sub(r"(?:^|\n)None\.$", "", body)
    joint = "\n" if body.rsplit("\n", 1)[-1].startswith("- ") else "\n\n"
    after = "\n" if text[found.end():] else ""
    return f"{text[:found.start(1)]}\n{(body + joint).lstrip()}{line}\n{after}{text[found.end():]}"


def new_record(record: Path, approved: dict[str, str]) -> str:
    filled = {"Known bugs": block("known-bugs", ""), "Your checklist": block("checklists", ""),
              "Decisions": "\n".join(f"- {name}: {words} Why:" for name, words in approved.items())}
    sections = "".join(f"\n## {name}\n" + (f"\n{filled[name]}\n" if filled.get(name) else "") for name in SECTIONS)
    return f"# {record.stem.replace('-', ' ').capitalize()}\n\n{block('commit', IN_PROGRESS)}\n{sections}"


def put(text: str, name: str, body: str) -> str:
    pattern = re.compile(rf"<!-- rstack:{name} -->.*?<!-- /rstack:{name} -->", re.DOTALL)
    if not pattern.search(text):
        raise ValueError(f"the record has no <!-- rstack:{name} --> and <!-- /rstack:{name} -->; add both lines")
    return pattern.sub(lambda _: block(name, body), text, count=1)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("record", type=Path)
    parser.add_argument("--add", action="append", default=[], nargs=2, metavar=("SECTION", "ENTRY"))
    parser.add_argument("--findings", action="append", default=[], metavar="AREA=FILE")
    parser.add_argument("--plan", action="append", default=[], type=Path)
    parser.add_argument("--checklist", action="append", default=[], type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        if args.add:
            if args.check or args.findings or args.plan or args.checklist:
                raise ValueError("--add stands alone; close the record in a separate run")
            text = args.record.read_text() if args.record.is_file() else new_record(args.record, {})
            for section, entry in args.add:
                text = add(text, section, entry_line(section, entry))
            args.record.parent.mkdir(parents=True, exist_ok=True)
            args.record.write_text(text)
            print(f"added to {args.record}")
            return 0
        if args.check and not args.record.is_file():
            raise ValueError(f"no record at {args.record}")
        if not args.check and not args.findings:
            raise ValueError("name the last findings file of each review: --findings <area>=<file>")
        bugs, approved = read_findings(args.findings)
        check_plans(args.plan)
        links = checklist_links(args.checklist, args.record)
        if args.check:
            expected = [block("known-bugs", bugs)] if args.findings else []
            expected += [block("checklists", links)] if args.checklist else []
            found = gaps(args.record.read_text(), expected, approved)
            print("\n".join(["INCOMPLETE", *found]) if found else "COMPLETE")
            return 1 if found else 0
        text = args.record.read_text() if args.record.is_file() else new_record(args.record, approved)
        for name, body in (("commit", described_commit()), ("known-bugs", bugs), ("checklists", links)):
            text = put(text, name, body)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"feature_record: {error}", file=sys.stderr)
        return 2
    args.record.parent.mkdir(parents=True, exist_ok=True)
    args.record.write_text(text)
    print(f"wrote {args.record}; still to do:")
    print("\n".join(f"- {gap}" for gap in gaps(text, [], approved)) or "- nothing the script can see")
    return 0


if __name__ == "__main__":
    sys.exit(main())
