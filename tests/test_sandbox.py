import unittest

from sandbox.model import DEFAULTS, simulate


class SandboxTests(unittest.TestCase):
    def run_case(self, **changes):
        return simulate(DEFAULTS | changes)["packet"]

    def test_missing_and_failing_rating(self):
        for rating, state in [(None, "UNKNOWN"), (30, "BLOCKED")]:
            p = self.run_case(rating=rating)
            self.assertEqual(p["decisions"]["ApproveSupplier"]["status"], state)
            self.assertEqual(p["decisions"]["PlaceOrder"]["status"], "WAITING")
            self.assertFalse(p["obligations"])
            self.assertEqual(p["decisions"]["PayInvoice"]["status"], "WAITING")

    def test_foreign_membership(self):
        p = self.run_case(buyer_member="Finance")
        self.assertEqual(p["decisions"]["PlaceOrder"]["status"], "REVIEW")
        self.assertEqual(p["decisions"]["PayInvoice"]["status"], "WAITING")
        p = self.run_case(buyer_member="Finance", buyer_team="Finance")
        self.assertEqual(p["decisions"]["PayInvoice"]["status"], "CURRENT")

    def test_move_controls(self):
        result = simulate(
            DEFAULTS | dict(purchasing_parent="Independent", finance_parent="Controls", peers=0)
        )
        self.assertEqual(result["paths"]["PayInvoice"], ["Controls", "Finance", "Payer"])
        p = result["packet"]
        self.assertEqual(p["decisions"]["PlaceOrder"]["status"], "CURRENT")
        self.assertEqual(p["decisions"]["PayInvoice"]["status"], "BLOCKED")

    def test_advice(self):
        p = self.run_case(peers=0, review_kind="Convention")
        self.assertEqual(p["decisions"]["PlaceOrder"]["conventions"][0]["outcome"], "FAIL")
        self.assertEqual(p["decisions"]["PayInvoice"]["status"], "CURRENT")
        self.assertEqual(self.run_case(peers=0)["decisions"]["PlaceOrder"]["status"], "BLOCKED")

    def test_partial_receipt(self):
        p = self.run_case(receipt="Partial", days=2)
        self.assertEqual(p["obligations"]["CheckDelivery@PlaceOrder"]["status"], "OVERDUE")
        self.assertEqual(p["decisions"]["PayInvoice"]["status"], "WAITING")

    def test_withhold_and_restore(self):
        p = self.run_case(votes="Withhold all votes")
        self.assertEqual(p["decisions"]["ApproveSupplier"]["status"], "REVIEW")
        self.assertFalse(p["obligations"])
        self.assertEqual(self.run_case()["decisions"]["PayInvoice"]["status"], "CURRENT")

    def test_boundaries(self):
        for patch in [
            dict(limit=True),
            dict(reviews=None),
            dict(buyer_team="Unknown"),
            dict(purchasing_parent="Finance", finance_parent="Purchasing"),
            dict(extra=0),
            dict(review_kind="Guard {}"),
            dict(invoice=-1),
        ]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                simulate(DEFAULTS | patch)
