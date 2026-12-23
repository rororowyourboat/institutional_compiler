"""Approval strategies used by the shared decision pass."""

from dataclasses import dataclass
from datetime import date
from typing import Protocol

from .domain import Decision
from .events import after, day
from .records import require


class Authority(Protocol):
    def assess(self, decision: Decision, basis: str) -> tuple[str, str, dict | None]: ...


class SnapshotAuthority:
    def __init__(self, approvals):
        self.approvals = approvals

    def assess(self, decision, basis):
        record = self.approvals.get(decision.name)
        if not record:
            return "REVIEW", "No approval on record", None
        if record["role"] != decision.reviewer:
            return "REVIEW", "Approval role does not match", record
        if record["basis"] != basis:
            return "REVIEW", "Approval covers a different basis", record
        return "CURRENT", "Recorded approval matches this basis", record


class Council:
    """Decision-scoped seats with a single level of delegation."""

    def __init__(self, policy, memberships):
        self.policy = policy
        self.memberships = memberships
        self.mandates = policy.mandates
        self.grants = {}
        self.votes = {}
        self.by_basis = {}
        self.by_decision = {}
        self.revoked = set()
        self.withdrawn = set()

    def inactive_reason(self, name, at):
        if name not in self.grants:
            return "unknown grant"
        if name in self.revoked:
            return f"grant {name} revoked"
        grant = self.grants[name]
        if grant.membership and not self.memberships.active(grant.membership, at):
            return f"membership {grant.membership} ended"
        if at > grant.until:
            return f"grant {name} expired"
        if grant.parent:
            return self.inactive_reason(grant.parent, at)
        return None

    def active(self, name, at):
        return self.inactive_reason(name, at) is None

    def apply(self, event, reports):
        data = event.data
        name, at = event.id, event.at
        if event.kind in ("grant", "delegate"):
            parent = data.get("grant")
            until = day(data["until"])
            require(until >= at, "Grant already expired")
            if parent:
                require(self.active(parent, at), "Inactive parent grant")
                root = self.grants[parent]
                require(
                    not root.parent and root.actor != data["actor"],
                    "Only one level of delegation to another actor is allowed",
                )
                require(until <= root.until, "Delegation outlives grant")
                decision, principal = root.decision, root.actor
            else:
                decision, principal = data["decision"], data["actor"]
                require(decision in self.mandates, "Unknown decision")
            membership = self.memberships.bind(
                self.policy.decisions[decision].owner, data["actor"], at, until
            )
            self.grants[name] = Grant(decision, data["actor"], principal, until, parent, membership)
        elif event.kind == "revoke":
            require(self.active(data["grant"], at), "Inactive grant")
            self.revoked.add(data["grant"])
        elif event.kind == "withdraw":
            require(
                data["vote"] in self.votes and data["vote"] not in self.withdrawn,
                "Unknown or withdrawn vote",
            )
            self.withdrawn.add(data["vote"])
        elif event.kind in ("approve", "object"):
            grant_id = data["grant"]
            require(self.active(grant_id, at), "Approval requires an active grant")
            grant = self.grants[grant_id]
            decision = grant.decision
            require(
                reports[decision]["basis"] == data["basis"], "Ineligible or stale approval basis"
            )
            if event.kind == "approve":
                expected = reports[decision]["departures"]
                require(
                    set(data.get("departures", {})) == set(expected),
                    f"Departure reasons must cover exactly {expected}",
                )
            for vote in self.classify(decision, data["basis"], at)[0]:
                other = self.grants[vote["grant"]]
                require(
                    not {other.actor, other.principal} & {grant.actor, grant.principal},
                    "Quorum requires independent actors and principals",
                )
            expiry = after(at, self.mandates[decision].valid_days - 1)
            self.by_basis.setdefault((decision, data["basis"]), []).append(name)
            self.by_decision.setdefault(decision, []).append(name)
            self.votes[name] = dict(
                data,
                id=name,
                position=event.kind,
                membership=grant.membership,
                actor=grant.actor,
                principal=grant.principal,
                at=at.isoformat(),
                until=min(expiry, grant.until).isoformat(),
            )
        else:
            raise ValueError(f"Unsupported authority event {event.kind}")

    def classify(self, decision, basis, at, *, full=False):
        eligible, excluded = [], []
        # Intermediate states need only matching votes. Explain older exclusions once at the cutoff.
        names = (
            self.by_decision.get(decision, ()) if full else self.by_basis.get((decision, basis), ())
        )
        for name in names:
            vote = self.votes[name]
            reason = self.inactive_reason(vote["grant"], at)
            if name in self.withdrawn:
                reason = "vote withdrawn"
            elif not reason and at > day(vote["until"]):
                reason = "vote expired"
            elif not reason and vote["basis"] != basis:
                reason = "different decision basis"
            if reason:
                excluded.append(dict(id=name, actor=vote["actor"], reason=reason))
            else:
                eligible.append(vote)
        return eligible, excluded

    def at(self, at, *, full=False):
        return CouncilView(self, at, full)


@dataclass(frozen=True)
class Grant:
    decision: str
    actor: str
    principal: str
    until: date
    parent: str | None
    membership: str | None


@dataclass(frozen=True)
class CouncilView:
    council: Council
    at: date
    full: bool

    def assess(self, decision, basis):
        votes, excluded = self.council.classify(decision.name, basis, self.at, full=self.full)
        quorum = self.council.mandates[decision.name].quorum
        objections = [v["id"] for v in votes if v["position"] == "object"]
        summary = dict(quorum=quorum, votes=votes, objections=objections, excluded=excluded)
        if objections:
            return "BLOCKED", "Unresolved objection from " + ", ".join(objections), summary
        status = "CURRENT" if len(votes) >= quorum else "REVIEW"
        return status, f"{len(votes)}/{quorum} eligible approvals", summary
