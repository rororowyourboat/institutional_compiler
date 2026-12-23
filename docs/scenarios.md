# Executable policy examples

Use examples to capture what the team believes the policy should do. Ask the person who owns the decision for a case that must pass, a case that must block and one where the facts are incomplete. Write down the expected status before running the compiler.

```sh
uv run ic test examples/teams
uv run just cases
```

Each lifecycle project can keep a `cases.json` array alongside its policy and history. The following case branches from the [Payments history](../examples/teams/history.json) immediately after the test results and adds a synthetic freeze. It leaves every original record untouched.

```json
[
  {
    "name": "A freeze applies to Payments",
    "as_of": "2026-05-01",
    "through": "tests",
    "append": [
      {
        "id": "freeze",
        "kind": "observe",
        "at": "2026-05-01",
        "source": "schedule",
        "version": "2",
        "values": {"freezeActive": 1, "onCallCount": 2}
      }
    ],
    "expect": {
      "decisions": {"Ship": "BLOCKED"},
      "rules": {"Ship/Engineering::Freeze": "FAIL"}
    }
  }
]
```

Each case has a unique name, an inclusive cutoff and at least one expectation. The optional `through` event selects an inclusive history prefix, useful for checking an intermediate state on a busy day. Optional `append` events must follow that prefix chronologically and fall within the cutoff. Branch before affected approvals if the scenario changes evidence. Real approval records for a different basis will correctly fail replay.

You can assert selected `decisions`, `obligations`, `rules` or `conventions`. A rule key combines its consumer and qualified rule ID. This disambiguates the same team or shared resource rule evaluated for different decisions. The optional `attention` array checks the entire outstanding queue without depending on its order. Unmentioned fields are ignored.

`ic test` exits 0 when all expectations match, 1 on a mismatch and 2 for invalid projects, scenarios or histories. A blocked decision can be the correct outcome. Use `--json` for machine-readable differences. The command does not issue approvals, modify records or send anything to external systems.

## Review the tests as policy

A team can start with the [checked-in cases](../examples/teams/cases.json). Ask a reviewer to challenge the expected outcomes, especially exceptions, personnel changes and duty deadlines. A passing suite establishes agreement with those examples. It cannot show that the examples cover all relevant obligations.

## Check for blind spots

```sh
uv run ic test examples/teams --coverage
uv run just coverage
```

The first command checks a single project. The second covers all seven included lifecycle projects. The supplier agreement cases show why this matters. A signed but superseded agreement fails the revision check and passes the signature check. An unsigned current revision produces the reverse pattern. Both decisions are BLOCKED.

The report separates outcomes the engine happened to see from outcomes a passing case explicitly asserted. For example, checking a final BLOCKED status does not establish which of two failing rules the test was intended to cover. Assert the named rule as well. A failed scenario earns no assertion coverage.

For each decision rule and convention the report asks whether the suite exercised a satisfied condition, an unsatisfied one and an unknown result. Pending permits, authorized exceptions and explained departures all preserve an unsatisfied predicate. Coverage uses case cutoffs. It does not inspect every intermediate event, prove expressions exhaustive, measure completion-rule coverage or establish that the model contains every required rule. Coverage gaps are advisory.

## Independent fixture check

`uv run just matrix` exercises the Payments model directly through OpenSysML. Each of six inputs has three representative states, including missing evidence. An independent Python expectation checks the five predicates across all 729 combinations. This is a finite regression test for the checked-in fixture. It covers neither every possible integer nor the team's authority transitions.
