# Integrating a review packet

Use the full `--json` output or the Python API for a workflow integration. A projection such as `--queue`, `--timeline` or `--explain` is a partial view. Treat unknown packet versions, unexpected statuses and failed compilations as unresolved.

## Read the result

| Field | Contract |
| --- | --- |
| format | The full packet type is `institutional-packet/1` |
| profile | `snapshot` for directly supplied records or `lifecycle` for dated events |
| policy | Revision ID for the policy text and applicable SysML packages |
| decisions | Map from decision definition ID to purpose, authority, inputs, checks, status and basis |
| attention | IDs of decisions and open obligations requiring immediate review |
| as_of, history_id | Lifecycle cutoff and identifier of its event prefix |
| observed | Latest retained measurement dates by source |
| memberships | Team memberships still active at the cutoff |
| timeline | Ordered decision states, reasons, bases and sparse obligation changes at external and calendar events |
| obligations | Instances indexed by definition and triggering event |
| departures | Historical votes that explained noncompliance with a named practice |

The direct review command returns 0 or 1 with a usable packet. Code 1 is how the compiler signals outstanding work. Code 2 indicates failed compilation and gives no usable packet. The exit code covers the full packet. It is never sufficient permission to perform a particular action.

## Route a case

```python
from institutional import Policy, read, work_queue
from pathlib import Path

project = Path("examples/delivery")
policy = Policy.from_path(project)
packet = policy.replay(read(project / "history.json"), "2026-06-02")
if packet["format"] != "institutional-packet/1":
    raise ValueError("Unsupported review packet")

decision = packet["decisions"]["PayInvoice"]
print(decision["status"])                    # WAITING
print(decision["waiting_for_obligations"])  # ['CheckDelivery@buy']
print(work_queue(packet)["items"][0]["owners"])  # ['Warehouse']
```

The decision-level `checks` array contains binding rules and the separate `conventions` array contains advice. Check `outcome` for the institutional result and `observed_truth` for the engine predicate when available. The latter can be false for a passing prohibition. Preserve the raw predicate outcome and authorizer on an exception. Use `rule` for the qualified ID. Diagnostic prose and rendering can change.

A nonempty `basis` identifies the case to be reviewed. REVIEW may have a basis without approval. CURRENT means that the modeled policy and available records support current reliance. It makes no guarantee of truth, legal validity or action execution. An inactive permit may be DORMANT. Missing and stale inputs stay UNKNOWN. The [snapshot status table](modeling.md) and [lifecycle guide](lifecycle.md) explain how to handle the other outcomes.

## Integration safeguards

- Bind each run to one institution, case stream and model revision outside the compiler. An input field name is global within that model. Separate tenants and unrelated orders.
- Derive actors and authorized records from verified identity, membership and delegation stores. A string in a JSON file is a statement by the event provider.
- Keep a reviewer-facing copy of the exact basis and underlying records. When evidence changes during review, re-evaluate eligibility. Never copy forward a basis into a different decision.
- Persist outstanding obligations through policy changes. Explicitly reconcile open and overdue instances.
- Before any action, independently enforce access control, current revision, freshness and idempotency. Serialize competing resource reservations in the system of record.
- Restrict access to logs, generated handbooks and archives. Treat all displayed user text as data when embedding it in HTML or other systems.

These boundaries also apply when an AI agent proposes a model edit, assembles a case or summarizes a report. Keep record issuance, approval and external execution separate from the agent that generated the proposal.
