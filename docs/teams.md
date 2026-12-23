# How teams, rules and conventions fit together

A release lead asks, “Can I ship this change on Friday?” Five different questions matter.

| Question | Where to look | What the compiler can decide |
| --- | --- | --- |
| Who owns the change? | Ship → ReleaseLead → Payments | The accountable role and its exact team |
| Who may vote? | A dated membership plus a decision grant | Whether the actor's seat is still usable |
| What must hold? | Engineering's freeze, Payments' coverage rule and Ship's build check | A failed mandatory predicate blocks the release |
| What calls for a written explanation? | Payments' daytime release practice | Each approver must explain a known after-hours release |
| What do we usually do? | Payments' Friday convention | Display a suggestion or missing evidence without vetoing approval |

Run `uv run just teams`. Read the [policy](../examples/teams/institution.toml) and the [fictional history](../examples/teams/history.json) side by side. The cited working agreement and change policy are fictional too.

## Team scope

```sysml
part def Payments :> Team {
    attribute :>> label = "Payments";
    ref part parent : Engineering;
    constraint def TwoOnCall :> Capability {
        in onCallCount : Integer;
        onCallCount >= 2
    }
}

part def ReleaseLead :> TeamRole {
    attribute :>> label = "Payments release lead";
    ref part :>> team : Payments;
}
```

The library supports a forest of teams. Each has at most one parent. Rules accumulate from root to leaf, followed by the decision's local checks. A child cannot shadow a parent rule. Each check retains its original qualified name. A cycle fails linking.

Team membership is exact. Joining Engineering confers no Payments seat, and joining Payments grants no Engineering authority. A person may join several teams. A TeamRole belongs to one team. A plain Role uses the earlier policy profile without a membership requirement. Use TeamRole wherever membership matters.

A `join` record gives the actor a dated membership. A `grant` gives a decision-specific seat. A `delegate` gives another eligible actor one level of delegated authority. An `assign` event binds an obligation to an eligible person. Grants and assignments cannot outlive their membership. A transfer recorded with `leave` invalidates grants and assignments tied to that membership. Rejoining creates a new membership and requires fresh authority.

## A convention is a testable recommendation

```sysml
constraint def PreferSecondLook :> Convention {
    doc /* Ask for two peer reviews on Fridays because weekend support is limited.
           Payments working agreement, section 4. */
    in friday : Integer;
    in peerReviews : Integer;
    friday == 0 or peerReviews >= 2
}
```

This example takes the Friday flag from review notes. The institution must decide which calendar and timezone determine that flag. OpenSysML evaluates the expression. The compiler reports PASS, FAIL or UNKNOWN in a separate conventions collection. Advisory-only observations are excluded from the approval basis. If a mandatory rule reads the same field, that use is binding. Changing the policy text itself changes the policy revision, even if only a note changed.

When a recommendation is unmet, a reviewer sees the text from the SysML `doc` comment. A natural-language note can explain a rule or cite its source. Its contents are never interpreted as executable policy. The compiler cannot verify the citation or infer a tacit practice from a conversation.

## What if the team expects “comply or explain”?

A ComplyOrExplain constraint lies between a recommendation and a hard limit. The Payments team normally releases during staffed hours. The example records an after-hours change to repair a customer outage.

| Policy type | When its predicate is false | Missing input |
| --- | --- | --- |
| Convention | Advisory suggestion | Advisory unknown |
| ComplyOrExplain | DEPARTURE. Every approval must give a reason specific to the rule | UNKNOWN prevents approval |
| Guard | BLOCKED unless a separately modeled ExceptionPermit applies | UNKNOWN prevents approval |

A Prohibition has the opposite polarity. A true predicate blocks and cannot be waived. A Convention can never authorize a decision.

An approval for an eligible departure adds a `departures` object to the usual fields. The keys must exactly match the qualified IDs shown in the report's decision-level `departures` list.

```json
{
  "departures": {
    "Payments::DaytimeRelease": "Fix a customer payment outage before the next staffed window"
  }
}
```

A general vote rationale alone will fail. Approval records must still carry a current basis and valid grant. The above is a field excerpt. See [the full event](../examples/teams/history.json).

Run `uv run ic examples/teams --as-of 2026-05-02 --departures` to recover the explanation after the transfer. The query shows each recorded vote and the decision status immediately after it. It does not imply that a quorum was reached or that the approval still counts. Repeated departures can prompt a policy review. The compiler never turns frequency into an entitlement. It checks that an explanation exists. Its quality remains a question for reviewers.

## What happens after the vote?

On May 1 the build passes, the freeze is off and two engineers are on call. Alex has a valid seat and explains the out-of-hours change. One Friday peer review produces a suggestion while Ship stays CURRENT. On May 2 Alex leaves Payments. The old vote no longer counts. Ship returns to REVIEW even though all mandatory checks still pass.

```sh
uv run ic examples/teams --impact team:Engineering
uv run ic examples/teams --as-of 2026-05-02 --explain Ship
uv run ic examples/teams --as-of 2026-05-02 --since 2026-05-01 --json
```

The last two commands exit 1 because the transfer leaves review work outstanding. The report identifies the excluded vote. Treating a transfer as ending reliance is an explicit design choice in this profile. Some institutions allow past decisions to survive personnel changes. They need a different authority strategy and corresponding acceptance tests.

## Turning a practice into a rule

1. Ask a team for an example of a good exception. If the practice admits informal exceptions, start with a Convention.
2. Give it a name, scope, source, reason and observable inputs. Keep it as a note if it cannot be evaluated reliably.
3. Replay representative cases. Count how often the advice would appear, how much evidence is missing and which people would receive it.
4. Have the responsible policy owner decide whether to promote it. Replace Convention with Guard or another mandatory predicate only after reviewing the consequences. Review any exception path independently.
5. Archive the earlier model and records. Re-establish reliance under the new revision. A pattern of past approvals is insufficient authority to change policy.

Cross-team matrices, informal social influence and disputes about who owns a rule remain human modeling questions. In a matrix organization, express separate accountable approvals as prerequisite decisions. Do not encode two principals as one actor to satisfy quorum.

## Protect reviewer time

Use `uv run just queue` for the staffing example. Two decisions fail one shared check. The work queue groups the matching diagnosis into one item, names both responsible roles and retains both affected decisions. Separate approvals always remain separate. Waiting dependents appear as downstream impact. An advisory suggestion by itself never creates a mandatory task.

```sh
uv run ic examples/staffing --as-of 2026-04-01 --queue --limit 1 --json
```

The limit controls presentation only. The JSON includes total and remaining counts plus the full workload by role. The CLI exits 1 whenever the underlying packet needs attention. The default order puts overdue duties first, followed by blocked decisions, missing evidence, open duties and pending reviews. Within each category it considers due date, downstream impact and name. This order is a starting point for triage. It carries no authority and makes no estimate of severity or staff capacity.

## Check policy with the team before collecting data

`uv run ic examples/teams --handbook` generates Markdown directly from the linked model. It includes the team hierarchy, review roles, limits on authority, inherited and local rules, advisory conventions, expected sources and exact model text. It never reads the history. Treat the output as sensitive if policy text or its comments contain confidential material.

Use the handbook in a walkthrough. Ask one person to identify an applicable rule that the model omitted, another to name a situation where the convention should admit a departure, and the responsible role to check who can act. Capture disagreements as [scenarios](scenarios.md) before changing the model.

## Try a rule change before adopting it

Would requiring two peer reviews on Fridays have made any difference to this release? Compare the same recorded evidence against two models. Work in a fresh temporary copy so the original policy and its approvals remain intact.

```sh
proposal=$(mktemp -d)
cp -R examples/teams/modules examples/teams/institution.toml "$proposal/"
sed -i.bak 's/PreferSecondLook :> Convention/PreferSecondLook :> Guard/' "$proposal/modules/organization.sysml"
uv run ic trial examples/teams "$proposal" --as-of 2026-05-01
```

Expected change in the sample

```text
- Ship · Payments::PreferSecondLook · Convention FAIL (advice) → Guard FAIL (violation)
```

Both models agree that the team received one review. The change is what that shortfall means. Before adopting the rule, ask whether a second reviewer could have joined the outage response in time and who would staff that duty. Compare a range of ordinary and exceptional cases. Do not count multiple cutoffs from the same release as independent observations.

The command validates the baseline history and takes its observations at the cutoff. It checks the linked decision predicates in each model using each mandate's own freshness limit. A new input, incompatible type or different required source can leave a rule UNKNOWN. Keep names, units and meanings stable across models. A unit change with the same field name and type is invisible to this comparison.

The report pairs decisions and qualified rules by name. It lists additions, removals and changes in kind, outcome or effect. A rename appears as removal and addition. The JSON includes both revisions and the baseline history ID. The command exits 0 for a successful comparison, including one with violations, and 2 for an invalid trial.

This is a comparison of raw checks before permits. It never carries votes into the proposal or reads a proposed history. Changes in roles, quorum, dependencies, permits and fulfillment need separate scenario tests. Equal outcomes on one sample say nothing about other inputs. Review the source diff, run [acceptance cases](scenarios.md) under the proposed policy and obtain fresh authority before relying on it.
