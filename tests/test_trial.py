import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from institutional import Policy, read, trial
from institutional.cli import main
from institutional.trial import render_trial


class TrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = Path("examples/teams")
        cls.base = Policy.from_path(cls.project)
        cls.events = read(cls.project / "history.json")
        cls.proposal = cls.base.source.replace(
            "PreferSecondLook :> Convention", "PreferSecondLook :> Guard"
        )

    def compare(self, source, date="2026-05-01"):
        return trial(self.base, Policy(source), self.events, date)

    def test_promotion(self):
        report = self.compare(self.proposal)
        (change,) = report["changes"]
        self.assertEqual(change["before"]["effect"], "advice")
        self.assertEqual(change["after"]["effect"], "violation")
        self.assertIn("Guard FAIL", render_trial(report))
        self.assertNotIn("Alex", json.dumps(report))
        self.assertEqual(
            self.base.replay(self.events, "2026-05-01")["decisions"]["Ship"]["status"], "CURRENT"
        )

    def test_proposed_age(self):
        result = self.compare(
            self.base.source.replace("maxAgeDays = 4", "maxAgeDays = 1"), "2026-05-03"
        )
        self.assertEqual(len(result["changes"]), 5)
        self.assertTrue(all(row["after"]["outcome"] == "UNKNOWN" for row in result["changes"]))
        self.assertIn("Stale:", render_trial(result))

    def test_source_contract(self):
        result = self.compare(self.base.source.replace('"build"', '"other-build"'))
        (row,) = result["changes"]
        self.assertEqual(row["after"]["effect"], "evidence")

    def test_type_change(self):
        source = self.base.source.replace("testsPassed : Integer", "testsPassed : Boolean").replace(
            "testsPassed > 0", "testsPassed == true"
        )
        (row,) = self.compare(source)["changes"]
        self.assertEqual(row["after"]["outcome"], "UNKNOWN")

    def test_no_automatic_equivalence(self):
        report = self.compare(self.base.source.replace("testsPassed > 0", "testsPassed > 50"))
        self.assertNotEqual(report["baseline"], report["proposal"])
        self.assertIn("on this sample", render_trial(report))

    def test_rename(self):
        result = self.compare(self.base.source.replace("BuildPassed", "BuildReady"))
        self.assertEqual(len(result["changes"]), 2)
        self.assertIsNone(result["changes"][0]["after"])
        self.assertIsNone(result["changes"][1]["before"])

    def test_bad_baseline(self):
        with self.assertRaises(ValueError):
            trial(self.base, self.base, self.events + [self.events[-1]], "2026-05-02")

    def test_cli(self):
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()) as out:
            Path(directory, "policy.sysml").write_text(self.proposal)
            self.assertEqual(
                main(["trial", str(self.project), directory, "--as-of", "2026-05-01", "--json"]), 0
            )
            self.assertEqual(json.loads(out.getvalue())["scope"], "decision_predicates_only")
