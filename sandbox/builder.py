"""Validate graph drafts, emit bounded SysML and simulate an independent case."""

import re
from graphlib import CycleError, TopologicalSorter

from institutional.events import day, parse
from institutional.history import Replay
from institutional.records import require

from .model import DATE, UNTIL, compile_policy

KINDS = ("team", "role", "decision", "evidence", "rule")
OPS = (">=", ">", "<=", "<", "==", "!=")
EFFECTS = ("Guard", "Prohibition", "Convention")
MAX_NODES = 80


def integer(value):
    return type(value) is int and -1000000 <= value <= 1000000


def validate(nodes):
    require(isinstance(nodes, list) and len(nodes) <= MAX_NODES, "Provide at most 80 nodes.")
    items = {}
    issues = []

    def alert(key, text, severity="error"):
        issues.append(dict(id=key, message=text, severity=severity))

    names = set()
    for n in nodes:
        require(
            isinstance(n, dict)
            and isinstance(n.get("id"), str)
            and re.fullmatch("n[0-9]{1,9}", n["id"]),
            "Invalid node identifier.",
        )
        key = n["id"]
        require(key not in items and n.get("type") in KINDS, "Duplicate ID or unknown node type.")
        require(isinstance(n.get("name"), str), "A name must be text.")
        items[key] = n
        name = n["name"].strip()
        if not name or len(name) > 60 or not name.isprintable():
            alert(key, "Enter a name of 1–60 printable characters.")
        token = (n["type"], name.casefold())
        if token in names:
            alert(key, "Choose a unique name for this type.")
        names.add(token)

    def valid(ref, *types):
        return isinstance(ref, str) and ref in items and items[ref]["type"] in types

    parents = {}
    graph = {}
    rules = []
    for key, n in items.items():
        kind = n["type"]
        if kind == "team":
            p = n.get("parent", "")
            if p != "" and not valid(p, "team"):
                alert(key, "Choose an existing parent team.")
            else:
                parents[key] = [p] if p else []
        elif kind == "role":
            if not valid(n.get("team"), "team"):
                alert(key, "Assign this role to a team.")
            if type(n.get("staffed")) is not bool:
                alert(key, "Set whether this role is staffed.")
        elif kind == "decision":
            if not valid(n.get("owner"), "role"):
                alert(key, "Choose an accountable role.")
            if type(n.get("approve")) is not bool:
                alert(key, "Set the simulated vote.")
            deps = n.get("requires")
            if (
                not isinstance(deps, list)
                or not all(valid(v, "decision") for v in deps)
                or len(set(deps)) != len(deps)
            ):
                alert(key, "Select distinct existing prerequisites.")
            else:
                graph[key] = deps
        elif kind == "evidence":
            if n.get("value") is not None and not integer(n["value"]):
                alert(
                    key,
                    "Supply a whole number between −1,000,000 and 1,000,000 or clear the value.",
                )
        elif kind == "rule":
            if not valid(n.get("target"), "decision", "team"):
                alert(key, "Attach this rule to a decision or team.")
            if not valid(n.get("input"), "evidence"):
                alert(key, "Choose an evidence input.")
            if (
                n.get("effect") not in EFFECTS
                or n.get("op") not in OPS
                or not integer(n.get("threshold"))
            ):
                alert(
                    key,
                    "Supply a valid rule and an integer threshold between −1,000,000 and 1,000,000.",
                )
            rules.append(n)
    for edges, kind in [(parents, "Team"), (graph, "Dependency")]:
        try:
            TopologicalSorter(edges).prepare()
        except CycleError as error:
            cycle = error.args[1]
            alert(cycle[0], kind + " cycle. " + " → ".join(items[i]["name"] for i in cycle))
    if not graph:
        alert("", "Add a decision to evaluate this institution.")
    if issues:
        return items, issues, set()
    active = set()
    used_roles = set()
    for key in graph:
        owner = items[key]["owner"]
        used_roles.add(owner)
        scope = {key}
        team = items[owner]["team"]
        while team:
            scope.add(team)
            team = items[team].get("parent")
        applies = [r for r in rules if r["target"] in scope]
        if not any(r["effect"] != "Convention" for r in applies):
            alert(
                key,
                "Add a mandatory rule here or on an owning team. Advice alone cannot authorize a decision.",
            )
        active.update(r["id"] for r in applies)
    inputs = {items[k]["input"] for k in active}
    for key, n in items.items():
        if n["type"] == "rule" and key not in active:
            alert(key, "No decision inherits this rule.", "warning")
        if n["type"] == "role" and key not in used_roles:
            alert(key, "No decision uses this role.", "warning")
        if n["type"] == "evidence" and key not in inputs:
            alert(key, "No active rule reads this evidence.", "warning")
    return items, issues, active


def generate(items, active):
    """Only generated identifiers, validated integers and enumerated tokens enter source."""
    lines = [
        "private import ScalarValues::*;",
        "private import Institutional::*;",
        "private import Lifecycle::*;",
        "private import Organization::*;",
    ]
    inputs = {items[k]["input"] for k in active}
    for key, n in items.items():
        kind = n["type"]
        if kind == "rule" or (kind == "evidence" and key not in inputs):
            continue
        base = {
            "team": "Team",
            "role": "TeamRole",
            "decision": "Decision",
            "evidence": "EvidenceSource",
        }[kind]
        lines.append(f"part def {key} :> {base} {{")
        field = {"decision": "purpose", "evidence": "sourceId"}.get(kind, "label")
        lines.append(f'    attribute :>> {field} = "{key}";')
        if kind == "team" and n.get("parent"):
            lines.append(f"    ref part parent : {n['parent']};")
        if kind == "role":
            lines.append(f"    ref part :>> team : {n['team']};")
        if kind == "evidence":
            lines.append(f"    attribute value{key} : Integer;")
        if kind == "decision":
            lines.append(f"    ref part :>> owner : {n['owner']};")
            for p in n["requires"]:
                lines.append(f"    ref part needs{p} : {p};")
        for rid, r in items.items():
            if rid not in active or r["target"] != key:
                continue
            arg = "value" + r["input"]
            lines.extend(
                [
                    f"    constraint def {rid} :> {r['effect']} {{",
                    f"        in {arg} : Integer;",
                    f"        {arg} {r['op']} {r['threshold']}",
                    "    }",
                ]
            )
        lines.append("}")
        if kind == "decision":
            lines.append(f"""part def seat{key} :> Mandate {{
    ref part :>> subjectDecision : {key};
    attribute :>> quorum = 1;
    attribute :>> validDays = 1;
    attribute :>> maxAgeDays = 1;
}}""")
    return "\n".join(lines)


def simulate_graph(nodes):
    items, issues, active = validate(nodes)
    if any(i["severity"] == "error" for i in issues):
        return dict(issues=issues)
    source = generate(items, active)
    policy = compile_policy(source)
    events = []
    when = day(DATE)
    run = Replay(policy, when)

    def emit(kind, key, **data):
        row = dict(kind=kind, id=kind + key, at=DATE, **data)
        run.apply(next(parse([row])))
        events.append(row)

    for field, key in policy.sources.items():
        value = items[key].get("value")
        if value is not None:
            emit("observe", key, source=key, version="1", values={field: value})
    for key, n in items.items():
        if n["type"] == "role" and n["staffed"]:
            emit("join", key, actor="holder" + key, team=n["team"], until=UNTIL)
    for key in policy.order:
        d = items[key]
        owner = d["owner"]
        if items[owner]["staffed"]:
            emit("grant", key, actor="holder" + owner, decision=key, until=UNTIL)
            basis = run.evaluate(when)[key]["basis"]
            if basis and d["approve"]:
                emit("approve", key, grant="grant" + key, basis=basis, rationale="Simulated only")
    # Final replay validates all record IDs and ordering as a single history.
    packet = policy.replay(events, DATE)
    for key, row in packet["decisions"].items():
        for c in row["checks"] + row["conventions"]:
            if c["outcome"] == "PASS":
                continue
            rid = c["rule"].split("::")[-1]
            rule = items[rid]
            evidence = items[rule["input"]]
            message = (
                "Missing evidence"
                if evidence.get("value") is None
                else "Evaluation unknown"
                if c["outcome"] == "UNKNOWN"
                else "Prohibited condition holds"
                if c["kind"] == "Prohibition"
                else "Rule unmet"
            )
            issues.append(
                dict(
                    id=rid,
                    decision=key,
                    message=f"{message} · {evidence['name']} {rule['op']} {rule['threshold']} (observed {evidence.get('value') if evidence.get('value') is not None else 'missing'})",
                    severity="warning" if c["kind"] == "Convention" else "blocker",
                )
            )
        if row["status"] == "REVIEW":
            staffed = items[row["owner"]]["staffed"]
            issues.append(
                dict(
                    id=key if staffed else row["owner"],
                    decision=key,
                    message="Simulated approval withheld."
                    if staffed
                    else "The accountable role is vacant.",
                    severity="warning",
                )
            )
        if row["waiting"]:
            issues.append(
                dict(
                    id=key,
                    message="Waiting for " + ", ".join(items[k]["name"] for k in row["waiting"]),
                    severity="waiting",
                )
            )
    return dict(
        issues=issues,
        decisions=packet["decisions"],
        source=source,
        history=events,
        revision=policy.revision,
    )
