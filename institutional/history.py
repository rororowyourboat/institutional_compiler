"""Replay trusted events into timed decision and obligation projections."""

from .authority import Council
from .events import day, parse
from .obligations import Register
from .records import fingerprint, require, validate_records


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
        validate_records(facts, keys, {"source", "version", "value"})
        # A partial replacement must never retain values from a previous version.
        for key in keys:
            self.facts.pop(key, None)
        self.facts.update(facts)
        self.versions.add((source, version))
        self.observed[source] = event.at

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


def replay(policy, history, as_of):
    require(policy.mandates, "History requires a lifecycle policy with mandates")
    cutoff = day(as_of)
    council = Council(policy.mandates)
    obligations = Register(policy)
    evidence = Observations(policy)
    timeline, prefix = [], []

    def evaluate(at):
        return policy._evaluate(evidence.facts, council.at(at), evidence.stale(at))

    for event in parse(history):
        if event.at > cutoff:
            continue
        try:
            if event.kind == "observe":
                evidence.observe(event)
            elif event.kind == "retract":
                evidence.retract(event)
            elif event.kind == "assign":
                obligations.assign(event)
            elif event.kind == "fulfill":
                obligations.fulfill(event)
            else:
                council.apply(
                    event, evaluate(event.at) if event.kind in ("approve", "object") else {}
                )
            reports = evaluate(event.at)
            obligations.activate(reports, event)
        except ValueError as exc:
            raise ValueError(f"{event.id}: {exc}") from exc
        prefix.append(dict(id=event.id, kind=event.kind, at=event.at.isoformat(), **event.data))
        timeline.append(
            dict(
                id=event.id,
                kind=event.kind,
                at=event.at.isoformat(),
                rationale=event.data.get("rationale"),
                decisions={k: v["status"] for k, v in reports.items()},
                obligations={k: v["status"] for k, v in obligations.report(event.at).items()},
            )
        )

    packet = policy.packet(evaluate(cutoff))
    duties = obligations.report(cutoff)
    packet.update(
        as_of=as_of,
        history_id=fingerprint(prefix),
        timeline=timeline,
        observed={k: v.isoformat() for k, v in evidence.observed.items()},
        obligations=duties,
    )
    packet["attention"].extend(k for k, v in duties.items() if v["status"] in ("OPEN", "OVERDUE"))
    return packet
