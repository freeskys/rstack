from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASE = (ROOT / 'skills/rstack-standardize-agent-behavior/SKILL.md').read_text()
HANDOFF = (ROOT / 'skills/rstack-pr-handoff/SKILL.md').read_text()
MODEL = (ROOT / 'skills/rstack-changes-model/SKILL.md').read_text()
ORCA = (ROOT / 'skills/rstack-standardize-agent-behavior-with-orca/SKILL.md').read_text()


class OptionalWorkflowTest(unittest.TestCase):
    def test_unattended_work_is_explicitly_opt_in_and_blocks_on_missing_decisions(self):
        self.assertIn('## Optional unattended execution', BASE)
        section = BASE.split('## Optional unattended execution', 1)[1].split('\n## ', 1)[0]
        for term in ('only when', 'blocked', 'preserve', 'resume', 'untrusted', 'write'):
            self.assertIn(term, section)

    def test_issue_approval_and_queue_label_are_distinct(self):
        section = BASE.split('## Optional unattended execution', 1)[1].split('\n## ', 1)[0]
        for term in ('GitHub issue', 'queue label', 'human approval', 'verification'):
            self.assertIn(term, section)

    def test_ready_transition_head_check_is_not_atomic(self):
        self.assertIn('not atomic', HANDOFF)
        self.assertIn('draft', HANDOFF)
        self.assertIn('reviewed commit', HANDOFF)

    def test_same_vendor_is_a_choice_not_an_override_of_workflow_rules(self):
        self.assertIn('same-vendor', MODEL)
        self.assertIn('fresh context', MODEL)
        self.assertIn('active workflow', MODEL)

    def test_static_checks_are_not_runtime_evidence(self):
        self.assertIn('static audit', BASE)
        self.assertIn('skill discovery', BASE)
        self.assertIn('end-to-end', BASE)

    def test_worker_rules_live_in_agents_md_and_briefs_carry_only_the_delta(self):
        section = ORCA.split('## Brief workers and verify handoffs', 1)[1].split('\n## ', 1)[0]
        for term in ('Worker rules', 'AGENTS.md', 'rstack:orca-worker-rules', 'R-worker-rules',
                     'Do not paste the standing rules', 'only a person can answer', '--task <task> --retry-of'):
            self.assertIn(term, section)
        rules = (ROOT / 'skills/rstack-standardize-agent-behavior/references/opt-in-rules.md').read_text()
        for term in ('unique name', 'outside the checkout', 'Coordinator-only files', 'worker_done'):
            self.assertIn(term, rules)

    def test_mechanical_checks_are_scripts_not_prompts(self):
        section = ORCA.split('## Brief workers and verify handoffs', 1)[1].split('\n## ', 1)[0]
        for term in ('scope_check.py', 'merge_gates.py', 'gate_resolve.py', '--report-path', 'PASS'):
            self.assertIn(term, section)

    def test_orca_skill_gates_sandbox_use_and_keeps_guard_on_outside(self):
        section = ORCA.split('## Run workers in a Docker sandbox', 1)[1].split('\n## ', 1)[0]
        for term in ('command -v sbx', 'rstack-sandbox', 'guard on', 'stays on'):
            self.assertIn(term, section)


if __name__ == '__main__':
    unittest.main()
