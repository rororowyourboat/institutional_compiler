"""Link decisions into a dependency graph and evaluate snapshots."""

from dataclasses import asdict
from graphlib import TopologicalSorter

from .authority import Authority, SnapshotAuthority
from .checks import LIFECYCLE_RULES, check
from .exceptions import apply_permits, conflicts, link_permits, unused_authorizers
from .frontend import Frontend
from .records import fingerprint, require, validate_records
from .teams import scope


class Policy:
    def __init__(self, source: str, *, frontend: Frontend | None = None):
        if frontend is None:
            from .sysml import SysMLFrontend

            frontend = SysMLFrontend()
        program = frontend.lower(source)
        self.evaluator = program.evaluator
        self.sources = dict(program.sources)
        self.mandates = dict(program.mandates)
        self.duties = dict(program.duties)
        self.roles = dict(program.roles)
        self.revision = program.revision
        self.teams = program.teams
        self.role_teams = program.role_teams
        decisions = scope(program)
        extended = (
            self.teams
            or any(d.conventions for d in decisions)
            or program.permits
            or self.mandates
            or self.duties
            or any(r.kind in LIFECYCLE_RULES for d in decisions for r in d.rules)
        )
        self.decisions = {d.name: d for d in decisions}
        require(decisions and len(decisions) == len(self.decisions), "Expected unique decisions")
        require(self.revision, "Expected policy revision")
        require(len(set(self.roles.values())) == len(self.roles), "Duplicate role labels")
        for d in decisions:
            require(
                d.owner in self.roles and self.roles[d.owner] == d.reviewer,
                f"{d.name}: invalid reviewing role",
            )
            require(
                d.rules
                and all(
                    r.kind in ("Guard", "Assumption", *LIFECYCLE_RULES) and r.inputs
                    for r in d.rules
                ),
                f"{d.name}: invalid rules",
            )
        self.inputs = {i for d in decisions for r in d.rules + d.conventions for i in r.inputs}
        if extended:
            require(
                self.mandates.keys() == self.decisions.keys(),
                "Lifecycle policies require one mandate per decision",
            )
        for key, mandate in self.mandates.items():
            require(
                mandate.decision == key
                and all(
                    type(n) is int and 1 <= n <= 36500
                    for n in (mandate.quorum, mandate.valid_days, mandate.max_age_days)
                ),
                f"{key}: invalid mandate",
            )
        completion = set()
        for key, duty in self.duties.items():
            require(
                duty.name == key
                and duty.responsible in self.roles
                and duty.rules
                and type(duty.due_days) is int
                and 1 <= duty.due_days <= 36500
                and all(r.kind == "Completion" and r.inputs for r in duty.rules),
                f"{key}: invalid obligation",
            )
            require(duty.trigger in self.decisions, f"{duty.name}: unresolved trigger")
            completion.update(i for r in duty.rules for i in r.inputs)
        require(not self.inputs & completion, "Completion fields cannot be decision inputs")
        fields = self.inputs | completion
        require(
            fields == self.sources.keys(),
            f"Unbound inputs: {sorted(fields - self.sources.keys())}, "
            f"unused fields: {sorted(self.sources.keys() - fields)}",
        )
        self.permits = link_permits(self.decisions, program.permits)
        graph = {d.name: list(d.requires) for d in decisions}
        for permit in self.permits.values():
            graph[permit.subject].append(permit.authorizer)
        for d in decisions:
            require(set(d.requires) <= graph.keys(), f"{d.name}: unresolved prerequisite")
        self.order = list(TopologicalSorter(graph).static_order())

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
            sources=self.sources,
            roles=self.roles,
            teams=[asdict(t) for t in self.teams.values()],
            role_teams=self.role_teams,
            permits=[asdict(p) for p in self.permits.values()],
            mandates=[asdict(m) for m in self.mandates.values()],
            obligations=[asdict(d) for d in self.duties.values()],
            decisions=[asdict(self.decisions[name]) for name in self.order],
        )

    def compile(self, facts, approvals, previous=None):
        require(not self.mandates, "Lifecycle policy requires --history and --as-of")
        validate_records(facts, self.inputs, {"source", "version", "value"})
        validate_records(approvals, self.decisions.keys(), {"role", "reviewer", "basis"})
        versions = {}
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
        return self.packet(reports)

    def packet(self, reports):
        return dict(
            policy=self.revision,
            decisions=reports,
            attention=[
                k
                for k, v in reports.items()
                if v["status"] not in ("CURRENT", "WAITING", "DORMANT")
            ],
        )

    def _evaluate(self, facts, authority: Authority, stale, evaluator=None):
        local = {
            name: [
                check(r, facts, self.sources, evaluator or self.evaluator, stale.get(name, ()))
                for r in d.rules
            ]
            for name, d in self.decisions.items()
        }
        dormant = unused_authorizers(self.permits, local)
        reports = {}
        for name in self.order:
            d = self.decisions[name]
            checks = local[name]
            keys = {key for r in d.rules for key in r.inputs}
            used = {k: facts[k] for k in sorted(keys) if k in facts}
            conditional = apply_permits(checks, self.permits, reports)
            requires = sorted(set(d.requires).union(conditional))
            parents = {p: reports[p]["basis"] for p in requires}
            waiting = [p for p in requires if reports[p]["status"] != "CURRENT"]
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
            elif waiting:
                status, reason = "WAITING", "Resolve upstream: " + ", ".join(waiting)
            else:
                basis = fingerprint([self.revision, name, used, parents])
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
                evidence=used,
                checks=checks,
                status=status,
                reason=reason,
                basis=basis,
                recorded_approval=approval,
            )
        return reports
