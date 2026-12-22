"""Replay trusted events into timed decision and obligation projections."""

from .authority import Council
from .checks import CachedEvaluator
from .events import Calendar, after, day, parse
from .obligations import Register
from .records import fingerprint, require, validate_records
from .teams import Memberships


class Observations:
    def __init__(self, policy):
        self.policy = policy
        self.facts = {}
        self.observed = {}
        self.versions = set()

    def observe(self, event):
        data = event.data
        source, version = data["source"], data["version"]
        keys = {k for k in self.policy.inputs if self.policy.sources[k] == source}
        require(keys, "Unknown observation source")
        require((source, version) not in self.versions, "Source version already recorded")
        facts = {
            key: dict(source=source, version=version, value=value)
            for key, value in data["values"].items()
        }
        validate_records(facts, keys, {"source", "version", "value"}, self.policy.field_types)
        for fact in facts.values():
            if "origins" in data:
                fact["origins"] = sorted(data["origins"])
            if "observed_on" in data:
                fact["observed_on"] = data["observed_on"]
        # A partial replacement must never retain values from a previous version.
        for key in keys:
            self.facts.pop(key, None)
        self.facts.update(facts)
        self.versions.add((source, version))
        self.observed[source] = day(data["observed_on"]) if "observed_on" in data else event.at
        return self.observed[source]

    def retract(self, event):
        source = event.data["source"]
        keys = [
            k
            for k, fact in self.facts.items()
            if fact["source"] == source and fact["version"] == event.data["version"]
        ]
        require(keys, "Retraction must refer to the current source version")
        for key in keys:
            del self.facts[key]
        del self.observed[source]

    def stale(self, at):
        return {
            name: {
                k
                for k, v in self.facts.items()
                if (at - self.observed[v["source"]]).days > mandate.max_age_days
            }
            for name, mandate in self.policy.mandates.items()
        }


class Replay:
    """A single run owns the mutable projections and pending calendar boundaries."""

    def __init__(self, policy, cutoff):
        self.policy = policy
        self.memberships = Memberships(policy)
        self.council = Council(policy, self.memberships)
        self.obligations = Register(policy, self.memberships)
        self.evidence = Observations(policy)
        self.calendar = Calendar(cutoff)
        self.evaluator = CachedEvaluator(policy.evaluator)
        self.timeline = []
        self.departures = []

    def evaluate(self, at, *, full=False):
        return self.policy._evaluate(
            self.evidence.facts,
            self.council.at(at, full=full),
            self.evidence.stale(at),
            self.evaluator,
            self.obligations,
        )

    def apply(self, event):
        if event.kind == "observe":
            observed = self.evidence.observe(event)
            for mandate in self.policy.mandates.values():
                if (
                    (event.at - observed).days
                    <= mandate.max_age_days
                    < (self.calendar.cutoff - observed).days
                ):
                    self.calendar.expires(after(observed, mandate.max_age_days))
        elif event.kind == "retract":
            self.evidence.retract(event)
        elif event.kind in ("join", "leave"):
            self.memberships.apply(event)
            if event.kind == "join":
                self.calendar.expires(day(event.data["until"]))
        elif event.kind == "assign":
            self.obligations.assign(event)
            self.calendar.expires(day(event.data["until"]))
        elif event.kind == "fulfill":
            self.obligations.fulfill(event)
        elif event.kind != "clock":
            vote = event.kind in ("approve", "object")
            self.council.apply(event, self.evaluate(event.at) if vote else {})
            if vote:
                self.calendar.expires(day(self.council.votes[event.id]["until"]))
        self.record(event)

    def record(self, event):
        reports = self.evaluate(event.at)
        opened = self.obligations.activate(reports, event)
        for name in opened:
            self.calendar.expires(day(self.obligations.items[name]["due"]))
        if event.kind == "approve" and event.data.get("departures"):
            vote = self.council.votes[event.id]
            decision = self.council.grants[vote["grant"]].decision
            for rule, reason in vote["departures"].items():
                self.departures.append(
                    dict(
                        decision=decision,
                        rule=rule,
                        vote=event.id,
                        actor=vote["actor"],
                        principal=vote["principal"],
                        at=vote["at"],
                        basis=vote["basis"],
                        reason=reason,
                        status_after_vote=reports[decision]["status"],
                    )
                )
        self.timeline.append(
            dict(
                id=event.id,
                kind=event.kind,
                at=event.at.isoformat(),
                rationale=event.data.get("rationale"),
                decisions={k: v["status"] for k, v in reports.items()},
                bases={k: v["basis"] for k, v in reports.items()},
                reasons={k: v["reason"] for k, v in reports.items()},
                obligation_changes=self.obligations.transitions(event, opened),
            )
        )

    def run(self, history):
        prefix = []
        cutoff = self.calendar.cutoff
        for event in parse(history):
            if event.at > cutoff:
                continue
            for tick in self.calendar.advance(event.at):
                self.record(tick)
            try:
                self.apply(event)
            except ValueError as exc:
                raise ValueError(f"{event.id}: {exc}") from exc
            prefix.append(dict(id=event.id, kind=event.kind, at=event.at.isoformat(), **event.data))
        for tick in self.calendar.advance(cutoff):
            self.record(tick)

        packet = self.policy.packet(self.evaluate(cutoff, full=True))
        duties = self.obligations.report(cutoff)
        packet.update(
            as_of=cutoff.isoformat(),
            history_id=fingerprint(prefix),
            timeline=self.timeline,
            observed={k: v.isoformat() for k, v in self.evidence.observed.items()},
            obligations=duties,
            memberships=self.memberships.report(cutoff),
            departures=self.departures,
        )
        packet["attention"].extend(
            k for k, v in duties.items() if v["status"] in ("OPEN", "OVERDUE")
        )
        return packet


def replay(policy, history, as_of):
    require(policy.mandates, "History requires a lifecycle policy with mandates")
    return Replay(policy, day(as_of)).run(history)
