import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError

from institutional import Policy, read
from institutional.schema import schema

ROOT = Path(__file__).resolve().parents[1] / "examples" / "agreement"
MODEL = (ROOT / "policy.sysml").read_text()


class ScalarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = Policy(MODEL)

    def setUp(self):
        self.history = read(ROOT / "history.json")

    def decision(self, day=4):
        packet = self.policy.replay(self.history, f"2026-07-{day:02}")
        return packet["decisions"]["RelyOnAgreement"]

    def test_missing_superseded_unsigned_and_ready(self):
        self.assertEqual(
            [self.decision(i)["status"] for i in range(1, 5)],
            ["UNKNOWN", "BLOCKED", "BLOCKED", "REVIEW"],
        )
        self.assertEqual(self.policy.describe()["field_types"]["signedByBoth"], "Boolean")
        self.assertEqual(self.policy.describe()["field_types"]["documentID"], "String")

    def test_no_coercion(self):
        for key, value in (
            ("signedByBoth", 1),
            ("signedByBoth", "true"),
            ("documentID", 12),
            ("documentID", False),
            ("documentID", " "),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                self.history = read(ROOT / "history.json")
                self.history[-1]["values"][key] = value
                self.decision()

    def test_ids_are_exact(self):
        self.history[-1]["values"]["documentID"] = "sup-42-r3"
        self.assertEqual(self.decision()["status"], "BLOCKED")

    def test_string_looks_like_a_number(self):
        self.history[0]["values"]["effectiveAgreement"] = "0012"
        self.history[-1]["values"]["documentID"] = "12"
        self.assertEqual(self.decision()["status"], "BLOCKED")

    def test_string_schema_and_boolean(self):
        validator = Draft202012Validator(schema(self.policy, "history"))
        validator.validate(self.history)
        self.history[1]["values"]["signedByBoth"] = 1
        with self.assertRaises(ValidationError):
            validator.validate(self.history)

    def test_field_type_mismatch(self):
        with self.assertRaisesRegex(ValueError, "is String, input expects Integer"):
            Policy(
                MODEL.replace("attribute documentID : String", "attribute documentID : Integer")
                .replace("in effectiveAgreement : String", "in effectiveAgreement : Integer")
                .replace("in documentID : String", "in documentID : Integer")
            )

    def test_boolean_completion(self):
        root = ROOT.parent / "delivery"
        policy = Policy(
            (root / "policy.sysml")
            .read_text()
            .replace("acceptedInFull : Integer", "acceptedInFull : Boolean")
            .replace("acceptedInFull == 1", "acceptedInFull == true")
        )
        events = read(root / "history.json")[:9]
        events[5]["basis"] = policy.replay(events[:5], "2026-06-01")["decisions"]["PlaceOrder"][
            "basis"
        ]
        events[7]["evidence"]["acceptedInFull"]["value"] = False
        events[8]["evidence"]["acceptedInFull"]["value"] = True
        self.assertEqual(
            policy.replay(events, "2026-06-03")["obligations"]["CheckDelivery@buy"]["status"],
            "FULFILLED",
        )
