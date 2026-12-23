"""An evidence-free review guide generated from the same graph used for evaluation."""

import re
from collections import defaultdict

from .rules import PREDICATES, Effect

HEADINGS = {
    Effect.REQUIRE: "Conditions that must hold",
    Effect.FORBID: "Conditions that must be absent",
    Effect.JUSTIFY: "Practices requiring an explanation for departures",
    Effect.ADVISE: "Advisory conventions",
    Effect.FULFILL: "Evidence of completion",
}


def rules_for(policy, rules):
    grouped = defaultdict(list)
    for rule in rules:
        grouped[PREDICATES[rule.kind].effect].append(rule)
    for effect, heading in HEADINGS.items():
        if effect not in grouped:
            continue
        yield ""
        yield f"### {heading}"
        yield ""
        for rule in grouped[effect]:
            yield f"- **{rule.symbol}** ({rule.kind})"
            if rule.note:
                yield "  " + " ".join(rule.note.split())
            for field in rule.inputs:
                yield f"  - `{field}` ({policy.field_types[field]}) from `{policy.sources[field]}`"


def team_chain(policy, role):
    name = policy.role_teams.get(role)
    chain = []
    while name:
        team = policy.teams[name]
        chain.append(team.label)
        name = team.parent
    return " → ".join(reversed(chain))


def days(count):
    return f"{count} calendar day" + ("" if count == 1 else "s")


def decision_page(policy, decision):
    yield ""
    yield f"## {decision.name}"
    yield ""
    yield decision.purpose
    if decision.note:
        yield ""
        yield decision.note
    yield ""
    yield f"- Accountable role **{decision.reviewer}** (`{decision.owner}`)"
    if teams := team_chain(policy, decision.owner):
        yield f"- Team hierarchy **{teams}**. The actor needs membership in the last team."
    if mandate := policy.mandates.get(decision.name):
        yield f"- Quorum of {mandate.quorum} under `{mandate.name}`"
        yield f"- Vote lifetime of {days(mandate.valid_days)}, including the vote date"
        yield f"- Maximum observation age of {days(mandate.max_age_days)}"
    else:
        yield "- Requires a matching role and snapshot approval basis."
    for parent in decision.requires:
        yield f"- Requires a current **{parent}** decision."
    for task in decision.completions:
        yield f"- Requires completion of **{task}** on the current triggering basis."
    for pool in decision.pools:
        yield f"- Shares capacity checks from **{pool}**."
    for permit in policy.permits.values():
        if permit.subject == decision.name:
            yield (
                f"- Only a known failure of **{permit.guard}** can use **{permit.name}**. "
                f"Seek separate authorization through **{permit.authorizer}**."
            )
        if permit.authorizer == decision.name:
            yield f"- Conditional exception review for **{permit.guard}**."
    yield from rules_for(policy, decision.rules + decision.conventions)
    for task in policy.duties.values():
        if task.trigger == decision.name:
            yield ""
            yield f"### On approval · {task.name}"
            yield ""
            yield task.task
            yield ""
            role = policy.roles[task.responsible]
            yield f"- **{role}** must provide evidence within {days(task.due_days)}."
            if team := team_chain(policy, task.responsible):
                yield f"- Responsible team **{team}**"
            yield from rules_for(policy, task.rules)


def handbook(policy):
    lines = [
        "# Decision handbook",
        "",
        f"Policy revision `{policy.revision}`",
        "",
        "This guide describes the declared policy. No case evidence or approval was evaluated.",
        "Use the model text below to check the exact predicates and thresholds.",
    ]
    for name in policy.order:
        lines.extend(decision_page(policy, policy.decisions[name]))
    # Fence model comments safely even when they contain a Markdown sample.
    width = max([2, *(len(run) for run in re.findall(r"`+", policy.source))]) + 1
    fence = "`" * width
    lines.extend(["", "## Policy source", "", fence + "sysml", policy.source.rstrip(), fence])
    return "\n".join(lines)
