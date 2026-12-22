import unittest
from pathlib import Path

from institutional import Policy, read, work_queue

ROOT = Path(__file__).resolve().parents[1] / "examples"


class QueueTests(unittest.TestCase):
    def queue(self, project, cutoff, limit=None):
        path = ROOT / project
        policy = Policy.from_path(path)
        return work_queue(policy.replay(read(path / "history.json"), cutoff), limit)

    def test_one_cause_two_owners(self):
        queue = self.queue("staffing", "2026-04-02")
        self.assertEqual(queue["total"], 1)
        item = queue["items"][0]
        self.assertEqual(item["subject"], "SharedTeam::NoDoubleBooking")
        self.assertEqual(set(item["owners"]), {"AuditLead", "ServiceLead"})
        self.assertEqual(set(item["targets"]), {"Support", "Audit"})

    def test_distinct_reviews_are_not_merged(self):
        queue = self.queue("staffing", "2026-04-01", 1)
        self.assertEqual((queue["total"], queue["remaining"], len(queue["items"])), (2, 1, 1))
        self.assertEqual(queue["by_role"], {"AuditLead": 1, "ServiceLead": 1})

    def test_advisory_only(self):
        self.assertEqual(self.queue("teams", "2026-05-01")["total"], 0)

    def test_assignment_and_deadline(self):
        item = self.queue("lifecycle", "2026-03-04")["items"][0]
        self.assertEqual(item["code"], "FULFILL")
        self.assertEqual(item["due"], "2026-03-03")
        self.assertIn("Jo", item["detail"])

    def test_waiting_is_impact(self):
        p = Policy.from_path(ROOT / "investment.sysml")
        packet = p.compile(read(ROOT / "revised.json"), read(ROOT / "approvals.json"))
        queue = work_queue(packet)
        self.assertEqual(queue["total"], 1)
        self.assertEqual(queue["items"][0]["affected"], ["Hiring"])
        with self.assertRaises(ValueError):
            work_queue(packet, 0)
