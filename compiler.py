"""Compile a small SysML v2 decision profile into a review packet."""
import argparse
from dataclasses import dataclass
from graphlib import TopologicalSorter
from hashlib import sha256
import json
from pathlib import Path
import sys

import opensysml


@dataclass(frozen=True)
class Rule:
    symbol: str
    inputs: tuple[str, ...]


@dataclass(frozen=True)
class Decision:
    name: str
    purpose: str
    reviewer: str
    requires: tuple[str, ...]
    rules: tuple[Rule, ...]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def type_of(symbol):
    specs = symbol.specializations
    require(len(specs) == 1 and specs[0].kind == "typing", f"{symbol.id}: expected one type")
    return specs[0].target_id


def extract(part, model):
    require(part.kind == "partDef" and not part.specializations,
            f"{part.id}: expected a standalone decision part definition")
    labels, dependencies, rules = {}, set(), []
    for child in part.children():
        if child.kind == "attributeUsage":
            require(child.name in ("purpose", "reviewer") and
                    type_of(child) == "ScalarValues::String", f"{child.id}: unsupported attribute")
            value = model.eval(child.name, context_symbol_id=part.id)
            require(nonempty(value), f"{child.id}: expected nonempty text")
            labels[child.name] = value
        elif child.kind == "partUsage" and child.is_reference:
            dependencies.add(type_of(child))
        elif child.kind == "constraintDef":
            inputs = []
            for arg in child.children():
                require(arg.kind == "referenceUsage" and arg.metadata.get("direction") == "in"
                        and type_of(arg) == "ScalarValues::Integer",
                        f"{arg.id}: expected an Integer input")
                inputs.append(arg.name)
            require(inputs, f"{child.id}: expected evidence inputs")
            rules.append(Rule(child.id, tuple(inputs)))
        else:
            raise ValueError(f"{child.id}: unsupported decision member {child.kind}")
    require(labels.keys() == {"purpose", "reviewer"} and rules,
            f"{part.id}: need purpose, reviewer and at least one constraint")
    return Decision(part.id, **labels, requires=tuple(sorted(dependencies)), rules=tuple(rules))


def fingerprint(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(encoded.encode()).hexdigest()


class Policy:
    def __init__(self, source):
        self.model = opensysml.loads(source)
        if not self.model.ok:
            raise ValueError("SysML errors: " + " | ".join(map(str, self.model.diagnostics)))
        self.revision = fingerprint(source)
        decisions = [extract(part, self.model) for part in self.model.root.children()]
        self.decisions = {d.name: d for d in decisions}
        require(decisions and len(decisions) == len(self.decisions), "Expected unique decisions")
        self.inputs = {i for d in decisions for r in d.rules for i in r.inputs}
        graph = {d.name: d.requires for d in decisions}
        for d in decisions:
            require(set(d.requires) <= graph.keys(), f"{d.name}: unresolved prerequisite")
        self.order = list(TopologicalSorter(graph).static_order())

    def check(self, rule, facts):
        missing = sorted(set(rule.inputs) - facts.keys())
        check = dict(rule=rule.symbol, inputs=list(rule.inputs))
        if missing:
            return dict(check, outcome="UNKNOWN", diagnostic="Missing: " + ", ".join(missing))
        args = {key: facts[key]["value"] for key in rule.inputs}
        verdict = self.model.verify_constraint(rule.symbol, named_arguments=args, engine="run")
        outcome = {"holds": "PASS", "violated": "FAIL"}.get(verdict.status, "UNKNOWN")
        return dict(check, outcome=outcome, engine=verdict.engine, diagnostic=str(verdict))

    def compile(self, facts, approvals, previous=None):
        validate_records(facts, self.inputs, {"source", "version", "value"})
        validate_records(approvals, self.decisions.keys(), {"role", "reviewer", "basis"})
        reports = {}
        for name in self.order:
            d = self.decisions[name]
            checks = [self.check(r, facts) for r in d.rules]
            keys = {key for r in d.rules for key in r.inputs}
            used = {k: facts[k] for k in sorted(keys) if k in facts}
            parents = {p: reports[p]["basis"] for p in d.requires}
            waiting = [p for p in d.requires if reports[p]["status"] != "CURRENT"]
            outcomes = {c["outcome"] for c in checks}
            basis = None
            approval = approvals.get(name)
            if "FAIL" in outcomes:
                status, reason = "BLOCKED", "A policy condition failed"
            elif "UNKNOWN" in outcomes:
                status, reason = "UNKNOWN", "Resolve incomplete evidence or evaluation"
            elif waiting:
                status, reason = "WAITING", "Resolve upstream: " + ", ".join(waiting)
            else:
                basis = fingerprint([self.revision, name, used, parents])
                if not approval:
                    status, reason = "REVIEW", "No approval on record"
                elif approval["role"] != d.reviewer:
                    status, reason = "REVIEW", "Approval role does not match"
                elif approval["basis"] != basis:
                    status, reason = "REVIEW", "Approval covers a different basis"
                else:
                    status, reason = "CURRENT", "Recorded approval matches this basis"
            reports[name] = dict(purpose=d.purpose, role=d.reviewer, requires=list(d.requires),
                                 waiting=waiting, evidence=used, checks=checks, status=status,
                                 reason=reason, basis=basis, recorded_approval=approval)
        if previous is not None:
            before = self.compile(previous, approvals)["decisions"]
            for name in self.order:
                row, old = reports[name], before[name]
                changes = {}
                for key in sorted(row["evidence"].keys() | old["evidence"].keys()):
                    prior, current = old["evidence"].get(key), row["evidence"].get(key)
                    if prior != current:
                        changes[key] = {"before": prior, "after": current}
                affected = [p for p in row["requires"] if reports[p]["affected"]]
                row.update(previous_status=old["status"], changes=changes,
                           affected_by=affected, affected=bool(changes or affected))
        return dict(policy=self.revision, decisions=reports,
                    attention=[k for k, v in reports.items() if v["status"] not in ("CURRENT", "WAITING")])


def validate_records(records, allowed, fields):
    require(isinstance(records, dict), "Expected a JSON object keyed by identifier")
    extra = records.keys() - allowed
    require(not extra, f"Undeclared records: {sorted(extra)}")
    for key, record in records.items():
        require(isinstance(record, dict) and record.keys() == fields,
                f"{key}: expected fields {sorted(fields)}")
        for field, value in record.items():
            if field == "value":
                require(type(value) is int and -(2**53) < value < 2**53,
                        f"{key}: expected a safe integer value")
            else:
                require(nonempty(value), f"{key}.{field}: expected nonempty text")


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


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
            lines.append(f"- {check['outcome']} {check['rule']} — {check['diagnostic']}")
        for key, item in decision["evidence"].items():
            lines.append(f"- {key} = {item['value']} ({item['source']} v{item['version']})")
        if decision["requires"]:
            lines.append("Depends on: " + ", ".join(decision["requires"]))
        if decision["basis"]:
            lines.append("Basis: " + decision["basis"])
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy", type=Path)
    parser.add_argument("facts", type=Path)
    parser.add_argument("--approvals", type=Path)
    parser.add_argument("--previous", type=Path, help="Earlier facts under the same policy")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        policy = Policy(args.policy.read_text(encoding="utf-8"))
        packet = policy.compile(read(args.facts), read(args.approvals) if args.approvals else {},
                                read(args.previous) if args.previous else None)
    except (ValueError, OSError, opensysml.OpenSysMLError) as exc:
        print(f"Compilation failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(packet, indent=2) if args.json else render(packet))
    return int(any(d["status"] != "CURRENT" for d in packet["decisions"].values()))


if __name__ == "__main__":
    sys.exit(main())
