"""`start_worker.py` sends a brief only to a worker on the chosen model."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/rstack-changes-model/scripts/start_worker.py"
TRIAGE = SCRIPT.parents[2] / "rstack-triage/scripts/triage.py"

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
    calls = open(os.environ["CALLS"]).read()
    if "worker-start" not in calls:
        print(os.environ["SCREEN"])
    elif calls.count('"--enter"') >= int(os.environ.get("ENTERS", "0")):
        print("esc interrupt")
    else:
        print(os.environ.get("IDLE", "[Pasted ~83 lines]"))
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

    def test_a_fix_brief_follows_the_triage_of_its_findings(self):
        run = {"command": "make check", "output": "wrong"}
        facts = {"title": "t", "location": "a.py:1", "trigger": "normal", "run": run}
        findings = self.root / "findings 1.json"
        findings.write_text(json.dumps([{**facts, "id": "H1", "harm": "blocked"}, {**facts, "id": "M1", "harm": "degraded"},
                                        {**facts, "id": "M2", "harm": "degraded", "approved": "yes"}]))
        brief, head = self.root / "brief.md", f"# Fix round 1\nFindings: {findings}\n"
        good = "## Fix\n1. [High] H1: t\n   - detail\n2. [Medium, user approved] M2: t\n## Checks\n- lint\n"
        asked = subprocess.run([sys.executable, str(TRIAGE), "--questions"], capture_output=True, text=True, check=True).stdout
        two, three = self.root / "findings 2.json", self.root / "findings 3.json"
        redone = self.root / "redo 2.json"
        redone.write_text(findings.read_text())
        (self.root / "redo 1.json").write_text(findings.read_text())
        for name in ("old 1.json", "old 2.json"):
            (self.root / name).write_text("[]")
        second = f"# Fix round 2\nFindings: {redone}\nPrevious: {self.root / 'redo 1.json'}\n"
        chose, why = "User chose: fix it, launch can wait\n", "Last round failed because: it merged two edits\nDifferent now: no merge\n"
        goal = "## Done when\n- Sign in works.\n"
        output = self.root / "real run.txt"
        output.write_text("exit 0\n")
        (self.root / "empty.txt").write_text("")
        unrun, ran = goal + asked, f"Real run: {output}\n"
        asked = ran + unrun
        sha, passed = "a" * 40, self.root / "passed 1.json"
        passed.write_text(json.dumps([{**facts, "id": "M1", "harm": "degraded"}]))
        proved, weak = self.root / "h1 proof.json", self.root / "weak.json"
        for path, result in ((proved, "PROVED"), (weak, "NOT PROVED")):
            path.write_text(json.dumps({"result": result, "head": sha, "command": ["make", "check"]}))
        again = f"# Review 2: task 4, fix round 1\nFindings: {two}\nPrevious: {findings}\nCommit: {sha}\n"
        third = again.replace("Review 2", "Review 3").replace(str(two), str(three)).replace(str(findings), str(redone))
        third = third.replace(str(three), str(self.root / "redo 3.json"))
        task = f"# Fix the login page\nStart: {sha}\nFiles: src/*, tests/*\nPriority: Launch\nNot high-risk: it changes one label\n{goal}"
        parts = {"Never": "no login without a password", "Access": "none", "Stores": "none", "Events": "none", "Open decisions": "none"}
        for name, left_out in (("sheet.md", ""), ("thin.md", "Events")):
            (self.root / name).write_text("".join(f"## {part}\n{'' if part == left_out else '- ' + line}\n" for part, line in parts.items()))
        sheet, thin = (f"Risk sheet: {self.root / name}\n" for name in ("sheet.md", "thin.md"))
        proofs = f"Proof H1: {proved}\nNo proof M2: docs only\n"
        cases = {
            "right": (head + good, None),
            "deferred one": (head + good.replace("## Checks", "3. [Medium] M1: small\n## Checks"), "M1"),
            "relabelled": (head + good.replace("## Checks", "3. [High] M1: small\n## Checks"), "M1"),
            "unknown": (head + good.replace("## Checks", "- [High] X9: extra\n## Checks"), "X9"),
            "missing blocker": (head + "## Fix\n1. [Medium, user approved] M2: t\n", "H1"),
            "no findings file": ("# Fix round 1\n" + good, "Findings:"),
            "lost findings file": ("# Fix round 1\nFindings: /no/such-1.json\n" + good, "/no/such-1.json"),
            "no list": (head + "Fix exactly these:\n1. [High] H1\n", "H1"),
            "second round": (second + chose + why + good, None),
            "second round, nobody asked the user": (second + why + good, "User chose:"),
            "second round alone": (f"# Fix round 2\nFindings: {redone}\n" + good, "Previous:"),
            "second round, same again": (second + chose + good, "Last round failed because:"),
            "second round, half an answer": (second + chose + "Last round failed because: x\nDifferent now:\n" + good, "Different now:"),
            "review": (f"# Review 1: task 4\nFindings: /new-1.json\n{asked}", None),
            "review, nothing to run": (f"# Review 1: task 4\nFindings: /new-1.json\nNo real run: docs only\n{unrun}", None),
            "review before a real run": (f"# Review 1: task 4\nFindings: /new-1.json\n{unrun}", "Real run:"),
            "review, no reason": (f"# Review 1: task 4\nFindings: /new-1.json\nNo real run:\n{unrun}", "Real run:"),
            "review, lost real run": (f"# Review 1: task 4\nFindings: /new-1.json\nReal run: /no/such.txt\n{unrun}", "/no/such.txt"),
            "review, empty real run": (f"# Review 1: task 4\nFindings: /new-1.json\nReal run: {self.root / 'empty.txt'}\n{unrun}", "empty.txt"),
            "review without questions": ("# Review 1: task 4\nFindings: /new-1.json\n" + ran + goal, "--questions"),
            "review without a goal": (f"# Review 1: task 4\nFindings: /new-1.json\n{asked.replace(goal, '')}", "Done when"),
            "review with an empty goal": (f"# Review 1: task 4\nFindings: /new-1.json\n{asked.replace('- Sign in works.', '')}", "Done when"),
            "third review": (third + chose + proofs + asked, None),
            "third review, nobody asked the user": (third + proofs + asked, "User chose:"),
            "review without file": (f"# Review 1: task 4\n{asked}", "Findings:"),
            "later review": (again + proofs + unrun, None),
            "later review, nothing was due": (again.replace(str(findings), str(passed)).replace(str(two), str(self.root / "passed 2.json")) + asked, None),
            "later review, no commit": (again.replace(f"Commit: {sha}\n", "") + proofs + asked, "Commit:"),
            "later review, a fix left out": (again + proofs.split("\n")[0] + "\n" + asked, "M2"),
            "later review, no reason": (again + proofs.replace("docs only", "") + asked, "M2"),
            "later review, lost proof": (again + proofs.replace(str(proved), "/no/such.proof") + asked, "/no/such.proof"),
            "later review, not proved": (again + proofs.replace(str(proved), str(weak)) + asked, "NOT PROVED"),
            "later review, proof of another commit": (again.replace(sha, "b" * 40) + proofs + asked, "a" * 40),
            "later review, one test for two fixes": (again + f"Proof H1: {proved}\nProof M2: {proved}\n" + asked, "own test"),
            "later review alone": (f"# Review 2: task 4\nFindings: /new-2.json\n{asked}", "Previous:"),
            "later review, lost file": (f"# Review 2\nFindings: /no/such-2.json\nPrevious: /no/such-1.json\n{asked}", "/no/such-1.json"),
            "review that starts over": (f"# Review 1\nFindings: {findings}\n{asked}", "round 2"),
            "review below a later round": (f"# Review 1\nFindings: {self.root / 'old 1.json'}\n{asked}", "round 3"),
            "fix below a later round": (f"# Fix round 1\nFindings: {self.root / 'old 1.json'}\n{good}", "old 2.json"),
            "round and file differ": (f"# Review 1\nFindings: /new-2.json\n{asked}", "-1.json"),
            "file without a round": (f"# Review 1\nFindings: /new.json\n{asked}", "-1.json"),
            "round skipped": (third.replace("redo 2.json", "redo 1.json") + chose + proofs + asked, "redo 2.json"),
            "title without a round": (f"# Review: task 4\nFindings: /new-1.json\n{asked}", "# Review <number>"),
            "task": (task, None),
            "risky task": (task.replace("Not high-risk: it changes one label\n", sheet), None),
            "task with a thin risk sheet": (task.replace("Not high-risk: it changes one label\n", thin), "Events"),
            "task that does not say its risk": (task.replace("Not high-risk: it changes one label\n", ""), "Risk sheet:"),
            "task without a reason": (task.replace("it changes one label", ""), "Risk sheet:"),
            "task with a lost risk sheet": (task.replace("Not high-risk: it changes one label\n", "Risk sheet: /no/such.md\n"), "/no/such.md"),
            "task without a goal": (task.replace(goal, ""), "Done when"),
            "task with seven goals": (task + "- More.\n" * 6, None),
            "task with eight goals": (task + "- More.\n" * 7, "7"),
            "task without a start": (task.replace(sha, "main"), "Start:"),
            "task without files": (task.replace("src/*, tests/*", ""), "Files:"),
            "task without a priority": (task.replace("Launch", "High"), "Priority:"),
            "later task": (task.replace("Launch", "Later") + chose, None),
            "later task, nobody asked the user": (task.replace("Launch", "Later"), "User chose:"),
            "read-only": ("# Read-only: find the callers\n", None),
        }
        for name, (text, refused) in cases.items():
            with self.subTest(name):
                brief.write_text(text)
                code, out, calls = self.start("--agent", "claude", "--model", "m", brief=str(brief))
                self.assertEqual((code, len(calls)), (1, 0) if refused else (0, 1), out)
                if refused:
                    self.assertIn(refused, out["error"])

    def test_session_harness_gets_the_brief_after_the_screen_shows_the_model(self):
        code, out, calls = self.start("--agent", "opencode", "--model", "vendor/fast-model-v4.1-flash")
        self.assertEqual((code, out), (0, {"session": "ses_Abc1", "terminal": "term_ab-1", "started": True, "submitted": True}))
        self.assertEqual([c[0] if c[0] == "opencode" else c[3] for c in calls],
                         ["opencode", "create", "read", "worker-start", "read"])
        self.assertEqual(calls[0][1], str(self.tree))
        self.assertEqual(calls[0][2:5], ["run", "-m", "vendor/fast-model-v4.1-flash"])
        self.assertIn("opencode --standalone -s ses_Abc1", calls[1])
        self.assertEqual(calls[-2][4:], ["--worktree", f"path:{self.tree}", "--terminal", "term_ab-1",
                                         "--run", "r1", "--spec-file", "a b.md"])

    def test_a_brief_left_in_the_input_box_is_submitted(self):
        model = ("--agent", "opencode", "--model", "vendor/fast-model-v4.1-flash")
        code, out, calls = self.start(*model, ENTERS="1")
        self.assertEqual((code, out["submitted"]), (0, True))
        self.assertEqual([c[2:] for c in calls if "--enter" in c], [["terminal", "send", "--terminal", "term_ab-1", "--enter"]])
        for screen, enters in (("[Pasted ~83 lines]", 10), ("Allow this command?", 0)):
            with self.subTest(screen=screen):
                code, out, calls = self.start(*model, ENTERS="99", IDLE=screen)
                self.assertEqual((code, out["started"], out["submitted"]), (1, True, False))
                self.assertIn("do not start another worker", out["error"])
                self.assertEqual(sum("--enter" in c for c in calls), enters)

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
