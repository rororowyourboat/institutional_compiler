import unittest
from pathlib import Path

from compiler import Policy, read

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
RELEASE = (EXAMPLES / "release.sysml").read_text()


class LibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = Policy(RELEASE)

    def setUp(self):
        self.facts = read(EXAMPLES / "release.json")

    def deploy(self):
        return self.policy.compile(self.facts, {})["decisions"]["Deploy"]

    def test_release_gate(self):
        self.assertEqual(self.deploy()["status"], "REVIEW")
        self.facts["executedTests"]["value"] = 0
        self.assertEqual(self.deploy()["status"], "BLOCKED")
        self.facts["executedTests"]["value"] = 132
        self.facts["failedTests"]["value"] = 1
        self.assertEqual(self.deploy()["status"], "BLOCKED")

    def test_wrong_source(self):
        self.facts["failedTests"]["source"] = "self-report"
        row = self.deploy()
        self.assertEqual(row["status"], "UNKNOWN")
        self.assertIsNone(row["basis"])
        self.assertIn("expected ci-report", row["checks"][0]["diagnostic"])

    def test_mixed_versions(self):
        self.facts["failedTests"]["version"] = "build-16"
        with self.assertRaisesRegex(ValueError, "mixed versions"):
            self.deploy()

    def test_linked_policy(self):
        policy = Policy((EXAMPLES / "investment.sysml").read_text()).describe()
        self.assertEqual(policy["sources"]["demandGrowthPct"], "demand-forecast")
        expansion = policy["decisions"][1]
        self.assertEqual(expansion["owner"], "InvestmentCommittee")
        self.assertEqual(expansion["requires"], ("Financing",))
        self.assertEqual([r["kind"] for r in expansion["rules"]], ["Assumption", "Guard"])

    def test_invalid_models(self):
        for old, new in [
            ("owner : ReleaseManager", "owner : TestReport"),
            ("ref part :>> owner : ReleaseManager;", ""),
            ("attribute failedTests", "attribute wrongField"),
            ("TestGate :> Guard", "TestGate"),
            (
                "part def Deploy",
                "part def Duplicate :> EvidenceSource { "
                'attribute :>> sourceId = "other"; attribute failedTests : Integer; } part def Deploy',
            ),
        ]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                Policy(RELEASE.replace(old, new))
