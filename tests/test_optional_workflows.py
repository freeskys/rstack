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

    def test_worker_brief_gives_scratch_fixtures_an_owner_and_a_clean_removal(self):
        section = ORCA.split('## Brief workers and verify handoffs', 1)[1].split('\n## ', 1)[0]
        for term in ('Scratch fixtures', 'unique name', 'created itself', 'outside the checkout',
                     'removed, retained', 'command guard', 'only a person can answer'):
            self.assertIn(term, section)

    def test_unread_follow_up_is_relaunched_instead_of_waited_on(self):
        section = ORCA.split('## Brief workers and verify handoffs', 1)[1].split('\n## ', 1)[0]
        for term in ('Unread follow-ups', 'Queued', 'held', '--retry-of', 'new Dispatch', 'do not wait'):
            self.assertIn(term, section)

    def test_wakes_are_read_once_through_the_digest(self):
        section = ORCA.split('## Close the review loop', 1)[1].split('\n## ', 1)[0]
        for term in ('digest.py', 'one line per message', 'never run it a second time', 'check paths'):
            self.assertIn(term, section)
        self.assertTrue((ROOT / 'skills/rstack-standardize-agent-behavior-with-orca/scripts/digest.py').exists())

    def test_orca_skill_gates_sandbox_use_and_keeps_guard_on_outside(self):
        section = ORCA.split('## Run workers in a Docker sandbox', 1)[1].split('\n## ', 1)[0]
        for term in ('command -v sbx', 'rstack-sandbox', 'guard on', 'stays on'):
            self.assertIn(term, section)


if __name__ == '__main__':
    unittest.main()
