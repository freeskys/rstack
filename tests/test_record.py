"""`feature_record.py` keeps a feature's record complete and its known bugs equal to the review's deferred findings."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/rstack-record/scripts/feature_record.py"
RUN = {"command": "make check", "output": "wrong"}


def finding(name, harm="degraded", **more):
    return {"id": name, "title": f"title of {name}", "location": "a.py:1", "harm": harm, "trigger": "normal", "run": RUN, **more}


class FeatureRecordTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.record = self.dir / "docs/features/sign-in.md"

    def findings(self, name, *items):
        path = self.dir / f"{name}.json"
        path.write_text(json.dumps(items))
        return f"{name}={path}"

    def call(self, *args):
        done = subprocess.run([sys.executable, str(SCRIPT), str(self.record), *args], cwd=self.dir, capture_output=True, text=True)
        return done.returncode, done.stdout + done.stderr

    def fill(self):
        text = self.record.read_text()
        for name, body in (("What it does", "Staff sign in."), ("Decisions", "- 2026-01-02, user: no guests. Why: cost."),
                           ("Your checklist", "- [ ] Add the DNS record. Done when: the page opens."), ("Not checked", "None.")):
            text = text.replace(f"## {name}\n", f"## {name}\n\n{body}\n", 1)
        self.record.write_text(text)

    def test_a_new_record_lists_the_deferred_findings_and_is_not_complete(self):
        web = self.findings("web", finding("F1"), finding("F2", "none"), finding("F3", fixed=RUN))
        api = self.findings("api", finding("F1", title="slow list"))
        self.assertEqual(self.call("--findings", web, "--findings", api)[0], 0)
        bugs = self.record.read_text().split("## Known bugs")[1].split("## ")[0]
        self.assertEqual([line for line in bugs.splitlines() if line.startswith("- ")], [
            "- [Medium] web F1: title of F1 (a.py:1)", "- [Medium] api F1: slow list (a.py:1)", "- [Low] web F2: title of F2 (a.py:1)"])
        code, out = self.call("--findings", web, "--findings", api, "--check")
        self.assertEqual(code, 1)
        for name in ("What it does", "Decisions", "Your checklist", "Not checked"):
            self.assertIn(f"{name}: empty", out)
        self.fill()
        self.assertEqual(self.call("--findings", web, "--findings", api, "--check"), (0, "COMPLETE\n"))

    def test_a_problem_from_before_the_change_is_a_known_bug_marked_as_such(self):
        web = self.findings("web", finding("F1", "security", before=RUN))
        self.assertEqual(self.call("--findings", web)[0], 0)
        self.assertRegex(self.record.read_text(), r"- \[Critical\] web F1: .*, there before this change\n")

    def test_what_the_user_shipped_with_is_a_known_bug_and_a_decision(self):
        web = self.findings("web", finding("F1", "blocked", accepted="ship it"))
        self.assertEqual(self.call("--findings", web)[0], 0)
        text = self.record.read_text()
        self.assertRegex(text, r"\n- \[High\] web F1: .*, accepted by the user\n")
        self.assertIn("web F1: title of F1. The user said: ship it.", text.split("## Decisions")[1].split("## ")[0])

    def test_entries_are_added_while_the_work_goes_on(self):
        self.assertEqual(self.call("--add", "Decisions", "user: no guests. Why: cost.")[0], 0)
        self.assertEqual(self.call("--add", "Known bugs", "[High] old zip flaw (export.py), there before this change",
                                   "--add", "Your checklist", "Add the DNS record. Done when: the page opens.")[0], 0)
        self.call("--add", "Known bugs", "[High] old zip flaw (export.py), there before this change")
        text = self.record.read_text()
        self.assertRegex(text, r"## Decisions\n\n- \d{4}-\d\d-\d\d, user: no guests\. Why: cost\.\n\n## Known bugs")
        self.assertEqual(text.count("- [High] old zip flaw (export.py), there before this change\n"), 1)
        self.assertIn("- [ ] Add the DNS record. Done when: the page opens.\n\n## Not checked", text)
        self.assertIn("> In progress", text)
        self.assertIn("in progress", self.call("--check")[1])
        web = self.findings("web", finding("F1"))
        self.assertEqual(self.call("--findings", web)[0], 0)
        closed = self.record.read_text()
        self.assertNotIn("> In progress", closed)
        self.assertLess(closed.index("web F1"), closed.index("old zip flaw"))
        self.assertIn("no guests", closed)

    def test_an_added_entry_replaces_none_and_keeps_what_people_wrote(self):
        self.call("--findings", self.findings("web"))
        self.fill()
        self.call("--add", "Not checked", "A real browser.", "--add", "Not checked", "A real")
        text = self.record.read_text()
        self.assertTrue(text.endswith("## Not checked\n\n- A real browser.\n- A real\n"), text)
        self.assertIn("Staff sign in.", text)

    def test_an_added_entry_in_the_wrong_form_changes_nothing(self):
        for section, entry, word in (("Decisions", "user: no guests", "Why:"), ("Decisions", "no guests. Why: cost.", "who decided"),
                                     ("Known bugs", "the logo is blurred", "severity"), ("Your checklist", "Add DNS", "Done when:"),
                                     ("Bugs", "x", "Known bugs"), ("Not checked", " ", "empty")):
            with self.subTest(section=section, entry=entry):
                code, out = self.call("--add", section, entry)
                self.assertEqual((code, self.record.exists()), (2, False))
                self.assertIn(word, out)
        self.assertEqual(self.call("--add", "Not checked", "x", "--findings", self.findings("web"))[0], 2)

    def test_an_update_changes_only_the_generated_bugs(self):
        self.call("--findings", self.findings("web", finding("F1"), finding("F2")))
        self.fill()
        by_hand = self.record.read_text().replace("## Your checklist", "- Reported by a user: the logo is blurred.\n\n## Your checklist")
        self.record.write_text(by_hand)
        later = self.findings("web", finding("F1", fixed=RUN), finding("F2"))
        code, out = self.call("--findings", later, "--check")
        self.assertEqual((code, "known-bugs: out of date" in out), (1, True))
        self.assertEqual(self.call("--findings", later)[0], 0)
        self.assertEqual(self.record.read_text(), by_hand.replace("- [Medium] web F1: title of F1 (a.py:1)\n", ""))
        self.assertEqual(self.call("--findings", later, "--check")[0], 0)
        self.assertEqual(self.call("--check")[0], 0)

    def test_an_unfinished_goal_gets_no_record(self):
        for item, name in ((finding("H1", "blocked"), "H1"), (finding("S1", "security", run=None), "S1"), (finding("M1", approved="yes"), "M1")):
            with self.subTest(name):
                code, out = self.call("--findings", self.findings("web", item))
                self.assertEqual((code, self.record.exists()), (2, False))
                self.assertIn(name, out)

    def test_entries_the_reader_cannot_use_are_refused(self):
        web = self.findings("web")
        self.call("--findings", web)
        self.fill()
        good = self.record.read_text()
        self.assertIn("None known.", good)
        for old, new, reason in ((" Why: cost.", "", "Why:"), ("Why: cost.", "Why:", "Why:"), (" Done when: the page opens.", "", "Done when:"),
                                 ("- [ ] Add", "- Add", "- [ ]"), ("## Not checked", "## Rest", "Not checked"),
                                 ("Add the DNS", "- [x] Add the\n- [ ] TODO the DNS", "TODO")):
            with self.subTest(reason):
                self.record.write_text(good.replace(old, new, 1))
                code, out = self.call("--findings", web, "--check")
                self.assertEqual((code, reason in out), (1, True), out)
        for empty in ("None.",):
            self.record.write_text(good.replace("- [ ] Add the DNS record. Done when: the page opens.", empty))
            self.assertEqual(self.call("--findings", web, "--check")[0], 0)

    def test_an_outdated_findings_file_is_refused(self):
        self.findings("web-10", finding("F1"))
        old = self.findings("web-9", finding("F1", "blocked", fixed=RUN))
        code, out = self.call("--findings", old)
        self.assertEqual((code, "web-10.json" in out), (2, True), out)
        self.assertEqual(self.call("--findings", f"web={self.dir / 'web-10.json'}")[0], 0)

    def test_an_open_plan_means_an_unfinished_goal(self):
        plan, web = self.dir / "plan.md", self.findings("web")
        for text, code in (("> **Status: IN PROGRESS.** half\n", 2), ("# Plan\n", 2), ("> **Status: IMPLEMENTED.** abc\n", 0)):
            with self.subTest(text):
                plan.write_text(text)
                self.assertEqual(self.call("--findings", web, "--plan", str(plan))[0], code)

    def test_what_the_user_approved_must_be_among_the_decisions(self):
        web = self.findings("web", finding("F1", fixed=RUN, approved="Accept it, with a warning"))
        self.call("--findings", web)
        self.assertIn("web F1: title of F1. The user said: Accept it, with a warning. Why:", self.record.read_text())
        self.record.write_text(self.record.read_text().replace("- web F1", "- web F9"))
        self.assertIn("web F1", self.call("--findings", web, "--check")[1])

    def test_other_checklists_are_linked_with_their_state(self):
        steps, web = self.dir / "docs/server steps.md", self.findings("web")
        steps.parent.mkdir()
        steps.write_text("- [ ] Restart\n- [x] Backup\n")
        args = ("--findings", web, "--checklist", str(steps))
        self.call(*args)
        self.fill()
        self.assertIn("- [ ] Work through [server steps.md](<../server steps.md>). Done when: it has no open step.", self.record.read_text())
        self.assertEqual(self.call(*args, "--check")[0], 0)
        steps.write_text("- [x] Restart\n- [x] Backup\n")
        self.assertEqual(self.call(*args, "--check")[0], 1)
        self.call(*args)
        self.assertIn("- [x] Work through [server steps.md]", self.record.read_text())
        self.assertEqual(self.call(*args, "--check")[0], 0)

    def test_the_record_names_its_commit(self):
        who = ["-c", "user.name=t", "-c", "user.email=t@t"]
        for args in (["init", "-q"], [*who, "commit", "-q", "--allow-empty", "-m", "c"]):
            subprocess.run(["git", *args], cwd=self.dir, check=True)
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=self.dir, capture_output=True, text=True).stdout.strip()
        self.call("--findings", self.findings("web"))
        self.assertIn(f"Describes commit `{head}`", self.record.read_text())

    def test_wrong_input_is_named(self):
        for args, reason in ((("--check",), "no record"), (("--findings", "a.json"), "<area>=<file>"), (("--findings", "a=/no/such"), "/no/such")):
            with self.subTest(reason):
                code, out = self.call(*args)
                self.assertEqual((code, reason in out), (2, True), out)


if __name__ == "__main__":
    unittest.main()
