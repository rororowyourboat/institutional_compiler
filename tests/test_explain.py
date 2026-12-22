import unittest
from pathlib import Path

from institutional import Policy, explain, read
from institutional.explain import format_explanation, format_timeline

ROOT = Path(__file__).resolve().parents[1] / "examples"


class ExplanationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.invest = Policy((ROOT / "investment.sysml").read_text())
        cls.release = Policy((ROOT / "lifecycle/policy.sysml").read_text())

    def test_upstream_cause(self):
        report = self.invest.compile(read(ROOT / "revised.json"), read(ROOT / "approvals.json"))
        result = explain(report, "Hiring")
        self.assertEqual([r["name"] for r in result["trace"]], ["Hiring", "Expansion"])
        self.assertIn("Expansion::DemandFloor", format_explanation(result))

    def test_missing_source(self):
        result = explain(self.invest.compile({}, {}), "Financing")
        self.assertIn("borrowingRateBps from loan-terms", format_explanation(result))

    def test_unknown_target(self):
        with self.assertRaisesRegex(ValueError, "Unknown review target"):
            explain(self.invest.compile({}, {}), "Typo")

    def test_obligation_explanation(self):
        history = read(ROOT / "lifecycle/history.json")
        report = self.release.replay(history, "2026-03-04")
        result = explain(report, "VerifyRollout@second")
        self.assertIn("Jo due 2026-03-03", format_explanation(result))
        self.assertIn("VerifyRollout@second → OVERDUE", format_timeline(report))

    def test_expired_assignment(self):
        history = read(ROOT / "lifecycle/history.json")[:8]
        history[-1]["until"] = "2026-03-02"
        report = self.release.replay(history, "2026-03-04")
        result = explain(report, "VerifyRollout@second")
        self.assertEqual(result["trace"][0]["actions"][0]["code"], "ASSIGN")
