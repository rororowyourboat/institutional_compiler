import unittest
from pathlib import Path

from institutional import Policy, read

ROOT = Path(__file__).resolve().parents[1] / "examples" / "procurement"
MODEL = (ROOT / "policy.sysml").read_text()


class PermitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = Policy(MODEL)

    def setUp(self):
        self.history = read(ROOT / "history.json")

    def decisions(self, day=1):
        return self.policy.replay(self.history, f"2026-05-{day:02}")["decisions"]

    def test_conditional_authorization(self):
        row = self.decisions()["Purchase"]
        self.assertEqual(row["status"], "CURRENT")
        self.assertEqual(row["checks"][0]["outcome"], "EXCEPTED")
        self.assertEqual(row["checks"][0]["predicate_outcome"], "FAIL")
        self.assertEqual(self.decisions(2)["Purchase"]["status"], "WAITING")
        self.history.pop()
        self.assertEqual(self.decisions()["Purchase"]["status"], "REVIEW")
        self.history.pop()
        self.assertEqual(self.decisions()["Purchase"]["status"], "WAITING")

    def test_no_permit_needed(self):
        self.history = self.history[:3]
        self.history[0]["values"]["amountUSD"] = 500
        rows = self.decisions()
        self.assertEqual(rows["EmergencyReview"]["status"], "DORMANT")
        self.assertEqual(rows["Purchase"]["status"], "REVIEW")
        self.assertEqual(rows["Purchase"]["requires"], [])

    def test_no_self_authorization(self):
        self.history[2]["actor"] = self.history[1]["actor"]
        self.assertEqual(self.decisions()["Purchase"]["status"], "BLOCKED")

    def test_missing_evidence_cannot_be_excepted(self):
        self.history = self.history[:3]
        del self.history[0]["values"]["amountUSD"]
        self.assertEqual(self.decisions()["Purchase"]["status"], "UNKNOWN")

    def test_prohibition_still_blocks(self):
        self.history.pop()
        self.history[0]["values"]["vendorBlocked"] = 1
        self.assertEqual(self.decisions()["Purchase"]["status"], "BLOCKED")

    def test_invalid_permit(self):
        for old, new in [
            ('= "RoutineLimit"', '= "IneligibleVendor"'),
            ('= "RoutineLimit"', '= "Typo"'),
            ("owner : Finance", "owner : Buyer"),
        ]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                Policy(MODEL.replace(old, new))
