"""Human-readable review packets."""


def render(packet):
    lines = ["# Decision review", "", "Needs attention: " +
             (", ".join(packet["attention"]) or "none")]
    for name, decision in packet["decisions"].items():
        lines.extend(["", f"## {name} [{decision['status']}] — {decision['role']}",
                      decision["purpose"], decision["reason"]])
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
            lines.append(f"- {check['outcome']} {check['kind']} {check['rule']} — {check['diagnostic']}")
        for key, item in decision["evidence"].items():
            lines.append(f"- {key} = {item['value']} ({item['source']} v{item['version']})")
        if decision["requires"]:
            lines.append("Depends on: " + ", ".join(decision["requires"]))
        if decision["basis"]:
            lines.append("Basis: " + decision["basis"])
    return "\n".join(lines)
