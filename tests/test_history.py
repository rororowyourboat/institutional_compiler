import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path

from institutional.checks import Verdict, check
from institutional.cli import main
from institutional.domain import Rule
from institutional.history import replay
from institutional.policy import Policy
from institutional.records import read

ROOT = Path(__file__).resolve().parents[1] / "examples" / "lifecycle"
MODEL = (ROOT / "policy.sysml").read_text()
EVENTS = read(ROOT / "history.json")
TASK = "VerifyRollout@second"


def event(kind, **data):
    return dict(kind=kind, id="extra", at="2026-03-03", **data)


class HistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = Policy(MODEL)

    def setUp(self):
        self.events = deepcopy(EVENTS)

    def packet(self, day=5):
        return replay(self.policy, self.events, f"2026-03-{day:02}")

    def deploy(self, day=5):
        return self.packet(day)["decisions"]["Deploy"]

    def test_end_to_end(self):
        for day, decision, duty in [
            (1, "REVIEW", None),
            (2, "CURRENT", "OPEN"),
            (3, "CURRENT", "OPEN"),
            (4, "CURRENT", "OVERDUE"),
            (5, "CURRENT", "LATE"),
            (6, "CURRENT", "LATE"),
            (7, "UNKNOWN", "LATE"),
        ]:
            with self.subTest(day=day):
                packet = self.packet(day)
                self.assertEqual(packet["decisions"]["Deploy"]["status"], decision)
                self.assertEqual(packet["obligations"].get(TASK, {}).get("status"), duty)
                self.assertEqual(TASK in packet["attention"], duty in ("OPEN", "OVERDUE"))

    def test_cutoff_does_not_leak_future_events(self):
        before = self.packet(2)
        self.assertEqual(before["profile"], "lifecycle")
        self.events = self.events[:8]
        self.assertEqual(before, self.packet(2))
        self.assertEqual(before["obligations"][TASK]["attempts"], [])

    def test_ineligible_inputs(self):
        for key, value, kind in [
            ("criticalIncidents", 1, "Counterevidence"),
            ("freezeActive", 1, "Prohibition"),
            ("onCallEngineers", 1, "Capability"),
            ("availableSlots", 1, "ResourceLimit"),
            ("failedTests", 1, "Claim"),
        ]:
            with self.subTest(key=key):
                self.events = deepcopy(EVENTS[:5])
                self.events[int(key != "failedTests")]["values"][key] = value
                row = self.deploy()
                self.assertEqual(row["status"], "BLOCKED")
                self.assertEqual(
                    [c["kind"] for c in row["checks"] if c["outcome"] == "FAIL"], [kind]
                )
                self.assertIsNone(row["basis"])

    def test_invalid_approval(self):
        self.events[5]["basis"] = "wrong"
        with self.assertRaisesRegex(ValueError, "first: .*basis"):
            self.packet()

    def test_vote_requires_live_authority(self):
        self.events[2]["until"] = "2026-03-01"
        with self.assertRaisesRegex(ValueError, "active grant"):
            self.packet()

    def test_independent_quorum(self):
        for grant in ("seat1", "seat2", "cover"):
            self.events = deepcopy(EVENTS[:7])
            self.events.append(
                event("approve", grant=grant, basis=EVENTS[5]["basis"], rationale="yes")
            )
            with self.assertRaisesRegex(ValueError, "independent"):
                self.packet()

    def test_actor_cannot_vote_twice_through_delegation(self):
        self.events[4]["actor"] = "Ari"
        with self.assertRaisesRegex(ValueError, "independent"):
            self.packet()

    def test_expiring_delegation(self):
        self.events[4]["until"] = "2026-03-02"
        self.assertEqual(self.deploy(2)["status"], "CURRENT")
        self.assertEqual(self.deploy(3)["status"], "REVIEW")

    def test_vote_expiry_inclusive(self):
        policy = Policy(MODEL.replace("validDays = 7", "validDays = 2"))
        basis = replay(policy, self.events[:5], "2026-03-01")["decisions"]["Deploy"]["basis"]
        for vote in self.events[5:7]:
            vote["basis"] = basis
        self.policy = policy
        self.assertEqual(self.deploy(3)["status"], "CURRENT")
        self.assertEqual(self.deploy(4)["status"], "REVIEW")

    def test_no_duty_erasure(self):
        for item in (
            event("revoke", grant="seat2", rationale="offboard"),
            event("withdraw", vote="first", rationale="changed mind"),
        ):
            self.events = deepcopy(EVENTS[:7]) + [item]
            self.assertEqual(self.deploy()["status"], "REVIEW")
            self.assertEqual(self.packet()["obligations"][TASK]["status"], "OVERDUE")

    def test_partial_updates_invalidate_omitted_fields(self):
        self.events = self.events[:7] + [
            event("observe", source="ci", version="18", values={"passedTests": 160})
        ]
        row = self.deploy()
        self.assertEqual(row["status"], "UNKNOWN")
        self.assertNotIn("failedTests", row["evidence"])

    def test_version_reuse_rejected(self):
        self.events = self.events[:7] + [
            event("observe", source="ci", version="17", values={"passedTests": 160})
        ]
        with self.assertRaisesRegex(ValueError, "already recorded"):
            self.packet()

    def test_revised_passing_evidence_requires_new_votes(self):
        self.events = self.events[:7] + [
            event("observe", source="ci", version="18", values=EVENTS[0]["values"])
        ]
        self.assertEqual(self.deploy()["status"], "REVIEW")
        self.assertEqual(len(self.packet()["obligations"]), 1)

    def test_completion_requires_evidence(self):
        self.events[-1]["evidence"]["healthyMinutes"]["source"] = "self"
        row = self.packet()["obligations"][TASK]
        self.assertEqual(row["status"], "OVERDUE")
        self.assertEqual(row["attempts"][-1]["checks"][0]["outcome"], "UNKNOWN")

    def test_timely_fulfillment(self):
        self.events = self.events[:-1]
        self.events[-1]["evidence"]["healthyMinutes"]["value"] = 30
        self.assertEqual(self.packet()["obligations"][TASK]["status"], "FULFILLED")
        self.assertFalse(self.packet()["attention"])

    def test_invalid_history(self):
        for item in [
            event("other"),
            event("observe", source="ci", values={"passedTests": True}, version="new"),
            event("delegate", grant="cover", actor="Chris", until="2026-03-04"),
            event("delegate", grant="seat2", actor="Chris", until="2026-04-01"),
            event("withdraw", vote="bad", rationale="invalid"),
            dict(EVENTS[0]),
            dict(EVENTS[0], id="new"),
            dict(event("grant"), unexpected=True),
        ]:
            self.events = deepcopy(EVENTS[:7]) + [item]
            with self.subTest(item=item), self.assertRaises(ValueError):
                self.packet()

    def test_snapshot_cannot_bypass_mandate(self):
        with self.assertRaisesRegex(ValueError, "requires --history"):
            self.policy.compile({}, {})

    def test_model_errors(self):
        for old, new in [
            ("quorum = 2", "quorum = 0"),
            ("dueDays = 1", "dueDays = -1"),
            (" :> Completion", " :> Claim"),
            ("responsible : Operations", "responsible : Pipeline"),
            ("subjectDecision : Deploy", "subjectDecision : Board"),
        ]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                Policy(MODEL.replace(old, new))

    def test_retraction(self):
        self.events = self.events[:7] + [
            event("retract", source="ci", version="17", rationale="bad test results")
        ]
        self.assertEqual(self.deploy()["status"], "UNKNOWN")
        self.assertEqual(self.packet()["obligations"][TASK]["status"], "OVERDUE")

    def test_assignment(self):
        self.events[7]["role"] = "Board"
        with self.assertRaisesRegex(ValueError, "responsible role"):
            self.packet()
        self.events[7]["role"] = "Operations"
        self.events[-1]["actor"] = "Someone else"
        with self.assertRaisesRegex(ValueError, "active assignment"):
            self.packet()

    def test_no_reuse_of_receipts(self):
        self.events[-1]["evidence"]["healthyMinutes"]["version"] = "17a"
        with self.assertRaisesRegex(ValueError, "already been used"):
            self.packet()

    def test_objection_supersedes_quorum_until_withdrawn(self):
        self.events = self.events[:7] + [
            dict(event("grant", decision="Deploy", actor="Lee", until="2026-03-15"), id="seat3"),
            event("object", grant="seat3", basis=EVENTS[5]["basis"], rationale="Investigate"),
        ]
        self.assertEqual(self.deploy()["status"], "BLOCKED")
        self.events.append(dict(event("withdraw", vote="extra", rationale="Resolved"), id="clear"))
        self.assertEqual(self.deploy()["status"], "CURRENT")
        self.assertEqual(len(self.packet()["obligations"]), 1)

    def test_objection_expiry_triggers_duty_without_later_events(self):
        self.events = (
            self.events[:5]
            + [
                dict(
                    event("grant", decision="Deploy", actor="Lee", until="2026-03-02"),
                    id="seat3",
                    at="2026-03-01",
                ),
                dict(
                    event("object", grant="seat3", basis=EVENTS[5]["basis"], rationale="Hold"),
                    at="2026-03-01",
                ),
            ]
            + self.events[5:7]
        )
        self.assertEqual(self.deploy(2)["status"], "BLOCKED")
        row = self.packet(5)["obligations"]["VerifyRollout@clock:2026-03-03"]
        self.assertEqual(row["opened"], "2026-03-03")
        self.assertEqual(row["status"], "OVERDUE")

    def test_predicate_cache_is_scoped_to_one_replay(self):
        from unittest.mock import patch

        with patch.object(
            self.policy.evaluator, "evaluate", wraps=self.policy.evaluator.evaluate
        ) as evaluate:
            self.packet()
            self.assertEqual(evaluate.call_count, 7)
            self.packet()
            self.assertEqual(evaluate.call_count, 14)

    def test_cli(self):
        for day, code in [("2026-03-04", 1), ("2026-03-05", 0), ("2026-02-30", 2)]:
            out, err = StringIO(), StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                result = main(
                    [
                        str(ROOT / "policy.sysml"),
                        "--history",
                        str(ROOT / "history.json"),
                        "--as-of",
                        day,
                        "--json",
                    ]
                )
            self.assertEqual(result, code)
            if code == 2:
                self.assertFalse(out.getvalue())
                self.assertIn("Invalid date", err.getvalue())
            else:
                self.assertEqual(json.loads(out.getvalue())["as_of"], day)


class EvaluatorTests(unittest.TestCase):
    def test_indeterminate_negative_does_not_pass(self):
        class Indeterminate:
            def evaluate(self, symbol, arguments):
                return Verdict(None, "test", "no result")

        result = check(
            Rule("Freeze", "Prohibition", ("flag",)),
            {"flag": {"source": "ops", "value": 0}},
            {"flag": "ops"},
            Indeterminate(),
        )
        self.assertEqual(result["outcome"], "UNKNOWN")
