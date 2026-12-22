import unittest
from pathlib import Path

from institutional import Policy, impact, read, render
from institutional.project import load_source

ROOT = Path(__file__).resolve().parents[1] / "examples" / "teams"
MODEL = load_source(ROOT)


class TeamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = Policy(MODEL)

    def setUp(self):
        self.events = read(ROOT / "history.json")

    def ship(self, at="2026-05-01"):
        return self.policy.replay(self.events, at)["decisions"]["Ship"]

    def test_scoped_rules(self):
        row = self.ship()
        self.assertEqual(row["status"], "CURRENT")
        self.assertEqual(row["team"], "Payments")
        self.assertEqual(
            [r["rule"] for r in row["checks"]],
            ["Engineering::Freeze", "Payments::TwoOnCall", "Ship::BuildPassed"],
        )
        self.assertEqual(row["conventions"][0]["outcome"], "FAIL")
        self.assertIn("Advisory", render(self.policy.replay(self.events, "2026-05-01")))

    def test_advice_does_not_invalidate(self):
        basis = self.ship()["basis"]
        self.events[2]["values"]["peerReviews"] = 2
        self.assertEqual(self.ship()["conventions"][0]["outcome"], "PASS")
        self.events.pop(2)
        row = self.ship()
        self.assertEqual(row["conventions"][0]["outcome"], "UNKNOWN")
        self.assertEqual(row["basis"], basis)
        self.assertEqual(row["status"], "CURRENT")

    def test_parent_team_has_binding_rules(self):
        self.events = self.events[:3]
        self.events[0]["values"]["freezeActive"] = 1
        self.assertEqual(self.ship()["status"], "BLOCKED")
        self.assertIn("Ship", impact(self.policy, "team:Engineering")["decisions"])

    def test_membership_alone_insufficient(self):
        self.events = self.events[:4]
        self.assertEqual(self.ship()["status"], "REVIEW")

    def test_parent_membership_does_not_confer_child_authority(self):
        self.events[3]["team"] = "Engineering"
        with self.assertRaisesRegex(ValueError, "membership of Payments"):
            self.ship()

    def test_transfer_permanently_ends_reliance(self):
        self.assertEqual(self.ship("2026-05-02")["status"], "REVIEW")
        self.events.append(dict(self.events[3], id="again", at="2026-05-02"))
        self.assertEqual(self.ship("2026-05-02")["status"], "REVIEW")

    def test_delegation_to_non_member(self):
        self.events = self.events[:5] + [
            dict(
                id="cover",
                kind="delegate",
                grant="seat",
                actor="Chris",
                at="2026-05-01",
                until="2026-05-02",
            )
        ]
        with self.assertRaisesRegex(ValueError, "membership of Payments"):
            self.ship()

    def test_grant_longer_than_membership(self):
        self.events[3]["until"] = "2026-05-03"
        with self.assertRaisesRegex(ValueError, "outlives membership"):
            self.ship()

    def test_parent_cycle(self):
        with self.assertRaisesRegex(ValueError, "cycle"):
            Policy(
                MODEL.replace(
                    'label = "Engineering";', 'label = "Engineering"; ref part parent : Payments;'
                )
            )

    def test_no_advisory_only_decision(self):
        with self.assertRaisesRegex(ValueError, "invalid rules"):
            Policy(
                MODEL.replace(":> Prohibition", ":> Convention")
                .replace(":> Capability", ":> Convention")
                .replace(":> Guard", ":> Convention")
            )

    def test_transfer_explains_excluded_vote(self):
        record = self.ship("2026-05-02")["recorded_approval"]
        self.assertEqual(record["excluded"][0]["reason"], "membership member ended")

    def test_advice_only_impact(self):
        row = impact(self.policy, "source:review-notes")["decisions"]["Ship"]
        self.assertTrue(row["advisory_only"])

    def test_rationale_in_review(self):
        row = self.ship()
        self.assertIn("customer-facing", row["note"])
        self.assertIn("change policy", row["checks"][0]["note"])
        self.assertIn("working agreement", row["conventions"][0]["diagnostic"])
