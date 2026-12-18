"""Deterministic checks that replace prompt rules: scope, merge gates, review verdict."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/rstack-standardize-agent-behavior-with-orca/scripts"


def run(script, *args, cwd=None):
    r = subprocess.run([sys.executable, str(SCRIPTS / script), *args], cwd=cwd, capture_output=True, text=True)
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


class GateResolveTest(Repo):
    def verdict(self, commit, verdict="PASS"):
        self.write("v.json", json.dumps({"commit": commit, "verdict": verdict, "findings": []}))

    def resolve(self, into, *extra):
        return run("gate_resolve.py", "--gate", "gate_1", "--verdict", "v.json", "--into", into, "--dry-run", *extra, cwd=self.dir)

    def test_pass_on_integrated_commit_would_resolve(self):
        head = self.commit("b.txt")
        self.verdict(head)
        code, out = self.resolve("HEAD")
        self.assertEqual(code, 0, out)
        self.assertIn("gate-resolve", out)

    def test_changes_needed_refuses(self):
        head = self.commit("b.txt")
        self.verdict(head, "CHANGES NEEDED")
        code, out = self.resolve("HEAD")
        self.assertEqual(code, 1, out)
        self.assertIn("verdict", out)

    def test_commit_not_in_ref_refuses(self):
        self.git("checkout", "-q", "-b", "other")
        head = self.commit("b.txt")
        self.git("checkout", "-q", "main")
        self.verdict(head)
        code, out = self.resolve("main")
        self.assertEqual(code, 1, out)
        self.assertIn("not in", out)

    def test_short_sha_in_verdict_is_accepted(self):
        head = self.commit("b.txt")
        self.verdict(head[:8])
        code, out = self.resolve("HEAD")
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
