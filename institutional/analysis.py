"""Read-only model and review packet queries. These never grant approval."""

from .records import require


def impact(policy, target):
    """Conservative static closure including conditional and shared-resource edges."""
    kind, sep, value = target.partition(":")
    choices = {
        "field": policy.sources,
        "source": set(policy.sources.values()),
        "role": policy.roles,
        "team": policy.teams,
        "decision": policy.decisions,
        "pool": {p for d in policy.decisions.values() for p in d.pools},
    }
    require(
        sep and kind in choices and value in choices[kind],
        f"Unknown target {target}. Use field:, source:, team:, role:, decision: or pool: with an ID",
    )
    fields = {
        name
        for name, source in policy.sources.items()
        if (kind == "field" and name == value) or (kind == "source" and source == value)
    }
    result = {}
    for name in policy.order:
        item = policy.decisions[name]
        reasons = []
        if (kind == "role" and item.owner == value) or (kind == "decision" and name == value):
            reasons.append(target)
        team = policy.role_teams.get(item.owner)
        while team:
            if kind == "team" and value == team:
                reasons.append(target)
            team = policy.teams[team].parent
        if kind == "pool" and value in item.pools:
            reasons.append(target)
        reasons.extend(
            "advisory:" + r.symbol for r in item.conventions if fields.intersection(r.inputs)
        )
        reasons.extend(r.symbol for r in item.rules if fields.intersection(r.inputs))
        reasons.extend(f"requires:{p}" for p in item.requires if p in result)
        reasons.extend(
            f"permit:{p.name}"
            for p in policy.permits.values()
            if p.subject == name and p.authorizer in result
        )
        if reasons:
            result[name] = dict(owner=item.owner, via=reasons)
    duties = {}
    for name, duty in policy.duties.items():
        reasons = [r.symbol for r in duty.rules if fields.intersection(r.inputs)]
        if kind == "role" and duty.responsible == value:
            reasons.append(target)
        if duty.trigger in result:
            reasons.append(f"trigger:{duty.trigger}")
        if reasons:
            duties[name] = dict(owner=duty.responsible, via=reasons)
    return dict(target=target, policy=policy.revision, decisions=result, obligations=duties)


def format_impact(result):
    lines = [f"# Potential impact of {result['target']}"]
    for section in ("decisions", "obligations"):
        for name, row in result[section].items():
            lines.append(f"- {name} · {row['owner']} via {', '.join(row['via'])}")
    return "\n".join(lines)


def compare(before, after):
    """Compare two projections. Preserve the revisions rather than inferring causality."""
    result = {"policy_changed": before["policy"] != after["policy"]}
    for key, packet in (("before", before), ("after", after)):
        result[key] = {k: packet.get(k) for k in ("policy", "history_id", "as_of")}
    for section in ("decisions", "obligations"):
        left, right = before.get(section, {}), after.get(section, {})
        changes = {}
        for name in sorted(left.keys() | right.keys()):
            a, b = left.get(name, {}), right.get(name, {})
            changed = sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
            if changed:
                changes[name] = dict(
                    before=a.get("status"),
                    after=b.get("status"),
                    changed=changed,
                    reason=b.get("reason", b.get("task")),
                )
        result[section] = changes
    return result


def format_comparison(result):
    lines = [f"# Changes from {result['before']['as_of']} to {result['after']['as_of']}"]
    for section in ("decisions", "obligations"):
        for name, item in result[section].items():
            lines.append(
                f"- {name} · {item['before'] or 'absent'} → {item['after'] or 'absent'}"
                f" · {', '.join(item['changed'])}"
            )
    if len(lines) == 1:
        lines.append("No changes to decisions or obligations.")
    return "\n".join(lines)
