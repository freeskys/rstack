"""One task through the real scripts, from its brief to the accepted gate and the feature record."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "skills"
sys.path.insert(0, str(SKILLS / "rstack-changes-model/scripts"))
from start_worker import HOW  # noqa: E402
ORCA = "rstack-standardize-agent-behavior-with-orca/scripts/"
GOAL = "## Done when\n- The function f returns two.\n## Checks\n- C1: call f twice\n"
RUN = {"command": "python3 tests/t.py", "output": "3"}


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.repo, self.notes, self.orca = root / "repo", root / "notes", root / "orca"
        self.repo.mkdir()
        self.notes.mkdir()
        self.orca.write_text("#!/bin/sh\necho started\n")
        self.orca.chmod(0o755)
        self.git("init", "-q", "-b", "main")
        self.base = self.commit("src/a.py", "def f(): return 1\n")

    def git(self, *args):
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        return subprocess.run(["git", *args], cwd=self.repo, env=env, capture_output=True, text=True, check=True).stdout.strip()

    def commit(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        self.git("add", ".")
        self.git("commit", "-qm", name)
        return self.git("rev-parse", "HEAD")

    def note(self, name, text):
        (self.notes / name).write_text(text if isinstance(text, str) else json.dumps(text))
        return str(self.notes / name)

    def script(self, name, *args, passes=True):
        done = subprocess.run([sys.executable, str(SKILLS / name), *map(str, args)], cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(done.returncode == 0, passes, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def start(self, brief, **more):
        return self.script("rstack-changes-model/scripts/start_worker.py", "--orca", self.orca, "--agent", "claude", "--worktree",
                           "new-child", "--", "--spec-file", brief, **more)

    def test_one_task_from_brief_to_record(self):
        triage = "rstack-triage/scripts/triage.py"
        questions = self.script(triage, "--questions")
        first, second = self.notes / "f-1.json", self.notes / "f-2.json"
        self.start(self.note("sheet.md", "# Read-only: compare the risk sheet with the code\n"))
        task = self.note("task.md", f"# Task: f\nStart: {self.base}\nFiles: src/*, tests/*\nPriority: Launch\nNot high-risk: one constant\n{GOAL}")
        self.start(task)
        built = self.commit("src/a.py", "def f(): return 3\n")

        evidence, shown = self.note("checks.txt", f"C1: {sys.executable} -B -c 'import sys; sys.path.insert(0, \"src\"); from a import f; f(); f()'\n"), self.notes / "c.json"
        self.script("rstack-proof/scripts/merge_gates.py", evidence, "--receipt", shown)
        self.start(self.note("r1.md", f"# Review 1\nFindings: {first}\nTask: {task}\nCommit: {built}\nEvidence: {evidence}\nReceipt: {shown}\n"
                                      f"Real run: {self.note('run.txt', 'f() -> 3')}\n{GOAL}{HOW}\n{questions}"))
        wrong = {"id": "F1", "title": "wrong value", "location": "src/a.py:1", "harm": "requirement", "trigger": "normal",
                 "quote": "function f returns two", "source": task, "run": RUN}
        self.note("f-1.json", [wrong])
        self.assertIn("CHANGES NEEDED", self.script(triage, first))

        fix = f"# Fix round 1\nFindings: {first}\nRule F1: f returns two for every caller; f has one body\n## Fix\n1. [High] F1: wrong value\n"
        check = ("rstack-changes-model/scripts/start_worker.py", "--check")
        self.script(*check, self.note("fix.md", fix))
        self.assertIn("X9", self.script(*check, self.note("creep.md", fix + "2. [Low] X9: nicer name\n"), passes=False))
        self.script(*check, self.notes / "lost.md", passes=False)
        (self.repo / "src/a.py").write_text("def f(): return 2\n")
        fixed = self.commit("tests/t.py", "import sys\nsys.path.insert(0, 'src')\nfrom a import f\nassert f() == 2\n")

        proof, gates, receipt = self.notes / "p1.json", self.note("gates.txt", f"test: {sys.executable} -B tests/t.py\n"), self.notes / "g.json"
        self.script("rstack-proof/scripts/prove_fix.py", "--base", built, "--tests", "tests/*", "--receipt", proof, "--",
                    sys.executable, "-B", "tests/t.py")
        self.start(self.note("r2.md", f"# Review 2\nFindings: {second}\nPrevious: {first}\nTask: {task}\nCommit: {fixed}\nProof F1: {proof}\n"
                                      f"{GOAL}{HOW}\n{questions}"))
        late = {"id": "N1", "title": "late", "location": "src/a.py:1", "harm": "blocked", "trigger": "normal", "run": RUN}
        self.note("f-2.json", [{**wrong, "fixed": {**RUN, "receipt": str(proof)}}, late])
        self.script("rstack-proof/scripts/merge_gates.py", gates, "--receipt", receipt)
        gate = (ORCA + "gate_resolve.py", "--gate", "g", "--findings", second, "--previous", first, "--commit", fixed, "--into", "main",
                "--brief", task, "--gates", gates, "--receipt", receipt, "--orca", self.orca)
        self.assertIn("DECISION NEEDED", self.script(*gate, passes=False))
        self.note("f-2.json", [{**wrong, "fixed": {**RUN, "receipt": str(proof)}}, {**late, "accepted": "ship it"}])
        self.script(*gate)

        record = "docs/features/f.md"
        self.script("rstack-record/scripts/feature_record.py", record, "--findings", f"f={second}")
        self.assertIn("N1", (self.repo / record).read_text())
        self.git("add", ".")
        self.git("commit", "-qm", "record")
        self.assertEqual(self.git("diff", "--name-only", fixed, "HEAD"), record)
        self.script(*gate)


if __name__ == "__main__":
    unittest.main()
