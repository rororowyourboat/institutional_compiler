"""Project a review packet into role-specific next steps and a dependency trace."""

from .records import require

REMEDIES = {
    "Assumption": "Revisit the premise with its evidence owner",
    "Guard": "Revise the proposal to satisfy the guard",
    "Claim": "Review the claim and supporting observations",
    "Counterevidence": "Investigate the contradictory evidence",
    "Prohibition": "Stop the proposed action while the prohibition holds",
    "Capability": "Arrange the missing operational capability",
    "ResourceLimit": "Adjust requested resources or confirm additional capacity",
}


def decision_actions(row):
    if row["status"] == "DORMANT":
        return
    if row["reason"] == "Permit and subject require independent reviewers":
        yield dict(
            code="SEPARATION",
            action="Withdraw conflicting votes and seek independent review",
            detail=row["reason"],
        )
    for check in row["checks"]:
        if check["outcome"] == "UNKNOWN":
            yield dict(
                code="EVIDENCE_REQUIRED",
                rule=check["rule"],
                action="Verify the input or evaluation",
                detail=check["diagnostic"],
                sources=check["expected_sources"],
            )
        elif check["outcome"] == "FAIL":
            yield dict(
                code="RULE_FAILED",
                rule=check["rule"],
                action=REMEDIES[check["kind"]],
                detail=check["diagnostic"],
            )
    if row["status"] == "REVIEW":
        yield dict(
            code="REVIEW_REQUIRED", action="Request an authorized review", detail=row["reason"]
        )
    if (row.get("recorded_approval") or {}).get("objections"):
        yield dict(code="OBJECTION", action="Resolve the recorded objection", detail=row["reason"])


def duty_action(item, as_of):
    if item["completed"]:
        return []
    assignment = item["assignment"]
    if not assignment or assignment["until"] < as_of:
        return [dict(code="ASSIGN", action="Assign an accountable actor", detail=item["task"])]
    return [
        dict(
            code="FULFILL",
            action="Supply completion evidence",
            detail=f"{assignment['actor']} due {item['due']}",
        )
    ]


def explain(packet, target):
    decisions = packet["decisions"]
    duties = packet.get("obligations", {})
    require(target in decisions or target in duties, f"Unknown review target {target}")
    trace = []
    if target in duties:
        item = duties[target]
        trace.append(
            dict(
                name=target,
                status=item["status"],
                owner=item["responsible"],
                reason=item["task"],
                actions=duty_action(item, packet["as_of"]),
                triggered_by=item["trigger_event"],
                basis=item["basis"],
            )
        )
        # An existing commitment survives loss of its parent's current approval.
    else:
        queue = [target]
        visited = set()
        while queue:
            name = queue.pop()
            if name in visited:
                continue
            visited.add(name)
            row = decisions[name]
            trace.append(
                dict(
                    name=name,
                    status=row["status"],
                    owner=row["role"],
                    team=row["team"],
                    excluded=(row["recorded_approval"] or {}).get("excluded", []),
                    notes=[
                        c["note"] for c in row["checks"] if c["outcome"] != "PASS" and c["note"]
                    ],
                    advisory=[c for c in row["conventions"] if c["outcome"] != "PASS"],
                    reason=row["reason"],
                    actions=list(decision_actions(row)),
                    waiting=row["waiting"],
                    basis=row["basis"],
                )
            )
            queue.extend(reversed(row["waiting"]))
    return dict(policy=packet["policy"], target=target, trace=trace)


def format_explanation(result):
    lines = [f"# Why {result['target']}?"]
    for entry in result["trace"]:
        lines.append(f"\n{entry['name']} [{entry['status']}] · {entry['owner']}")
        lines.append(entry["reason"])
        for step in entry["actions"]:
            label = step.get("rule", step["code"])
            lines.append(f"- {label} · {step['action']} — {step['detail']}")
            for field, source in step.get("sources", {}).items():
                lines.append(f"  {field} from {source}")
        lines.extend(entry.get("notes", []))
        for vote in entry.get("excluded", []):
            lines.append(f"- Excluded {vote['id']} ({vote['actor']}) — {vote['reason']}")
        for c in entry.get("advisory", []):
            lines.append(f"- Advisory {c['rule']} · {c['diagnostic']}")
        if entry["basis"]:
            lines.append("Basis: " + entry["basis"])
    return "\n".join(lines)


def format_timeline(packet):
    lines = [f"# History through {packet['as_of']}"]
    previous = {}
    for event in packet["timeline"]:
        states = event["decisions"] | event["obligation_changes"]
        changes = [f"{k} → {v}" for k, v in states.items() if previous.get(k) != v]
        summary = ", ".join(changes) or "no status change"
        lines.append(f"{event['at']}  {event['id']} ({event['kind']})  {summary}")
        if event["rationale"]:
            lines.append("  " + event["rationale"])
        previous.update(states)
    return "\n".join(lines)
