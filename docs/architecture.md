# Architecture and extension guide

The public entry point is `institutional.Policy`. Construct a policy once per revision and evaluate many snapshots or histories. Each replay builds its own state. Keep the source, library versions and original input records for audit.

## Follow a decision through the compiler

| Pass | Input and output | Implementation |
| --- | --- | --- |
| Resolve | One file or an ordered project becomes SysML text | [project.py](../institutional/project.py) |
| Lower | OpenSysML resolves specializations and produces typed declarations and a predicate evaluator | [sysml.py](../institutional/sysml.py), [domain.py](../institutional/domain.py) |
| Link | Bind inherited rules, roles, evidence, shared capacity and conditional dependencies. Reject invalid references and cycles | [linker.py](../institutional/linker.py), [teams.py](../institutional/teams.py), [exceptions.py](../institutional/exceptions.py) |
| Bind and check | Classify evidence issues and evaluate positive or negative predicates | [rules.py](../institutional/rules.py), [checks.py](../institutional/checks.py) |
| Authorize | Assess a role record or classify eligible votes against each decision basis | [authority.py](../institutional/authority.py) |
| Replay | Advance calendar boundaries and apply trusted events in order | [events.py](../institutional/events.py), [history.py](../institutional/history.py) |
| Track | Create, assign and verify outstanding obligations | [obligations.py](../institutional/obligations.py) |
| Query | Trace blockers, compare packets, calculate impact or export input contracts | [explain.py](../institutional/explain.py), [analysis.py](../institutional/analysis.py), [schema.py](../institutional/schema.py) |
| Present | Render Markdown or JSON, enforce CLI modes and exit codes | [render.py](../institutional/render.py), [cli.py](../institutional/cli.py) |

The dependency graph contains a node per decision. Ordinary references create mandatory edges. Permit decisions create potential edges for cycle checking, activated only by a failed, eligible Guard. Sharing a team policy or a resource check shares a constraint without introducing a prerequisite. An obligation reference contributes an edge to its triggering decision and a separate completion check. Obligation instances live outside the graph. They keep their original trigger basis across later invalidation.

## Use the Python API

```python
from pathlib import Path
from institutional import Policy, compare, explain, impact, read, render

project = Path("examples/lifecycle")
policy = Policy.from_path(project)
events = read(project / "history.json")
before = policy.replay(events, "2026-03-04")
after = policy.replay(events, "2026-03-05")
print(impact(policy, "source:ci"))
print(explain(before, "VerifyRollout@second"))
print(compare(before, after))
print(render(after))
```

For the original snapshot profile, use `Policy.from_path("examples/investment.sysml")` and `policy.compile(facts, approvals, previous=None)`. Both paths return review packets. `compiler.py` remains a compatibility entry point. The installable package exports the same Policy class.

## Compare a proposed policy

Use `institutional.trial(baseline, proposal, events, as_of)` for two lifecycle Policy objects. The [trial pass](../institutional/trial.py) uses the original replay to recover observations and recomputes decision checks under both models. The [worked example](teams.md#try-a-rule-change-before-adopting-it) describes its limits. Use `compare` on two independently valid packets for a broader comparison of decisions and duties.

## Organize a larger institution

Use a directory with `policy.sysml` and `history.json`. For a split policy, add an [institution.toml](../examples/teams/institution.toml) manifest. Its ordered `modules` list replaces the default policy file. Only listed, distinct .sysml files inside the project are read. Each fragment contributes to one shared namespace. The loader joins texts with one newline. Keep imports in an early module and names unique. The manifest deliberately avoids implicit discovery.

A team can now own [organizational rules](../examples/teams/modules/organization.sysml), maintain an [evidence contract](../examples/teams/modules/inputs.sysml) and review [release decisions](../examples/teams/modules/release.sysml) independently in Git. The combined policy revision still covers all of them. File paths alone do not change a revision when the resulting text is identical.

## Choose the smallest extension

**Domain policy.** Start with a model. A new approval role, dependency, threshold, advisory practice or completion rule usually needs only SysML and test fixtures. Add a failing and a passing case. Use `--inspect` and `--impact` to verify the links.

**Different input language or checker.** Implement the [Frontend](../institutional/frontend.py) protocol. Its `lower(source)` method returns a Program with declarations, a revision identifier and an Evaluator. The evaluator returns Verdict with true, false or unknown, engine name and a diagnostic. Pass the frontend to `Policy(source, frontend=adapter)`. See the [in-memory example](../tests/test_frontend.py). The adapter must use stable, globally unique predicate IDs, preserve the meaning of its inputs, and change its revision whenever semantics change. An evaluator must be deterministic and free of side effects. Replay caches by predicate and typed arguments within one run.

**Rule vocabulary.** The predicate catalog in `rules.py` assigns each constraint type a package, an effect and a reviewer remedy. The frontend resolves its qualified name, the linker checks permitted contexts, the checker interprets its polarity and the explanation pass reports its remedy. New effects need an explicit decision about missing evidence and whether the result can affect authority.

**New institutional primitive.** Define its SysML contract and immutable domain type. Add lowering and structural validation. Specify whether it changes eligibility, the approval basis, routing or only advice. Implement the smallest pass that consumes it and add packet, explanation and impact tests. Never let an unsupported construct disappear silently.

**Different governance policy.** The internal Authority protocol separates role matching from dated quorum. Changing whether transfers invalidate earlier approvals affects more than a vote count. Update authority event handling, expiry scheduling, status explanations and tests together. Authority strategies are internal implementation boundaries. The public constructor currently accepts a frontend.

**New event.** Add fields to the event grammar, update JSON Schema, validate references and dates, then update the appropriate projection. Add a cutoff test, an invalid transition test and a replay test. Check whether a clock transition can change the result without an external event.

## Reproducibility and scale

A snapshot revision covers the base library and model. Lifecycle policies also include the lifecycle library, organizational constructs add the organization library, and corroboration adds the assurance library. Exact text changes, including whitespace and documentation changes, can invalidate previous approvals. The key covers no compiler executable or engine version. Store those separately. Never edit history to manufacture a current vote after a policy change.

Replays retain one row per event or calendar tick, including decision statuses, reasons and bases. Obligation changes are sparse. Votes are indexed by decision and basis, and historical exclusions are calculated at the cutoff. The CLI still holds history and output in memory, re-evaluates the decision graph at each step and never promises exactly-once delivery to external systems.

`uv run just benchmark` uses synthetic data, one decision and an in-memory evaluator. It checks current status and the number of superseded votes. This isolates replay costs from parsing and OpenSysML service startup. Measure the actual workload before sizing an integration.

## Engineering checks

Run `uv run just lint`, `uv run just test` and `uv run just wheel`. The wheel bundles all four SysML packages and a project template. The tests use the real OpenSysML service plus a replaceable in-memory frontend. The JSON Schema validator and formatter are development dependencies.
