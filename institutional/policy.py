"""Link decisions into a dependency graph and evaluate snapshots."""

from copy import deepcopy
from dataclasses import asdict
from types import MappingProxyType

from .authority import Authority, SnapshotAuthority
from .checks import check
from .exceptions import apply_permits, conflicts, unused_authorizers
from .frontend import Frontend
from .linker import link
from .records import fingerprint, require, validate_records


class Policy:
    def __init__(self, source: str, *, frontend: Frontend | None = None):
        if frontend is None:
            from .sysml import SysMLFrontend

            frontend = SysMLFrontend()
        self.source = source
        program = frontend.lower(source)
        graph = link(program)
        self.evaluator = program.evaluator
        self.revision = program.revision
        self.field_types = MappingProxyType(
            {k: program.field_types.get(k, "Integer") for k in program.sources}
        )
        self.sources = MappingProxyType(dict(program.sources))
        self.mandates = MappingProxyType(dict(program.mandates))
        self.duties = MappingProxyType(dict(program.duties))
        self.roles = MappingProxyType(dict(program.roles))
        self.teams = MappingProxyType(dict(program.teams))
        self.role_teams = MappingProxyType(dict(program.role_teams))
        self.decisions = graph.decisions
        self.permits = graph.permits
        self.inputs = graph.inputs
        self.order = graph.order

    @classmethod
    def from_path(cls, path, **options):
        from pathlib import Path

        from .project import load_source

        return cls(load_source(Path(path)), **options)

    def replay(self, history, as_of):
        from .history import replay

        return replay(self, history, as_of)

    def describe(self):
        return dict(
            policy=self.revision,
            sources=dict(self.sources),
            field_types=dict(self.field_types),
            roles=dict(self.roles),
            teams=[asdict(t) for t in self.teams.values()],
            role_teams=dict(self.role_teams),
            permits=[asdict(p) for p in self.permits.values()],
            mandates=[asdict(m) for m in self.mandates.values()],
            obligations=[asdict(d) for d in self.duties.values()],
            decisions=[asdict(self.decisions[name]) for name in self.order],
        )

    def compile(self, facts, approvals, previous=None):
        require(not self.mandates, "Lifecycle policy requires --history and --as-of")
        validate_records(facts, self.inputs, {"source", "version", "value"}, self.field_types)
        validate_records(approvals, self.decisions.keys(), {"role", "reviewer", "basis"})
        versions: dict[str, str] = {}
        for key, fact in facts.items():
            source = self.sources[key]
            if fact["source"] == source:
                require(
                    versions.setdefault(source, fact["version"]) == fact["version"],
                    f"{source}: mixed versions in one snapshot",
                )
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
                row.update(
                    previous_status=old["status"],
                    changes=changes,
                    affected_by=affected,
                    affected=bool(changes or affected),
                )
        return deepcopy(self.packet(reports))

    def packet(self, reports):
        return dict(
            format="institutional-packet/1",
            profile="lifecycle" if self.mandates else "snapshot",
            policy=self.revision,
            decisions=reports,
            attention=[
                k
                for k, v in reports.items()
                if v["status"] not in ("CURRENT", "WAITING", "DORMANT")
            ],
        )

    def _evaluate(self, facts, authority: Authority, stale, evaluator=None, register=None):
        local = {
            name: [
                check(r, facts, self.sources, evaluator or self.evaluator, stale.get(name, ()))
                for r in d.rules
            ]
            for name, d in self.decisions.items()
        }
        dormant = unused_authorizers(self.permits, local)
        reports: dict[str, dict] = {}
        for name in self.order:
            d = self.decisions[name]
            checks = local[name]
            keys = {key for r in d.rules for key in r.inputs}
            used = {k: facts[k] for k in sorted(keys) if k in facts}
            conditional = apply_permits(checks, self.permits, reports)
            requires = sorted(set(d.requires).union(conditional))
            parents = {p: reports[p]["basis"] for p in requires}
            waiting = [p for p in requires if reports[p]["status"] != "CURRENT"]
            receipts, pending = {}, []
            if d.completions:
                require(register is not None, "Completion edges need a lifecycle register")
                receipts, pending = register.resolve(d.completions, reports)
            outcomes = {c["outcome"] for c in checks}
            departures = [c["rule"] for c in checks if c["outcome"] == "DEPARTURE"]
            basis = None
            approval = None
            if name in dormant:
                status, reason = "DORMANT", "No failed guard calls for this exception"
            elif "FAIL" in outcomes:
                status, reason = "BLOCKED", "A policy condition failed"
            elif "UNKNOWN" in outcomes:
                status, reason = "UNKNOWN", "Resolve incomplete evidence or evaluation"
            elif waiting or pending:
                status, reason = "WAITING", "Resolve upstream: " + ", ".join(waiting + pending)
            else:
                inputs = [self.revision, name, used, parents]
                if receipts:
                    inputs.append(receipts)
                basis = fingerprint(inputs)
                status, reason, approval = authority.assess(d, basis)
                if departures and status == "REVIEW":
                    reason += ". Explain " + ", ".join(departures)
                if conflicts(approval, conditional, reports):
                    status, reason = "BLOCKED", "Permit and subject require independent reviewers"
                    basis = None
            advice = [
                check(r, facts, self.sources, evaluator or self.evaluator, stale.get(name, ()))
                for r in d.conventions
            ]
            advisory_keys = {k for r in d.conventions for k in r.inputs}
            reports[name] = dict(
                team=self.role_teams.get(d.owner),
                departures=departures,
                conventions=advice,
                advisory_evidence={k: facts[k] for k in sorted(advisory_keys) if k in facts},
                purpose=d.purpose,
                note=d.note,
                owner=d.owner,
                role=d.reviewer,
                requires=requires,
                pools=list(d.pools),
                waiting=waiting,
                waiting_for_obligations=pending,
                completions=receipts,
                evidence=used,
                checks=checks,
                status=status,
                reason=reason,
                basis=basis,
                recorded_approval=approval,
            )
        return reports
