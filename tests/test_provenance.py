import unittest
from pathlib import Path

from institutional import Policy, read

ROOT = Path(__file__).resolve().parents[1] / "examples" / "corroboration"


class CorroborationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = Policy.from_path(ROOT)

    def setUp(self):
        self.events = read(ROOT / "history.json")

    def row(self, day):
        return self.policy.replay(self.events, f"2026-02-{day:02}")["decisions"]["AcceptEstimate"]

    def test_lineage_matters(self):
        self.assertEqual(self.row(2)["status"], "UNKNOWN")
        copied = self.row(3)
        self.assertEqual(copied["status"], "BLOCKED")
        self.assertIn("panel-A", copied["checks"][0]["diagnostic"])
        self.assertEqual(self.row(4)["status"], "REVIEW")

    def test_disjoint_but_disagree(self):
        self.events[-1]["values"]["reviewedSales"] = 111
        row = self.row(4)
        self.assertEqual(row["status"], "BLOCKED")
        self.assertFalse(row["checks"][0]["observed_truth"])

    def test_compare_declared_roots_as_sets(self):
        self.events[-1]["origins"] = ["orders", "interviews"]
        basis = self.row(4)["basis"]
        self.events[-1]["origins"].reverse()
        self.assertEqual(self.row(4)["basis"], basis)
        self.events[-1]["origins"] = ["orders", "secondary"]
        self.assertNotEqual(self.row(4)["basis"], basis)

    def test_delay_does_not_extend_validity(self):
        self.assertEqual(self.row(6)["status"], "REVIEW")
        self.assertEqual(self.row(7)["status"], "UNKNOWN")
        packet = self.policy.replay(self.events, "2026-02-07")
        self.assertEqual(packet["timeline"][-1]["at"], "2026-02-07")

    def test_stale_on_arrival_cannot_insert_past_clock_event(self):
        self.events[0]["observed_on"] = "2025-01-01"
        packet = self.policy.replay(self.events, "2026-02-07")
        dates = [r["at"] for r in packet["timeline"]]
        self.assertEqual(dates, sorted(dates))
        self.assertEqual(self.row(4)["status"], "UNKNOWN")

    def test_invalid_lineage_or_dates(self):
        for field, value in (
            ("observed_on", "2026-02-03"),
            ("origins", ["x", "x"]),
            ("origins", []),
            ("origins", ["x", 1]),
            ("origins", "panel"),
        ):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.events = read(ROOT / "history.json")
                self.events[0][field] = value
                self.row(4)

    def test_corroboration_needs_two_providers(self):
        text = (ROOT / "policy.sysml").read_text()
        start = text.index("}\npart def InternalReview")
        end = text.index("    attribute reviewedSales")
        with self.assertRaisesRegex(ValueError, "at least two sources"):
            Policy(text[:start] + text[end:])
