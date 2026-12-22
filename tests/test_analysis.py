import unittest
from pathlib import Path

from institutional import Policy, compare, impact, read

ROOT = Path(__file__).resolve().parents[1] / "examples"


class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.release = Policy((ROOT / "lifecycle/policy.sysml").read_text())
        cls.invest = Policy((ROOT / "investment.sysml").read_text())

    def test_reverse_dependencies(self):
        rows = impact(self.invest, "source:demand-forecast")["decisions"]
        self.assertEqual(list(rows), ["Expansion", "Hiring"])
        self.assertEqual(rows["Hiring"]["via"], ["requires:Expansion"])

    def test_field_and_role(self):
        for target in ("field:passedTests", "role:Board", "decision:Deploy"):
            result = impact(self.release, target)
            self.assertIn("Deploy", result["decisions"])
            self.assertIn("VerifyRollout", result["obligations"])

    def test_completion_field(self):
        result = impact(self.release, "source:telemetry")
        self.assertFalse(result["decisions"])
        self.assertIn("VerifyRollout", result["obligations"])

    def test_unknown_source(self):
        with self.assertRaisesRegex(ValueError, "Unknown target"):
            impact(self.release, "source:invalid")

    def test_shared_capacity(self):
        policy = Policy((ROOT / "staffing/policy.sysml").read_text())
        rows = impact(policy, "pool:SharedTeam")["decisions"]
        self.assertEqual(set(rows), {"Audit", "Support"})

    def test_conditional_authority(self):
        policy = Policy((ROOT / "procurement/policy.sysml").read_text())
        rows = impact(policy, "role:Finance")["decisions"]
        self.assertEqual(rows["Purchase"]["via"], ["permit:UrgentPurchase"])

    def test_compare(self):
        history = read(ROOT / "lifecycle/history.json")
        before = self.release.replay(history, "2026-03-04")
        after = self.release.replay(history, "2026-03-05")
        result = compare(before, after)
        self.assertFalse(result["decisions"])
        change = result["obligations"]["VerifyRollout@second"]
        self.assertEqual((change["before"], change["after"]), ("OVERDUE", "LATE"))
        self.assertIn("attempts", change["changed"])
