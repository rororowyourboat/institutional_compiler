import unittest
from pathlib import Path

from institutional import Policy, handbook

ROOT = Path(__file__).resolve().parents[1] / "examples"


class HandbookTests(unittest.TestCase):
    def test_history_free_guide(self):
        p = Policy.from_path(ROOT / "teams")
        guide = handbook(p)
        self.assertIn(p.revision, guide)
        self.assertIn("Engineering → Payments", guide)
        self.assertIn("Conditions that must be absent", guide)
        self.assertIn("Advisory conventions", guide)
        self.assertIn("explanation for departures", guide)
        self.assertIn("onCallCount >= 2", guide)
        self.assertNotIn("Alex", guide)

    def test_receipt_requirements(self):
        guide = handbook(Policy.from_path(ROOT / "delivery"))
        self.assertIn("Requires completion of **CheckDelivery**", guide)
        self.assertIn("warehouse-log", guide)
        self.assertIn("Warehouse lead", guide)

    def test_exception_scope(self):
        guide = handbook(Policy.from_path(ROOT / "procurement"))
        self.assertIn("separate authorization through **EmergencyReview**", guide)

    def test_snapshot_guide(self):
        guide = handbook(Policy.from_path(ROOT / "investment.sysml"))
        self.assertIn("snapshot approval basis", guide)
        self.assertIn("demand-forecast", guide)
        self.assertIn("Requires a current **Expansion**", guide)
