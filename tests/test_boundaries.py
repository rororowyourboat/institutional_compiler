import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from institutional import Policy, read
from institutional.checks import Verdict, check
from institutional.domain import Rule
from institutional.events import parse

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class BoundaryTests(unittest.TestCase):
    def test_packet_isolated_from_mutable_inputs(self):
        facts = read(EXAMPLES / "baseline.json")
        approvals = read(EXAMPLES / "approvals.json")
        packet = Policy.from_path(EXAMPLES / "investment.sysml").compile(facts, approvals)
        facts["demandGrowthPct"]["value"] = 0
        approvals["Expansion"]["reviewer"] = "new reviewer"
        row = packet["decisions"]["Expansion"]
        self.assertEqual(row["evidence"]["demandGrowthPct"]["value"], 20)
        self.assertNotEqual(row["recorded_approval"]["reviewer"], "new reviewer")

    def test_nested_history_isolated(self):
        records = read(EXAMPLES / "lifecycle/history.json")
        packet = Policy.from_path(EXAMPLES / "lifecycle").replay(records, "2026-03-05")
        records[-1]["evidence"]["healthyMinutes"]["value"] = 0
        attempts = packet["obligations"]["VerifyRollout@second"]["attempts"]
        self.assertEqual(attempts[-1]["evidence"]["healthyMinutes"]["value"], 42)

    def test_reject_ambiguous_actor_ids(self):
        for actor in ("Alex ", " Alex", "A\u200blex", "A\nlex", "Rene\u0301"):
            with self.subTest(actor=actor), self.assertRaisesRegex(ValueError, "invalid actor"):
                list(
                    parse(
                        [
                            dict(
                                id="a",
                                kind="grant",
                                at="2026-01-01",
                                decision="Deploy",
                                actor=actor,
                                until="2026-01-02",
                            )
                        ]
                    )
                )

    def test_invalid_number(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "facts.json"
            for symbol in ("NaN", "Infinity", "-Infinity"):
                path.write_text('{"value":' + symbol + "}")
                with self.assertRaisesRegex(ValueError, "Invalid JSON number"):
                    read(path)

    def test_evaluator_cannot_return_truthy_numbers(self):
        class Broken:
            def evaluate(self, symbol, arguments):
                return Verdict(1, "fixture", "invalid")

        with self.assertRaisesRegex(ValueError, "invalid evaluator verdict"):
            check(
                Rule("Review", "Guard", ("x",)),
                {"x": {"value": 3, "source": "contract"}},
                {"x": "contract"},
                Broken(),
            )

    def test_profile_rejects_silently_ignored_shapes(self):
        base = (EXAMPLES / "release.sysml").read_text()
        for old, new in (
            ("part def Deploy", "abstract part def Deploy"),
            ("attribute failedTests : Integer;", "attribute failedTests : Integer[0..*];"),
            ("attribute failedTests : Integer;", "attribute failedTests : Integer = 12;"),
            ("in failedTests : Integer;", "in failedTests : Integer[0..1];"),
            ("ref part :>> owner : ReleaseManager;", "ref part :>> owner : ReleaseManager[0..*];"),
        ):
            with self.subTest(new=new), self.assertRaises(ValueError):
                Policy(base.replace(old, new))
        with self.assertRaisesRegex(ValueError, "reserved"):
            Policy(base + "\npackage Institutional {part def Hidden;}")

    def test_unevaluable_predicate_stays_unknown(self):
        model = (EXAMPLES / "release.sysml").read_text()
        p = Policy(model.replace("executedTests > 0 and failedTests == 0", ""))
        row = p.compile(read(EXAMPLES / "release.json"), {})["decisions"]["Deploy"]
        self.assertEqual(row["status"], "UNKNOWN")
        self.assertIsNone(row["basis"])
