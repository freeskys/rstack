#!/usr/bin/env python3
"""Work out the severity of review findings from facts, so that two reviewers with the same facts agree.

Input is a JSON list of findings: id, title, location, harm, trigger, and proof: `run` with `command` and
`output`, or `quote` for harm `requirement`. `--questions` prints the answers a reviewer can choose from.
Optional keys: `check`, the item of the brief that the failure breaks, `size`, the measured size a failure needs and the largest one real examples reach, `before`, a run that shows the same failure without the change under review, which puts the finding
outside its scope, `fixed`, the run that shows the failure is gone, `changed`, why a fact differs from the
`--previous` review, `from_fix`, a run that shows it worked before the last fix, and the user's own words in
`approved`, when they choose to fix a finding now, or `accepted`, when they ship with it. The policy file belongs to the user.

With `--previous`, a new finding blocks only when the last fix caused it or it is a security problem. The user decides
on any other new Critical or High one, so that a review of fixes cannot start the search again.

`## Origin` says where each finding comes from: `contract`, something the executor was told; `repo-rule`, the repository's rules;
`fix-caused`; or `plan-gap`, something nobody told the executor. It never changes a severity or the verdict. `--stats <folder>` counts
the first reviews that passed, the reviews per task, and the origins over the findings files `<task>-<N>.json` in a folder.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from fnmatch import fnmatch
from pathlib import Path

LEVELS = ("Low", "Medium", "High", "Critical")
# One level per trigger, in the order of TRIGGERS.
SECURITY = ("Critical",) * 4
SEVERE, MAIN = ("Critical", "High", "Medium", "Medium"), ("High", "High", "Medium", "Medium")
HARMS = {
    "security": (SECURITY, "someone can see or do what they are not allowed to, a secret or private data is exposed, a protection is "
                           "missing or can be bypassed, or a dependency or image has a known vulnerability (CVE)"),
    "data-loss": (SEVERE, "data is lost, left behind after a deletion, or stored wrong, and nothing in the product shows it or brings it back"),
    "money": (SEVERE, "a price, charge, payout, or tax is wrong"),
    "irreversible": (SEVERE, "a deletion, payment, or message to a person goes to the wrong target, happens twice, or happens without consent"),
    "outage": (SEVERE, "a service stops, or no user can work"),
    "blocked": (MAIN, "a user cannot finish a task the product offers, and no retry, other page, or other device gets it done"),
    "requirement": (MAIN, "a line of `Done when` or an approved requirement is not met, or a required check fails; quote it"),
    "degraded": ((LEVELS[1], LEVELS[1], LEVELS[0], LEVELS[0]), "wrong, missing, or confusing, but a user can still finish the task or put it right"),
    "none": ((LEVELS[0],) * 4, "no failure a user meets: polish, naming, a missing test for code that works, or a slowdown, size, or cost that people would not notice"),
}
TRIGGERS = {
    "normal": "ordinary use, or an attacker who only needs to try",
    "condition": "one thing out of the ordinary: a timeout, a restart, two people at once, unusual input, or a person's mistake such as the wrong "
                 "target, tab, or setting",
    "rare": "a coincidence that nobody can bring about on purpose: a moment shorter than a second, or two unrelated failures at the same time",
    "precondition": "another defect or already corrupt data must exist first; a person's mistake is a `condition`",
}
POLICY = ".rstack-triage.json"
RULE_FILES = ("AGENTS.md", "CLAUDE.md", "GEMINI.md")
# A size is out of reach when it fails only at FAR times the largest one found in at least SAMPLES real examples.
FAR, SAMPLES = 10, 10


def questions() -> str:
    lines = ["Do not rate findings. For each one, choose from these lists and give the proof.", "",
             "`harm`: the first line that is true."]
    lines += [f"- `{name}`: {text}." for name, (_, text) in HARMS.items()]
    lines += ["", "`trigger`: what must happen first. Answer as if every unfinished feature were switched on."]
    lines += [f"- `{name}`: {text}." for name, text in TRIGGERS.items()]
    lines += ["", "Proof: `run` with the `command` you ran and the `output` that shows the failure. For `requirement`, `quote` "
              "the requirement instead, and add `source` with the path of the file it stands in: a `## Done when` list or the "
              "repository's rules. A fix list is not a requirement. Leave the proof out when you only read the code.", "",
              "When a failure needs a large size or number, measure it; do not call it unlikely. Count the same thing in at least "
              f"{SAMPLES} real examples, such as earlier inputs or files of the repository, and add "
              '`"size": {"what": "...", "fails_at": <number>, "largest": <number>, "samples": <number>, '
              '"run": {"command": "...", "output": "..."}}`. The output shows `largest` and `samples`; the finding\'s own `run` shows '
              "`fails_at`. Without real examples, leave `size` out.", "",
              "Write a JSON list to the findings file you were given:",
              '[{"id": "F1", "title": "...", "location": "path:line", "harm": "...", "trigger": "...", '
              '"run": {"command": "...", "output": "..."}}]',
              'Add `"before": {"command": "...", "output": "..."}` when a run on the revision the change started from shows the '
              "same failure. That finding is outside the scope of this change. The problem the change was asked to solve, and an "
              "approved requirement, are always inside.", "",
              'Add `"check": "C2"` when the failure breaks that item of `## Checks`, or `"check": "A1"` for an item of '
              "`## Added after the work started`. The lists do not limit you: report a failure that no item covers too, without `check`.", "",
              "After an earlier review, check the findings that were due and what their fixes changed. Do not search the rest of the "
              'work again. Add `"from_fix": {"command": "...", "output": "..."}` to a new finding when a run on the commit before the '
              "fix shows that it worked there.", "",
              "Copy each finding of the earlier review with the same id, except those already `fixed`. Add "
              '`"fixed": {"command": "...", "output": "...", "receipt": "<path>"}` when a run shows that the failure is gone. The receipt '
              "is the one your brief names for that finding; without one, write `no_receipt` with the reason. If a harm, trigger, "
              "or proof differs, add `changed` with the new fact."]
    return "\n".join(lines)


def shows(proof: object, number: int) -> bool:
    return ran(proof) and str(number) in re.findall(r"\d+", f"{proof['command']} {proof['output']}")


def check_size(name: str, item: dict) -> None:
    size = item["size"] if isinstance(item["size"], dict) else {}
    if not size.get("what") or not ran(size.get("run")):
        raise ValueError(f"{name}: size needs what was counted, and the run that counted it")
    for key, least, proof in (("fails_at", 1, item.get("run")), ("largest", 0, size["run"]), ("samples", SAMPLES, size["run"])):
        if type(size.get(key)) is not int or size[key] < least or not shows(proof, size[key]):
            raise ValueError(f"{name}: size.{key} is a whole number of at least {least} that its run shows")


def out_of_reach(item: dict) -> bool:
    return "size" in item and item["size"]["fails_at"] >= FAR * max(item["size"]["largest"], 1)


def check(findings: list[dict], previous: list[dict]) -> None:
    before = {item["id"]: item for item in previous}
    seen: set[str] = set()
    for item in findings:
        name = item.get("id")
        if not name or name in seen:
            raise ValueError(f"every finding needs its own id: {name or item}")
        seen.add(name)
        if "severity" in item:
            raise ValueError(f"{name}: remove severity; it follows from harm, trigger, and proof")
        for key, allowed in (("harm", HARMS), ("trigger", TRIGGERS)):
            if item.get(key) not in allowed:
                raise ValueError(f"{name}: {key} must be one of {', '.join(allowed)}")
        if not item.get("title") or not item.get("location"):
            raise ValueError(f"{name}: title and location are required")
        if "check" in item and not re.fullmatch(r"[CA]\d+", str(item["check"])):
            raise ValueError(f"{name}: check is the number of one item of the brief, such as C2; leave it out when no item covers the failure")
        if item["harm"] == "requirement" and not item.get("quote"):
            raise ValueError(f"{name}: harm requirement needs the quote of the requirement")
        if "before" in item and (item["harm"] == "requirement" or not ran(item["before"])):
            raise ValueError(f"{name}: before needs the command and the output that show it, and never applies to a requirement")
        if "from_fix" in item and not ran(item["from_fix"]):
            raise ValueError(f"{name}: from_fix needs the command and the output that show it worked before the fix")
        if "size" in item:
            check_size(name, item)
        if item.get("accepted") and item.get("approved"):
            raise ValueError(f"{name}: the user either fixes it now (approved) or ships with it (accepted)")
        if "fixed" in item and not ran(item["fixed"]):
            raise ValueError(f"{name}: fixed needs the command and the output that show it")
        old = before.get(name)
        if old and not item.get("changed") and (any(old.get(key) != item.get(key) for key in ("harm", "trigger", "size"))
                                                or ran(old.get("run")) and not ran(item.get("run"))):
            raise ValueError(f"{name}: harm, trigger, size, or proof differs from the earlier review; say in `changed` which fact is new")
    lost = [name for name, old in before.items() if name not in seen and "fixed" not in old]
    if lost:
        raise ValueError(f"findings of the earlier review are missing: {', '.join(lost)}; copy them, with `fixed` where a run shows it")


def requirements(path: Path) -> str:
    """The part of a file that can hold a requirement: of a brief, only what the task must do."""
    text = path.read_text()
    goals = re.findall(r"^## Done when\b.*\n((?:(?!##? ).*\n?)*)", text, re.MULTILINE)
    return "\n".join(goals) if goals or re.match(r"# (?:Fix|Review|Task)\b", text) else text


def check_evidence(findings: list[dict]) -> None:
    """Read the files the findings point to. Not part of `load`: a record can outlive them."""
    def words(text: str) -> str:
        return f" {re.sub(r'[^a-z0-9]+', ' ', text.lower()).strip()} "

    for item in findings:
        name = item["id"]
        if "fixed" in item:
            receipt = item["fixed"].get("receipt")
            if not receipt and not item["fixed"].get("no_receipt"):
                raise ValueError(f"{name}: fixed needs the receipt of prove_fix.py, or no_receipt with the reason")
            result = json.loads(Path(receipt).read_text())["result"] if receipt else "PROVED"
            if result != "PROVED":
                raise ValueError(f"{name}: the receipt {receipt} says {result}")
        elif item["harm"] == "requirement":
            if not item.get("source"):
                raise ValueError(f"{name}: harm requirement needs source, the file its quote stands in")
            quote = words(item["quote"])
            if len(quote.split()) < 3:
                raise ValueError(f"{name}: quote at least three words of the requirement")
            if quote not in words(requirements(Path(item["source"]))):
                raise ValueError(f"{name}: the quote is not in a requirement of {item['source']}")


def ran(proof: object) -> bool:
    return isinstance(proof, dict) and bool(proof.get("command") and proof.get("output"))


def severity(item: dict, policy: list[dict]) -> str:
    row = HARMS[item["harm"]][0]
    if not ran(item.get("run")) and not ran(item.get("before")) and not item.get("accepted") and item["harm"] != "requirement":
        return "Decide" if row in (SECURITY, SEVERE) else "Low"
    level = row[list(TRIGGERS).index(item["trigger"])]
    if out_of_reach(item) and row not in (SECURITY, SEVERE):
        level = min(level, row[-1], key=LEVELS.index)
    if item["harm"] == "none":
        return level
    floors = [rule["minimum"] for rule in policy if rule.get("harm", item["harm"]) == item["harm"]
              and fnmatch(item["location"], rule.get("paths", "*"))]
    return max([level, *floors], key=LEVELS.index)


def sections(findings: list[dict], policy: list[dict], known: set[str] | None = None) -> dict[str, list[str]]:
    """`known` holds the ids of the earlier review; without one, every finding is from the first review."""
    result: dict[str, list[str]] = {"Fix": [], "Decide": [], "Deferred": [], "Outside": [], "Fixed": []}
    result["Fixed"] = [f"{item['id']}: {item['title']}" for item in findings if "fixed" in item]
    rated = [(severity(item, policy), item) for item in findings if "fixed" not in item]
    for level, item in sorted(rated, key=lambda pair: -LEVELS.index(pair[0]) if pair[0] in LEVELS else 0):
        blocker = level in ("Critical", "High") and "before" not in item
        late = known is not None and item["id"] not in known and "from_fix" not in item and item["harm"] != "security"
        label = f"{level}, user accepted" if item.get("accepted") else \
            f"{level}, user approved" if item.get("approved") and (late or not blocker) else level
        section = "Outside" if "before" in item and not item.get("approved") else "Deferred" if item.get("accepted") \
            else "Fix" if item.get("approved") or blocker and not late else "Decide" if blocker or level == "Decide" else "Deferred"
        result[section].append(f"[{label}] {item['id']}: {item['title']} ({item['location']})")
    return result


def origin(item: dict) -> str:
    check = item.get("check", "")
    if "from_fix" in item:
        return "fix-caused"
    if item["harm"] == "requirement" and not check:
        return "repo-rule" if Path(item.get("source", "")).name in RULE_FILES else "contract"
    return "contract" if check.startswith("C") else "plan-gap"


def origins(findings: list[dict]) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for item in findings:
        if "before" not in item:
            result.setdefault(origin(item), []).append(item["id"])
    return dict(sorted(result.items()))


def stats(folder: Path, policy: Path | None = None) -> str:
    rules_file = policy or Path(POLICY)
    rules = json.loads(rules_file.read_text()) if rules_file.is_file() else []
    tasks: dict[str, dict[int, list[dict]]] = {}
    unread = []
    for path in sorted(folder.glob("*.json")):
        name = re.fullmatch(r"(.*?)(\d+)", path.stem)
        try:
            items = json.loads(path.read_text()) if name else None
            if isinstance(items, list):
                check(items, [])
                tasks.setdefault(name.group(1), {})[int(name.group(2))] = items
        except (ValueError, KeyError, TypeError, AttributeError):
            unread.append(path.name)
    passed = fair = reviews = 0
    counts: dict[str, int] = {}
    for rounds in tasks.values():
        seen: set[str] = set()
        reviews += len(rounds)
        for place, number in enumerate(sorted(rounds)):
            found = [origin(item) for item in rounds[number] if item["id"] not in seen and "before" not in item
                     and severity(item, rules) in ("Critical", "High")]
            seen |= {item["id"] for item in rounds[number]}
            for name in found:
                counts[name] = counts.get(name, 0) + 1
            if not place:
                passed, fair = passed + (not found), fair + (set(found) <= {"plan-gap"})
    lines = [f"tasks reviewed: {len(tasks)}", f"first review passed: {passed} of {len(tasks)}",
             f"first review passed, plan gaps aside: {fair} of {len(tasks)}", f"reviews per task: {reviews / max(len(tasks), 1):.2f}",
             "blocking findings: " + (", ".join(f"{name} {count}" for name, count in sorted(counts.items())) or "none")]
    return "\n".join(lines + ([f"not read: {', '.join(unread)}"] if unread else []))


def verdict(parts: dict[str, list[str]]) -> str:
    if any(line.startswith(("[Critical", "[High")) for line in parts["Fix"]):
        return "CHANGES NEEDED"
    return "DECISION NEEDED" if parts["Decide"] else "PASS"


def load(findings: Path, previous: Path | None = None, policy: Path | None = None) -> dict[str, list[str]]:
    policy = policy or Path(POLICY)
    rules = json.loads(policy.read_text()) if policy.is_file() else []
    items = json.loads(findings.read_text())
    earlier = json.loads(previous.read_text()) if previous else []
    check(items, earlier)
    return sections(items, rules, {item["id"] for item in earlier} if previous else None)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("findings", nargs="?", type=Path)
    parser.add_argument("--previous", type=Path, help="the findings file of the review before this one")
    parser.add_argument("--policy", type=Path, help=f"default: {POLICY} in the current directory")
    parser.add_argument("--questions", action="store_true", help="print the text for a reviewer's brief")
    parser.add_argument("--stats", type=Path, metavar="FOLDER", help="count passes, reviews, and origins over saved findings files")
    args = parser.parse_args()
    if args.stats:
        if not args.stats.is_dir():
            parser.error(f"no folder at {args.stats}")
        print(stats(args.stats, args.policy))
        return 0
    if args.questions:
        print(questions())
        return 0
    if not args.findings:
        parser.error("name a findings file or use --questions")
    try:
        parts = load(args.findings, args.previous, args.policy)
        items = json.loads(args.findings.read_text())
        check_evidence(items)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"triage: {error}", file=sys.stderr)
        return 2
    print(f"Verdict: {verdict(parts)}")
    for name, lines in parts.items():
        if lines:
            print(f"\n## {name}\n" + "\n".join(f"{number}. {line}" for number, line in enumerate(lines, 1)))
    found = origins(items)
    if found:
        print("\n## Origin\n" + "\n".join(f"{number}. {name}: {', '.join(ids)}" for number, (name, ids) in enumerate(found.items(), 1)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
