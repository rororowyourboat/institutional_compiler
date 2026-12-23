"""Keep the static explorer aligned with the executable examples."""

import json
import unittest

from scripts.build_explorer import CASES, ROOT, export


class ExplorerTests(unittest.TestCase):
    def test_export_matches_replay(self):
        source = (ROOT / "site/examples.js").read_text(encoding="utf-8")
        frames = json.loads(source.split("const examples = ", 1)[1].removesuffix(";\n"))
        self.assertEqual(set(frames), set(CASES))
        for key in CASES:
            with self.subTest(example=key):
                actual = json.loads(json.dumps(export(key)))
                self.assertEqual(frames[key], actual, "Regenerate with uv run just site-data")
