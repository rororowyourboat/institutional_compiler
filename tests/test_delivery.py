import unittest
from pathlib import Path

from institutional import Policy, explain, impact, read, work_queue

ROOT = Path(__file__).resolve().parents[1] / "examples" / "delivery"


class DeliveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = Policy.from_path(ROOT)

    def setUp(self):
        self.history = read(ROOT / "history.json")

    def packet(self, day):
        return self.policy.replay(self.history, f"2026-06-{day:02}")

    def test_delivery_edges(self):
        for day, expected in [
            (1, "WAITING"),
            (2, "WAITING"),
            (3, "REVIEW"),
            (4, "CURRENT"),
            (5, "WAITING"),
            (6, "WAITING"),
        ]:
            with self.subTest(day=day):
                self.assertEqual(self.packet(day)["decisions"]["PayInvoice"]["status"], expected)
        self.assertEqual(self.packet(2)["attention"], ["CheckDelivery@buy"])
        self.assertEqual(self.packet(6)["attention"], ["CheckDelivery@rebuy"])

    def test_binding_to_completion_evidence(self):
        row = self.packet(4)["decisions"]["PayInvoice"]
        self.assertEqual(row["completions"]["CheckDelivery"]["receipt"], "received")
        self.history[8]["evidence"]["acceptedInFull"]["version"] = "corrected"
        self.assertNotEqual(self.packet(3)["decisions"]["PayInvoice"]["basis"], row["basis"])
        with self.assertRaisesRegex(ValueError, "stale approval basis"):
            self.packet(4)

    def test_old_receipt_is_visible_but_cannot_cover_new_basis(self):
        packet = self.packet(6)
        self.assertEqual(packet["obligations"]["CheckDelivery@buy"]["status"], "FULFILLED")
        row = packet["decisions"]["PayInvoice"]
        self.assertEqual(row["waiting_for_obligations"], ["CheckDelivery@rebuy"])
        self.assertFalse(row["completions"])
        self.assertIsNone(row["basis"])

    def test_explain_and_route(self):
        packet = self.packet(2)
        trace = explain(packet, "PayInvoice")["trace"]
        self.assertEqual([row["name"] for row in trace], ["PayInvoice", "CheckDelivery@buy"])
        queue = work_queue(packet)
        self.assertEqual(queue["items"][0]["affected"], ["PayInvoice"])
        self.assertEqual(queue["items"][0]["owners"], ["Warehouse"])

    def test_static_analysis(self):
        for target in ("source:warehouse-log", "obligation:CheckDelivery", "role:Warehouse"):
            affected = impact(self.policy, target)
            self.assertEqual(list(affected["decisions"]), ["PayInvoice"])
            self.assertIn("CheckDelivery", affected["obligations"])

    def test_reject_implicitly_circular_commitment(self):
        model = (
            (ROOT / "policy.sysml")
            .read_text()
            .replace(
                "ref part :>> triggerDecision : PlaceOrder;",
                "ref part :>> triggerDecision : PayInvoice;",
            )
        )
        with self.assertRaisesRegex(ValueError, "cycle"):
            Policy(model)
