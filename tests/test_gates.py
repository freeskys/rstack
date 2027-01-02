"""Deterministic checks that replace prompt rules: scope, merge gates, review verdict."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "skills"
HOME = {"merge_gates.py": "rstack-proof"}


def run(script, *args, cwd=None):
    r = subprocess.run([sys.executable, str(SKILLS / HOME.get(script, "rstack-standardize-agent-behavior-with-orca") / "scripts" / script), *args], cwd=cwd, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


class Repo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.git("init", "-q", "-b", "main")
        self.write("a.txt", "a")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.base = self.git("rev-parse", "HEAD").strip()

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        return subprocess.run(["git", *args], cwd=self.dir, env=env, capture_output=True, text=True, check=True).stdout

    def write(self, name, text):
        p = self.dir / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit(self, name, text="x"):
        self.write(name, text)
        self.git("add", ".")
        self.git("commit", "-qm", name)
        return self.git("rev-parse", "HEAD").strip()


class ScopeCheckTest(Repo):
    def test_forbidden_path_fails_and_is_named(self):
        head = self.commit(".github/workflows/ci.yml")
        code, out = run("scope_check.py", "--base", self.base, "--head", head, "--forbid", ".github/workflows/*", cwd=self.dir)
        self.assertEqual(code, 1, out)
        self.assertIn(".github/workflows/ci.yml", out)

    def test_allowed_paths_pass(self):
        head = self.commit("src/x.go")
        code, out = run("scope_check.py", "--base", self.base, "--head", head, "--forbid", ".github/workflows/*", cwd=self.dir)
        self.assertEqual(code, 0, out)

    def test_a_path_outside_the_allowed_ones_fails_and_is_named(self):
        self.commit("src/x.go")
        head = self.commit("docs/x.md")
        args = ("--base", self.base, "--head", head, "--allow", "src/*")
        code, out = run("scope_check.py", *args, cwd=self.dir)
        self.assertEqual(code, 1, out)
        self.assertIn("NOT ALLOWED docs/x.md", out)
        self.assertNotIn("src/x.go", out)
        self.assertEqual(run("scope_check.py", *args, "--allow", "docs/*", cwd=self.dir)[0], 0)
        self.assertEqual(run("scope_check.py", *args[:4], cwd=self.dir)[0], 2)


class MergeGatesTest(Repo):
    def test_runs_every_gate_and_fails_on_any_failure(self):
        self.write("gates.txt", "ok: true\nbad: false\n# comment\nlast: echo hi\n")
        code, out = run("merge_gates.py", "gates.txt", cwd=self.dir)
        self.assertEqual(code, 1, out)
        self.assertIn("PASS ok", out)
        self.assertIn("FAIL bad", out)
        self.assertIn("PASS last", out)

    def test_all_pass(self):
        self.write("gates.txt", "ok: true\n")
        code, out = run("merge_gates.py", "gates.txt", cwd=self.dir)
        self.assertEqual(code, 0, out)


    def gates(self, *args, text="ok: true\nslow: sleep 0.4\nslower: sleep 0.4\n"):
        self.write("gates.txt", text)
        return run("merge_gates.py", "gates.txt", *args, cwd=self.dir)

    def test_a_receipt_holds_only_for_the_same_code_and_commands(self):
        self.assertEqual(self.gates("--receipt", "r.json")[0], 0)
        self.assertEqual(self.gates("--check", "r.json"), (0, "CURRENT ok\nCURRENT slow\nCURRENT slower\n"))
        self.assertIn("MISSING new", self.gates("--check", "r.json", text="new: true\n")[1])
        code, out = self.gates("--check", "r.json", text="ok: true || true\n")
        self.assertEqual(code, 1)
        self.assertIn("OTHER COMMAND ok", out)
        self.write("a.txt", "edited")
        self.assertEqual(self.gates("--check", "r.json")[0], 2)
        self.git("commit", "-qam", "edit")
        code, out = self.gates("--check", "r.json")
        self.assertEqual(code, 1)
        self.assertIn("OUT OF DATE ok", out)

    def test_a_receipt_can_be_checked_for_a_named_commit(self):
        head = self.git("rev-parse", "HEAD").strip()
        self.gates("--receipt", "r.json", text="ok: true\n")
        self.commit("b.txt")
        self.write("a.txt", "edited")
        self.assertEqual(self.gates("--check", "r.json", "--commit", head, text="ok: true\n"), (0, "CURRENT ok\n"))
        self.assertIn("OUT OF DATE ok", self.gates("--check", "r.json", "--commit", "HEAD", text="ok: true\n")[1])
        self.assertEqual(self.gates("--check", "r.json", "--commit", head, text="# none\n")[0], 1)

    def test_a_failed_gate_never_becomes_current(self):
        self.assertEqual(self.gates("--receipt", "r.json", text="bad: false\n")[0], 1)
        code, out = self.gates("--check", "r.json", text="bad: false\n")
        self.assertEqual(code, 1)
        self.assertIn("FAILED bad", out)

    def test_no_receipt_for_uncommitted_code_or_a_gate_that_edits(self):
        self.write("a.txt", "edited")
        code, out = self.gates("--receipt", "r.json")
        self.assertEqual(code, 2)
        self.assertIn("a.txt", out)
        self.git("commit", "-qam", "edit")
        code, out = self.gates("--receipt", "r.json", text="fmt: echo more >> a.txt\n")
        self.assertEqual(code, 2)
        self.assertFalse((self.dir / "r.json").exists())

    def test_a_receipt_holds_no_output(self):
        self.gates("--receipt", "r.json", text="leak: echo hunter2-$((40+2))\n")
        self.assertNotIn("hunter2-42", (self.dir / "r.json").read_text())

    def test_jobs_run_at_the_same_time_and_print_in_order(self):
        text = "a: until [ -e b.up ]; do sleep 0.05; done\nb: touch b.up\n"
        code, out = self.gates("--jobs", "2", text=text)
        self.assertEqual(code, 0, out)
        self.assertLess(out.index("PASS a"), out.index("PASS b"))


class GateResolveTest(Repo):
    def findings(self, *harms, name="f.json", **more):
        run = {"command": "make check", "output": "wrong"}
        self.write(name, json.dumps([{"id": f"F{n}", "title": "t", "location": "a:1", "harm": harm, "trigger": "normal", "run": run, **more}
                                     for n, harm in enumerate(harms)]))

    def resolve(self, commit, into, *extra, files="*.txt", tree=None):
        self.write("brief.md", f"# Task\nStart: {self.base}\nFiles: src/*, {files}\n")
        self.write("gates.txt", "ok: true\n")
        found = subprocess.run(["git", "rev-parse", f"{commit}^{{tree}}"], cwd=self.dir, capture_output=True, text=True).stdout.strip()
        self.write("r.json", json.dumps({"ok": {"command": "true", "exit": 0, "seconds": 0, "tree": tree or found}}))
        return run("gate_resolve.py", "--gate", "gate_1", "--findings", "f.json", "--commit", commit, "--into", into, "--dry-run",
                   "--brief", "brief.md", "--gates", "gates.txt", "--receipt", "r.json", *extra, cwd=self.dir)

    def test_scope_and_checks_are_part_of_the_gate(self):
        head = self.commit("b.txt")
        self.findings()
        code, out = self.resolve(head, "HEAD", files="docs/*")
        self.assertEqual(code, 1, out)
        self.assertIn("NOT ALLOWED b.txt", out)
        code, out = self.resolve(head, "HEAD", tree="0" * 40)
        self.assertEqual(code, 1, out)
        self.assertIn("OUT OF DATE ok", out)
        self.write("empty.md", "# Task\n")
        code, out = self.resolve(head, "HEAD", "--brief", "empty.md")
        self.assertEqual(code, 1, out)
        self.assertIn("Start:", out)

    def test_an_integrated_commit_without_blockers_would_resolve(self):
        head = self.commit("b.txt")
        for harms in ((), ("degraded", "none")):
            self.findings(*harms)
            for sha in (head, head[:8]):
                code, out = self.resolve(sha, "HEAD")
                self.assertEqual(code, 0, out)
                self.assertIn("gate-resolve", out)

    def test_verify_only_checks_the_same_gate_without_orca(self):
        head = self.commit("b.txt")
        self.findings()
        code, out = self.resolve(head, "HEAD", "--verify-only", "--orca", "/no/orca")
        self.assertEqual(code, 0, out)
        self.assertIn("PASS", out)
        self.assertNotIn("gate-resolve", out)
        self.findings("blocked")
        code, out = self.resolve(head, "HEAD", "--verify-only")
        self.assertEqual(code, 1, out)
        self.assertIn("CHANGES NEEDED", out)

    def test_the_triage_decides_not_a_typed_verdict(self):
        head = self.commit("b.txt")
        self.findings("blocked", verdict="PASS")
        code, out = self.resolve(head, "HEAD")
        self.assertEqual(code, 1, out)
        self.assertIn("CHANGES NEEDED", out)
        self.findings("security", run=None)
        self.assertIn("DECISION NEEDED", self.resolve(head, "HEAD")[1])

    def test_a_dropped_finding_or_unreadable_file_refuses(self):
        head = self.commit("b.txt")
        self.findings("blocked", name="old.json")
        self.findings()
        code, out = self.resolve(head, "HEAD", "--previous", "old.json")
        self.assertEqual(code, 1, out)
        self.assertIn("F0", out)
        self.write("f.json", "PASS")
        self.assertEqual(self.resolve(head, "HEAD")[0], 1)

    def test_commit_not_in_ref_refuses(self):
        self.git("checkout", "-q", "-b", "other")
        head = self.commit("b.txt")
        self.git("checkout", "-q", "main")
        self.findings()
        code, out = self.resolve(head, "main")
        self.assertEqual(code, 1, out)
        self.assertIn("not in", out)
        self.assertEqual(self.resolve("nope", "main")[0], 1)


if __name__ == "__main__":
    unittest.main()
