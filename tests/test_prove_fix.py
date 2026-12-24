"""`prove_fix.py` shows that a test fails without the fix and passes with it."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/rstack-proof/scripts/prove_fix.py"
TEST = "from calc import add\nassert add(2, 2) == 4, 'add is wrong'\n"
WEAK = "from calc import add\nassert add(0, 0) == 0\n"


class ProveFixTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.git("init", "-q", "-b", "main")
        self.base = self.commit({"calc.py": "def add(a, b):\n    return a - b\n", "test_old.py": "pass\n"})

    def git(self, *args):
        who = {f"GIT_{role}_{key}": "t@t" for role in ("AUTHOR", "COMMITTER") for key in ("NAME", "EMAIL")}
        return subprocess.run(["git", *args], cwd=self.dir, env={**os.environ, **who}, capture_output=True, text=True, check=True).stdout.strip()

    def commit(self, files):
        for name, text in files.items():
            (self.dir / name).write_text(text)
        self.git("add", ".")
        self.git("commit", "-qm", "c")
        return self.git("rev-parse", "HEAD")

    def fix(self, test=TEST, code="def add(a, b):\n    return a + b\n"):
        return self.commit({"calc.py": code, "test_calc.py": test})

    def prove(self, *command, tests="test_*.py", extra=()):
        command = command or (sys.executable, "test_calc.py")
        done = subprocess.run([sys.executable, str(SCRIPT), "--base", self.base, "--tests", tests, *extra, "--", *command],
                              cwd=self.dir, capture_output=True, text=True)
        return done.returncode, done.stdout + done.stderr

    def test_a_test_that_needs_the_fix_is_proof(self):
        self.fix()
        code, out = self.prove()
        self.assertEqual((code, out.splitlines()[0]), (0, "PROVED"))
        self.assertIn("add is wrong", out)

    def test_a_test_that_passes_without_the_fix_is_not(self):
        self.fix(test=WEAK)
        code, out = self.prove()
        self.assertEqual((code, out.splitlines()[0]), (1, "NOT PROVED"))

    def test_a_failure_on_head_is_told_apart_from_an_old_one(self):
        self.fix(code="def add(a, b):\n    return 5\n")
        code, out = self.prove()
        self.assertEqual((code, out.splitlines()[0]), (1, "BROKEN"))
        self.assertIn("no such file", out.lower())
        code, out = self.prove(sys.executable, "-c", "import calc; assert calc.add(3, 1) == 2")
        self.assertIn("CAUSED HERE", out)
        code, out = self.prove(sys.executable, "-c", "import calc; assert calc.add(3, 1) == 4, 'x'")
        self.assertIn("ALSO RED ON THE BASE", out)

    def test_a_broken_setup_is_no_result(self):
        self.fix()
        for command, extra, reason in ((("no-such-command",), (), "127"),
                                       ((sys.executable, "-c", "import time; time.sleep(9)"), ("--timeout", "0.5"), "0.5"),
                                       ((), ("--setup", "exit 3"), "setup")):
            with self.subTest(reason=reason):
                code, out = self.prove(*command, extra=extra)
                self.assertEqual((code, out.splitlines()[0]), (2, "NO RESULT"))
                self.assertIn(reason, out)
        code, out = self.prove(tests="*.spec.ts")
        self.assertEqual((code, out.splitlines()[0]), (2, "NO RESULT"))
        self.assertIn("*.spec.ts", out)

    def test_the_receipt_names_the_result_and_the_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            receipt = Path(tmp, "h1.json")
            for test, extra, result in ((TEST, (), "PROVED"), (WEAK, (), "NOT PROVED"), (WEAK, ("--setup", "exit 3"), "NO RESULT")):
                with self.subTest(result):
                    self.git("reset", "-q", "--hard", self.base)
                    head = self.fix(test=test)
                    self.prove(extra=("--receipt", str(receipt), *extra))
                    self.assertEqual(json.loads(receipt.read_text()), {
                        "result": result, "base": self.base, "head": head, "tests": ["test_calc.py"],
                        "command": [sys.executable, "test_calc.py"]})
            self.prove(extra=("--receipt", str(receipt)), tests="*.spec.ts")
            self.assertEqual(json.loads(receipt.read_text())["result"], "NO RESULT")

    def test_the_checkout_is_untouched(self):
        self.fix()
        (self.dir / "calc.py").write_text("my unsaved work")
        self.prove()
        self.assertEqual((self.dir / "calc.py").read_text(), "my unsaved work")
        self.assertEqual(self.git("worktree", "list").count("\n"), 0)


if __name__ == "__main__":
    unittest.main()
