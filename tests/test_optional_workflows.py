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

    def test_high_risk_tasks_settle_and_review_a_risk_sheet_before_coding(self):
        section = BASE.split('## Settle risk cases before coding', 1)[1].split('\n## ', 1)[0]
        for term in ('access control', 'isolation boundaries', 'deletion or export',
                     'cannot be undone', '**Never:**', '**Access:**', '**Stores:**', '**Events:**',
                     '**Open decisions:**', 'Before implementation starts, a fresh reviewer',
                     'shows them failing', 'needs no sheet'):
            self.assertIn(term, section)
        brief = ORCA.split('## Brief workers and verify handoffs', 1)[1].split('\n## ', 1)[0]
        for term in ('Settle risk cases before coding', 'before the executor\'s `worker-start`'):
            self.assertIn(term, brief)

    def test_findings_are_triaged_and_medium_and_low_are_deferred_by_default(self):
        self.assertIn('../rstack-triage/SKILL.md', BASE.split('## Triage findings', 1)[1].split('\n## ', 1)[0])
        section = (ROOT / 'skills/rstack-triage/SKILL.md').read_text()
        rows = {line.split('|')[1].strip(): line for line in section.splitlines() if line.startswith('| ')}
        self.assertIn('Critical and High', rows['Fix'])
        self.assertIn('ask the user', rows['Decide'])
        self.assertIn('Medium and Low', rows['Deferred'])
        for term in ('Nobody types a severity', 'scripts/triage.py', '--questions', '--previous', 'only after they choose it',
                     'one deferred list', 'Triage a deferred finding again', 'The user owns it'):
            self.assertIn(term, section)
        self.assertIn('Critical and High findings are review blockers', BASE)

    def test_triage_sends_what_got_through_to_5_why(self):
        origins = (ROOT / 'skills/rstack-triage/SKILL.md').read_text().split('## Where a finding comes from', 1)[1].split('\n## ', 1)[0]
        rule = next(line for line in origins.splitlines() if '../5-why/SKILL.md' in line)
        for term in ('`plan-gap`', '`fix-caused`', 'repository rule'):
            self.assertIn(term, rule)
        failed = (ROOT / 'skills/rstack-triage/SKILL.md').read_text().split('one review of those fixes.', 1)[1].split('| Choice |', 1)[0]
        for term in ('../5-why/SKILL.md', 'why the fix did not hold', 'adds no fix round'):
            self.assertIn(term, failed)
        self.assertIn('\nname: 5-why\n', (ROOT / 'skills/5-why/SKILL.md').read_text())

    def test_worker_rules_keep_guarded_text_out_of_shell_edits(self):
        rules = (ROOT / 'skills/rstack-standardize-agent-behavior/references/repository-rules.md').read_text()
        worker = rules.split('<!-- rstack:orca-worker-rules -->', 1)[1].split('````', 1)[0]
        self.assertIn('file-editing tool', worker)
        self.assertIn('Leave your scratch files', worker)

    def test_worker_rules_live_in_agents_md_and_briefs_carry_only_the_delta(self):
        section = ORCA.split('## Brief workers and verify handoffs', 1)[1].split('\n## ', 1)[0]
        for term in ('Worker rules', 'AGENTS.md', 'rstack:orca-worker-rules', 'R-worker-rules',
                     'Do not paste the standing rules', 'only a person can answer', '--task <task> --retry-of'):
            self.assertIn(term, section)
        rules = (ROOT / 'skills/rstack-standardize-agent-behavior/references/repository-rules.md').read_text()
        for term in ('unique name', 'outside the checkout', 'Coordinator-only files', 'worker_done'):
            self.assertIn(term, rules)

    def test_mechanical_checks_are_scripts_not_prompts(self):
        section = ORCA.split('## Brief workers and verify handoffs', 1)[1].split('\n## ', 1)[0]
        for term in ('scope_check.py', 'merge_gates.py', 'gate_resolve.py', '--report-path', 'PASS'):
            self.assertIn(term, section)

    def test_orca_skill_gates_sandbox_use_and_keeps_guard_on_outside(self):
        section = ORCA.split('## Run workers in a Docker sandbox', 1)[1].split('\n## ', 1)[0]
        for term in ('detect-sbx.sh', 'sbx=ready', 'host fallback only where authorized', 'stays on'):
            self.assertIn(term, section)


if __name__ == '__main__':
    unittest.main()
