"""Route outstanding work without issuing duplicate requests for a shared rule."""

from collections import Counter

from .explain import decision_actions, duty_action
from .records import require

# Presentation order only. It never changes the outcome of a decision.
PRIORITY = {"OVERDUE": 0, "BLOCKED": 1, "UNKNOWN": 2, "OPEN": 3, "REVIEW": 4}


def work_queue(packet, limit=None):
    require(limit is None or (type(limit) is int and limit > 0), "Expected a positive queue limit")
    decisions = packet["decisions"]
    downstream: dict[str, set[str]] = {name: set() for name in decisions}
    # A review packet preserves the compiler's topological order, but JSON tools
    # may reorder keys. Trace explicit waiting links instead of relying on order.
    for dependent, row in decisions.items():
        pending = list(row["waiting"])
        while pending:
            parent = pending.pop()
            if dependent not in downstream[parent]:
                downstream[parent].add(dependent)
                pending.extend(decisions[parent]["waiting"])
        for task in row["waiting_for_obligations"]:
            downstream.setdefault(task, set()).add(dependent)

    for duty in packet.get("obligations", {}):
        for name in list(downstream.get(duty, ())):
            downstream[duty].update(downstream[name])
    groups: dict[tuple[str, str, str], dict] = {}
    for name in packet["attention"]:
        if name in decisions:
            row = decisions[name]
            actions = decision_actions(row)
            owner = row["owner"]
        else:
            row = packet["obligations"][name]
            actions = duty_action(row, packet["as_of"])
            owner = row["responsible"]
        for step in actions:
            # A rule can be shared by two decisions with different freshness windows.
            # Combine only identical diagnostics. Reviews stay decision-specific.
            key = (step["code"], step.get("rule", name), step["detail"])
            task = groups.setdefault(
                key,
                dict(
                    code=step["code"],
                    action=step["action"],
                    subject=step.get("rule", name),
                    detail=step["detail"],
                    status=row["status"],
                    due=row.get("due"),
                    targets=[],
                    owners=[],
                    affected=[],
                ),
            )
            task["targets"].append(name)
            if PRIORITY[row["status"]] < PRIORITY[task["status"]]:
                task["status"] = row["status"]
            if owner not in task["owners"]:
                task["owners"].append(owner)
            task["affected"] = sorted(set(task["affected"]) | downstream.get(name, set()))

    items = sorted(
        groups.values(),
        key=lambda t: (PRIORITY[t["status"]], t["due"] or "", -len(t["affected"]), t["subject"]),
    )
    by_role = Counter(role for task in items for role in task["owners"])
    visible = items[:limit]
    return dict(
        policy=packet["policy"],
        as_of=packet.get("as_of"),
        total=len(items),
        remaining=len(items) - len(visible),
        by_role=dict(sorted(by_role.items())),
        items=visible,
    )


def render_queue(queue):
    lines = [f"# Review queue · {queue['total']} total · {queue['remaining']} not shown"]
    for task in queue["items"]:
        lines.append(f"\n[{task['status']}] {task['subject']} · {', '.join(task['owners'])}")
        lines.append(task["action"])
        lines.append(task["detail"])
        if task["due"]:
            lines.append("Due " + task["due"])
        if task["targets"] != [task["subject"]]:
            lines.append("For " + ", ".join(task["targets"]))
        if task["affected"]:
            lines.append("Downstream " + ", ".join(task["affected"]))
    return "\n".join(lines)
