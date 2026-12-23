"""A small in-memory frontend proves the runtime works without a SysML engine."""

import unittest

from institutional import Policy
from institutional.checks import Verdict
from institutional.domain import Decision, Rule
from institutional.frontend import Program
from institutional.records import fingerprint


class FixtureFrontend:
    def lower(self, source):
        rule = Rule("Review::Threshold", "Guard", ("count",))
        decision = Decision("Review", "Check count", "Lead", "Team lead", (), (rule,))
        return Program(
            fingerprint(source),
            (decision,),
            {"count": "register"},
            {},
            {},
            {"Lead": "Team lead"},
            self,
        )

    def evaluate(self, symbol, arguments):
        if symbol != "Review::Threshold":
            raise ValueError("Unknown predicate")
        return Verdict(arguments["count"] >= 2, "fixture", "Requires two entries")


class FrontendTests(unittest.TestCase):
    def test_alternate_frontend(self):
        policy = Policy("fixture", frontend=FixtureFrontend())
        facts = {"count": {"source": "register", "value": 1, "version": "a"}}
        self.assertEqual(policy.compile(facts, {})["decisions"]["Review"]["status"], "BLOCKED")
        facts["count"]["value"] = 2
        row = policy.compile(facts, {})["decisions"]["Review"]
        self.assertEqual(row["status"], "REVIEW")
        self.assertEqual(row["checks"][0]["engine"], "fixture")

    def test_inspection_cannot_rewrite_policy(self):
        policy = Policy("fixture", frontend=FixtureFrontend())
        details = policy.describe()
        details["sources"]["count"] = "external"
        details["roles"]["Lead"] = "Other"
        self.assertEqual(policy.sources["count"], "register")
        self.assertEqual(policy.roles["Lead"], "Team lead")
        with self.assertRaises(TypeError):
            policy.sources["count"] = "external"

    def test_conflicting_predicate_ids(self):
        from dataclasses import replace

        class Conflicting(FixtureFrontend):
            def lower(self, source):
                program = super().lower(source)
                other = replace(
                    program.decisions[0],
                    name="Other",
                    rules=(Rule("Review::Threshold", "Assumption", ("count",)),),
                )
                return replace(program, decisions=(*program.decisions, other))

        with self.assertRaisesRegex(ValueError, "conflicting predicate"):
            Policy("fixture", frontend=Conflicting())

    def test_permits_require_exclusive_local_guard(self):
        from dataclasses import replace

        from institutional.domain import ExceptionPermit, Mandate, Team

        class Shared(FixtureFrontend):
            def lower(self, source):
                program = super().lower(source)
                (subject,) = program.decisions
                (guard,) = subject.rules
                approval = Decision(
                    "Authorize",
                    "Exception",
                    "Controller",
                    "Finance",
                    (),
                    (Rule("Authorize::Limit", "Guard", ("count",)),),
                )
                peer = replace(subject, name="Peer")
                if source == "inherited":
                    subject = replace(subject, rules=())
                    peer = replace(
                        peer,
                        rules=(Rule("Peer::Limit", "Guard", ("count",)),),
                        owner="Controller",
                        reviewer="Finance",
                    )
                items = (subject, approval, peer)
                return replace(
                    program,
                    decisions=items,
                    roles={"Lead": "Team lead", "Controller": "Finance"},
                    permits=(ExceptionPermit("Emergency", "Review", guard.symbol, "Authorize"),),
                    mandates={d.name: Mandate(d.name + "Seat", d.name, 1, 1, 1) for d in items},
                    teams={"Operations": Team("Operations", "Operations", None, (guard,))}
                    if source == "inherited"
                    else {},
                    role_teams={"Lead": "Operations"} if source == "inherited" else {},
                )

        for source, reason in [("inherited", "local Guard"), ("shared", "shared guard")]:
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, reason):
                Policy(source, frontend=Shared())
