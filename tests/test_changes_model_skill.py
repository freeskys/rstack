"""Locks the model-selector trigger and the Grok harness entry."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = (ROOT / "skills/rstack-changes-model/SKILL.md").read_text()
README = (ROOT / "README.md").read_text()
BASE = (ROOT / "skills/rstack-standardize-agent-behavior/SKILL.md").read_text()
ORCA = (ROOT / "skills/rstack-standardize-agent-behavior-with-orca/SKILL.md").read_text()
REFERENCES = ROOT / "skills/rstack-standardize-agent-behavior/references"
INSTALL = (REFERENCES / "install.md").read_text()


class ChangesModelSkillTest(unittest.TestCase):
    def test_description_triggers_on_setup_and_named_models(self):
        description = SKILL.split("---", 2)[1]
        self.assertIn("Use when", description)
        for phrase in ("set up", "Grok", "Neon", "Carbon", "Hydrogen", "Argon"):
            self.assertIn(phrase, description)

    def test_grok_is_a_saved_harness_with_a_catalog(self):
        self.assertIn("| Grok Build | `grok` | `grok models`", SKILL)
        saved = SKILL.split("as the saved harness IDs", 1)[0].rsplit("Use ", 1)[-1]
        for harness_id in ("claude", "codex", "antigravity", "opencode", "pi", "kilo", "grok"):
            self.assertIn(f"`{harness_id}`", saved)

    def test_readme_installs_and_triggers_model_setup_from_grok(self):
        self.assertIn("--agent claude-code codex opencode antigravity pi kilo grok", README)
        section = README.split("## Standardize agent behavior", 1)[1].split("## ", 1)[0]
        self.assertIn("skills/rstack-changes-model/SKILL.md", section)
        self.assertIn("planning, execution, and review", section)
        self.assertIn("/rstack-changes-model", section)
        self.assertNotIn("## Choose models for each role", README)

    def test_setup_prompt_can_preselect_models(self):
        quick_start = README.split("## Quick start", 1)[1].split("## ", 1)[0]
        self.assertIn("Models: Planning claude/claude-opus-5-6/medium", quick_start)
        self.assertIn("If a Models line is present", quick_start)
        self.assertIn("rstack-changes-model", quick_start)
        self.assertIn("already names a role's harness and model", SKILL)
        self.assertIn("skip steps 1 and 2 for that role", SKILL)

    def test_audit_skill_routes_setup_requests_to_the_selector(self):
        self.assertIn("set up, add, or change", BASE)
        self.assertIn("rstack-changes-model", BASE)

    def test_opencode_start_is_verified_on_screen_with_a_recovery(self):
        startup = SKILL.split("### OpenCode startup and recovery", 1)[1].split("\n## ", 1)[0]
        self.assertIn("opencode run -m <provider/model> --format json", startup)
        self.assertIn("the receipt can match while the session runs another model", startup)
        self.assertIn("opencode --standalone -s <session-id>", startup)
        self.assertIn("types the brief into the shell", startup)
        self.assertIn("ended its turn without `worker_done`", startup)

    def test_start_brief_is_complete(self):
        self.assertIn("Put every constraint in the start brief", ORCA)

    def test_worker_rule_avoids_the_guarded_docker_command(self):
        rules = (REFERENCES / "opt-in-rules.md").read_text()
        self.assertIn("`docker stop <literal name>`", rules)
        self.assertNotIn("`docker rm -f <literal name>`", rules)

    def test_preflight_launch_and_review_stay_distinct(self):
        self.assertIn("live runtime readiness separately", README)
        self.assertIn("defaults come from `rstack-changes-model`", ORCA)
        self.assertNotIn("tier table", ORCA + README)
        self.assertIn("does not check that any model can launch", ORCA)
        self.assertIn("there is no requested value to match", ORCA)
        self.assertIn("a succeeded review Task is not one", ORCA)
        self.assertIn("--base-branch", ORCA)
        for text in (SKILL, ORCA):
            self.assertIn("need neither Orca guide", text)
            self.assertIn("once per session", text)
        self.assertIn("catalog.py\" --check", SKILL)
        self.assertIn("catalog.py\" --defaults", SKILL)
        self.assertIn("catalog.py --defaults", BASE)
        self.assertIn("except OpenCode, which saves `default` because it accepts no effort", SKILL)
        self.assertIn("| Planning | Codex | `gpt-6.2-sol` | `medium` |", SKILL)
        self.assertIn("| Execution | Claude Code | `claude-sonnet-5-6` | `medium` |", SKILL)
        self.assertNotIn("| Review | Codex |", SKILL)
        self.assertIn("Review follows Execution", SKILL)
        self.assertIn("Codex, Claude Code, Antigravity, then Grok Build", SKILL)
        self.assertNotIn("alternate pairing", SKILL)
        self.assertNotIn("applicable workflow default", SKILL)
        self.assertNotIn("| Review | codex |", SKILL)
        self.assertIn("A Review without a row follows Execution", SKILL)
        self.assertIn("Follow Execution", SKILL)
        self.assertIn("replace an older intro with the one below", SKILL)
        self.assertIn("List the plan tier first for Planning and Review and the execute tier first for Execution", SKILL)
        self.assertIn("uses the other tier", SKILL)
        self.assertIn("Grok Build has one tier", SKILL)
        self.assertIn("Planning and Execution share a vendor", SKILL)
        self.assertIn("does not block the choice", SKILL)
        self.assertIn("matches what `Follow Execution` resolves to", SKILL)
        self.assertIn("R-workflow-models", INSTALL)
        self.assertIn("The default effort is `medium`", SKILL)
        self.assertIn("| Harness | Plan tier | Execute tier | Effort |", SKILL)
        for row in ("| Claude Code | `claude-opus-5-6` | `claude-sonnet-5-6` | `medium` |",
                    "| Codex | `gpt-6.2-sol` | `gpt-6-luna` | `medium` |",
                    "| Antigravity | `gemini-4-carbon-medium` | `gemini-4-hydrogen-medium` | `medium` when the listed ID has that suffix |",
                    "| Grok Build | `grok-4.7` | `grok-4.7` | `medium` |"):
            self.assertIn(row, SKILL)
        self.assertIn("Any vendor can fill any role", SKILL)

    def test_opencode_deepseek_is_a_quick_option(self):
        self.assertIn("Quick options are ready rows", SKILL)
        self.assertIn("`opencode` / `opencode-go/deepseek-v4.1-flash` / `default`", SKILL)
        self.assertIn("DeepSeek V4.1 Flash 1214", SKILL)
        self.assertIn("OpenCode DeepSeek quick option", SKILL)

    def test_opencode_launch_validation_expects_a_real_turn(self):
        self.assertIn("--check --worktree-mode existing", SKILL)
        self.assertIn("launch in an existing worktree", SKILL)
        self.assertIn("unsent draft", SKILL)
        self.assertIn("Verify the first reply or task progress separately", SKILL)
        self.assertIn("OpenCode startup and recovery", SKILL)
        self.assertIn("Connect an integration", SKILL)
        self.assertIn("terminal list --worktree <selector> --include-visual-layouts --json", SKILL)
        self.assertIn("worker terminal handle", SKILL)
        self.assertIn("same Dispatch", SKILL)
        self.assertIn("OpenCode startup and recovery", ORCA)
        self.assertIn("first reply or task progress", ORCA)

    def test_catalog_loads_once_and_caches_the_next_run(self):
        self.assertIn("scripts/catalog.py", SKILL)
        self.assertIn("~/.cache/rstack/harness-catalog.json", SKILL)
        self.assertIn("Do not query a catalog again while the user is choosing", SKILL)
        self.assertIn("--refresh", SKILL)
        self.assertIn("in parallel", SKILL)
        self.assertIn("one question-tool call", SKILL)
        self.assertIn("Change Planning (existing:", SKILL)
        self.assertIn("Change Execution (existing:", SKILL)
        self.assertIn("Change Review (existing:", SKILL)
        self.assertIn("Cancel", SKILL)
        self.assertIn("A selection runs no command", SKILL)
        self.assertIn("Ask once which fixes to apply", INSTALL)
        self.assertIn("A selection runs no install", INSTALL)
        self.assertIn("Do not re-check a role while the user is still choosing", ORCA)
        self.assertIn("one question for the whole set", ORCA)

    def test_chooser_shows_current_and_only_offers_installed_supported_harnesses(self):
        self.assertIn("show each current harness in the `existing` value", SKILL)
        self.assertIn("Offer only supported harnesses marked installed in the snapshot", SKILL)
        self.assertIn("Do not ask the user to type a harness name", SKILL)
        self.assertIn("locally cached model list", SKILL)
        self.assertIn("supported harnesses", SKILL)


class BaseReferenceTest(unittest.TestCase):
    def test_moved_text_is_linked_and_keeps_every_rule(self):
        rules = (REFERENCES / "opt-in-rules.md").read_text()
        for name in ("sequence-diagram", "minimal-design-docs", "retrospective-memory"):
            toggle = (ROOT / f"skills/rstack-{name}/SKILL.md").read_text()
            block = toggle.split("```markdown\n", 1)[1].split("\n```", 1)[0]
            self.assertIn(block, rules)
            self.assertIn(block.splitlines()[0], BASE)
            self.assertNotIn(block.splitlines()[1], BASE)
        for name in ("opt-in-rules.md", "install.md"):
            self.assertIn(f"(references/{name})", BASE)


if __name__ == "__main__":
    unittest.main()
