"""`triage.py` works out severity from the reviewer's answers, never from a rating someone typed."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/rstack-triage/scripts/triage.py"
RUN = {"command": "make check", "output": "row missing"}
FIXED = {**RUN, "no_receipt": "docs only"}


def finding(id="F1", harm="degraded", trigger="normal", **more):
    return {"id": id, "title": "a title", "location": "src/a.py:3", "harm": harm, "trigger": trigger, "run": RUN, **more}


class TriageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, name, data):
        (self.root / name).write_text(json.dumps(data))
        return str(self.root / name)

    def triage(self, findings, *args):
        done = subprocess.run([sys.executable, str(SCRIPT), self.write("f.json", findings), *args],
                              capture_output=True, text=True, cwd=self.root)
        return done.returncode, done.stdout, done.stderr

    def test_the_table(self):
        table = {
            ("security",): ("Critical",) * 4,
            ("data-loss", "money", "irreversible", "outage"): ("Critical", "High", "Medium", "Medium"),
            ("blocked",): ("High", "High", "Medium", "Medium"),
            ("degraded",): ("Medium", "Medium", "Low", "Low"),
            ("none",): ("Low",) * 4,
        }
        for harms, row in table.items():
            for harm in harms:
                for trigger, expected in zip(("normal", "condition", "rare", "precondition"), row):
                    with self.subTest(harm=harm, trigger=trigger):
                        code, out, err = self.triage([finding(harm=harm, trigger=trigger)])
                        self.assertEqual((code, err), (0, ""))
                        self.assertIn(f"[{expected}] F1: a title (src/a.py:3)", out)

    def test_the_origin_follows_from_facts(self):
        rule = {"harm": "requirement", "quote": "every table has an index"}
        (self.root / "task.md").write_text("# Task\n## Done when\n- every table has an index\n")
        (self.root / "AGENTS.md").write_text("every table has an index\n")
        for name, more, origin in (("a listed check", {"check": "C2"}, "contract"), ("a late check", {"check": "A1"}, "plan-gap"),
                                   ("nobody listed it", {}, "plan-gap"), ("goal", {**rule, "source": str(self.root / "task.md")}, "contract"),
                                   ("repository", {**rule, "source": str(self.root / "AGENTS.md")}, "repo-rule"),
                                   ("the fix", {"check": "C2", "from_fix": RUN}, "fix-caused")):
            with self.subTest(name):
                code, out, err = self.triage([finding(**more)])
                self.assertEqual((code, err), (0, ""))
                self.assertIn(f"## Origin\n1. {origin}: F1", out)
        self.assertNotIn("## Origin", self.triage([finding(before=RUN)])[1])
        for wrong in ("2", "C", "", 2, "the second one"):
            with self.subTest(wrong=wrong):
                code, _, err = self.triage([finding(check=wrong)])
                self.assertEqual(code, 2)
                self.assertIn("check", err)

    def test_an_origin_never_softens_the_verdict(self):
        for more in ({}, {"check": "A1"}, {"check": "C1"}):
            self.assertIn("Verdict: CHANGES NEEDED", self.triage([finding(harm="blocked", **more)])[1])

    def test_stats_count_rounds_and_origins(self):
        folder = self.root / "notes"
        folder.mkdir()
        blocked = finding(harm="blocked", check="C1")
        for name, found in (("a-1", []), ("b-1", [finding(harm="blocked")]), ("c-1", [blocked, finding("F2")]),
                            ("c-2", [{**blocked, "fixed": FIXED}, finding("F2"), finding("F3", harm="blocked", from_fix=RUN)])):
            (folder / f"{name}.json").write_text(json.dumps(found))
        (folder / "gates-1.json").write_text('{"lint": {"exit": 0}}')
        (folder / "broken-1.json").write_text('[{"id": "F1"}]')
        done = subprocess.run([sys.executable, str(SCRIPT), "--stats", str(folder)], capture_output=True, text=True, cwd=self.root)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.splitlines(), [
            "tasks reviewed: 3", "first review passed: 1 of 3", "first review passed, plan gaps aside: 2 of 3", "reviews per task: 1.33",
            "blocking findings: contract 1, fix-caused 1, plan-gap 1", "not read: broken-1.json"])

    def test_a_size_nobody_reaches_is_measured_not_claimed(self):
        run = {"command": "review with 59900 backticks", "output": "exit 1"}
        size = {"what": "backticks in a row", "fails_at": 59900, "largest": 5, "samples": 12,
                "run": {"command": "longest run in 12 pull requests", "output": "samples 12, largest 5"}}
        def rate(harm="blocked", trigger="condition", **changes):
            return self.triage([finding(harm=harm, trigger=trigger, run=run, size={**size, **changes})])
        for harm, trigger, expected in (("blocked", "condition", "Medium"), ("blocked", "normal", "Medium"), ("degraded", "condition", "Low"),
                                        ("data-loss", "condition", "High"), ("security", "condition", "Critical")):
            with self.subTest(harm=harm, trigger=trigger):
                self.assertIn(f"[{expected}] F1", rate(harm, trigger)[1])
        near = {"command": "x", "output": "samples 12, largest 5991"}
        self.assertIn("[High] F1", rate(largest=5991, run=near)[1])
        exact = {"command": "x", "output": "samples 12, largest 5990"}
        self.assertIn("[Medium] F1", rate(largest=5990, run=exact)[1])
        for name, changes, word in (("too few samples", {"samples": 9}, "samples"), ("not in the output", {"largest": 6}, "largest"),
                                    ("part of another number", {"largest": 1}, "largest"), ("no run", {"run": None}, "run"),
                                    ("not in the failing run", {"fails_at": 70000}, "fails_at"), ("a word", {"largest": "few"}, "largest"),
                                    ("nothing named", {"what": ""}, "what")):
            with self.subTest(name):
                code, _, err = rate(**changes)
                self.assertNotEqual(code, 0)
                self.assertIn(word, err)

    def test_a_new_size_needs_the_new_fact(self):
        run = {"command": "x 100", "output": "exit 1"}
        size = {"what": "rows", "fails_at": 100, "largest": 2, "samples": 10, "run": {"command": "count", "output": "10 files, largest 2"}}
        old = self.write("old.json", [finding(harm="blocked", run=run)])
        self.assertIn("changed", self.triage([finding(harm="blocked", run=run, size=size)], "--previous", old)[2])
        self.assertIn("[Medium] F1", self.triage([finding(harm="blocked", run=run, size=size, changed="measured")], "--previous", old)[1])

    def test_verdict_and_sections(self):
        code, out, _ = self.triage([finding("L", "none"), finding("H", "blocked"), finding("M")])
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[0], "Verdict: CHANGES NEEDED")
        self.assertLess(out.index("## Fix"), out.index("[High] H"))
        self.assertLess(out.index("[High] H"), out.index("## Deferred"))
        self.assertLess(out.index("## Deferred"), out.index("[Medium] M"))
        self.assertEqual(self.triage([finding("M")])[1].splitlines()[0], "Verdict: PASS")
        self.assertEqual(self.triage([])[1].splitlines()[0], "Verdict: PASS")

    def test_a_requirement_needs_its_quote(self):
        broken = finding(harm="requirement")
        self.assertIn("quote", self.triage([broken])[2])
        quoted = {**broken, "quote": "every write asks for a reason", "run": None}
        self.assertIn("source", self.triage([quoted])[2])
        rules = self.root / "AGENTS.md"
        rules.write_text("# Rules\n\n- Every write\n  asks for a **reason**.\n")
        self.assertIn("[High] F1", self.triage([{**quoted, "source": "AGENTS.md"}])[1])
        self.assertIn("not in", self.triage([{**quoted, "quote": "every read asks for a reason", "source": "AGENTS.md"}])[2])
        self.assertIn("three words", self.triage([{**quoted, "quote": "a reason", "source": "AGENTS.md"}])[2])
        self.assertIn("no-such.md", self.triage([{**quoted, "source": "no-such.md"}])[2])
        self.assertEqual(self.triage([{**quoted, "fixed": FIXED}])[0], 0)

    def test_a_fix_names_its_receipt_or_a_reason(self):
        for name, result in (("good.json", "PROVED"), ("weak.json", "NOT PROVED")):
            self.write(name, {"result": result})
        for proof, error in (({}, "receipt"), ({"receipt": "good.json"}, None), ({"receipt": "weak.json"}, "NOT PROVED"),
                             ({"receipt": "lost.json"}, "lost.json"), ({"no_receipt": "docs only"}, None)):
            with self.subTest(proof):
                code, _, stderr = self.triage([finding(fixed={**RUN, **proof})])
                self.assertEqual(code, 2 if error else 0, stderr)
                self.assertIn(error or "", stderr)

    def test_a_fix_brief_is_not_a_requirement(self):
        quoted = finding(harm="requirement", quote="every write asks for a reason", source="brief.md")
        for text, code in (("# Fix round 2\n## Fix\n1. [High] F0: every write asks for a reason\n", 2),
                           ("# Fix round 2\n## Done when\n- Every write asks for a reason.\n## Fix\n1. x\n", 0),
                           ("# Task: writes\nEvery write asks for a reason.\n## Done when\n- It saves.\n", 2)):
            (self.root / "brief.md").write_text(text)
            with self.subTest(text):
                self.assertEqual(self.triage([quoted])[0], code)

    def test_without_proof_severe_harm_goes_to_the_user_and_the_rest_is_low(self):
        out = self.triage([finding(harm="security", run=None)])[1]
        self.assertTrue(out.startswith("Verdict: DECISION NEEDED"))
        self.assertIn("## Decide", out)
        self.assertIn("[Low] F1", self.triage([finding(harm="blocked", run=None)])[1])
        self.assertIn("[Low] F1", self.triage([finding(harm="blocked", run={"command": "x", "output": ""})])[1])

    def test_a_failure_from_before_the_change_is_outside_unless_the_user_chose_it(self):
        old = finding(harm="security", before=RUN)
        out = self.triage([old])[1]
        self.assertEqual(out.splitlines()[0], "Verdict: PASS")
        self.assertIn("## Outside\n1. [Critical] F1", out)
        self.assertNotIn("## Fix", out)
        chosen = self.triage([{**old, "approved": "fix it here"}])[1]
        self.assertEqual(chosen.splitlines()[0], "Verdict: CHANGES NEEDED")
        self.assertIn("## Fix\n1. [Critical, user approved] F1", chosen)
        self.assertIn("## Outside\n1. [Critical] F1", self.triage([{**old, "run": None}])[1])

    def test_outside_needs_a_run_and_never_holds_a_requirement(self):
        for bad in (finding(before="it was there"), finding(before={"command": "x", "output": ""}),
                    finding(harm="requirement", quote="Every write asks for a reason", before=RUN)):
            code, _, err = self.triage([bad])
            self.assertEqual(code, 2)
            self.assertIn("F1: before", err)

    def test_a_typed_severity_or_unknown_answer_is_refused(self):
        for bad, word in ((finding(severity="Low"), "severity"), (finding(harm="bad"), "harm"),
                          (finding(trigger="never"), "trigger"), (finding(id=""), "id")):
            code, out, err = self.triage([bad])
            self.assertEqual((code, out), (2, ""))
            self.assertIn(word, err)
        self.assertIn("F1", self.triage([finding(), finding()])[2])

    def test_a_later_review_cannot_drop_a_finding_or_its_proof(self):
        old = self.write("old.json", [finding("H", "blocked"), finding("M")])
        code, _, err = self.triage([finding("H", "blocked")], "--previous", old)
        self.assertEqual(code, 2)
        self.assertIn("M", err)
        unproven = [finding("H", "blocked", run=None), finding("M")]
        self.assertIn("changed", self.triage(unproven, "--previous", old)[2])
        fixed = [finding("H", "blocked", fixed=FIXED), finding("M")]
        out = self.triage(fixed, "--previous", old)[1]
        self.assertTrue(out.startswith("Verdict: PASS"))
        self.assertNotIn("## Fix\n", out)
        self.assertIn("## Fixed\n1. H: a title", out)
        self.assertIn("fixed", self.triage([finding("H", "blocked", fixed="yes")])[2])
        done = self.write("done.json", fixed)
        self.assertEqual(self.triage([finding("M")], "--previous", done)[0], 0)

    def test_what_a_later_review_finds_blocks_only_when_a_fix_caused_it_or_it_is_security(self):
        old = self.write("old.json", [finding("H", "blocked")])
        fixed = finding("H", "blocked", fixed=FIXED)
        for harm in ("blocked", "requirement", "money"):
            with self.subTest(harm):
                late = finding("N", harm, quote="every write asks for a reason", source=self.write("rules.md", "every write asks for a reason"))
                out = self.triage([fixed, late], "--previous", old)[1]
                self.assertTrue(out.startswith("Verdict: DECISION NEEDED"))
                self.assertIn("## Decide\n1. [High] N" if harm != "money" else "## Decide\n1. [Critical] N", out)
                out = self.triage([fixed, {**late, "from_fix": RUN}], "--previous", old)[1]
                self.assertTrue(out.startswith("Verdict: CHANGES NEEDED"))
        self.assertIn("## Fix\n1. [Critical] N", self.triage([fixed, finding("N", "security")], "--previous", old)[1])
        self.assertIn("## Deferred\n1. [Medium] N", self.triage([fixed, finding("N")], "--previous", old)[1])
        self.assertIn("from_fix", self.triage([finding(from_fix="yes")])[2])

    def test_the_user_can_ship_with_a_finding(self):
        for item, line in ((finding("H", "blocked"), "[High, user accepted] H"), (finding("S", "money", run=None), "[Critical, user accepted] S")):
            out = self.triage([{**item, "accepted": "ship it, nobody uses that yet"}])[1]
            self.assertTrue(out.startswith("Verdict: PASS"))
            self.assertIn(f"## Deferred\n1. {line}", out)
        self.assertIn("accepted", self.triage([finding(accepted="ship", approved="fix")])[2])

    def test_the_policy_raises_but_never_touches_polish(self):
        policy = self.write("p.json", [{"paths": "src/pay/*", "minimum": "High"}, {"harm": "money", "minimum": "Critical"}])
        rows = [finding("A", location="src/pay/x.py:1"), finding("B", "none", location="src/pay/x.py:1"),
                finding("C", "money", "precondition"), finding("D")]
        out = self.triage(rows, "--policy", policy)[1]
        for line in ("[High] A", "[Low] B", "[Critical] C", "[Medium] D"):
            self.assertIn(line, out)

    def test_a_later_review_keeps_the_rating_unless_it_says_what_changed(self):
        before = self.write("before.json", [finding("A"), finding("B")])
        code, _, err = self.triage([finding("A", "blocked"), finding("B")], "--previous", before)
        self.assertEqual(code, 2)
        self.assertIn("A", err)
        code, out, _ = self.triage([finding("A", "blocked", changed="there is no other page for it"), finding("B")],
                                   "--previous", before)
        self.assertEqual(code, 0)
        self.assertIn("[High] A", out)
        self.assertEqual(self.triage([finding("A"), finding("B"), finding("N", "blocked")], "--previous", before)[0], 0)

    def test_the_user_can_choose_a_deferred_finding(self):
        out = self.triage([finding(approved="yes, name it now")])[1]
        self.assertIn("[Medium, user approved] F1", out)
        self.assertTrue(out.startswith("Verdict: PASS"))

    def test_the_questions_name_every_answer(self):
        done = subprocess.run([sys.executable, str(SCRIPT), "--questions"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0)
        for word in ("security", "data-loss", "money", "irreversible", "outage", "blocked", "requirement", "degraded",
                     "none", "normal", "condition", "rare", "precondition"):
            self.assertIn(f"`{word}`", done.stdout)


if __name__ == "__main__":
    unittest.main()
