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
        "obligation": policy.duties,
        "pool": {p for d in policy.decisions.values() for p in d.pools},
    }
    require(
        sep and kind in choices and value in choices[kind],
        f"Unknown target {target}. Use field:, source:, team:, role:, decision:, obligation: or pool: with an ID",
    )
    fields = {
        name
        for name, source in policy.sources.items()
        if (kind == "field" and name == value) or (kind == "source" and source == value)
    }
    result, binding = {}, set()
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
        for task in item.completions:
            duty = policy.duties[task]
            if (
                (kind == "obligation" and value == task)
                or (kind == "role" and value == duty.responsible)
                or (kind == "team" and value == policy.role_teams.get(duty.responsible))
                or any(fields.intersection(r.inputs) for r in duty.rules)
            ):
                reasons.append(f"completion:{task}")
        reasons.extend(f"requires:{p}" for p in item.requires if p in binding)
        reasons.extend(
            f"permit:{p.name}"
            for p in policy.permits.values()
            if p.subject == name and p.authorizer in binding
        )
        if reasons:
            advisory_only = all(reason.startswith("advisory:") for reason in reasons)
            if not advisory_only:
                binding.add(name)
            result[name] = dict(owner=item.owner, via=reasons, advisory_only=advisory_only)
    duties = {}
    for name, duty in policy.duties.items():
        reasons = [r.symbol for r in duty.rules if fields.intersection(r.inputs)]
        if kind == "obligation" and value == name:
            reasons.append(target)
        if kind == "role" and duty.responsible == value:
            reasons.append(target)
        if kind == "team" and policy.role_teams.get(duty.responsible) == value:
            reasons.append(target)
        if duty.trigger in binding:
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
