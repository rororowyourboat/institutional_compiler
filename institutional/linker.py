"""Check cross-declaration invariants and assemble the decision dependency graph."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from graphlib import TopologicalSorter
from types import MappingProxyType

from .domain import SCALARS, Decision, ExceptionPermit, Rule
from .exceptions import link_permits
from .frontend import Program
from .records import identifier, nonempty, require
from .rules import BINDING_RULES, PREDICATES
from .teams import scope


@dataclass(frozen=True)
class Graph:
    decisions: Mapping[str, Decision]
    inputs: frozenset[str]
    permits: Mapping[str, ExceptionPermit]
    order: tuple[str, ...]


def positive(value):
    return type(value) is int and 1 <= value <= 36500


def validate_declarations(program, decisions):
    require(all(identifier(source) for source in program.sources.values()), "Invalid source ID")
    require(nonempty(program.revision), "Expected policy revision")
    require(len(set(program.roles.values())) == len(program.roles), "Duplicate role labels")
    require(
        all(nonempty(x) for x in (*program.sources.values(), *program.roles.values())),
        "Expected nonempty source and role identifiers",
    )
    symbols: dict[str, Rule] = {}
    for item in (*decisions.values(), *program.duties.values()):
        rules = item.rules + (item.conventions if isinstance(item, Decision) else ())
        require(len({r.symbol for r in rules}) == len(rules), f"{item.name}: repeated predicate")
        for rule in rules:
            require(
                rule.inputs and len(set(rule.inputs)) == len(rule.inputs),
                f"{rule.symbol}: expected distinct inputs",
            )
            require(
                symbols.setdefault(rule.symbol, rule) == rule,
                f"{rule.symbol}: conflicting predicate declarations",
            )
    for d in decisions.values():
        require(
            d.owner in program.roles and program.roles[d.owner] == d.reviewer,
            f"{d.name}: invalid reviewing role",
        )
        require(
            d.rules
            and all(r.kind in BINDING_RULES for r in d.rules)
            and all(r.kind == "Convention" for r in d.conventions),
            f"{d.name}: invalid rules",
        )
    return set(symbols.values())


def validate_mandates(program, decisions, rules):
    extended = (
        program.teams
        or program.permits
        or program.mandates
        or program.duties
        or any(PREDICATES[r.kind].package != "Institutional" for r in rules)
    )
    if extended:
        require(
            program.mandates.keys() == decisions.keys(),
            "Lifecycle policies require one mandate per decision",
        )
    for key, mandate in program.mandates.items():
        require(
            mandate.decision == key
            and all(
                positive(n) for n in (mandate.quorum, mandate.valid_days, mandate.max_age_days)
            ),
            f"{key}: invalid mandate",
        )


def evidence_inputs(program, decisions):
    inputs = frozenset(
        i for d in decisions.values() for r in d.rules + d.conventions for i in r.inputs
    )
    completion: set[str] = set()
    for key, duty in program.duties.items():
        require(
            duty.name == key
            and duty.responsible in program.roles
            and duty.rules
            and positive(duty.due_days)
            and all(r.kind == "Completion" for r in duty.rules),
            f"{key}: invalid obligation",
        )
        require(duty.trigger in decisions, f"{duty.name}: unresolved trigger")
        completion.update(i for r in duty.rules for i in r.inputs)
    require(not inputs & completion, "Completion fields cannot be decision inputs")
    fields = inputs | completion
    require(
        fields == program.sources.keys(),
        f"Unbound inputs: {sorted(fields - program.sources.keys())}, "
        f"unused fields: {sorted(program.sources.keys() - fields)}",
    )
    return inputs


def link(program: Program) -> Graph:
    scoped = scope(program)
    decisions = {}
    for d in scoped:
        require(set(d.completions) <= program.duties.keys(), f"{d.name}: unknown obligation")
        triggers = {program.duties[name].trigger for name in d.completions}
        decisions[d.name] = replace(d, requires=tuple(sorted(set(d.requires) | triggers)))
    require(decisions and len(scoped) == len(decisions), "Expected unique decisions")
    rules = validate_declarations(program, decisions)
    inputs = evidence_inputs(program, decisions)
    require(program.field_types.keys() <= program.sources.keys(), "Undeclared evidence types")
    for rule in rules:
        types = rule.input_types or ("Integer",) * len(rule.inputs)
        require(len(types) == len(rule.inputs), f"{rule.symbol}: input type count mismatch")
        for key, kind in zip(rule.inputs, types, strict=True):
            declared = program.field_types.get(key, "Integer")
            require(
                kind in SCALARS and kind == declared,
                f"{rule.symbol}: {key} is {declared}, input expects {kind}",
            )
        if rule.kind == "Corroboration":
            require(
                len({program.sources[k] for k in rule.inputs}) >= 2,
                f"{rule.symbol}: corroboration requires at least two sources",
            )
    validate_mandates(program, decisions, rules)
    permits = link_permits(decisions, program.permits, program.decisions)
    graph = {d.name: list(d.requires) for d in decisions.values()}
    for permit in permits.values():
        graph[permit.subject].append(permit.authorizer)
    for d in scoped:
        require(set(d.requires) <= graph.keys(), f"{d.name}: unresolved prerequisite")
    order = tuple(TopologicalSorter(graph).static_order())
    return Graph(MappingProxyType(decisions), inputs, MappingProxyType(permits), order)
