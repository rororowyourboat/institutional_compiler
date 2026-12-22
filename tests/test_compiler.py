import json
import unittest
from pathlib import Path

from compiler import Policy, read, unique

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
SOURCE = (EXAMPLES / "investment.sysml").read_text()


class DecisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = Policy(SOURCE)

    def setUp(self):
        self.facts = read(EXAMPLES / "baseline.json")
        self.approvals = read(EXAMPLES / "approvals.json")

    def report(self):
        return self.policy.compile(self.facts, self.approvals)["decisions"]

    def test_baseline(self):
        packet = self.policy.compile(self.facts, self.approvals)
        self.assertEqual(packet["format"], "institutional-packet/1")
        self.assertEqual(packet["profile"], "snapshot")
        self.assertEqual(packet["attention"], [])
        self.assertEqual([d["status"] for d in packet["decisions"].values()], ["CURRENT"] * 3)

    def test_impact(self):
        packet = self.policy.compile(read(EXAMPLES / "revised.json"), self.approvals, self.facts)
        d = packet["decisions"]
        self.assertFalse(d["Financing"]["affected"])
        self.assertEqual(d["Financing"]["status"], "CURRENT")
        self.assertEqual(d["Expansion"]["status"], "BLOCKED")
        self.assertEqual(d["Hiring"]["status"], "WAITING")
        self.assertEqual(d["Hiring"]["affected_by"], ["Expansion"])
        self.assertEqual(packet["attention"], ["Expansion"])
        change = d["Expansion"]["changes"]["demandGrowthPct"]
        self.assertEqual([change[k]["value"] for k in ("before", "after")], [20, 5])

    def test_missing(self):
        del self.facts["feasibleUnits"]
        row = self.report()["Expansion"]
        self.assertEqual(row["status"], "UNKNOWN")
        self.assertIsNone(row["basis"])

    def test_stale_approval_even_on_pass_and_downstream_reapproval(self):
        self.facts["demandGrowthPct"]["version"] = "4"
        row = self.report()["Expansion"]
        self.assertEqual(row["status"], "REVIEW")
        self.approvals["Expansion"]["basis"] = row["basis"]
        self.assertEqual(self.report()["Hiring"]["status"], "REVIEW")

    def test_threshold_uses_model(self):
        self.facts["demandGrowthPct"]["value"] = 15
        self.assertEqual(self.report()["Expansion"]["status"], "REVIEW")
        policy = Policy(SOURCE.replace(">= 15", ">= 16"))
        self.assertEqual(
            policy.compile(self.facts, {})["decisions"]["Expansion"]["status"], "BLOCKED"
        )

    def test_no_approval(self):
        self.assertEqual(self.policy.compile(self.facts, {})["attention"], ["Financing"])

    def test_wrong_role(self):
        self.approvals["Financing"]["role"] = "Other"
        self.assertEqual(self.report()["Financing"]["status"], "REVIEW")
        self.assertEqual(self.report()["Hiring"]["status"], "WAITING")

    def test_unexpected_input(self):
        self.facts["invented"] = {}
        with self.assertRaisesRegex(ValueError, "Undeclared"):
            self.report()

    def test_invalid_scalar(self):
        for value in (True, 1.1, "20", 2**53):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "integer"):
                self.facts["demandGrowthPct"]["value"] = value
                self.report()

    def test_duplicate_key(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            json.loads('{"a":1,"a":2}', object_pairs_hook=unique)

    def test_invalid_sysml(self):
        with self.assertRaises(ValueError):
            Policy("part def Broken {")

    def test_cycle(self):
        with self.assertRaisesRegex(ValueError, "cycle"):
            Policy(
                SOURCE.replace(
                    "part def Financing :> Decision {",
                    "part def Financing :> Decision { ref part loopBack : Hiring;",
                )
            )

    def test_unsupported_type(self):
        with self.assertRaisesRegex(ValueError, "Integer"):
            Policy(SOURCE.replace("in demandGrowthPct : Integer", "in demandGrowthPct : Real"))


class CommandTests(unittest.TestCase):
    def run_compiler(self, facts, *options):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO

        from compiler import main

        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(
                [
                    str(EXAMPLES / "investment.sysml"),
                    str(EXAMPLES / facts),
                    "--approvals",
                    str(EXAMPLES / "approvals.json"),
                    *options,
                ]
            )
        return code, out.getvalue(), err.getvalue()

    def test_status_and_output_contract(self):
        code, text, err = self.run_compiler("baseline.json")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("Needs attention: none", text)
        code, text, err = self.run_compiler(
            "revised.json", "--json", "--previous", str(EXAMPLES / "baseline.json")
        )
        self.assertEqual((code, err), (1, ""))
        report = json.loads(text)
        self.assertEqual(report["attention"], ["Expansion"])
        row = report["decisions"]["Expansion"]
        failed = [check["rule"] for check in row["checks"] if check["outcome"] == "FAIL"]
        self.assertEqual(failed, ["Expansion::DemandFloor"])
        self.assertEqual(row["role"], "Investment committee")

    def test_invalid_input_has_no_packet(self):
        code, text, err = self.run_compiler("investment.sysml", "--json")
        self.assertEqual((code, text), (2, ""))
        self.assertIn("Compilation failed", err)
