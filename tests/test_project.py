import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator, ValidationError

from institutional import Policy, read
from institutional.cli import main
from institutional.schema import schema

ROOT = Path(__file__).resolve().parents[1] / "examples"


def run(*args):
    out, err = StringIO(), StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


class ProjectTests(unittest.TestCase):
    def test_new_project(self):
        with TemporaryDirectory() as folder:
            target = str(Path(folder) / "team expenses")
            self.assertEqual(run("init", target)[0], 0)
            code, out, err = run(target, "--as-of", "2026-01-01", "--json")
            self.assertEqual((code, err), (1, ""))
            self.assertEqual(json.loads(out)["decisions"]["Spend"]["status"], "REVIEW")
            path = Path(target) / "history.json"
            path.write_text("my changes")
            self.assertEqual(run("init", target)[0], 2)
            self.assertEqual(path.read_text(), "my changes")

    def test_compatibility(self):
        policy = Policy((ROOT / "investment.sysml").read_text())
        for mode, file in [("facts", "baseline.json"), ("approvals", "approvals.json")]:
            definition = schema(policy, mode)
            Draft202012Validator.check_schema(definition)
            Draft202012Validator(definition).validate(read(ROOT / file))

    def test_event_contracts(self):
        for project in (
            "lifecycle",
            "staffing",
            "procurement",
            "teams",
            "delivery",
            "corroboration",
        ):
            folder = ROOT / project
            code, out, err = run(str(folder), "--schema", "history")
            self.assertEqual((code, err), (0, ""))
            definition = json.loads(out)
            Draft202012Validator.check_schema(definition)
            validator = Draft202012Validator(definition)
            history = read(folder / "history.json")
            validator.validate(history)
            history[0]["values"]["unexpected"] = 0
            with self.assertRaises(ValidationError):
                validator.validate(history)

    def test_conflicting_cli_options(self):
        project = str(ROOT / "lifecycle")
        for options in (
            ["--timeline"],
            ["--schema", "facts"],
            ["--since", "2026-03-04"],
            ["--inspect", "--as-of", "2026-03-05"],
            ["--as-of", "2026-03-04", "--since", "2026-03-05"],
        ):
            with self.subTest(options=options):
                code, out, err = run(project, *options)
                self.assertEqual((code, out), (2, ""))
                self.assertIn("Compilation failed", err)

    def test_explicit_modules(self):
        policy = Policy.from_path(ROOT / "teams")
        self.assertEqual(policy.decisions["Ship"].owner, "ReleaseLead")
        self.assertIn("Payments", policy.teams)

    def test_manifest_failure_modes(self):
        from institutional.project import load_source

        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "demo.sysml").write_text("// first")
            for invalid in (
                'modules = ["../bad.sysml"]',
                'modules = ["/tmp/file.sysml"]',
                'modules = ["demo.sysml","./demo.sysml"]',
                'modules = ["paper.txt"]',
                "modules = []",
                "models = []",
            ):
                (root / "institution.toml").write_text(invalid)
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    load_source(root)
