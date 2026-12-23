# Run a first institutional pilot

**Can purchasing rely on the supplier agreement in front of them?** Use this one decision to test the process before connecting a workflow. Keep the current decision maker in charge throughout the pilot. Use fictional or approved, de-identified records on a local machine.

## Walk through four cases

```sh
uv sync --locked
uv run ic examples/agreement --handbook
uv run ic test examples/agreement --coverage
uv run ic examples/agreement --as-of 2026-07-04 --explain RelyOnAgreement
```

The last command returns 1 because counsel still has work to do. Read the [policy](../examples/agreement/policy.sysml), [records](../examples/agreement/history.json) and [acceptance cases](../examples/agreement/cases.json) together.

| Evidence at cutoff | Expected status | Next action |
| --- | --- | --- |
| July 1 · Register entry alone | UNKNOWN | Locate the executed copy |
| July 2 · Signed copy of an older revision | BLOCKED | Reconcile the revision with the register |
| July 3 · Matching revision, incomplete signing | BLOCKED | Resolve the missing signature |
| July 4 · Matching revision, recorded as signed by both | REVIEW | Counsel checks the case and decides whether to approve |

Ask the team what would still make July 4 unsafe. A side letter might change the terms. An authorized signer might have left. An omitted amendment could make both sources agree on the wrong revision. No change to a prompt or a threshold resolves a missing source. Have a records owner identify how the team discovers amendments and decide what evidence of that search to require.

## Decide who owns each step

| Step | Candidate automation | Human responsibility |
| --- | --- | --- |
| Gather | Retrieve the register entry and candidate copies | Records owner defines the authoritative inventory, access rules and freshness window |
| Extract | Suggest document ID and signing status with page references | A reviewer verifies the source and preserves uncertainty if the page is missing or ambiguous |
| Check | Compare typed values, freshness and provenance where modeled | Counsel defines the controls and reviews disputed evidence |
| Decide | Present the exact decision basis and route pending work | An authorized person records the decision and reasons through a trusted process |
| Follow up | Track required receipts, deadlines and changed evidence | The responsible team owns fulfillment and escalation |

The example starts at the check step. It has no document reader, signature validator or identity service. An AI extraction is a proposal. Do not let the extractor attest to the completeness of its own search. If a signature page is unavailable, omit the unknown field. A recorded false value asserts that the condition failed. Use a new source version for corrections.

## Measure the whole workflow

Choose a historical sample independently of the model author. Include routine cases, known incidents, disputed judgments and missing records. Keep a separate holdout after tuning the policy. Ask two reviewers to label the required action before seeing the compiler result. Record disagreements and resolve them with the accountable owner or keep them explicitly unresolved.

Keep a local evaluation sheet with one row per case. Suggested columns are case ID, cutoff, policy revision, reference action, compiler status, proposed next action, role, evidence gap, current review minutes, pilot review minutes, elapsed time, final disposition and incident notes. Use pseudonymous IDs and keep supporting documents in the approved records system.

| Question | Measure |
| --- | --- |
| Did we miss material risks? | Cases that bypassed a required stop or review divided by cases requiring that control |
| Did we consume scarce reviewer time? | Total review minutes per completed case, including rework and reconciliation. Also report unresolved cases and their age |
| Is the queue sustainable? | New work items by role each week, items closed, backlog and age of the oldest item |
| Are required sources available? | Cases missing each required source divided by cases requiring it |
| Is a convention creating friction? | Decisions with a departure divided by eligible decisions, with a separate count of missing evidence |

Use the same time window and case mix for comparisons. Report counts alongside rates and leave ratios undefined when the denominator is zero. A targeted set of incidents tests whether failures can be detected. It cannot estimate their frequency in routine operations.

For example, 120 proposals per day with 25% routed to counsel and 12 minutes per review require six hours of review per day. With four hours available, ten more cases enter the backlog each day even before rework. Run `uv run just queue` to see how a shared cause can be grouped. A display limit cannot solve a capacity shortage.

## Make the rollout decision

Agree on stop conditions, risk tolerances, the fallback process and a named response owner before the pilot. Investigate any missed mandatory control. Check whether the issue came from the source inventory, extraction, modeled policy, authority record or routing. Add a regression case at that boundary. Repeat the assessment on fresh cases.

Use a [policy trial](teams.md#try-a-rule-change-before-adopting-it) for a proposed rule change. Review [integration safeguards](integration.md#integration-safeguards) and [record retention](memory.md) before connecting live systems. Continue sampling routine cases after launch, including cases the system would allow through. A team that reviews only escalations cannot observe its missed blockers.
