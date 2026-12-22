"""OpenSysML frontend. All symbol traversal lives here."""

from pathlib import Path

import opensysml

from .checks import Verdict
from .domain import Decision, ExceptionPermit, Mandate, Obligation, Rule, Team
from .frontend import Program
from .records import fingerprint, nonempty, require
from .rules import DECISION_RULES, PREDICATES


def type_of(symbol):
    specs = symbol.specializations
    require(len(specs) == 1 and specs[0].kind == "typing", f"{symbol.id}: expected one type")
    return specs[0].target_id


LIBRARY = Path(__file__).parent / "library" / "Institutional.sysml"
if not LIBRARY.exists():
    LIBRARY = Path(__file__).parent.parent / "library" / "Institutional.sysml"


def qualified(name):
    if name in PREDICATES:
        return PREDICATES[name].package + "::" + name
    if name in ("Team", "TeamRole"):
        return "Organization::" + name
    extended = (
        "Mandate",
        "Obligation",
        "ResourcePool",
        "ExceptionPermit",
    )
    return ("Lifecycle::" if name in extended else "Institutional::") + name


def specialization(symbol, allowed):
    specs = symbol.specializations
    targets = {qualified(name): name for name in allowed}
    require(
        len(specs) == 1 and specs[0].kind == "specializes" and specs[0].target_id in targets,
        f"{symbol.id}: specialize one of {', '.join(allowed)}",
    )
    return targets[specs[0].target_id]


def label(part, model, field, base):
    matches = [c for c in part.children() if c.name == field]
    require(
        len(matches) == 1 and matches[0].kind == "attributeUsage",
        f"{part.id}: expected one {field}",
    )
    specs = matches[0].specializations
    require(
        len(specs) == 1
        and specs[0].kind == "redefines"
        and specs[0].target_id == f"{qualified(base)}::{field}",
        f"{part.id}: redefine {field}",
    )
    value = model.eval(field, context_symbol_id=part.id)
    require(nonempty(value), f"{part.id}.{field}: expected nonempty text")
    return value


def documentation(symbol):
    return "\n".join(doc.body.strip() for doc in symbol.documentation if doc.body.strip())


def extract_rule(child, allowed=DECISION_RULES):
    kind = specialization(child, allowed)
    inputs = []
    for arg in child.children():
        if arg.kind == "documentation":
            continue
        require(
            arg.kind == "referenceUsage"
            and arg.metadata.get("direction") == "in"
            and type_of(arg) == "ScalarValues::Integer",
            f"{arg.id}: expected an Integer input",
        )
        inputs.append(arg.name)
    require(inputs and len(inputs) == len(set(inputs)), f"{child.id}: expected unique inputs")
    return Rule(child.id, kind, tuple(inputs), documentation(child))


def extract(part, model, roles, pools, duties):
    completions = set()
    purpose = label(part, model, "purpose", "Decision")
    owner, dependencies, rules, resources = None, set(), [], set()
    for child in part.children():
        if child.name == "purpose" or child.kind == "documentation":
            continue
        if child.kind == "partUsage" and child.is_reference:
            if child.name == "owner":
                specs = child.specializations
                types = [s.target_id for s in specs if s.kind == "typing"]
                require(
                    owner is None
                    and len(specs) == 2
                    and len(types) == 1
                    and types[0] in roles
                    and any(
                        s.kind == "redefines" and s.target_id == "Institutional::Decision::owner"
                        for s in specs
                    ),
                    f"{child.id}: redefine owner with a concrete Role",
                )
                owner = types[0]
            else:
                target = type_of(child)
                if target in pools:
                    resources.add(target)
                elif target in duties:
                    completions.add(target)
                else:
                    dependencies.add(target)
        elif child.kind == "constraintDef":
            rules.append(extract_rule(child))
        else:
            raise ValueError(f"{child.id}: unsupported decision member {child.kind}")
    for resource in sorted(resources):
        rules.extend(pools[resource])
    if not owner or not rules:
        raise ValueError(f"{part.id}: need owner and at least one constraint")
    return Decision(
        part.id,
        purpose,
        owner,
        roles[owner],
        tuple(sorted(dependencies)),
        tuple(rules),
        tuple(sorted(resources)),
        completions=tuple(sorted(completions)),
        note=documentation(part),
    )


def extract_team(part, model):
    name = label(part, model, "label", "Team")
    parent, rules = None, []
    for child in part.children():
        if child.name == "label":
            continue
        if child.kind == "constraintDef":
            rules.append(extract_rule(child))
        else:
            require(
                parent is None
                and child.kind == "partUsage"
                and child.is_reference
                and child.name == "parent",
                f"{child.id}: expected ref part parent",
            )
            parent = type_of(child)
    return Team(part.id, name, parent, tuple(rules))


def team_reference(part):
    refs = [c for c in part.children() if c.name == "team"]
    require(
        len(refs) == 1 and refs[0].kind == "partUsage" and refs[0].is_reference,
        f"{part.id}: expected team reference",
    )
    specs = refs[0].specializations
    targets = [s.target_id for s in specs if s.kind == "typing"]
    require(
        len(specs) == 2
        and len(targets) == 1
        and any(
            s.kind == "redefines" and s.target_id == "Organization::TeamRole::team" for s in specs
        ),
        f"{part.id}: redefine team with a concrete Team",
    )
    return targets[0]


def declarations(model):
    teams, role_teams = {}, {}
    roles: dict[str, str] = {}
    sources: dict[str, str] = {}
    parts, extensions, pools = [], [], {}
    for part in model.root.children():
        if part.id in ("Institutional", "Lifecycle", "Organization") and part.kind == "package":
            continue
        require(part.kind == "partDef", f"{part.id}: expected a part definition")
        base = specialization(
            part,
            (
                "Role",
                "Team",
                "TeamRole",
                "EvidenceSource",
                "Decision",
                "Mandate",
                "Obligation",
                "ResourcePool",
                "ExceptionPermit",
            ),
        )
        if base in ("Mandate", "Obligation", "ExceptionPermit"):
            extensions.append((part, base))
        elif base == "ResourcePool":
            members = list(part.children())
            require(
                members and all(c.kind == "constraintDef" for c in members),
                f"{part.id}: expected resource limits",
            )
            pools[part.id] = tuple(extract_rule(c, ("ResourceLimit",)) for c in members)
        elif base == "Decision":
            parts.append(part)
        elif base == "Team":
            teams[part.id] = extract_team(part, model)
        elif base in ("Role", "TeamRole"):
            role = label(part, model, "label", "Role")
            if base == "TeamRole":
                role_teams[part.id] = team_reference(part)
            require(
                len(list(part.children())) == (2 if base == "TeamRole" else 1)
                and role not in roles.values(),
                f"{part.id}: expected only a unique role label",
            )
            roles[part.id] = role
        else:
            source = label(part, model, "sourceId", base)
            fields = [c for c in part.children() if c.name != "sourceId"]
            require(
                fields and source not in sources.values(),
                f"{part.id}: expected a unique source with fields",
            )
            for field in fields:
                require(
                    field.kind == "attributeUsage" and type_of(field) == "ScalarValues::Integer",
                    f"{field.id}: expected an Integer field",
                )
                require(field.name not in sources, f"{field.id}: ambiguous evidence field")
                sources[field.name] = source
    obligations = {p.id for p, base in extensions if base == "Obligation"}
    decisions = [extract(p, model, roles, pools, obligations) for p in parts]
    unused = pools.keys() - {pool for d in decisions for pool in d.pools}
    require(not unused, f"Unreferenced resource pools: {sorted(unused)}")
    mandates, duties, permits = {}, {}, []
    for part, base in extensions:
        item = lifecycle_part(part, base, model, roles)
        if isinstance(item, ExceptionPermit):
            permits.append(item)
        elif isinstance(item, Mandate):
            require(item.decision not in mandates, f"{part.id}: duplicate mandate")
            mandates[item.decision] = item
        else:
            require(item.name not in duties, f"{part.id}: duplicate obligation")
            duties[item.name] = item
    return decisions, sources, mandates, duties, roles, tuple(permits), teams, role_teams


def lifecycle_part(part, base, model, roles):
    fields, rules = {}, []
    references = {"subjectDecision", "triggerDecision", "responsible", "authorization"}
    required = {
        "Mandate": {"subjectDecision", "quorum", "validDays", "maxAgeDays"},
        "Obligation": {"triggerDecision", "responsible", "dueDays", "task"},
        "ExceptionPermit": {"subjectDecision", "authorization", "guardName"},
    }[base]
    for child in part.children():
        if child.kind == "constraintDef" and base == "Obligation":
            rules.append(extract_rule(child, ("Completion",)))
            continue
        key = child.name
        require(key in required and key not in fields, f"{child.id}: unexpected member")
        specs = child.specializations
        require(
            any(
                s.kind == "redefines" and s.target_id == f"Lifecycle::{base}::{key}" for s in specs
            ),
            f"{child.id}: expected redefinition",
        )
        if key in references:
            targets = [s.target_id for s in specs if s.kind == "typing"]
            require(
                child.kind == "partUsage"
                and child.is_reference
                and len(specs) == 2
                and len(targets) == 1,
                f"{child.id}: expected typed reference",
            )
            fields[key] = targets[0]
        else:
            require(
                child.kind == "attributeUsage" and len(specs) == 1,
                f"{child.id}: expected attribute",
            )
            value = model.eval(key, context_symbol_id=part.id)
            if key in ("task", "guardName"):
                require(nonempty(value), f"{child.id}: expected nonempty text")
            else:
                require(
                    type(value) is int and 1 <= value <= 36500,
                    f"{child.id}: expected integer from 1 to 36500",
                )
            fields[key] = value
    require(required == fields.keys(), f"{part.id}: missing {sorted(required - fields.keys())}")
    if base == "ExceptionPermit":
        subject = fields["subjectDecision"]
        return ExceptionPermit(
            part.id, subject, subject + "::" + fields["guardName"], fields["authorization"]
        )
    if base == "Mandate":
        return Mandate(
            part.id,
            fields["subjectDecision"],
            fields["quorum"],
            fields["validDays"],
            fields["maxAgeDays"],
        )
    require(fields["responsible"] in roles and rules, f"{part.id}: need role and completion rule")
    return Obligation(
        part.id,
        fields["triggerDecision"],
        fields["responsible"],
        fields["task"],
        fields["dueDays"],
        tuple(rules),
    )


class OpenEvaluator:
    def __init__(self, model):
        self.model = model

    def evaluate(self, symbol, arguments):
        verdict = self.model.verify_constraint(symbol, named_arguments=arguments, engine="run")
        return Verdict(
            {"holds": True, "violated": False}.get(verdict.status), verdict.engine, str(verdict)
        )


def load(source):
    library = LIBRARY.read_text(encoding="utf-8")
    extension = LIBRARY.with_name("Lifecycle.sysml").read_text(encoding="utf-8")
    organization = LIBRARY.with_name("Organization.sysml").read_text(encoding="utf-8")
    model = opensysml.loads("\n".join([library, extension, organization, source]))
    if not model.ok:
        raise ValueError("SysML errors: " + " | ".join(map(str, model.diagnostics)))
    return library, extension, organization, model


class SysMLFrontend:
    def lower(self, source: str) -> Program:
        library, extension, organization, model = load(source)
        decisions, sources, mandates, duties, roles, permits, teams, role_teams = declarations(
            model
        )
        extended = (
            mandates
            or duties
            or permits
            or any(
                PREDICATES[r.kind].package != "Institutional" for d in decisions for r in d.rules
            )
        )
        # Keep snapshot revision identifiers stable when no lifecycle constructs are used.
        revision = fingerprint([library, extension, source] if extended else [library, source])
        if (
            teams
            or role_teams
            or any(r.kind in ("Convention", "ComplyOrExplain") for d in decisions for r in d.rules)
        ):
            revision = fingerprint([library, extension, organization, source])
        return Program(
            revision,
            tuple(decisions),
            sources,
            mandates,
            duties,
            roles,
            OpenEvaluator(model),
            permits,
            teams,
            role_teams,
        )
