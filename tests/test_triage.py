"""`triage.py` works out severity from the reviewer's answers, never from a rating someone typed."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/rstack-triage/scripts/triage.py"
RUN = {"command": "make check", "output": "row missing"}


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
            ("security",): ("Critical", "Critical", "Critical"),
            ("data-loss", "money", "irreversible", "outage"): ("Critical", "High", "Medium"),
            ("blocked",): ("High", "High", "Medium"),
            ("degraded",): ("Medium", "Medium", "Low"),
            ("none",): ("Low", "Low", "Low"),
        }
        for harms, row in table.items():
            for harm in harms:
                for trigger, expected in zip(("normal", "condition", "precondition"), row):
                    with self.subTest(harm=harm, trigger=trigger):
                        code, out, err = self.triage([finding(harm=harm, trigger=trigger)])
                        self.assertEqual((code, err), (0, ""))
                        self.assertIn(f"[{expected}] F1: a title (src/a.py:3)", out)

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
        out = self.triage([{**broken, "quote": "Every write asks for a reason", "run": None}])[1]
        self.assertIn("[High] F1", out)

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
                          (finding(trigger="rare"), "trigger"), (finding(id=""), "id")):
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
        fixed = [finding("H", "blocked", fixed=RUN), finding("M")]
        out = self.triage(fixed, "--previous", old)[1]
        self.assertTrue(out.startswith("Verdict: PASS"))
        self.assertNotIn("## Fix\n", out)
        self.assertIn("## Fixed\n1. H: a title", out)
        self.assertIn("fixed", self.triage([finding("H", "blocked", fixed="yes")])[2])
        done = self.write("done.json", fixed)
        self.assertEqual(self.triage([finding("M")], "--previous", done)[0], 0)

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
                     "none", "normal", "condition", "precondition"):
            self.assertIn(f"`{word}`", done.stdout)


if __name__ == "__main__":
    unittest.main()
