"""The Orca digest turns noisy check output into one line per message."""
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/rstack-standardize-agent-behavior-with-orca/scripts/digest.py"

REVIEW = """msg_c59bc638421b worker_done from term_18bd0037
 PASS: Kopiagsa Task 4 fixes at e6123243
 Reviewed e6123243 (0c765952..e6123243): verdict PASS with no blocking findings; all four prior findings are closed.
 payload: taskId=task_cecadafcae79 dispatchId=ctx_9530736db19a outcome=succeeded reportPath=/tmp/r.md
To give this worker more work: orca orchestration send --to dispatch:ctx_9530736db19a
"""

CHANGES = """msg_0abd8d5af3b9 worker_done from term_820fbd0c
  Task 4 review of 0c765952: changes needed
  Reviewed 0c765952: verdict CHANGES NEEDED; no leak in the SQL.
  payload: taskId=task_c7323e112651 dispatchId=ctx_71478bc23f4e outcome=succeeded
"""

PROMPT = """msg_stop_28455a0cef2cf85a5350cd53 escalation from term_9ee19695 [HIGH]
  Worker is waiting for permission
  Worker term_9ee19695 is waiting for permission while running task "Review" (task_0b8bc65d9ed0): Allow Bash?
  S=/private/tmp/x/scratchpad; M=$S/base/migrations; rm -f $M/zz_seed_test.go
  Reason given: Hook PreToolUse:Bash requires confirmation for this command: [careful] Destructive: deletes files outside this session's folder, or through a variable that may be empty.
  payload: taskId=task_0b8bc65d9ed0 dispatchId=ctx_99a9d0128490 handle=term_9ee19695 stopReason=needs-input approval.state=open approval.approvalId=apr_f9d3 approval.summary.detail="S=/private/tmp/x/scratchpad; M=$S/base/migrations; rm -f $M/zz_seed_test.go" approval.summary.reason="[careful] Destructive: deletes files outside this session's folder, or through a variable that may be empty."
"""

OUTSIDE = PROMPT.replace("/private/tmp/x/scratchpad", "/Users/me/project")

ANSWERED = """msg_stop_e1e48b47cc14 status from term_9ee19695
 Worker approval answered
 payload: taskId=task_0b8bc65d9ed0 dispatchId=ctx_99a9d0128490 approval.state=answered approval.approvalId=apr_7a49
"""

BOX_ART = """msg_stop_1 escalation from term_a [HIGH]
  Worker has made no progress
  Worker term_a has made no progress on task "x" (task_1) for 15 min.
  ╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
  │ cost  $1.56 │
  payload: taskId=task_1 dispatchId=ctx_1 modelWait=waiting
"""


def run(text):
    result = subprocess.run([sys.executable, str(SCRIPT)], input=text, capture_output=True, text=True, check=True)
    return result.stdout.strip()


class DigestTest(unittest.TestCase):
    def test_empty_input_says_no_messages(self):
        self.assertEqual(run("No messages.\nNext: Orca wakes you.\n"), "no messages")

    def test_pass_review_reports_commit_and_verdict_on_one_line(self):
        out = run(REVIEW)
        self.assertEqual(len(out.splitlines()), 1)
        for term in ("worker_done", "task_cecadafcae79", "ctx_9530736db19a", "outcome=succeeded", "verdict=PASS", "commit=e6123243"):
            self.assertIn(term, out)

    def test_changes_needed_is_not_reported_as_pass(self):
        out = run(CHANGES)
        self.assertIn("verdict=CHANGES NEEDED", out)
        self.assertNotIn("verdict=PASS", out)

    def test_scratchpad_prompt_is_marked_routine_and_names_the_risk(self):
        out = run(PROMPT)
        for term in ("PROMPT", "apr_f9d3", "scratchpad-only", "delete through a variable", "zz_seed_test.go"):
            self.assertIn(term, out)

    def test_prompt_outside_the_scratchpad_asks_for_a_look(self):
        out = run(OUTSIDE)
        self.assertIn("check paths", out)
        self.assertNotIn("scratchpad-only", out)

    def test_answered_approval_is_one_short_line(self):
        out = run(ANSWERED)
        self.assertIn("approval answered", out)
        self.assertNotIn("PROMPT", out)

    def test_box_art_and_screen_dumps_do_not_reach_the_output(self):
        out = run(BOX_ART)
        self.assertNotIn("╌", out)
        self.assertNotIn("$1.56", out)
        self.assertLess(len(out), 200)

    def test_several_messages_give_one_line_each(self):
        out = run(REVIEW + CHANGES + ANSWERED)
        self.assertEqual(len(out.splitlines()), 3)


REST = """msg_rest_0e9fb0e10dbf2a6c5cfc7d85 escalation from term_b66f9c06 [HIGH]
  Worker is waiting on a prompt
  Worker term_b66f9c06 is stopped at a prompt that needs a person (approval or a question) while running task "Review" (task_f8a5).
Last output:
Run shell command
 \u2502 cd /Users/mac/orca/workspaces/x/fusilier; S=/tmp/claude-501/-Users-x/scratchpad;
 \u2502  N=$(cat $S/pgname); docker stop $N >/dev/null && docker rm -v $N >/dev/null
 \u2502 Hook PreToolUse:Bash requires confirmation for this command:
 \u2502 [careful] Destructive: deletes files outside this session's folder, or through a variable that may be empty.
payload: taskId=task_f8a5 dispatchId=ctx_477d stopReason=needs-input
"""
DONE = """msg_done worker_done from term_1
  Task 5 done: c6244836; add 2 allowlist lines
  Committed Task 5 as c6244836c403d29fde04d29db12782cf7218569c and checks pass. You need to add allowlist lines for legacyCashTenant, and the image build fails. Unverified items are in the report.
payload: taskId=task_ede4 dispatchId=ctx_f8aa outcome=succeeded
"""


def digest(text):
    return subprocess.run([sys.executable, str(SCRIPT)], input=text, capture_output=True, text=True).stdout


class RestAndActionTest(unittest.TestCase):
    def test_rest_prompt_shows_the_command_it_waits_on(self):
        out = digest(REST)
        self.assertIn("PROMPT", out)
        self.assertIn("docker rm -v $N", out)
        self.assertIn("through a variable", out)

    def test_worker_done_surfaces_the_coordinator_action(self):
        out = digest(DONE)
        self.assertIn("ACTION: You need to add allowlist lines for legacyCashTenant", out)


if __name__ == "__main__":
    unittest.main()
