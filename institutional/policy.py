"""Link decisions into a dependency graph and evaluate snapshots."""
from dataclasses import asdict
from graphlib import TopologicalSorter

from .records import fingerprint, require, validate_records
from .sysml import declarations, load


class Policy:
    def __init__(self, source):
        library, self.model = load(source)
        self.revision = fingerprint([library, source])
        decisions, self.sources = declarations(self.model)
        self.decisions = {d.name: d for d in decisions}
        require(decisions and len(decisions) == len(self.decisions), "Expected unique decisions")
        self.inputs = {i for d in decisions for r in d.rules for i in r.inputs}
        require(self.inputs == self.sources.keys(),
                f"Unbound inputs: {sorted(self.inputs - self.sources.keys())}, "
                f"unused fields: {sorted(self.sources.keys() - self.inputs)}")
        graph = {d.name: d.requires for d in decisions}
        for d in decisions:
            require(set(d.requires) <= graph.keys(), f"{d.name}: unresolved prerequisite")
        self.order = list(TopologicalSorter(graph).static_order())

    def describe(self):
        return dict(policy=self.revision, sources=self.sources,
                    decisions=[asdict(self.decisions[name]) for name in self.order])

    def check(self, rule, facts):
        missing = sorted(set(rule.inputs) - facts.keys())
        check = dict(rule=rule.symbol, kind=rule.kind, inputs=list(rule.inputs),
                     expected_sources={k: self.sources[k] for k in rule.inputs})
        if missing:
            return dict(check, outcome="UNKNOWN", diagnostic="Missing: " + ", ".join(missing))
        wrong = [f"{k}: expected {self.sources[k]}, got {facts[k]['source']}"
                 for k in rule.inputs if facts[k]["source"] != self.sources[k]]
        if wrong:
            return dict(check, outcome="UNKNOWN", diagnostic=", ".join(wrong))
        args = {key: facts[key]["value"] for key in rule.inputs}
        verdict = self.model.verify_constraint(rule.symbol, named_arguments=args, engine="run")
        outcome = {"holds": "PASS", "violated": "FAIL"}.get(verdict.status, "UNKNOWN")
        return dict(check, outcome=outcome, engine=verdict.engine, diagnostic=str(verdict))

    def compile(self, facts, approvals, previous=None):
        validate_records(facts, self.inputs, {"source", "version", "value"})
        validate_records(approvals, self.decisions.keys(), {"role", "reviewer", "basis"})
        versions = {}
        for key, fact in facts.items():
            source = self.sources[key]
            if fact["source"] == source:
                require(versions.setdefault(source, fact["version"]) == fact["version"],
                        f"{source}: mixed versions in one snapshot")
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
            reports[name] = dict(purpose=d.purpose, owner=d.owner, role=d.reviewer, requires=list(d.requires),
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
