import unittest

from sandbox.builder import simulate_graph


def graph():
    return [
        dict(id="n1", type="team", name="Leadership", parent=""),
        dict(id="n2", type="team", name="Recruiting", parent="n1"),
        dict(id="n3", type="role", name="Head", team="n2", staffed=True),
        dict(id="n4", type="evidence", name="Budget", value=100),
        dict(id="n5", type="decision", name="Fund", owner="n3", approve=True, requires=[]),
        dict(
            id="n6",
            type="rule",
            name="Minimum",
            input="n4",
            target="n1",
            op=">=",
            threshold=90,
            effect="Guard",
        ),
        dict(id="n7", type="decision", name="Hire", owner="n3", approve=True, requires=["n5"]),
    ]


class BuilderTests(unittest.TestCase):
    def test_inherited(self):
        nodes = graph()
        result = simulate_graph(nodes)
        self.assertEqual(result["issues"], [])
        self.assertEqual(result["decisions"]["n7"]["status"], "CURRENT")
        nodes[3]["value"] = None
        self.assertEqual(simulate_graph(nodes)["decisions"]["n7"]["status"], "UNKNOWN")
        nodes[1]["parent"] = ""
        self.assertNotIn("decisions", simulate_graph(nodes))

    def test_chain(self):
        nodes = graph()
        nodes[4]["approve"] = False
        r = simulate_graph(nodes)
        self.assertEqual(r["decisions"]["n5"]["status"], "REVIEW")
        self.assertEqual(r["decisions"]["n7"]["status"], "WAITING")
        nodes[2]["staffed"] = False
        self.assertIn("vacant", simulate_graph(nodes)["issues"][0]["message"])

    def test_cycles(self):
        nodes = graph()
        nodes[0]["parent"] = "n2"
        nodes[4]["requires"] = ["n7"]
        self.assertEqual(len(simulate_graph(nodes)["issues"]), 2)

    def test_isolation(self):
        nodes = graph()
        nodes[0]["name"] = 'Danger"; }'
        self.assertNotIn("Danger", simulate_graph(nodes)["source"])
        nodes[5]["op"] = ">= 1 }"
        self.assertNotIn("source", simulate_graph(nodes))
        nodes[0]["id"] = "bad"
        with self.assertRaises(ValueError):
            simulate_graph(nodes)

    def test_advice_and_prohibition(self):
        nodes = graph()
        nodes.append(
            dict(
                nodes[5],
                id="n8",
                target="n5",
                name="Caution",
                effect="Convention",
                op="<",
                threshold=-1,
            )
        )
        r = simulate_graph(nodes)
        self.assertEqual(r["decisions"]["n5"]["status"], "CURRENT")
        self.assertEqual(r["issues"][0]["severity"], "warning")
        nodes[-1].update(effect="Prohibition", op=">=")
        r = simulate_graph(nodes)
        self.assertEqual(r["decisions"]["n5"]["status"], "BLOCKED")
        self.assertEqual(r["decisions"]["n7"]["status"], "WAITING")

    def test_generated_case_round_trips(self):
        from institutional import Policy
        from sandbox.model import DATE

        model = simulate_graph(graph())
        packet = Policy(model["source"]).replay(model["history"], DATE)
        self.assertEqual(packet["decisions"], model["decisions"])

    def test_bad_graphs(self):
        for index, patch in [
            (2, dict(team="")),
            (4, dict(requires=["n1"])),
            (3, dict(value=False)),
            (5, dict(input="n17")),
            (5, dict(effect="Convention")),
        ]:
            nodes = graph()
            nodes[index].update(patch)
            self.assertNotIn("decisions", simulate_graph(nodes))
