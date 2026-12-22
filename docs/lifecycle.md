# Lifecycle modeling and replay

The [release policy](../examples/lifecycle/policy.sysml) and [history](../examples/lifecycle/history.json) show how a decision creates durable work. All names and records are fictional.

## Try the timeline

```sh
uv run just timeline
uv run just lifecycle 2026-03-04
uv run just changes
```

| End of day | Deploy | VerifyRollout@second | Reason |
| --- | --- | --- | --- |
| March 1 | REVIEW | Absent | Two eligible approvals required |
| March 2 | CURRENT | OPEN | Ari and Sam voted. Sam represents Robin |
| March 3 | CURRENT | OPEN | Ten healthy minutes fall short of thirty |
| March 4 | CURRENT | OVERDUE | The due date passed with no successful evidence |
| March 5 | CURRENT | LATE | Forty-two healthy minutes confirmed |
| March 7 | UNKNOWN | LATE | The evidence is more than five days old |

LATE records a completed obligation with a missed deadline. The prototype leaves it out of the open work queue. An institution that requires incident review for late work needs an additional escalation rule. No modeled action is executed by this CLI.

## Model the authorization

Each decision in a lifecycle policy has exactly one Mandate. Snapshot approvals cannot satisfy it. A mandate supplies a positive quorum, a vote lifetime and a maximum observation age in calendar days. Integer parameters range from 1 through 36500.

```sysml
part def ReleaseMandate :> Mandate {
    ref part :>> subjectDecision : Deploy;
    attribute :>> quorum = 2;
    attribute :>> validDays = 7;
    attribute :>> maxAgeDays = 5;
}
```

A dated vote is valid on the day it was cast and for the next `validDays - 1` days, subject to the underlying grant and any withdrawal. Observation age starts at zero on the declared `observed_on` date, defaulting to the recording date. An observation cannot arrive before its measurement date. An observation is stale when age is greater than `maxAgeDays`. These dates are trusted assertions. Use a trusted ingestion system to preserve original timestamps.

## Model the commitment

```sysml
part def VerifyRollout :> Obligation {
    ref part :>> triggerDecision : Deploy;
    ref part :>> responsible : Operations;
    attribute :>> task = "Confirm thirty healthy minutes after rollout";
    attribute :>> dueDays = 1;
    constraint def Healthy :> Completion {
        in healthyMinutes : Integer;
        healthyMinutes >= 30
    }
}
```

First reaching CURRENT creates one instance per obligation definition and approval basis. A repaired quorum on the same basis keeps its original due date. A new basis can create another instance. Reversing or expiring an approval never deletes existing commitments. This profile assumes that reaching CURRENT itself creates the duty. Where actual execution should trigger the clock, model that milestone separately or add an execution event before relying on this profile.

Each instance is named `Definition@triggerEvent`. A calendar transition can be the trigger. The assigned actor must supply evidence for all completion rules. Every attempted report stays visible. A failed check leaves the duty open. A source/version pair can appear in only one completion attempt during replay, including failed attempts. Supply a new version for a new attempt. Missing or misattributed fields yield UNKNOWN. Completion fields must be separate from decision fields.

## Event contract

History is a JSON array in nondecreasing date order. The common fields are a unique text `id`, an ISO `at` date and a `kind`. The prefix `clock:` is reserved. Entries on the same day apply in array order, after calendar boundaries. Every field in the table is required. The compiler rejects additional fields.

| Kind | Additional fields | Effect |
| --- | --- | --- |
| observe | source, version, values | Replace a source snapshot. Omitted keys become missing. Optional observed_on and [origins](library.md) describe age and lineage |
| retract | source, version, rationale | Withdraw the current source version |
| join | team, actor, until | Record exact team membership |
| leave | membership, rationale | End the referenced membership |
| grant | decision, actor, until | Provide one actor a decision seat |
| delegate | grant, actor, until | Delegate a direct seat for at most its remaining lifetime |
| revoke | grant, rationale | Invalidate the grant and its delegates |
| approve | grant, basis, rationale | Count one eligible vote for this basis. Add departures only for [comply-or-explain](teams.md) deviations |
| object | grant, basis, rationale | Block reliance while the objection remains eligible |
| withdraw | vote, rationale | Remove a vote or objection by event ID |
| assign | obligation, role, actor, until | Assign or replace responsibility for an open instance. Use the role definition ID |
| fulfill | obligation, actor, evidence | Record completion evidence with source, version and integer value per field |

Actor IDs must represent stable identities. Event IDs, actor IDs, sources and versions must use printable, Unicode NFC text with no surrounding whitespace. Matching is case sensitive. Normalize upstream identities before issuing records. A principal and delegate cannot occupy separate quorum seats, and one actor cannot represent multiple concurrent seats for the same decision basis. Anyone who can edit the history can fabricate records. Identity proof, entitlement to issue grants and the integrity of the event stream belong to the trusted integration.

## Build a history incrementally

Start with observations and grants. Run `ic PROJECT --as-of YYYY-MM-DD --json`. When a decision is eligible, the report includes its basis. A real reviewer examines the proposal. Only after an explicit decision should an integration record an approve or object event carrying the exact basis, grant and rationale.

A recorded vote against an ineligible or different basis is a history error. A previously valid vote may later cease counting through a changed basis, revocation, expiry or withdrawal. Use `--explain` to inspect exclusions. Export `ic PROJECT --schema history` for structural validation. JSON Schema helps editors and ingestion services. Ordering, canonical dates, exact integer decoding, active references, distinct voters and eligibility still require replay.

Replay takes an explicit inclusive cutoff. Future events undergo envelope validation. Their semantic effects and details stay outside the projection. Calendar boundaries are evaluated even when no person writes a record. The history ID fingerprints input events through the cutoff. Generated clock events are excluded. Archive policy text, package versions, original events, cutoff and packet together. A fingerprint alone cannot reconstruct the past.

## Shared resources and exceptions

In [staffing](../examples/staffing/policy.sysml) two independent decisions reference the same ResourcePool. Its limits are evaluated for each consumer and its inputs enter both approval bases. The model author supplies the aggregate formula. This check detects modeled conflicts. It does not reserve capacity or serialize concurrent writes.

In [procurement](../examples/procurement/policy.sysml) one ExceptionPermit names one local Guard and a separate authorizing decision. Only a definite guard failure activates that dependency. The authorizer must cover the guard's inputs and have a different owning role. No shared principal or delegate may approve both sides. Permits cannot waive inherited rules, prohibitions, resource checks, missing evidence or other permits.

An unused authorizer is DORMANT. A failed guard pending authorization is PENDING, leaving its subject WAITING when other checks pass. A current authorization marks the check EXCEPTED, preserves the underlying failed predicate and contributes its basis to the subject. The subject still needs approval. The authorizer's expiry can restore WAITING. The model author must bind all contextual facts relevant to a permit. A numeric limit alone cannot establish that an emergency was genuine.

## When a later decision requires proof of performance

[Delivery and payment](../examples/delivery/policy.sysml) uses a typed reference to an obligation inside a decision.

```sysml
ref part receipt : CheckDelivery;
```

The linker adds an implicit prerequisite on the triggering decision. PayInvoice needs both a current PlaceOrder and successful completion for that exact order basis. A cycle involving the implicit edge fails at link time.

A failed attempt leaves the task open. A successful attempt records the instance and fingerprints the receipt, actor, assignment ID and evidence against the triggering basis. That receipt contributes to the payment basis. The compiler accepts an eventual late completion while retaining LATE in the record. A policy requiring on-time completion needs an additional condition.

```sh
uv run just delivery
uv run ic examples/delivery --as-of 2026-06-02 --explain PayInvoice
uv run ic examples/delivery --impact source:warehouse-log
```

The explanation command exits 1. Finance waits for the assigned warehouse actor. A revised purchase order invalidates current reliance even at the same dollar amount. Reapproving the new version creates a new reconciliation duty. This deliberately conservative rule may require another review of an existing delivery. It never directs a second shipment or payment. The example models one order stream and assumes external evidence relates to that order. Isolate separate cases and use trusted reconciliation before any financial integration.
