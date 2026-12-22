"""Human-readable review packets."""


def render(packet):
    lines = [
        "# Decision review",
        "",
        "Needs attention: " + (", ".join(packet["attention"]) or "none"),
    ]
    if "as_of" in packet:
        lines.append("As of " + packet["as_of"])
    for name, decision in packet["decisions"].items():
        lines.extend(
            [
                "",
                f"## {name} [{decision['status']}] — {decision['role']}",
                decision["purpose"],
                decision["reason"],
            ]
        )
        if decision["note"]:
            lines.append(decision["note"])
        if decision["team"]:
            lines.append("Team: " + decision["team"])
        if "affected" in decision:
            if decision["affected"]:
                lines.append("Previously: " + decision["previous_status"])
            for key, change in decision["changes"].items():
                old = change["before"]
                label = f"{old['value']} ({old['source']} v{old['version']})" if old else "missing"
                lines.append(f"- Changed {key}, previously {label}")
            if decision["affected_by"]:
                lines.append("Affected via: " + ", ".join(decision["affected_by"]))
        for check in decision["checks"]:
            lines.append(
                f"- {check['outcome']} {check['kind']} {check['rule']} — {check['diagnostic']}"
            )
            if check["note"]:
                lines.append("  " + check["note"])
            if "permit" in check:
                lines.append(f"  Permit {check['permit']} via {check['authorizer']}")
        for convention in decision["conventions"]:
            label = {"PASS": "met", "FAIL": "suggestion", "UNKNOWN": "unverified"}[
                convention["outcome"]
            ]
            lines.append(f"- Advisory ({label}) {convention['rule']} — {convention['diagnostic']}")
        for key, item in decision["evidence"].items():
            lines.append(f"- {key} = {item['value']} ({item['source']} v{item['version']})")
            if "origins" in item:
                lines.append("  Declared origins " + ", ".join(item["origins"]))
            if "observed_on" in item:
                lines.append("  Observed " + item["observed_on"])
        if decision["requires"]:
            lines.append("Depends on: " + ", ".join(decision["requires"]))
        for receipt in decision["completions"].values():
            lines.append(f"Relies on {receipt['instance']} · receipt {receipt['receipt']}")
        if decision["basis"]:
            lines.append("Basis: " + decision["basis"])
        for vote in (decision["recorded_approval"] or {}).get("excluded", []):
            lines.append(f"- Excluded {vote['id']} ({vote['actor']}) — {vote['reason']}")
        for vote in (decision["recorded_approval"] or {}).get("votes", []):
            lines.append(
                f"- {vote['position']} · {vote['actor']} for {vote['principal']} through {vote['until']} — "
                f"{vote['rationale']}"
            )
            for rule, reason in vote.get("departures", {}).items():
                lines.append(f"  {rule} · {reason}")
    for key, item in packet.get("obligations", {}).items():
        lines.extend(
            [
                "",
                f"## {key} [{item['status']}] — {item['responsible']}",
                item["task"],
                f"Due {item['due']} · triggered by {item['decision']}",
            ]
        )
        if assignment := item["assignment"]:
            lines.append(f"Assigned to {assignment['actor']} through {assignment['until']}")
        for attempt in item["attempts"]:
            for check in attempt["checks"]:
                lines.append(
                    f"- {attempt['at']} {check['outcome']} {check['rule']} — {check['diagnostic']}"
                )
    return "\n".join(lines)


def format_departures(packet):
    lines = [f"# Recorded departures through {packet['as_of']}"]
    for row in packet["departures"]:
        lines.append(
            f"- {row['at']} {row['decision']} · {row['rule']} · "
            f"{row['actor']} ({row['vote']}) · {row['status_after_vote']} after vote"
        )
        lines.append("  " + row["reason"])
    if not packet["departures"]:
        lines.append("No recorded departures.")
    return "\n".join(lines)
