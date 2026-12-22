"""Link narrowly scoped exceptions. Missing evidence and prohibitions never qualify."""

from collections.abc import Mapping

from .domain import Decision, ExceptionPermit
from .records import require


def link_permits(
    decisions: Mapping[str, Decision], permits: tuple[ExceptionPermit, ...]
) -> dict[str, ExceptionPermit]:
    linked = {}
    for permit in permits:
        subject = decisions.get(permit.subject)
        authorizer = decisions.get(permit.authorizer)
        if subject is None or authorizer is None:
            raise ValueError(f"{permit.name}: unknown decision")
        require(subject.owner != authorizer.owner, f"{permit.name}: use a separate authority role")
        guard = next((r for r in subject.rules if r.symbol == permit.guard), None)
        if guard is None or guard.kind != "Guard":
            raise ValueError(f"{permit.name}: expected a local Guard")
        inputs = {key for rule in authorizer.rules for key in rule.inputs}
        require(set(guard.inputs) <= inputs, f"{permit.name}: approval must cover the guard inputs")
        require(
            permit.guard not in linked, f"{permit.name}: duplicate exception for {permit.guard}"
        )
        linked[permit.guard] = permit
    authorizers = {p.authorizer for p in permits}
    require(
        not authorizers.intersection(p.subject for p in permits),
        "A permit decision cannot itself rely on an exception",
    )
    require(
        not authorizers.intersection(parent for d in decisions.values() for parent in d.requires),
        "Permit decisions are conditional and cannot be ordinary prerequisites",
    )
    return linked


def apply_permits(checks, permits, reports):
    """Return conditional dependencies and preserve the original predicate result."""
    dependencies = set()
    for check in checks:
        permit = permits.get(check["rule"])
        if not permit or check["outcome"] != "FAIL":
            continue
        dependencies.add(permit.authorizer)
        approval = reports[permit.authorizer]
        check.update(
            predicate_outcome="FAIL",
            permit=permit.name,
            authorizer=permit.authorizer,
            outcome="EXCEPTED" if approval["status"] == "CURRENT" else "PENDING",
        )
    return sorted(dependencies)


def unused_authorizers(permits, local):
    candidates = {permit.authorizer for permit in permits.values()}
    for row in local.values():
        for check in row:
            if check["outcome"] == "FAIL" and check["rule"] in permits:
                candidates.discard(permits[check["rule"]].authorizer)
    return candidates


def conflicts(approval, conditional, reports):
    def participants(record):
        votes = (record or {}).get("votes", [])
        return {person for v in votes for person in (v["principal"], v["actor"])}

    subject = participants(approval)
    return any(
        subject & participants(reports[parent]["recorded_approval"]) for parent in conditional
    )
