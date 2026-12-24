#!/usr/bin/env python3
"""Check that the global agent config and a repository follow the agreed approach.

Usage: python3 validate.py [--repo DIR] [--global-only | --repo-only] [--agent AGENT] [--with-orca] [--diff-base REV]
Prints PASS, FAIL and WARN findings and exits 1 when any check fails.
Reports locations and expected settings without printing raw config values.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

# The approach, as data. Change it here when the approach changes.
SKILL_OVERRIDES = {
    "_gstack-command": "off",
    "office-hours": "off",
    "autoplan": "off",
    "gstack-ship": "off",
    "plan-eng-review": "user-invocable-only",
    "plan-ceo-review": "user-invocable-only",
    "review": "user-invocable-only",
}
ROUTING_SECTION = "## Skill routing"
ORCA_SECTION = "## Plan execution (Orca)"
STAGE_OWNERS = {
    "New feature or behavior change": ("superpowers:brainstorming", "superpowers:writing-plans"),
    "Execute a single-task plan": ("superpowers:executing-plans",),
    "Bug, failing test, unexpected behavior": ("superpowers:systematic-debugging",),
    "New code": ("superpowers:test-driven-development",),
    "Tests for existing code": ("gen-test",),
    "Review": ("superpowers:requesting-code-review", "superpowers:receiving-code-review"),
    "Claim work is done or passing": ("superpowers:verification-before-completion",),
    "Finish a branch": ("superpowers:finishing-a-development-branch",),
    "Write or edit a skill": ("superpowers:writing-skills",),
    "Security review": ("security-reviewer",),
    "Explore code": ("CodeGraph",),
}
ORCA_STAGE_OWNERS = {**STAGE_OWNERS, "Execute a plan with 2+ tasks": ("Orca orchestration",)}
TABLE_DELIMITER = re.compile(r":?-+:?")
MODEL_SOURCE = "rstack-changes-model"  # owns the Planning, Execution, and Review defaults
# Repo skills that shadow a superpowers stage owner or change the agent's voice.
CLASHING_SKILLS = {
    "tdd-workflow", "security-review", "verification-loop", "code-review",
    "brainstorming", "writing-plans", "executing-plans", "systematic-debugging",
    "test-driven-development", "verification-before-completion",
}
CLASHING_PREFIXES = ("caveman", "cavecrew")
POINTER_FILES = ("CLAUDE.md", "GEMINI.md", "QWEN.md")  # first line @AGENTS.md
POINTER_MAX_LINES = 20
CURSORRULES_MAX_LINES = 5
STATUS_LINE = re.compile(r"^> \*\*Status: (NOT IMPLEMENTED|IN PROGRESS|IMPLEMENTED)\.\*\*")
SUPERPOWERS_DOC_DIRS = tuple(Path("docs/superpowers") / name for name in ("plans", "specs"))
DIAGRAM_RULE = "<!-- rstack:superpowers-sequence-diagrams -->"
DESIGN_DOC_RULE = "<!-- rstack:superpowers-minimal-design-docs -->"
DESIGN_DOC_SECTIONS = ("Goal", "Approaches", "Design")
RETRO_RULE = "<!-- rstack:superpowers-retrospectives -->"
WORKER_RULE = "<!-- rstack:orca-worker-rules -->"
WORKFLOW_MODELS = "## Workflow models"
REVIEW_FOLLOWS = "A Review without a row follows Execution"
# Harnesses whose models all come from one vendor; OpenCode, Pi, and Kilo Code route to many.
HARNESS_VENDORS = {"claude": "Anthropic", "codex": "OpenAI", "antigravity": "Google", "grok": "xAI"}
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
COMMENT_OPEN = re.compile(r" {0,3}<!--")
TABLE_INDENT = re.compile(r" {0,3}\S")
SEQUENCE_MESSAGE = re.compile(r"^[^:]+(?:-+>{1,2}|-+[)x])[^:]+:\s*\S")
ECC_WORD = re.compile(r"\becc\b", re.IGNORECASE)
AGENT_NAMES = {"claude-code": "Claude Code", "codex": "Codex"}
AGENTS = (*AGENT_NAMES, "opencode", "antigravity", "pi", "kilo")
CODEX_PLUGIN = re.compile(
    r"""^[ \t]*\[[ \t]*plugins[ \t]*\.[ \t]*(["'])(?P<name>[^"'@\n]+)@[^"'\n]+\1[ \t]*\][^\n]*\n"""
    r"(?P<body>.*?)(?=^[ \t]*\[|\Z)", re.M | re.S
)


class Report:
    def __init__(self):
        self.counts = {"PASS": 0, "FAIL": 0, "WARN": 0}

    def add(self, level, check, message):
        self.counts[level] += 1
        print(f"{level:<5} {check}  {message}")

    def check(self, check, problems, ok_message, level="FAIL"):
        if problems:
            for p in problems:
                self.add(level, check, p)
        else:
            self.add("PASS", check, ok_message)


def read(path):
    try:
        return path.read_text()
    except (OSError, UnicodeDecodeError):
        return None


def section(text, heading):
    match = re.search(rf"^{re.escape(heading)}[ \t]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return match[1] if match else None


def routing_problems(path, routing, stage_owners):
    owners = {}
    for line in routing.splitlines():
        cells = line.split("|")
        if len(cells) >= 4 and not cells[0].strip():
            owners[cells[1].strip()] = cells[2]
    if "Review after a task" in owners:
        owners["Review"] = owners["Review after a task"]
    return [
        f"{path}: the owner for '{stage}' should include {', '.join(expected)}"
        for stage, expected in stage_owners.items()
        if not all(owner in owners.get(stage, "") for owner in expected)
    ]


def table_cells(line):
    """Split a GFM table row into stripped cells; outer pipes are optional."""
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [cell.strip() for cell in line.split("|")]


def live_markdown(text):
    """Blank fenced code and HTML comment blocks, delimiters included, so they add no headings or
    table rows and still bound tables."""
    lines, fence, comment = [], None, False
    for line in text.splitlines():
        match = FENCE.match(line)
        if fence:
            if match and match[1].startswith(fence) and not match[2].strip():
                fence = None
        elif comment:
            comment = "-->" not in line
        elif match:
            fence = match[1]
        elif COMMENT_OPEN.match(line):
            comment = "-->" not in line[line.index("<!--") + 4:]
        else:
            lines.append(line)
            continue
        lines.append("")
    return "\n".join(lines) + "\n"


def has_role_table(text):
    """Return True if live_markdown text has a table whose header starts with a Role column,
    whatever harness, vendor, or model columns follow."""
    # Lines indented four or more columns are indented code, not table rows.
    lines = [line if TABLE_INDENT.match(line) else "" for line in text.splitlines()]
    return any((header := table_cells(line))[:1] == ["Role"]
               and len(cells := table_cells(nxt)) == len(header)
               and all(TABLE_DELIMITER.fullmatch(c) for c in cells)
               for line, nxt in zip(lines, lines[1:]))


def matching_lines(path, pattern):
    text = read(path) or ""
    return [f"{path}:{n}" for n, line in enumerate(text.splitlines(), 1) if pattern.search(line)]


def check_superpowers(r, check, path, enabled_count):
    if enabled_count == 0:
        r.add("FAIL", check, f"{path}: enable or install Superpowers through the agent's plugin manager")
    elif enabled_count > 1:
        r.add("FAIL", check, f"{path}: multiple Superpowers plugins are enabled; keep one")
    else:
        r.add("PASS", check, f"{path}: one Superpowers plugin is enabled in settings")


def global_skill_roots(home):
    return {
        "Claude Code": (home / ".claude/skills",),
        "Codex": (home / ".agents/skills", home / ".codex/skills"),
    }


def check_workflow_tools(r, skill_roots, ponytail_plugins):
    missing = [
        f"{agent}: Ponytail was not found in saved plugin settings or {', '.join(map(str, roots))}; confirm in {agent}"
        for agent, roots in skill_roots.items()
        if not ponytail_plugins[agent] and not any((root / "ponytail/SKILL.md").is_file() for root in roots)
    ]
    r.check("G-ponytail", missing, f"Ponytail is configured or has a global skill file for {' and '.join(skill_roots)}")


def check_orca_skills(r, skill_roots):
    missing = [
        f"{agent}: missing {name} (looked in {', '.join(map(str, roots))}); use the Orca skills registry"
        for agent, roots in skill_roots.items()
        for name in ("orca-cli", "orchestration")
        if not any((root / name / "SKILL.md").is_file() for root in roots)
    ]
    r.check("G-orca-skills", missing, f"orca-cli and orchestration have global skill files for {' and '.join(skill_roots)}")


def check_global_routing(r, home, with_orca, agent):
    claude_md, codex_md = home / ".claude/CLAUDE.md", home / ".codex/AGENTS.md"
    stage_owners = ORCA_STAGE_OWNERS if with_orca else STAGE_OWNERS
    routing_files = {"claude-code": ("G-claude-routing", claude_md), "codex": ("G-codex-routing", codex_md)}
    for selected, (check, path) in routing_files.items():
        if agent is not None and selected != agent:
            continue
        text = read(path) or ""
        routing = section(text, ROUTING_SECTION)
        if routing is None:
            problems = [f"{path} has no '{ROUTING_SECTION}' section"]
        else:
            problems = routing_problems(path, routing, stage_owners)
        summary = f"{path} has the expected stage owners"
        if with_orca:
            orca = section(live_markdown(text), ORCA_SECTION)
            if orca is None:
                problems.append(f"{path} has no '{ORCA_SECTION}' section")
            else:
                if MODEL_SOURCE not in orca:
                    problems.append(f"{path}: the Orca section must say role models come from {MODEL_SOURCE}")
                if has_role_table(orca):
                    problems.append(f"{path}: remove the role model table; role defaults live in {MODEL_SOURCE}")
            summary += " and Orca section"
        r.check(check, problems, summary)


def check_claude_setup(r, home):
    settings_path = home / ".claude/settings.json"
    try:
        settings = json.loads(read(settings_path) or "")
        if not isinstance(settings, dict):
            raise ValueError
    except ValueError:
        r.add("FAIL", "G-skill-overrides", f"{settings_path} must be a readable JSON object")
        settings = {}
    else:
        overrides = settings.get("skillOverrides")
        problems = [
            f"{settings_path}: skillOverrides.{name} should be {want!r}"
            for name, want in SKILL_OVERRIDES.items()
            if not isinstance(overrides, dict) or overrides.get(name) != want
        ]
        r.check("G-skill-overrides", problems, "gstack and review skills are restricted")
        enabled = settings.get("enabledPlugins", {})
        enabled_count = sum(name.startswith("superpowers@") and active is True
                            for name, active in enabled.items()) if isinstance(enabled, dict) else 0
        check_superpowers(r, "G-claude-superpowers", settings_path, enabled_count)

    problems = []
    enabled = settings.get("enabledPlugins", {})
    if isinstance(enabled, dict) and any(k.startswith("ecc@") and v for k, v in enabled.items()):
        problems.append(f"{settings_path}: enabledPlugins enables an ECC plugin")
    marketplaces = settings.get("extraKnownMarketplaces", {})
    if isinstance(marketplaces, dict) and "ecc" in marketplaces:
        problems.append(f"{settings_path}: extraKnownMarketplaces.ecc is present")
    installed = read(home / ".claude/plugins/installed_plugins.json") or ""
    if re.search(r'"[^"]*@ecc"', installed):
        problems.append(f"{home}/.claude/plugins/installed_plugins.json lists an @ecc plugin")
    ponytail = isinstance(enabled, dict) and any(
        name.startswith("ponytail@") and active is True for name, active in enabled.items())
    return ponytail, problems


def check_codex_setup(r, home):
    codex_config = home / ".codex/config.toml"
    codex_plugins = [
        match["name"] for match in CODEX_PLUGIN.finditer(read(codex_config) or "")
        if re.search(r"^[ \t]*enabled[ \t]*=[ \t]*true[ \t]*(?:#.*)?$", match["body"], re.M)
    ]
    check_superpowers(r, "G-codex-superpowers", codex_config, codex_plugins.count("superpowers"))
    ecc_config = re.compile(r'^\[(plugins\."ecc@|marketplaces\.ecc\]|hooks\.state\."ecc@)')
    problems = [f"{loc}: ECC section in Codex config" for loc in matching_lines(codex_config, ecc_config)]
    return "ponytail" in codex_plugins, problems


def global_checks(r, home, with_orca, agent=None):
    r.check("G-rtk", [] if shutil.which("rtk") else ["rtk is not on the current PATH"],
            "an rtk executable is on the current PATH")
    check_global_routing(r, home, with_orca, agent)
    ponytail_plugins = {}
    ecc_problems = []
    for key, check in (("claude-code", check_claude_setup), ("codex", check_codex_setup)):
        if agent is None or agent == key:
            ponytail_plugins[AGENT_NAMES[key]], problems = check(r, home)
            ecc_problems.extend(problems)

    if agent in (None, "opencode"):
        for name in ("opencode.json", "opencode.jsonc"):
            ecc_problems.extend(f"{loc}: mentions ECC" for loc in
                                matching_lines(home / ".config/opencode" / name, ECC_WORD))
    if ponytail_plugins or agent == "opencode":
        r.check("G-no-ecc", ecc_problems, "no ECC entries found in the checked settings")

    if ponytail_plugins:
        skill_roots = {name: roots for name, roots in global_skill_roots(home).items() if name in ponytail_plugins}
        check_workflow_tools(r, skill_roots, ponytail_plugins)
        if with_orca:
            check_orca_skills(r, skill_roots)
    else:
        r.add("WARN", "G-agent-coverage", f"{agent}: verify routing and skill discovery in the running agent")


def is_ignored(repo, rel):
    return subprocess.run(["git", "-C", str(repo), "check-ignore", "-q", rel], capture_output=True).returncode == 0


def skill_names(repo):
    names = set()
    for d in (repo / ".agents/skills", repo / ".claude/skills"):
        names |= {p.name for p in skill_entries(d)}
    return names


def skill_entries(root):
    if not root.is_dir():
        return []
    return sorted((p for p in root.iterdir() if p.is_dir() or p.is_symlink()), key=lambda p: p.name)


def same_path(left, right):
    return left.exists() and right.exists() and left.resolve() == right.resolve()


def skill_link_problems(repo):
    agents, claude = repo / ".agents/skills", repo / ".claude/skills"
    if agents.is_symlink() or claude.is_symlink():
        return directory_link_problems(agents, claude)
    problems = []
    by_name = {}
    for root in (agents, claude):
        for entry in skill_entries(root):
            by_name.setdefault(entry.name, {})[root] = entry
    for name in sorted(by_name):
        problems.extend(skill_entry_problems(name, by_name[name].get(agents), by_name[name].get(claude)))
    return problems


def directory_link_problems(agents, claude):
    if agents.is_symlink() and claude.is_symlink():
        if same_path(agents, claude):
            return []
        return [".agents/skills and .claude/skills link to different places"]
    link, other, other_name = (agents, claude, ".claude/skills") if agents.is_symlink() else (claude, agents, ".agents/skills")
    if same_path(link, other):
        return []
    return [f"{link.parent.name}/skills links somewhere other than {other_name}"]


def skill_entry_problems(name, agents_entry, claude_entry):
    agents_real = is_real_dir(agents_entry)
    claude_real = is_real_dir(claude_entry)
    if is_broken(agents_entry) or is_broken(claude_entry):
        side = ".agents/skills" if is_broken(agents_entry) else ".claude/skills"
        return [f"{side}/{name} is a broken link"]
    if agents_real and claude_real:
        return [f"{name}: copies in both .agents/skills and .claude/skills; keep one and link the other"]
    if agents_real and is_link(claude_entry):
        if not same_path(claude_entry, agents_entry):
            return [f".claude/skills/{name} does not resolve to .agents/skills/{name}"]
        return []
    if claude_real and is_link(agents_entry):
        if not same_path(agents_entry, claude_entry):
            return [f".agents/skills/{name} does not resolve to .claude/skills/{name}"]
        return []
    if agents_real:
        return [f".claude/skills/{name} is missing; link it to ../../.agents/skills/{name}"]
    if claude_real:
        return [f".agents/skills/{name} is missing; link it to ../../.claude/skills/{name}"]
    if is_link(agents_entry) and is_link(claude_entry):
        if same_path(agents_entry, claude_entry) and (agents_entry.resolve() / "SKILL.md").is_file():
            return []
        return [f"{name}: .agents/skills and .claude/skills must link to the same skill"]
    present = agents_entry if agents_entry is not None else claude_entry
    if not (present.resolve() / "SKILL.md").is_file():
        return [f"{present.parent.parent.name}/skills/{name} does not link to a skill"]
    missing = ".claude/skills" if agents_entry is not None else ".agents/skills"
    return [f"{missing}/{name} is missing; link it to the same skill"]


def is_real_dir(path):
    return path is not None and path.is_dir() and not path.is_symlink()


def is_link(path):
    return path is not None and path.is_symlink() and path.exists()


def is_broken(path):
    return path is not None and path.is_symlink() and not path.exists()


def link_only_dir(path, other):
    if path.is_symlink():
        return same_path(path, other)
    entries = skill_entries(path)
    if not entries or not other.is_dir():
        return False
    other_resolved = other.resolve()
    for entry in entries:
        if not entry.is_symlink() or not entry.exists():
            return False
        target = entry.resolve()
        if target != other_resolved and other_resolved not in target.parents:
            return False
    return True


def skills_tracked_problems(repo):
    problems = []
    pairs = ((".agents/skills", ".claude/skills"), (".claude/skills", ".agents/skills"))
    for rel, other_rel in pairs:
        path, other = repo / rel, repo / other_rel
        if not path.exists() or not is_ignored(repo, rel):
            continue
        if link_only_dir(path, other) and not is_ignored(repo, other_rel):
            continue
        problems.append(f"{rel} is ignored by git, so the skills are not shared")
    return problems


def has_sequence_diagram_section(text):
    in_section = False
    fence = None
    mermaid_lines = None
    entries = 0
    for line in text.splitlines():
        stripped = line.strip()
        match = FENCE.match(line)
        if fence:
            if match and match[1].startswith(fence) and not match[2].strip():
                if mermaid_lines is not None:
                    if not (mermaid_lines and mermaid_lines[0] == "sequenceDiagram"
                            and any(SEQUENCE_MESSAGE.match(item) for item in mermaid_lines[1:])):
                        return False
                    entries += 1
                fence = None
                mermaid_lines = None
            elif mermaid_lines is not None and stripped:
                mermaid_lines.append(stripped)
        elif match:
            fence = match[1]
            if in_section and match[2].strip() == "mermaid":
                mermaid_lines = []
        elif re.match(r"^ {0,3}#{1,2}(?:\s|$)", line):
            if in_section:
                break
            in_section = stripped == "## Sequence diagram"
        elif in_section and re.match(r"^ {0,3}Omitted:\s+\S", line):
            entries += 1
    return entries == 1 and mermaid_lines is None


def changed_superpowers_docs(repo, diff_base):
    git = ["git", "-C", str(repo)]
    rev = diff_base if diff_base is not None else "HEAD"
    base = subprocess.run([*git, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{rev}^{{commit}}"],
                          capture_output=True)
    if base.returncode == 0:
        diff_target = [os.fsdecode(base.stdout.strip())]
    elif diff_base is None and base.returncode == 1:
        diff_target = ["--cached"]
    else:
        raise ValueError(f"cannot resolve revision {rev!r} to a Git commit")

    dirs = [path.as_posix() for path in SUPERPOWERS_DOC_DIRS]
    diff = subprocess.check_output([*git, "diff", "--name-only", "--no-renames", "-z", *diff_target, "--", *dirs],
                                   stderr=subprocess.PIPE)
    untracked = subprocess.check_output([*git, "ls-files", "--others", "--exclude-standard", "-z", "--", *dirs],
                                        stderr=subprocess.PIPE)
    candidates = {Path(os.fsdecode(name)) for output in (diff, untracked) for name in output.split(b"\0") if name}
    return sorted(path for path in candidates if path.parent in SUPERPOWERS_DOC_DIRS
                  and path.suffix == ".md" and (repo / path).is_file())


def changed_docs_or_fail(r, check, repo, diff_base):
    """Return the changed Superpowers docs, or None after reporting why they could not be listed."""
    try:
        return changed_superpowers_docs(repo, diff_base)
    except ValueError as error:
        r.add("FAIL", check, str(error))
    except subprocess.CalledProcessError as error:
        r.add("FAIL", check, f"could not identify changed Superpowers docs: {os.fsdecode(error.stderr).strip()}")
    return None


def check_sequence_diagrams(r, docs, repo):
    problems = [f"{path} needs a '## Sequence diagram' section with a Mermaid sequence diagram or an Omitted reason"
                for path in docs if not has_sequence_diagram_section(read(repo / path) or "")]
    r.check("R-sequence-diagram", problems,
            "changed Superpowers specs and plans include a sequence diagram or omission")


def check_design_docs(r, docs, repo):
    problems = []
    for path in docs:
        if path.parent.name != "specs":
            continue
        text = live_markdown(read(repo / path) or "")
        missing = [s for s in DESIGN_DOC_SECTIONS if not re.search(rf"^## {s}[ \t]*$", text, re.M)]
        if missing:
            problems.append(f"{path} needs {', '.join(f'## {s}' for s in missing)}")
    r.check("R-design-doc", problems, "changed Superpowers specs have Goal, Approaches, and Design sections")


def check_retrospectives(r, docs, repo):
    problems = []
    for path in docs:
        if path.parent.name != "plans":
            continue
        text = read(repo / path) or ""
        head = [line for line in text.splitlines() if line.strip()][:2]
        status = STATUS_LINE.match(head[1]) if len(head) == 2 else None
        if status and status[1] == "IMPLEMENTED" and not re.search(r"^## Retrospective[ \t]*$", live_markdown(text), re.M):
            problems.append(f"{path} is IMPLEMENTED but has no '## Retrospective' section")
    r.check("R-retrospective", problems, "changed IMPLEMENTED plans have a Retrospective section")


def workflow_models_problems(text):
    problems = [] if REVIEW_FOLLOWS in text else [
        f"AGENTS.md: update the '{WORKFLOW_MODELS}' intro; a Review without a row follows Execution"]
    harness = {cells[0]: cells[1] for line in text.splitlines()
               if len(cells := table_cells(line)) >= 2 and cells[0] in ("Execution", "Review")}
    # shortcut: needs both rows saved; the default Execution lives in rstack-changes-model, not here.
    vendors = [HARNESS_VENDORS.get(harness.get(role)) for role in ("Execution", "Review")]
    if vendors[0] and vendors[0] == vendors[1]:
        problems.append(f"AGENTS.md: the Review row uses the same vendor as Execution ({vendors[0]}); "
                        "confirm whether the active workflow requires different vendors; preserve an authorized same-vendor choice")
    return problems


def repo_checks(r, repo, diff_base=None, with_orca=False):
    agents_md = read(repo / "AGENTS.md")
    if agents_md is None:
        r.add("FAIL", "R-agents", f"{repo}/AGENTS.md is missing")
    else:
        r.add("PASS", "R-agents", "AGENTS.md exists")
        has_rule = re.search(r"^#+ Plans and Specs", agents_md, re.M)
        r.check("R-status-rule", [] if has_rule else ["AGENTS.md has no 'Plans and Specs — Status Tags' section"],
                "AGENTS.md has the plan/spec status-tag rule")
        models = section(live_markdown(agents_md), WORKFLOW_MODELS)
        if models is not None:
            r.check("R-workflow-models", workflow_models_problems(models),
                    "Workflow models rows follow the rstack-changes-model rules", level="WARN")

    problems = []
    for name in POINTER_FILES:
        text = read(repo / name)
        if text is None:
            if name == "CLAUDE.md":
                problems.append("CLAUDE.md is missing; create it with '@AGENTS.md'")
            continue
        lines = text.splitlines()
        first = next((line.strip() for line in lines if line.strip()), "")
        if first != "@AGENTS.md":
            problems.append(f"{name}:1 does not start with '@AGENTS.md'")
        elif len(lines) > POINTER_MAX_LINES:
            problems.append(f"{name} has {len(lines)} lines; keep only harness notes (max {POINTER_MAX_LINES})")
    cursor = read(repo / ".cursorrules")
    if cursor is not None:
        if "AGENTS.md" not in cursor:
            problems.append(".cursorrules needs a pointer to AGENTS.md")
        line_count = len(cursor.splitlines())
        if line_count > CURSORRULES_MAX_LINES:
            problems.append(f".cursorrules has {line_count} lines; keep the pointer file within {CURSORRULES_MAX_LINES}")
    r.check("R-pointers", problems, "harness files point to AGENTS.md")

    if (repo / ".agents/skills").exists() or (repo / ".claude/skills").exists():
        r.check("R-skill-links", skill_link_problems(repo),
                "each skill is stored once, in .agents/skills or .claude/skills, and the other entry links to it")
        r.check("R-skills-tracked", skills_tracked_problems(repo),
                "skill copies are tracked; a gitignored directory may only hold links to them", level="WARN")

    clashing = sorted(n for n in skill_names(repo) if n in CLASHING_SKILLS or n.startswith(CLASHING_PREFIXES))
    r.check("R-clashing-skills", [f"skill '{n}' clashes with the superpowers stage owners; remove it" for n in clashing],
            "no repo skill clashes with superpowers")

    untagged = []
    for directory in SUPERPOWERS_DOC_DIRS:
        d = repo / directory
        for p in sorted(d.glob("*.md")) if d.is_dir() else []:
            head = [line for line in (read(p) or "").splitlines() if line.strip()][:2]
            if len(head) < 2 or not head[0].startswith("# ") or not STATUS_LINE.match(head[1]):
                untagged.append(f"{p.relative_to(repo)} needs a status line directly under its title")
    r.check("R-plan-status", untagged, "every plan and spec has a status line below its title", level="WARN")
    rules = (agents_md or "").splitlines()
    if with_orca:  # workers load AGENTS.md but never the coordinator's skill
        r.check("R-worker-rules", [] if WORKER_RULE in rules else ["AGENTS.md has no worker rules marker; see references/repository-rules.md"],
                "AGENTS.md carries the Orca worker rules", level="WARN")
    if agents_md is not None:  # R-agents reports a missing file
        r.check("R-required-rules", [f"AGENTS.md lacks {marker}; see references/repository-rules.md"
                                     for marker in (DIAGRAM_RULE, DESIGN_DOC_RULE, RETRO_RULE) if marker not in rules],
                "AGENTS.md carries the sequence diagram, design doc, and retrospective rules")
    diagrams, design_docs, retros = DIAGRAM_RULE in rules, DESIGN_DOC_RULE in rules, RETRO_RULE in rules
    if diagrams or design_docs or retros:
        first = "R-sequence-diagram" if diagrams else "R-design-doc" if design_docs else "R-retrospective"
        docs = changed_docs_or_fail(r, first, repo, diff_base)
        if docs is not None and diagrams:
            check_sequence_diagrams(r, docs, repo)
        if docs is not None and design_docs:
            check_design_docs(r, docs, repo)
        if docs is not None and retros:
            check_retrospectives(r, docs, repo)


def git_root(path):
    r = subprocess.run(["git", "-C", str(path), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return Path(r.stdout.strip()) if r.returncode == 0 else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".", help="repository to check (default: the current one)")
    ap.add_argument("--agent", choices=AGENTS, help="limit global checks to one agent (default: full audit)")
    ap.add_argument("--with-orca", action="store_true", help="include Orca in the global checks")
    ap.add_argument("--diff-base", metavar="REV", help="compare diagram documents to REV (default: HEAD)")
    scope = ap.add_mutually_exclusive_group()
    scope.add_argument("--global-only", action="store_true")
    scope.add_argument("--repo-only", action="store_true")
    args = ap.parse_args()

    r = Report()
    if not args.repo_only:
        global_checks(r, Path(os.path.expanduser("~")), args.with_orca, args.agent)
    if not args.global_only:
        repo = git_root(Path(args.repo))
        if repo is None:
            r.add("WARN", "R-repo", f"{args.repo} is not in a git repository; repository checks skipped")
        else:
            print(f"repo: {repo}")
            repo_checks(r, repo, args.diff_base, args.with_orca)
    c = r.counts
    print(f"\n{c['PASS']} passed, {c['FAIL']} failed, {c['WARN']} warnings")
    return 1 if c["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
