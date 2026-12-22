import unittest
from pathlib import Path

from institutional import Policy, read

ROOT = Path(__file__).resolve().parents[1] / "examples" / "staffing"
MODEL = (ROOT / "policy.sysml").read_text()


class PoolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = Policy(MODEL)

    def test_joint_infeasibility(self):
        history = read(ROOT / "history.json")
        before = self.policy.replay(history, "2026-04-01")
        after = self.policy.replay(history, "2026-04-02")
        for name in ("Audit", "Support"):
            self.assertEqual(before["decisions"][name]["status"], "REVIEW")
            row = after["decisions"][name]
            self.assertEqual(row["status"], "BLOCKED")
            self.assertEqual(row["pools"], ["SharedTeam"])
            self.assertEqual(row["requires"], [])
            self.assertEqual([c["outcome"] for c in row["checks"]], ["PASS", "FAIL"])

    def test_shared_input_cannot_go_missing(self):
        history = read(ROOT / "history.json")
        del history[-1]["values"]["auditHours"]
        packet = self.policy.replay(history, "2026-04-02")
        self.assertEqual(packet["decisions"]["Support"]["status"], "UNKNOWN")

    def test_unused_pool(self):
        with self.assertRaisesRegex(ValueError, "Unreferenced"):
            Policy(MODEL.replace("ref part staff : SharedTeam;", ""))

    def test_pool_cannot_contain_unrelated_rules(self):
        with self.assertRaisesRegex(ValueError, "ResourceLimit"):
            Policy(MODEL.replace(":> ResourceLimit", ":> Claim"))
