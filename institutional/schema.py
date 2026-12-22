"""Generate JSON Schema contracts from linked policy inputs."""

from .events import FIELDS
from .records import require

TEXT = {"type": "string", "pattern": r"\S"}
INTEGER = {"type": "integer", "minimum": -(2**53) + 1, "maximum": 2**53 - 1}
SCALARS: dict[str, dict] = {"Integer": INTEGER, "Boolean": {"type": "boolean"}, "String": TEXT}
DATE = {"type": "string", "format": "date", "pattern": r"^\d{4}-\d{2}-\d{2}$"}


def record(properties, *, partial=False):
    result = dict(type="object", properties=properties, additionalProperties=False)
    if not partial:
        result["required"] = sorted(properties)
    return result


def evidence(policy, fields):
    return record(
        {
            name: record(
                dict(
                    source={"const": policy.sources[name]},
                    version=TEXT,
                    value=SCALARS[policy.field_types[name]],
                )
            )
            for name in sorted(fields)
        },
        partial=True,
    )


def events(policy):
    by_source: dict[str, dict[str, dict]] = {}
    for field in sorted(policy.inputs):
        by_source.setdefault(policy.sources[field], {})[field] = SCALARS[policy.field_types[field]]
    receipt_fields = policy.sources.keys() - policy.inputs
    variants = []
    for kind, fields in FIELDS.items():
        if kind in ("join", "leave") and not policy.teams:
            continue
        if kind in ("fulfill", "assign") and not policy.duties:
            continue
        base = {
            "id": dict(TEXT, **{"not": {"pattern": "^clock:"}}),
            "at": DATE,
            "kind": {"const": kind},
        }
        base.update({name: TEXT for name in fields.split()})
        if kind == "observe":
            for source, props in by_source.items():
                values = dict(record(props, partial=True), minProperties=1)
                variant = record(dict(base, source={"const": source}, values=values))
                variant["properties"].update(
                    observed_on=DATE,
                    origins=dict(type="array", items=TEXT, minItems=1, uniqueItems=True),
                )
                variants.append(variant)
            continue
        if kind == "retract":
            base["source"] = {"enum": sorted(by_source)}
        if kind == "join":
            base["team"] = {"enum": sorted(policy.teams)}
        if kind == "grant":
            base["decision"] = {"enum": sorted(policy.decisions)}
        if kind == "assign":
            base["role"] = {"enum": sorted({d.responsible for d in policy.duties.values()})}
        if "until" in base:
            base["until"] = DATE
        if "basis" in base:
            base["basis"] = {"type": "string", "pattern": "^[a-f0-9]{64}$"}
        if kind == "fulfill":
            base["evidence"] = dict(evidence(policy, receipt_fields), minProperties=1)
        variant = record(base)
        if kind == "approve":
            norms = {
                r.symbol: TEXT
                for d in policy.decisions.values()
                for r in d.rules
                if r.kind == "ComplyOrExplain"
            }
            if norms:
                variant["properties"]["departures"] = dict(
                    record(norms, partial=True), minProperties=1
                )
        variants.append(variant)
    return dict(type="array", items={"oneOf": variants})


def schema(policy, mode):
    if mode == "history":
        require(policy.mandates, "History schema requires mandates")
        body = events(policy)
    else:
        require(not policy.mandates, "Use --schema history for lifecycle policies")
        if mode == "facts":
            body = evidence(policy, policy.inputs)
        elif mode == "approvals":
            body = record(
                {
                    name: record(
                        dict(
                            reviewer=TEXT,
                            role={"const": d.reviewer},
                            basis={"type": "string", "pattern": "^[a-f0-9]{64}$"},
                        )
                    )
                    for name, d in policy.decisions.items()
                },
                partial=True,
            )
        else:
            raise ValueError(f"Unknown schema {mode}")
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": f"Institutional {mode} for {policy.revision}",
        **body,
    }
