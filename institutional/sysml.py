"""OpenSysML frontend. All symbol traversal lives here."""
from pathlib import Path

import opensysml

from .domain import Decision, Rule
from .records import nonempty, require


def type_of(symbol):
    specs = symbol.specializations
    require(len(specs) == 1 and specs[0].kind == "typing", f"{symbol.id}: expected one type")
    return specs[0].target_id


LIBRARY = Path(__file__).parent.parent / "library" / "Institutional.sysml"


def specialization(symbol, allowed):
    specs = symbol.specializations
    targets = {"Institutional::" + name: name for name in allowed}
    require(len(specs) == 1 and specs[0].kind == "specializes"
            and specs[0].target_id in targets,
            f"{symbol.id}: specialize one of {', '.join(allowed)}")
    return targets[specs[0].target_id]


def label(part, model, field, base):
    matches = [c for c in part.children() if c.name == field]
    require(len(matches) == 1 and matches[0].kind == "attributeUsage",
            f"{part.id}: expected one {field}")
    specs = matches[0].specializations
    require(len(specs) == 1 and specs[0].kind == "redefines"
            and specs[0].target_id == f"Institutional::{base}::{field}",
            f"{part.id}: redefine {field}")
    value = model.eval(field, context_symbol_id=part.id)
    require(nonempty(value), f"{part.id}.{field}: expected nonempty text")
    return value


def extract_rule(child):
    kind = specialization(child, ("Assumption", "Guard"))
    inputs = []
    for arg in child.children():
        require(arg.kind == "referenceUsage" and arg.metadata.get("direction") == "in"
                and type_of(arg) == "ScalarValues::Integer",
                f"{arg.id}: expected an Integer input")
        inputs.append(arg.name)
    require(inputs and len(inputs) == len(set(inputs)), f"{child.id}: expected unique inputs")
    return Rule(child.id, kind, tuple(inputs))


def extract(part, model, roles):
    purpose = label(part, model, "purpose", "Decision")
    owner, dependencies, rules = None, set(), []
    for child in part.children():
        if child.name == "purpose":
            continue
        if child.kind == "partUsage" and child.is_reference:
            if child.name == "owner":
                specs = child.specializations
                types = [s.target_id for s in specs if s.kind == "typing"]
                require(owner is None and len(specs) == 2 and len(types) == 1
                        and types[0] in roles and any(s.kind == "redefines" and
                        s.target_id == "Institutional::Decision::owner" for s in specs),
                        f"{child.id}: redefine owner with a concrete Role")
                owner = types[0]
            else:
                dependencies.add(type_of(child))
        elif child.kind == "constraintDef":
            rules.append(extract_rule(child))
        else:
            raise ValueError(f"{child.id}: unsupported decision member {child.kind}")
    require(owner and rules, f"{part.id}: need owner and at least one constraint")
    return Decision(part.id, purpose, owner, roles[owner], tuple(sorted(dependencies)), tuple(rules))


def declarations(model):
    roles, sources, parts = {}, {}, []
    for part in model.root.children():
        if part.id == "Institutional" and part.kind == "package":
            continue
        require(part.kind == "partDef", f"{part.id}: expected a part definition")
        base = specialization(part, ("Role", "EvidenceSource", "Decision"))
        if base == "Decision":
            parts.append(part)
        elif base == "Role":
            role = label(part, model, "label", base)
            require(len(list(part.children())) == 1 and role not in roles.values(),
                    f"{part.id}: expected only a unique role label")
            roles[part.id] = role
        else:
            source = label(part, model, "sourceId", base)
            fields = [c for c in part.children() if c.name != "sourceId"]
            require(fields and source not in sources.values(),
                    f"{part.id}: expected a unique source with fields")
            for field in fields:
                require(field.kind == "attributeUsage" and type_of(field) == "ScalarValues::Integer",
                        f"{field.id}: expected an Integer field")
                require(field.name not in sources, f"{field.id}: ambiguous evidence field")
                sources[field.name] = source
    return [extract(p, model, roles) for p in parts], sources



def load(source):
    library = LIBRARY.read_text(encoding="utf-8")
    model = opensysml.loads(library + "\n" + source)
    if not model.ok:
        raise ValueError("SysML errors: " + " | ".join(map(str, model.diagnostics)))
    return library, model
