import unittest
from copy import deepcopy
from pathlib import Path

from institutional.archive import capture, verify
from institutional.records import fingerprint

ROOT = Path(__file__).resolve().parents[1] / "examples" / "teams"


class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.review = capture(ROOT, "2026-05-01")

    def test_prefix_is_portable(self):
        data = self.review["review"]
        self.assertNotIn("transfer", [event["id"] for event in data["history"]])
        self.assertIn("part def Ship", data["source"])
        self.assertEqual(data["packet"]["history_id"], fingerprint(data["history"]))
        self.assertTrue(verify(self.review)["reproduced"])

    def test_original_not_mutated(self):
        before = fingerprint(self.review)
        verify(self.review)
        self.assertEqual(fingerprint(self.review), before)

    def test_detects_changed_content(self):
        archive = deepcopy(self.review)
        archive["review"]["history"][0]["version"] = "changed"
        with self.assertRaisesRegex(ValueError, "identifier mismatch"):
            verify(archive)

    def test_replay_detects_fabricated_outcome(self):
        archive = deepcopy(self.review)
        archive["review"]["packet"]["decisions"]["Ship"]["status"] = "BLOCKED"
        archive["content_id"] = fingerprint(archive["review"])
        result = verify(archive)
        self.assertFalse(result["reproduced"])
        self.assertEqual(result["changed_sections"], ["decisions"])

    def test_no_library_substitution(self):
        archive = deepcopy(self.review)
        archive["review"]["libraries"]["Organization.sysml"] = "other"
        archive["content_id"] = fingerprint(archive["review"])
        with self.assertRaisesRegex(ValueError, "library versions"):
            verify(archive)

    def test_no_future_events(self):
        archive = deepcopy(self.review)
        archive["review"]["as_of"] = "2026-04-30"
        archive["content_id"] = fingerprint(archive["review"])
        with self.assertRaisesRegex(ValueError, "later events"):
            verify(archive)
