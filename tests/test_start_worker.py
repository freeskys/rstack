"""`start_worker.py` sends a brief only to a worker on the chosen model."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/rstack-changes-model/scripts/start_worker.py"

FAKE = '''#!{python}
import json, os, sys
args = sys.argv[1:]
name = os.path.basename(sys.argv[0])
with open(os.environ["CALLS"], "a") as log:
    log.write(json.dumps([name, os.getcwd(), *args]) + "\\n")
if name == "opencode":
    if "bad" in args[2]:
        print(json.dumps({{"sessionID": "ses_bad", "error": {{"message": "Model unavailable"}}}}))
        sys.exit(1)
    print(json.dumps({{"type": "text", "sessionID": "ses_Abc1"}}))
elif args[:2] == ["terminal", "create"]:
    print(json.dumps({{"result": {{"terminal": {{"handle": "term_ab-1"}}}}}}))
elif args[:2] == ["terminal", "read"]:
    print(os.environ["SCREEN"])
elif args[:2] == ["orchestration", "worker-start"]:
    print("dispatchId=ctx_1")
    sys.exit(int(os.environ.get("START_EXIT", "0")))
'''
SCREEN = "some text\n  Build · Fast Model V4.1 Flash 1214 Some Provider"


class StartWorkerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.tree = self.root / "tree with space"
        self.tree.mkdir()
        for name in ("orca", "opencode"):
            (self.root / name).write_text(FAKE.format(python=sys.executable))
            (self.root / name).chmod(0o755)
        self.calls_file = self.root / "calls"

    def start(self, *args, worktree=None, brief="a b.md", **env):
        self.calls_file.write_text("")
        done = subprocess.run(
            [sys.executable, str(SCRIPT), "--orca", str(self.root / "orca"), "--pause", "0",
             "--worktree", worktree or f"path:{self.tree}", *args, "--", "--run", "r1", "--spec-file", brief],
            capture_output=True, text=True,
            env={**os.environ, "PATH": f"{self.root}:{os.environ['PATH']}", "CALLS": str(self.calls_file),
                 "SCREEN": SCREEN, **env})
        self.assertEqual(done.stderr, "")
        calls = [json.loads(line) for line in self.calls_file.read_text().splitlines()]
        return done.returncode, json.loads(done.stdout.splitlines()[0]), calls

    def test_a_fix_brief_carries_only_blockers_and_approved_items(self):
        brief = self.root / "brief.md"
        cases = {
            "blockers": ("# Fix round 1\n## Fix\n1. [Critical] a\n   - detail\n2. [High] b\n## Checks\n- lint\n", None),
            "approved": ("# Fix round 1\n## Fix\n- [High] a\n- [Low, user approved] b\n", None),
            "medium": ("# Fix round 1\n## Fix\n1. [High] a\n2. [Medium] small one\n", "[Medium] small one"),
            "unrated": ("## Fix these\n1. M4. name it\n", "M4. name it"),
            "no list": ("# Fix round 2\nFix exactly these:\n1. [High] a\n", "## Fix"),
            "empty list": ("# Fix round 2\n## Fix\nthe logo\n", "## Fix"),
            "review": ("# Review 2: task 4, fix round 1\n1. Is it fixed?\n", None),
            "task": ("# Fix the login page\n1. Sign in works.\n", None),
        }
        for name, (text, refused) in cases.items():
            with self.subTest(name):
                brief.write_text(text)
                code, out, calls = self.start("--agent", "claude", "--model", "m", brief=str(brief))
                self.assertEqual((code, len(calls)), (1, 0) if refused else (0, 1))
                if refused:
                    self.assertIn(refused, out["error"])

    def test_session_harness_gets_the_brief_after_the_screen_shows_the_model(self):
        code, out, calls = self.start("--agent", "opencode", "--model", "vendor/fast-model-v4.1-flash")
        self.assertEqual((code, out), (0, {"session": "ses_Abc1", "terminal": "term_ab-1", "started": True}))
        self.assertEqual([c[0] if c[0] == "opencode" else c[3] for c in calls],
                         ["opencode", "create", "read", "worker-start"])
        self.assertEqual(calls[0][1], str(self.tree))
        self.assertEqual(calls[0][2:5], ["run", "-m", "vendor/fast-model-v4.1-flash"])
        self.assertIn("opencode --standalone -s ses_Abc1", calls[1])
        self.assertEqual(calls[-1][4:], ["--worktree", f"path:{self.tree}", "--terminal", "term_ab-1",
                                         "--run", "r1", "--spec-file", "a b.md"])

    def test_wrong_or_missing_screen_sends_nothing_and_closes_the_terminal(self):
        for screen, reason in ((SCREEN.replace("V4.1", "V4.12"), "the screen shows"), ("Connect an integration", "did not appear")):
            with self.subTest(screen=screen):
                code, out, calls = self.start("--agent", "opencode", "--model", "vendor/fast-model-v4.1-flash", SCREEN=screen)
                self.assertEqual((code, out["started"]), (1, False))
                self.assertIn(reason, out["error"])
                self.assertEqual(calls[-1][2:], ["terminal", "close", "--terminal", "term_ab-1"])
                self.assertFalse([c for c in calls if "worker-start" in c])

    def test_refusals_happen_before_any_terminal(self):
        for args, worktree, reason in ((("--model", "vendor/bad"), None, "Model unavailable"),
                                       (("--model", "vendor/m"), "new-child", "existing worktree"),
                                       (("--model", "vendor/m", "--effort", "medium"), None, "no effort")):
            with self.subTest(reason=reason):
                code, out, calls = self.start("--agent", "opencode", *args, worktree=worktree)
                self.assertEqual((code, out["started"]), (1, False))
                self.assertIn(reason, out["error"])
                self.assertFalse([c for c in calls if c[0] == "orca"])

    def test_other_harnesses_go_straight_to_worker_start(self):
        for args, passed in ((("--agent", "claude", "--model", "m1", "--effort", "medium"),
                              ["--agent", "claude", "--model", "m1", "--effort", "medium"]),
                             (("--agent", "opencode"), ["--agent", "opencode"])):
            with self.subTest(args=args):
                code, out, calls = self.start(*args, worktree="new-child")
                self.assertEqual((code, out, len(calls)), (0, {"started": True}, 1))
                self.assertEqual(calls[0][4:], ["--worktree", "new-child", *passed, "--run", "r1", "--spec-file", "a b.md"])

    def test_a_failed_worker_start_keeps_the_terminal_for_inspection(self):
        code, out, calls = self.start("--agent", "opencode", "--model", "vendor/fast-model", START_EXIT="3")
        self.assertEqual((code, out["started"], out["terminal"]), (3, False, "term_ab-1"))
        self.assertFalse([c for c in calls if "close" in c])


if __name__ == "__main__":
    unittest.main()
