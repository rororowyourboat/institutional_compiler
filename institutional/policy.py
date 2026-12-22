"""Link decisions into a dependency graph and evaluate snapshots."""
from dataclasses import asdict
from graphlib import TopologicalSorter

from .records import fingerprint, require, validate_records
from .authority import Authority, SnapshotAuthority
from .checks import check, LIFECYCLE_RULES
from .sysml import declarations, load, OpenEvaluator


class Policy:
    def __init__(self, source):
        library, extension, model = load(source)
        self.evaluator = OpenEvaluator(model)
        decisions, self.sources, self.mandates, self.duties, self.roles = declarations(model)
        extended = self.mandates or self.duties or any(
            r.kind in LIFECYCLE_RULES for d in decisions for r in d.rules)
        self.revision = fingerprint([library, extension, source] if extended else [library, source])
        self.decisions = {d.name: d for d in decisions}
        require(decisions and len(decisions) == len(self.decisions), "Expected unique decisions")
        self.inputs = {i for d in decisions for r in d.rules for i in r.inputs}
        if extended:
            require(self.mandates.keys() == self.decisions.keys(),
                    "Lifecycle policies require one mandate per decision")
        completion = set()
        for duty in self.duties.values():
            require(duty.trigger in self.decisions, f"{duty.name}: unresolved trigger")
            completion.update(i for r in duty.rules for i in r.inputs)
        require(not self.inputs & completion, "Completion fields cannot be decision inputs")
        fields = self.inputs | completion
        require(fields == self.sources.keys(),
                f"Unbound inputs: {sorted(fields - self.sources.keys())}, "
                f"unused fields: {sorted(self.sources.keys() - fields)}")
        graph = {d.name: d.requires for d in decisions}
        for d in decisions:
            require(set(d.requires) <= graph.keys(), f"{d.name}: unresolved prerequisite")
        self.order = list(TopologicalSorter(graph).static_order())

    def describe(self):
        return dict(policy=self.revision, sources=self.sources, roles=self.roles,
                    mandates=[asdict(m) for m in self.mandates.values()],
                    obligations=[asdict(d) for d in self.duties.values()],
                    decisions=[asdict(self.decisions[name]) for name in self.order])

    def compile(self, facts, approvals, previous=None):
        require(not self.mandates, "Lifecycle policy requires --history and --as-of")
        validate_records(facts, self.inputs, {"source", "version", "value"})
        validate_records(approvals, self.decisions.keys(), {"role", "reviewer", "basis"})
        versions = {}
        for key, fact in facts.items():
            source = self.sources[key]
            if fact["source"] == source:
                require(versions.setdefault(source, fact["version"]) == fact["version"],
                        f"{source}: mixed versions in one snapshot")
        reports = self._evaluate(facts, SnapshotAuthority(approvals), {})
        for name, report in reports.items():
            report["recorded_approval"] = approvals.get(name)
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
        return self.packet(reports)

    def packet(self, reports):
        return dict(policy=self.revision, decisions=reports,
                    attention=[k for k, v in reports.items() if v["status"] not in ("CURRENT", "WAITING")])

    def _evaluate(self, facts, authority: Authority, stale):
        reports = {}
        for name in self.order:
            d = self.decisions[name]
            checks = [check(r, facts, self.sources, self.evaluator, stale.get(name, ())) for r in d.rules]
            keys = {key for r in d.rules for key in r.inputs}
            used = {k: facts[k] for k in sorted(keys) if k in facts}
            parents = {p: reports[p]["basis"] for p in d.requires}
            waiting = [p for p in d.requires if reports[p]["status"] != "CURRENT"]
            outcomes = {c["outcome"] for c in checks}
            basis = None
            approval = None
            if "FAIL" in outcomes:
                status, reason = "BLOCKED", "A policy condition failed"
            elif "UNKNOWN" in outcomes:
                status, reason = "UNKNOWN", "Resolve incomplete evidence or evaluation"
            elif waiting:
                status, reason = "WAITING", "Resolve upstream: " + ", ".join(waiting)
            else:
                basis = fingerprint([self.revision, name, used, parents])
                status, reason, approval = authority.assess(d, basis)
            reports[name] = dict(purpose=d.purpose, owner=d.owner, role=d.reviewer, requires=list(d.requires),
                                 waiting=waiting, evidence=used, checks=checks, status=status,
                                 reason=reason, basis=basis, recorded_approval=approval)
        return reports
