import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from institutional import Policy, read
from institutional.cli import main
from institutional.project import initialize
from institutional.scenarios import run_cases


class CaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1] / "institutional" / "starter"
        cls.policy = Policy.from_path(cls.root)
        cls.history = read(cls.root / "history.json")

    def test_replay_does_not_write_records(self):
        cases = read(self.root / "cases.json")
        result = run_cases(self.policy, self.history, cases)
        self.assertTrue(result["passed"])
        self.assertEqual(self.history, read(self.root / "history.json"))

    def test_differences_reported(self):
        cases = read(self.root / "cases.json")
        cases[0]["expect"]["decisions"]["Spend"] = "CURRENT"
        result = run_cases(self.policy, self.history, cases)
        self.assertFalse(result["passed"])
        self.assertTrue(result["cases"][1]["passed"])
        self.assertEqual(
            result["cases"][0]["differences"],
            [dict(path="decisions.Spend", expected="CURRENT", actual="REVIEW")],
        )

    def test_invalid_cases(self):
        case = read(self.root / "cases.json")[0]
        for cases in (
            [],
            [case, case],
            [dict(case, through="missing")],
            [dict(case, expect={})],
            [dict(case, expect={"votes": {}})],
            [dict(case, append=[dict(self.history[0], at="2028-01-01")])],
        ):
            with self.subTest(cases=cases), self.assertRaises(ValueError):
                run_cases(self.policy, self.history, cases)

    def test_cli_codes(self):
        with TemporaryDirectory() as temp, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            root = Path(temp) / "project"
            initialize(root)
            path = root / "cases.json"
            args = ["test", str(root), "--json"]
            self.assertEqual(main(args), 0)
            cases = read(path)
            cases[0]["expect"]["attention"] = []
            path.write_text(json.dumps(cases))
            self.assertEqual(main(args), 1)
            path.write_text("[]")
            self.assertEqual(main(args), 2)

    def test_coverage_does_not_count_incidental_passes(self):
        cases = read(self.root / "cases.json")
        result = run_cases(self.policy, self.history, cases, coverage=True)
        rule = result["coverage"]["Spend/Spend::WithinBudget"]
        self.assertEqual(rule["seen"], ["FAIL", "PASS"])
        self.assertEqual(rule["asserted"], ["FAIL"])
        self.assertEqual(rule["untested"], ["satisfied", "unknown"])

    def test_failed_scenario_does_not_claim_coverage(self):
        cases = read(self.root / "cases.json")
        cases[1]["expect"]["decisions"]["Spend"] = "CURRENT"
        result = run_cases(self.policy, self.history, cases, coverage=True)
        self.assertEqual(result["coverage"]["Spend/Spend::WithinBudget"]["asserted"], [])
