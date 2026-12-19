"""Exercise the cleanup preflight using real Git and an Orca receipt fixture."""
import json

from test_gates import Repo, run


class CleanupCheckTest(Repo):
    def setUp(self):
        super().setUp()
        self.tree = self.dir.parent / (self.dir.name + "-worker")
        self.git("worktree", "add", "-qb", "worker", str(self.tree))
        self.write("orca", """#!/usr/bin/env python3
import json
from pathlib import Path
import sys

data = json.loads(Path(__file__).with_name("receipts.json").read_text())
key = "worktree" if sys.argv[1] == "worktree" else "next" if "--cursor" in sys.argv else "workers"
print(json.dumps({"ok": True, "result": data[key]}))
""")
        self.orca = self.dir / "orca"
        self.orca.chmod(0o755)
        self.workspace = f"repo::{self.tree}"
        self.worker = {"dispatchId": "ctx_one", "workspace": self.workspace, "state": "succeeded"}
        self.receipt()

    def tearDown(self):
        self.git("worktree", "remove", "--force", str(self.tree))
        super().tearDown()

    def receipt(self, workers=None, **fields):
        self.write("receipts.json", json.dumps({
            "worktree": {"worktree": {"id": self.workspace, "path": str(self.tree),
                                      "hostId": "local", "isMainWorktree": False}},
            "workers": {"scope": {"run": "run_one"}, "workers": workers or [self.worker], **fields},
            "next": {"scope": {"run": "run_one"}, "workers": [
                {"dispatchId": "ctx_followup", "workspace": self.workspace, "state": "ready"}]},
        }))

    def cleanup_check(self, *extra, into="refs/heads/main", commit=None):
        return run("cleanup_check.py", "--worktree", str(self.tree), "--commit", commit or self.base,
                   "--into", into, "--run", "run_one", "--dispatch", "ctx_one",
                   "--orca", str(self.orca), *extra, cwd=self.dir)

    def test_clean_published_worktree_is_eligible_without_deletion(self):
        code, out = self.cleanup_check()
        self.assertEqual(code, 0, out)
        self.assertIn("eligible", out)
        self.assertTrue(self.tree.is_dir())

    def test_git_checks_block_dirty_wrong_commit_or_unintegrated_work(self):
        (self.tree / "untracked").touch()
        code, out = self.cleanup_check()
        self.assertEqual(code, 1, out)
        self.assertIn("uncommitted", out)
        (self.tree / "untracked").unlink()
        (self.tree / "a.txt").write_text("worker change")
        self.git("-C", str(self.tree), "commit", "-qam", "worker change")
        head = self.git("-C", str(self.tree), "rev-parse", "HEAD").strip()
        for commit, into, reason in ((self.base, "refs/heads/main", "HEAD"),
                                     (head, "refs/heads/main", "not reachable"),
                                     (head, "refs/heads/worker", "own branch")):
            with self.subTest(reason=reason):
                code, out = self.cleanup_check(commit=commit, into=into)
                self.assertEqual(code, 1, out)
                self.assertIn(reason, out)

    def test_open_follow_up_blocks_cleanup_even_on_later_page(self):
        self.receipt(nextCursor="page-two")
        code, out = self.cleanup_check()
        self.assertEqual(code, 1, out)
        self.assertIn("ctx_followup", out)

    def test_stopped_attempt_requires_confirmed_exit(self):
        stopped = {"dispatchId": "ctx_stopped", "workspace": self.workspace, "state": "stopped"}
        for liveness, expected in (("exited", 0), ("unverifiable", 1)):
            with self.subTest(liveness=liveness):
                self.receipt([self.worker, dict(stopped, liveness=liveness)])
                code, out = self.cleanup_check()
                self.assertEqual(code, expected, out)

    def test_neither_other_workspace_nor_inside_report_counts(self):
        self.worker["workspace"] = "repo::/different"
        self.receipt()
        code, out = self.cleanup_check()
        self.assertEqual(code, 1, out)
        self.assertIn("belongs", out)
        self.worker["workspace"] = self.workspace
        self.receipt()
        code, out = self.cleanup_check("--report", str(self.tree / "a.txt"))
        self.assertEqual(code, 1, out)
        self.assertIn("outside", out)

    def test_live_remote_branch_can_preserve_worker_commit(self):
        self.git("init", "--bare", "-q", "published.git")
        self.git("remote", "add", "published", str(self.dir / "published.git"))
        self.git("push", "-q", "published", "worker:refs/heads/worker")
        code, out = self.cleanup_check("--remote", "published", into="refs/heads/worker")
        self.assertEqual(code, 0, out)
