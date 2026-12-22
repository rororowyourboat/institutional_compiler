# A vocabulary for institutional decisions

Start with a specific action someone wants to authorize. For a software release, who can approve it? Which report counts? Could a build pass with zero tests executed? Which other decisions rely on that approval?

The [library](../library/Institutional.sysml) defines five abstract SysML v2 types. The compiler assigns institutional semantics to their relationships. This first profile covers decisions that depend on evidence and recorded authorization. Actual operations and their consequences remain outside the model.

## What to model

| Primitive | Relationship | Question the compiler answers |
| --- | --- | --- |
| Decision | Redefines purpose and one owner. References zero or more other decisions | What action is under review, and what must already be current? |
| Role | Can own many decisions. Has a unique label for matching approval records | Which role must sign off? |
| EvidenceSource | Declares one source ID and one or more named Integer fields | Which source may supply each observation? |
| Assumption | A constraint owned by a decision, with inputs bound to evidence fields by name | Does the evidence still support a premise? |
| Guard | A constraint owned by a decision, bound in the same way | Does the proposal comply with a limit? |

A false assumption and a violated guard both block reliance. Their remedies differ. If expected demand falls, revisit the case for expansion. If planned production exceeds capacity, resize the proposal or secure more capacity. Neither condition can be waived by supplying an approval.

**Two relationships deserve special care.** A reference to another decision means reliance on its current approval. Mere chronological order is insufficient reason to draw that edge. Sharing an evidence field means two consumers read the same observation. Neither consumer thereby becomes a prerequisite of the other.

## From model to packet

1. **Link.** Load the library and policy together. Resolve specializations and owner references with OpenSysML. Index fields by name, resolve prerequisites and reject cycles. Run `uv run --locked just inspect` to see the result before supplying data.
2. **Bind.** Join each rule input to a declared field, then to a versioned observation. A missing or misattributed value yields UNKNOWN for that check. Combining versions of one declared source rejects the snapshot.
3. **Evaluate.** Run the SysML constraint using its bound integers. A failed local check yields BLOCKED. An unresolved upstream approval yields WAITING when the local checks pass.
4. **Request judgment.** Compute a basis from both model texts, the decision ID, consumed observations and prerequisite bases. Matching a recorded approval can move REVIEW to CURRENT. The compiler never performs the action.
5. **Reconsider.** Replay with changed evidence. In [investment](../examples/investment.sysml), a downgrade from 20% to 5% growth breaks the demand assumption. Hiring waits on expansion even if its headcount guard passes. Financing remains current.

A fact is a runtime assertion about a field. An approval is a runtime record of a judgment. Keeping those records separate from the reusable definitions lets us replay a policy against different snapshots. The compiler checks labels and versions for consistency. It cannot establish that a report is authentic, complete, recent or about the intended build.

## Try a second institution

The [release model](../examples/release.sysml) reads two fields from one CI report. The same compiler handles this case without any release-specific Python.

```sh
uv run --locked just inspect examples/release.sysml
uv run --locked python compiler.py examples/release.sysml examples/release.json
```

The second command exits 1 because the release manager still needs to decide.

| Executed | Failed | Evidence | Outcome | Next action |
| --- | --- | --- | --- | --- |
| 132 | 0 | CI report, build 17 | REVIEW | Examine the release and record a decision |
| 0 | 0 | CI report, build 17 | BLOCKED | Run the suite |
| 132 | 0 | Failure count from a self-report | UNKNOWN | Retrieve the CI result |
| 132 | 0 | CI counts from builds 16 and 17 | Invalid snapshot | Retrieve one consistent report |

## Additional library packages

The [lifecycle library](../library/Lifecycle.sysml) adds mandates, obligations, completion tests, positive claims, counterevidence, prohibitions, capabilities, resource limits, shared pools and scoped exception permits. See [lifecycle modeling](lifecycle.md) for replay semantics.

The [organization library](../library/Organization.sysml) adds Team, TeamRole, Convention and ComplyOrExplain. [Teams and conventions](teams.md) explains which checks flow down a team hierarchy and which observations change only the advice shown to a reviewer.

The [architecture guide](architecture.md) maps primitives to passes and explains how to extend the compiler.

## Can two reports corroborate each other?

The [assurance package](../library/Assurance.sysml) adds a Corroboration constraint. It requires two or more distinct declared sources, a list of underlying origin IDs per source and a SysML predicate comparing their observations.

```sh
uv run just corroboration
uv run ic examples/corroboration --as-of 2026-02-03 --explain AcceptEstimate
```

In the [example](../examples/corroboration/history.json), a survey and an analyst report both predict 100 units. Both cite the same panel. Their numerical agreement does not satisfy the independence requirement. A later estimate of 104 based on order records has distinct declared origins and falls within the model's ten-unit tolerance. The decision becomes eligible for review.

| Condition | Outcome |
| --- | --- |
| Missing value, stale observation or absent origins | UNKNOWN |
| Any shared origin across the contributing sources | FAIL |
| Disjoint declared origins | Evaluate the comparison in OpenSysML |

Supply stable upstream IDs in the optional `origins` array of each observe event. Each origin list applies to that version of the source as a whole. Report the full set of underlying sources, including indirect ones. The compiler sorts the IDs before binding the approval basis. A change of order is immaterial. A change in membership of the set is material.

The compiler can compare declarations. It cannot discover an omitted shared dataset, judge statistical independence, verify a citation or prove that two people made independent judgments. An organization should independently audit its lineage inventory and test deliberately duplicated sources.
