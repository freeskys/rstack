"""Tests for skills/rstack-standardize-agent-behavior/scripts/validate.py.

Each test builds a home and a repo that follow the approach, breaks one
thing, and checks that exactly the expected check fails.
Run: python3 -m unittest discover -s tests
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/rstack-standardize-agent-behavior/scripts/validate.py"

ROLE_TABLE = """| Role | Harness | Model | Effort |
|---|---|---|---|
| Planning | `harness-a` | `model-a` | `medium` |
| Execution | `harness-b` | `model-b` | `medium` |
"""
OWNERS = """| Stage | Owner |
|---|---|
| New feature or behavior change | `superpowers:brainstorming`, then `superpowers:writing-plans` |
| Execute a plan with 2+ tasks | Orca orchestration (see Plan execution) |
| Execute a single-task plan | `superpowers:executing-plans`, inline |
| Bug, failing test, unexpected behavior | `superpowers:systematic-debugging` |
| New code | `superpowers:test-driven-development` |
| Tests for existing code | `gen-test` |
| Review | `superpowers:requesting-code-review`; `superpowers:receiving-code-review` on feedback |
| Claim work is done or passing | `superpowers:verification-before-completion` |
| Finish a branch | `superpowers:finishing-a-development-branch` |
| Write or edit a skill | `superpowers:writing-skills` |
| Security review | `security-reviewer` |
| Explore code | CodeGraph |
"""
ORCA_POINTER = "Role models: the repo's `## Workflow models` rows, then the `rstack-changes-model` defaults.\n"
ROUTING = "## Skill routing\n\n" + OWNERS + "\n## Plan execution (Orca)\n\n" + ORCA_POINTER
DIAGRAM_RULE = "<!-- rstack:superpowers-sequence-diagrams -->"
DESIGN_DOC_RULE = "<!-- rstack:superpowers-minimal-design-docs -->"
RETRO_RULE = "<!-- rstack:superpowers-retrospectives -->"
WORKER_RULE = "<!-- rstack:orca-worker-rules -->"
STATUS_RULE = f"## Plans and Specs — Status Tags\n\nrules\n\n{DIAGRAM_RULE}\n{DESIGN_DOC_RULE}\n{RETRO_RULE}\n"
DIAGRAM = "## Sequence diagram\n\n```mermaid\nsequenceDiagram\n    A->>B: Request\n```\n"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def good_home(home):
    write(home / ".claude/CLAUDE.md", "# me\n\n" + ROUTING)
    write(home / ".codex/AGENTS.md", "@RTK.md\n\n" + ROUTING)
    write(home / ".claude/settings.json", json.dumps({
        "skillOverrides": {
            "_gstack-command": "off", "office-hours": "off", "autoplan": "off", "gstack-ship": "off",
            "plan-eng-review": "user-invocable-only", "plan-ceo-review": "user-invocable-only",
            "review": "user-invocable-only",
        },
        "enabledPlugins": {"superpowers@claude-plugins-official": True, "ponytail@ponytail": True},
        "extraKnownMarketplaces": {},
    }))
    write(home / ".codex/config.toml",
          '[plugins."superpowers@claude-plugins-official"]\nenabled = true\n\n'
          '[plugins."superpowers@openai-curated"]\nenabled = false\n')
    write(home / ".agents/skills/ponytail/SKILL.md", "---\nname: ponytail\n---\n")
    for skill in ("orca-cli", "orchestration"):
        write(home / ".agents/skills" / skill / "SKILL.md", f"---\nname: {skill}\n---\n")
        link = home / ".claude/skills" / skill
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(Path("../../.agents/skills") / skill)


def good_repo(repo):
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    write(repo / "AGENTS.md", "# AGENTS.md\n\n" + STATUS_RULE)
    write(repo / "CLAUDE.md", "@AGENTS.md\n\n## Claude Code\n\nnote\n")
    write(repo / ".agents/skills/gen-test/SKILL.md", "---\nname: gen-test\n---\n")
    (repo / ".claude/skills").mkdir(parents=True)
    os.symlink("../../.agents/skills/gen-test", repo / ".claude/skills/gen-test")
    write(repo / "docs/superpowers/plans/p.md", "# P\n\n> **Status: NOT IMPLEMENTED.** new\n\n## Sequence diagram\n\nOmitted: One task.\n")


class ValidateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.home, self.repo = root / "home", root / "repo"
        self.bin = root / "bin"
        write(self.bin / "rtk", "#!/bin/sh\n")
        (self.bin / "rtk").chmod(0o755)
        (self.bin / "git").symlink_to(shutil.which("git"))
        good_home(self.home)
        good_repo(self.repo)

    def tearDown(self):
        self.tmp.cleanup()

    def run_validate(self, *args):
        env = dict(os.environ, HOME=str(self.home), PATH=str(self.bin))
        r = subprocess.run([sys.executable, str(SCRIPT), "--repo", str(self.repo), *args],
                           env=env, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def assert_fails(self, check_id, *args):
        code, out = self.run_validate(*args)
        self.assertEqual(code, 1, out)
        failed = {line.split()[1] for line in out.splitlines() if line.startswith("FAIL")}
        self.assertEqual(failed, {check_id}, out)

    def test_good_setup_passes(self):
        code, out = self.run_validate()
        self.assertEqual(code, 0, out)
        self.assertNotIn("FAIL", out)
        self.assertNotIn("WARN", out)
        self.assertIn("PASS  G-rtk", out)
        self.assertIn("PASS  G-ponytail", out)

    def test_single_agent_audit_accepts_codex_without_claude(self):
        shutil.rmtree(self.home / ".claude")
        code, out = self.run_validate("--agent", "codex", "--global-only")
        self.assertEqual(code, 0, out)
        self.assertIn("PASS  G-codex-superpowers", out)
        self.assertIn("PASS  G-rtk", out)
        self.assertIn("PASS  G-ponytail", out)
        self.assertNotIn(".claude", out)
        self.assertNotIn("R-agents", out)
        (self.home / ".codex/config.toml").unlink()
        self.assert_fails("G-codex-superpowers", "--agent", "codex", "--global-only")

    def test_single_agent_audit_accepts_claude_without_codex(self):
        shutil.rmtree(self.home / ".codex")
        shutil.rmtree(self.home / ".agents/skills/ponytail")
        code, out = self.run_validate("--agent", "claude-code", "--global-only")
        self.assertEqual(code, 0, out)
        self.assertIn("PASS  G-claude-superpowers", out)
        self.assertIn("PASS  G-skill-overrides", out)
        self.assertIn("PASS  G-ponytail", out)
        self.assertNotIn(".codex", out)
        (self.bin / "rtk").unlink()
        self.assert_fails("G-rtk", "--agent", "claude-code", "--global-only")

    def test_single_agent_audit_reports_unverified_plugin_discovery(self):
        shutil.rmtree(self.home / ".claude")
        shutil.rmtree(self.home / ".codex")
        for agent in ("opencode", "antigravity", "pi", "kilo"):
            with self.subTest(agent=agent):
                code, out = self.run_validate("--agent", agent, "--global-only")
                self.assertEqual(code, 0, out)
                self.assertIn("PASS  G-rtk", out)
                self.assertIn(f"WARN  G-agent-coverage  {agent}:", out)
                self.assertNotIn("G-ponytail", out)
                self.assertNotIn("G-codex-superpowers", out)
                self.assertNotIn("G-claude-superpowers", out)

    def test_single_agent_orca_audit_checks_orca_skills(self):
        shutil.rmtree(self.home / ".claude")
        flags = ("--agent", "codex", "--with-orca", "--global-only")
        code, out = self.run_validate(*flags)
        self.assertEqual(code, 0, out)
        self.assertIn("PASS  G-orca-skills", out)
        (self.home / ".agents/skills/orchestration/SKILL.md").unlink()
        self.assert_fails("G-orca-skills", *flags)

    def test_missing_tools_fail_global_checks_in_both_variants(self):
        (self.bin / "rtk").unlink()
        (self.home / ".agents/skills/ponytail/SKILL.md").unlink()
        for flags in ((), ("--with-orca",)):
            with self.subTest(flags=flags):
                code, out = self.run_validate(*flags)
                self.assertEqual(code, 1, out)
                failed = {line.split()[1] for line in out.splitlines() if line.startswith("FAIL")}
                self.assertEqual(failed, {"G-rtk", "G-ponytail"}, out)
                self.assertIn("FAIL  G-ponytail  Codex", out)
                self.assertNotIn("FAIL  G-ponytail  Claude Code", out)

        code, out = self.run_validate("--repo-only")
        self.assertEqual(code, 0, out)
        self.assertNotIn("G-rtk", out)
        self.assertNotIn("G-ponytail", out)

    def test_ponytail_plugin_is_recognized_in_codex(self):
        (self.home / ".agents/skills/ponytail/SKILL.md").unlink()
        config = self.home / ".codex/config.toml"
        original = config.read_text()
        for header in ('[plugins."ponytail@ponytail"]', "  [ plugins . 'ponytail@ponytail' ]"):
            with self.subTest(header=header):
                write(config, original + f"\n{header}\nenabled = true\n")
                code, out = self.run_validate()
                self.assertEqual(code, 0, out)
                self.assertIn("PASS  G-ponytail", out)

    def test_base_setup_passes_without_orca(self):
        routing = "## Skill routing\n\n" + OWNERS.replace("Orca orchestration (see Plan execution)", "Local execution")
        write(self.home / ".claude/CLAUDE.md", routing)
        write(self.home / ".codex/AGENTS.md", routing)
        (self.home / ".agents/skills/orca-cli/SKILL.md").unlink()
        (self.home / ".agents/skills/orchestration/SKILL.md").unlink()
        code, out = self.run_validate()
        self.assertEqual(code, 0, out)
        self.assertIn("PASS  G-claude-routing", out)
        self.assertIn("PASS  R-agents", out)
        self.assertNotIn("Orca", out)
        self.assertNotIn("G-orca-skills", out)

    def test_orca_setup_passes_with_original_checks(self):
        code, out = self.run_validate("--with-orca")
        self.assertEqual(code, 0, out)
        self.assertIn("PASS  G-orca-skills", out)
        self.assertIn("PASS  R-agents", out)

    def test_orca_section_required_in_orca_mode(self):
        write(self.home / ".codex/AGENTS.md", ROUTING.split("## Plan execution (Orca)")[0])
        self.assert_fails("G-codex-routing", "--with-orca")

    def test_missing_claude_routing(self):
        write(self.home / ".claude/CLAUDE.md", "# me\n")
        self.assert_fails("G-claude-routing")

    def test_missing_codex_routing(self):
        write(self.home / ".codex/AGENTS.md", "@RTK.md\n")
        self.assert_fails("G-codex-routing")

    def test_orca_section_must_point_at_changes_model(self):
        no_pointer = "the Orca section must say role models come from rstack-changes-model"
        table = "remove the role model table; role defaults live in rstack-changes-model"
        routing = ROUTING.replace(ORCA_POINTER, "")
        broken = {
            "no pointer": (routing, (no_pointer,)),
            "pointer only in a fence": (routing + "```\n" + ORCA_POINTER + "```\n", (no_pointer,)),
            "role table": (ROUTING + "\n" + ROLE_TABLE, (table,)),
            "role table without pointer": (routing + ROLE_TABLE, (no_pointer, table)),
            "role table without outer pipes": (
                ROUTING + "\n" + "\n".join(line.strip("|") for line in ROLE_TABLE.splitlines()) + "\n", (table,)),
            "role table with aligned delimiter": (
                ROUTING + "\n" + ROLE_TABLE.replace("|---|---|---|---|", "| :--- |:-:| ---: | - |"), (table,)),
            "role table with other columns": (ROUTING + "\n| Role | Model |\n|---|---|\n| Review | `model-c` |\n", (table,)),
        }
        for agent, check, name in (("claude-code", "G-claude-routing", ".claude/CLAUDE.md"),
                                   ("codex", "G-codex-routing", ".codex/AGENTS.md")):
            path = self.home / name
            for case, (text, messages) in broken.items():
                write(path, text)
                for selection in (("--agent", agent), ()):
                    with self.subTest(agent=agent, case=case, selection=selection):
                        code, out = self.run_validate("--with-orca", "--global-only", *selection)
                        failed = {line.split()[1] for line in out.splitlines() if line.startswith("FAIL")}
                        self.assertEqual(code, 1, out)
                        self.assertEqual(failed, {check}, out)
                        for message in messages:
                            self.assertIn(f"{path}: {message}", out)
            write(path, ROUTING)

    def test_orca_section_ignores_fenced_commented_and_indented_copies(self):
        path = self.home / ".codex/AGENTS.md"
        routing, orca = ROUTING.split("## Plan execution (Orca)")
        missing = f"{path} has no '## Plan execution (Orca)' section"
        for case, text in {"fenced-only section": routing + "```markdown\n## Plan execution (Orca)" + orca + "```\n",
                           "comment-only section": routing + "<!--\n## Plan execution (Orca)" + orca + "-->\n"}.items():
            write(path, text)
            with self.subTest(case=case):
                code, out = self.run_validate("--with-orca", "--global-only")
                self.assertEqual(code, 1, out)
                self.assertIn(missing, out)
        for case, table in {"fenced table": "```\n" + ROLE_TABLE + "```\n",
                            "commented table": "<!--\n" + ROLE_TABLE + "-->\n",
                            "indented-code table": "".join("    " + line for line in ROLE_TABLE.splitlines(True))}.items():
            write(path, ROUTING + "\n" + table)
            with self.subTest(case=case):
                code, out = self.run_validate("--with-orca", "--global-only")
                self.assertEqual(code, 0, out)
                self.assertIn("PASS  G-codex-routing", out)

    def test_orca_section_is_not_checked_without_orca_or_for_other_agents(self):
        for name in (".claude/CLAUDE.md", ".codex/AGENTS.md"):
            write(self.home / name, ROUTING.replace(ORCA_POINTER, ROLE_TABLE))
        for flags in (("--agent", "codex"), ("--agent", "claude-code"), (),
                      ("--agent", "opencode", "--with-orca")):
            with self.subTest(flags=flags):
                _, out = self.run_validate("--global-only", *flags)
                self.assertNotIn("rstack-changes-model", out)

    def test_orca_owner_drift(self):
        write(self.home / ".codex/AGENTS.md", ROUTING.replace("Orca orchestration", "Local execution"))
        self.assert_fails("G-codex-routing", "--with-orca")

    def test_skill_override_missing(self):
        p = self.home / ".claude/settings.json"
        d = json.loads(p.read_text())
        d["skillOverrides"]["review"] = "on"
        write(p, json.dumps(d))
        self.assert_fails("G-skill-overrides")

    def test_skill_override_reports_key_without_value(self):
        p = self.home / ".claude/settings.json"
        d = json.loads(p.read_text())
        d["skillOverrides"]["review"] = "SECRET123"
        write(p, json.dumps(d))
        code, out = self.run_validate()
        self.assertEqual(code, 1, out)
        self.assertIn("skillOverrides.review", out)
        self.assertNotIn("SECRET123", out)

    def test_invalid_settings_shape(self):
        (self.home / ".claude/skills/ponytail").symlink_to("../../.agents/skills/ponytail")
        write(self.home / ".claude/settings.json", "[]")
        self.assert_fails("G-skill-overrides")

    def test_ecc_enabled_in_claude(self):
        p = self.home / ".claude/settings.json"
        d = json.loads(p.read_text())
        d["enabledPlugins"]["ecc@ecc"] = True
        write(p, json.dumps(d))
        self.assert_fails("G-no-ecc")

    def test_ecc_in_codex(self):
        with open(self.home / ".codex/config.toml", "a") as f:
            f.write('\n[plugins."ecc@ecc"]\nenabled = true\n')
        self.assert_fails("G-no-ecc")

    def test_ecc_in_opencode_reports_location_not_content(self):
        write(self.home / ".config/opencode/opencode.jsonc", '{\n  "token": "SECRET123",\n  "plugin": ["ecc-universal"]\n}\n')
        code, out = self.run_validate()
        self.assertIn("opencode.jsonc:3", out)
        self.assertNotIn("SECRET123", out)
        self.assert_fails("G-no-ecc")

    def test_duplicate_codex_superpowers(self):
        p = self.home / ".codex/config.toml"
        write(p, p.read_text().replace("enabled = false", "enabled = true"))
        self.assert_fails("G-codex-superpowers")

    def test_missing_claude_superpowers(self):
        path = self.home / ".claude/settings.json"
        settings = json.loads(path.read_text())
        del settings["enabledPlugins"]["superpowers@claude-plugins-official"]
        write(path, json.dumps(settings))
        self.assert_fails("G-claude-superpowers")

    def test_missing_codex_superpowers(self):
        path = self.home / ".codex/config.toml"
        write(path, path.read_text().replace("enabled = true", "enabled = false"))
        self.assert_fails("G-codex-superpowers")

    def test_curated_codex_superpowers_alone_passes(self):
        write(self.home / ".codex/config.toml",
              '[plugins."superpowers@openai-curated"]\n# marketplace install\nenabled = true\n')
        code, out = self.run_validate()
        self.assertEqual(code, 0, out)

    def test_orca_skill_missing_in_claude(self):
        (self.home / ".claude/skills/orchestration").unlink()
        self.assert_fails("G-orca-skills", "--with-orca")
        _, out = self.run_validate("--with-orca")
        self.assertIn("Claude Code: missing orchestration", out)
        self.assertNotIn("Codex: missing orchestration", out)

    def test_orca_skill_broken_in_both_agents(self):
        (self.home / ".agents/skills/orca-cli/SKILL.md").unlink()
        self.assert_fails("G-orca-skills", "--with-orca")
        _, out = self.run_validate("--with-orca")
        self.assertIn("Claude Code: missing orca-cli", out)
        self.assertIn("Codex: missing orca-cli", out)

    def test_missing_agents_md(self):
        (self.repo / "AGENTS.md").unlink()
        self.assert_fails("R-agents")

    def test_missing_status_rule(self):
        write(self.repo / "AGENTS.md", "# AGENTS.md\n\n" + STATUS_RULE.split("\n", 1)[1])
        self.assert_fails("R-status-rule")

    def test_standalone_claude_md(self):
        write(self.repo / "CLAUDE.md", "# CLAUDE.md\n\nall the rules\n")
        self.assert_fails("R-pointers")

    def test_missing_claude_md(self):
        (self.repo / "CLAUDE.md").unlink()
        self.assert_fails("R-pointers")

    def test_long_cursorrules(self):
        write(self.repo / ".cursorrules", "rules\n" * 20)
        self.assert_fails("R-pointers")

    def test_cursorrules_pointer_passes(self):
        write(self.repo / ".cursorrules", "Follow AGENTS.md in the repository root.\n")
        code, out = self.run_validate()
        self.assertEqual(code, 0, out)

    def test_skill_copy_instead_of_link(self):
        os.unlink(self.repo / ".claude/skills/gen-test")
        write(self.repo / ".claude/skills/gen-test/SKILL.md", "copy\n")
        self.assert_fails("R-skill-links")

    def test_skill_without_claude_link(self):
        write(self.repo / ".agents/skills/new-service/SKILL.md", "x\n")
        self.assert_fails("R-skill-links")

    def test_reversed_skill_layout(self):
        os.unlink(self.repo / ".claude/skills/gen-test")
        (self.repo / ".agents/skills/gen-test").rename(self.repo / ".claude/skills/gen-test")
        os.symlink("../../.claude/skills/gen-test", self.repo / ".agents/skills/gen-test")
        code, out = self.run_validate()
        self.assertEqual(code, 0, out)

    def test_gitignored_link_dir_passes_when_copies_are_tracked(self):
        os.unlink(self.repo / ".claude/skills/gen-test")
        (self.repo / ".agents/skills/gen-test").rename(self.repo / ".claude/skills/gen-test")
        os.symlink("../../.claude/skills/gen-test", self.repo / ".agents/skills/gen-test")
        write(self.repo / ".gitignore", ".agents/skills\n")
        code, out = self.run_validate("--repo-only")
        self.assertEqual(code, 0, out)
        self.assertIn("PASS  R-skills-tracked", out)

    def test_gitignored_claude_links_pass_when_agents_copies_are_tracked(self):
        write(self.repo / ".gitignore", ".claude/skills\n")
        code, out = self.run_validate("--repo-only")
        self.assertEqual(code, 0, out)
        self.assertIn("PASS  R-skills-tracked", out)

    def test_gitignored_canonical_skills_warn(self):
        write(self.repo / ".gitignore", ".agents/skills\n")
        code, out = self.run_validate("--repo-only")
        self.assertEqual(code, 0, out)
        self.assertIn("WARN  R-skills-tracked", out)
        self.assertIn(".agents/skills is ignored", out)
        self.assertNotIn(".claude/skills is ignored", out)

    def test_gitignored_links_outside_the_repo_still_warn(self):
        outside = self.repo.parent / "outside-skill"
        write(outside / "SKILL.md", "---\nname: gen-test\n---\n")
        os.unlink(self.repo / ".claude/skills/gen-test")
        (self.repo / ".claude/skills").rmdir()
        shutil.rmtree(self.repo / ".agents/skills/gen-test")
        os.symlink(outside, self.repo / ".agents/skills/gen-test")
        write(self.repo / ".gitignore", ".agents/skills\n")
        code, out = self.run_validate("--repo-only")
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL  R-skill-links", out)
        self.assertIn("WARN  R-skills-tracked", out)

    def test_skill_link_to_other_target_fails(self):
        os.unlink(self.repo / ".claude/skills/gen-test")
        os.symlink("../../CLAUDE.md", self.repo / ".claude/skills/gen-test")
        self.assert_fails("R-skill-links")

    def test_whole_dir_symlink_passes(self):
        os.unlink(self.repo / ".claude/skills/gen-test")
        (self.repo / ".claude/skills").rmdir()
        os.symlink("../.agents/skills", self.repo / ".claude/skills")
        code, out = self.run_validate()
        self.assertEqual(code, 0, out)

    def test_clashing_skill(self):
        write(self.repo / ".agents/skills/tdd-workflow/SKILL.md", "x\n")
        os.symlink("../../.agents/skills/tdd-workflow", self.repo / ".claude/skills/tdd-workflow")
        self.assert_fails("R-clashing-skills")

    def test_untagged_plan_warns(self):
        write(self.repo / "docs/superpowers/specs/s.md", "# S\n\nno tag\n\n## Goal\n\n## Approaches\n\n## Design\n\n## Sequence diagram\n\nOmitted: One step.\n")
        code, out = self.run_validate()
        self.assertEqual(code, 0, out)
        self.assertIn("WARN  R-plan-status", out)
        self.assertIn("docs/superpowers/specs/s.md", out)

    def test_status_after_body_warns(self):
        write(self.repo / "docs/superpowers/plans/p.md",
              "# P\n\nBody text\n\n> **Status: NOT IMPLEMENTED.** new\n\n## Sequence diagram\n\nOmitted: One task.\n")
        code, out = self.run_validate()
        self.assertEqual(code, 0, out)
        self.assertIn("WARN  R-plan-status", out)

    def add_plan_without_diagram(self):
        write(self.repo / "docs/superpowers/plans/p.md", "# P\n\n> **Status: NOT IMPLEMENTED.** new\n")

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-C", str(self.repo), "-c", "user.name=Fixture",
             "-c", "user.email=fixture@example.com", *args], text=True).strip()

    def test_each_missing_required_rule_fails(self):
        for marker in (DIAGRAM_RULE, DESIGN_DOC_RULE, RETRO_RULE):
            with self.subTest(marker):
                write(self.repo / "AGENTS.md", f"# AGENTS.md\n\n{STATUS_RULE.replace(marker, '')}")
                code, out = self.run_validate("--repo-only")
                self.assertEqual(code, 1, out)
                failed = [line for line in out.splitlines() if line.startswith("FAIL")]
                self.assertEqual(len(failed), 1, out)
                self.assertIn(f"R-required-rules  AGENTS.md lacks {marker}", failed[0])

    def test_sequence_diagram_checks_changed_documents(self):
        self.add_plan_without_diagram()
        self.git("add", ".")
        self.git("commit", "-qm", "Baseline")
        doc = "# Design\n> **Status: NOT IMPLEMENTED.**\n\n"
        good = {
            "specs/sequence.md": DIAGRAM,
            "plans/omission.md": "## Sequence diagram\n\nOmitted: Single task with no handoff.\n",
        }
        bad = {
            "plans/missing.md": "No sequence yet.\n",
            "specs/empty.md": "## Sequence diagram\n```mermaid\nsequenceDiagram\n```\n",
            "specs/empty-reason.md": "## Sequence diagram\nOmitted: \n",
            "specs/example.md": f"````markdown\n{DIAGRAM}````\n",
            "specs/unclosed.md": DIAGRAM.removesuffix("```\n"),
            "specs/both.md": DIAGRAM + "\nOmitted: Example.\n",
            "specs/omission-unclosed.md": "## Sequence diagram\nOmitted: Example.\n```mermaid\n",
        }
        for rel, body in (good | bad).items():
            write(self.repo / "docs/superpowers" / rel, doc + body)

        for flags in (("--repo-only",), ("--repo-only", "--with-orca")):
            with self.subTest(flags=flags):
                code, out = self.run_validate(*flags)
                self.assertEqual(code, 1, out)
                warnings = {line.split()[2] for line in out.splitlines()
                            if line.startswith("FAIL  R-sequence-diagram")}
                self.assertEqual(warnings, {f"docs/superpowers/{rel}" for rel in bad}, out)

    def test_sequence_diagram_changed_paths_and_explicit_base(self):
        self.add_plan_without_diagram()
        docs = self.repo / "docs/superpowers/plans"
        for name in ("staged", "unstaged", "deleted"):
            write(docs / f"{name}.md", f"# {name}\n> **Status: NOT IMPLEMENTED.**\n")
        self.git("add", ".")
        self.git("commit", "-qm", "Baseline")
        base = self.git("rev-parse", "HEAD")
        self.git("mv", "docs/superpowers/plans/p.md", "docs/superpowers/plans/renamed.md")
        (docs / "deleted.md").unlink()
        for name in ("staged", "unstaged", "renamed"):
            p = docs / f"{name}.md"
            write(p, p.read_text() + "\nChanged.\n")
        self.git("add", "docs/superpowers/plans/staged.md")

        def sequence_warnings(*flags):
            code, out = self.run_validate("--repo-only", *flags)
            self.assertEqual(code, int("FAIL  R-sequence-diagram" in out), out)
            return {line.split()[2] for line in out.splitlines()
                    if line.startswith("FAIL  R-sequence-diagram")}

        changed = {f"docs/superpowers/plans/{name}.md" for name in ("staged", "unstaged", "renamed")}
        self.assertEqual(sequence_warnings(), changed)
        self.git("add", "-A")
        self.git("commit", "-qm", "Change plans")
        self.assertEqual(sequence_warnings(), set())
        self.assertEqual(sequence_warnings("--diff-base", base), changed)

    def test_sequence_diagram_checks_staged_and_untracked_documents_without_head(self):
        self.add_plan_without_diagram()
        self.git("add", "docs/superpowers/plans/p.md")
        write(self.repo / "docs/superpowers/specs/s.md", "# Spec\n> **Status: NOT IMPLEMENTED.**\n")
        code, out = self.run_validate("--repo-only")
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL  R-sequence-diagram  docs/superpowers/plans/p.md", out)
        self.assertIn("FAIL  R-sequence-diagram  docs/superpowers/specs/s.md", out)

    def test_sequence_diagram_invalid_diff_base_fails(self):
        self.add_plan_without_diagram()
        code, out = self.run_validate("--repo-only", "--diff-base", "missing-revision")
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL  R-sequence-diagram", out)
        self.assertIn("missing-revision", out)

    def test_workflow_models_section(self):
        intro = ("Use these repository model overrides for the corresponding roles. Roles without a row use the "
                 "`rstack-changes-model` defaults. A Review without a row follows Execution: the plan tier of a "
                 "different vendor. Resolve them before starting or delegating work.\n\n")
        old_intro = ("Use these repository model overrides for the corresponding roles. Roles without a row inherit "
                     "the workflow defaults. Resolve them before starting or delegating work.\n\n")
        head = "| Role | Harness | Model | Effort |\n| --- | --- | --- | --- |\n"
        review_claude = "| Review | claude | `claude-opus-5-5` | `medium` |\n"
        cases = {
            "current intro": (intro + head + "| Planning | claude | `claude-opus-5-5` | `medium` |\n", set()),
            "old intro": (old_intro + head + "| Planning | claude | `claude-opus-5-5` | `medium` |\n", {"intro"}),
            # The default Execution lives in rstack-changes-model; the validator keeps no copy of it.
            "review without saved execution": (intro + head + review_claude, set()),
            "review same vendor as saved execution": (
                intro + head + "| Execution | codex | `gpt-6-luna` | `medium` |\n| Review | codex | `gpt-6.2-sol` | `medium` |\n",
                {"vendor"}),
            "review other vendor": (
                intro + head + "| Execution | codex | `gpt-6-luna` | `medium` |\n" + review_claude, set()),
            "review on aggregator harness": (intro + head + "| Review | opencode | `claude-agent/opus` | `default` |\n", set()),
        }
        messages = {"intro": "AGENTS.md: update the '## Workflow models' intro; a Review without a row follows Execution",
                    "vendor": "AGENTS.md: the Review row uses the same vendor as Execution"}
        for case, (body, expected) in cases.items():
            write(self.repo / "AGENTS.md", f"# AGENTS.md\n\n{STATUS_RULE}\n## Workflow models\n\n{body}")
            with self.subTest(case=case):
                code, out = self.run_validate("--repo-only")
                self.assertEqual(code, 0, out)
                for key, message in messages.items():
                    (self.assertIn if key in expected else self.assertNotIn)(message, out)
                if "vendor" in expected:
                    self.assertIn("confirm whether the active workflow requires different vendors", out)
                    self.assertNotIn("remove it to follow Execution", out)

    def test_workflow_models_check_needs_the_section(self):
        code, out = self.run_validate("--repo-only")
        self.assertEqual(code, 0, out)
        self.assertNotIn("R-workflow-models", out)

    def test_design_doc_checks_changed_specs_only(self):
        write(self.repo / "AGENTS.md", f"# AGENTS.md\n\n{STATUS_RULE}")
        self.git("add", ".")
        self.git("commit", "-qm", "Baseline")
        doc = "# Design\n> **Status: NOT IMPLEMENTED.**\n\n"
        sections = "## Goal\n\nWhy.\n\n## Approaches\n\n- A (chosen).\n\n## Design\n\nHow.\n"
        write(self.repo / "docs/superpowers/specs/good.md", doc + sections)
        write(self.repo / "docs/superpowers/specs/no-design.md", doc + sections.split("## Design")[0])
        write(self.repo / "docs/superpowers/specs/fenced.md", doc + f"```markdown\n{sections}```\n")
        write(self.repo / "docs/superpowers/plans/plan.md", doc + "No design sections.\n")
        code, out = self.run_validate("--repo-only")
        self.assertEqual(code, 1, out)
        warnings = {line.split()[2] for line in out.splitlines() if line.startswith("FAIL  R-design-doc")}
        self.assertEqual(warnings, {"docs/superpowers/specs/no-design.md", "docs/superpowers/specs/fenced.md"}, out)

    def test_retrospective_checks_changed_implemented_plans_only(self):
        write(self.repo / "AGENTS.md", f"# AGENTS.md\n\n{STATUS_RULE}")
        write(self.repo / "docs/superpowers/plans/old.md", "# Old\n> **Status: IMPLEMENTED.**\n")
        self.git("add", ".")
        self.git("commit", "-qm", "Baseline")
        done = "# Plan\n> **Status: IMPLEMENTED.**\n\nSteps.\n"
        retro = "\n## Retrospective\n\nWhat didn't work: nothing notable.\n"
        write(self.repo / "docs/superpowers/plans/no-retro.md", done)
        write(self.repo / "docs/superpowers/plans/with-retro.md", done + retro)
        write(self.repo / "docs/superpowers/plans/fenced.md", done + f"```markdown{retro}```\n")
        write(self.repo / "docs/superpowers/plans/in-progress.md", "# Plan\n> **Status: IN PROGRESS.**\n")
        write(self.repo / "docs/superpowers/specs/spec.md", done)
        code, out = self.run_validate("--repo-only")
        self.assertEqual(code, 1, out)
        warnings = {line.split()[2] for line in out.splitlines() if line.startswith("FAIL  R-retrospective")}
        self.assertEqual(warnings, {"docs/superpowers/plans/no-retro.md", "docs/superpowers/plans/fenced.md"}, out)

    def test_worker_rules_are_checked_only_for_orca_audits(self):
        code, out = self.run_validate("--repo-only")
        self.assertEqual(code, 0, out)
        self.assertNotIn("R-worker-rules", out)
        code, out = self.run_validate("--repo-only", "--with-orca")
        self.assertEqual(code, 0, out)
        self.assertIn("WARN  R-worker-rules", out)
        write(self.repo / "AGENTS.md", f"# AGENTS.md\n\n{STATUS_RULE}\n{WORKER_RULE}\n")
        code, out = self.run_validate("--repo-only", "--with-orca")
        self.assertEqual(code, 0, out)
        self.assertIn("PASS  R-worker-rules", out)


if __name__ == "__main__":
    unittest.main()
