"""Cross-check the event scheduler against a day-by-day truth table for a fictional council."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import product
from time import perf_counter

from institutional import Policy, work_queue
from institutional.checks import Verdict
from institutional.domain import Decision, Mandate, Obligation, Rule, Team
from institutional.frontend import Program
from institutional.records import fingerprint


def iso(n):
    return (date(2026, 1, 28) + timedelta(days=n)).isoformat()


@dataclass(frozen=True)
class CouncilFixture:
    lifetime: int
    max_age: int
    due: int

    def lower(self, source):
        decision = Decision(
            "Review", "Fixture decision", "Lead", "Lead", (), (Rule("Ready", "Guard", ("ready",)),)
        )
        duty = Obligation(
            "Confirm",
            "Review",
            "Lead",
            "Fixture task",
            self.due,
            (Rule("Done", "Completion", ("done",)),),
        )
        mandate = Mandate("Seats", "Review", 2, self.lifetime, self.max_age)
        return Program(
            fingerprint(source),
            (decision,),
            {"ready": "case", "done": "receipt"},
            {"Review": mandate},
            {"Confirm": duty},
            {"Lead": "Lead"},
            self,
            teams={"Unit": Team("Unit", "Review team", None, ())},
            role_teams={"Lead": "Unit"},
        )

    def evaluate(self, symbol, arguments):
        return Verdict(all(v == 1 for v in arguments.values()), "fixture", symbol)


def start(policy):
    events = [
        dict(id="f", kind="observe", source="case", version="1", at=iso(0), values={"ready": 1})
    ]
    for actor in ("first", "second", "cover", "third"):
        events.append(
            dict(
                id="member-" + actor, kind="join", actor=actor, team="Unit", at=iso(0), until=iso(9)
            )
        )
    for actor in ("first", "second"):
        events.append(
            dict(id=actor, kind="grant", actor=actor, decision="Review", at=iso(0), until=iso(8))
        )
    basis = policy.replay(events, iso(0))["decisions"]["Review"]["basis"]
    return events, basis


def scenario(prefix, basis, cover_end, veto_end, loss, change):
    history = prefix + [
        dict(
            id="cover",
            kind="delegate",
            actor="cover",
            grant="second",
            at=iso(0),
            until=iso(cover_end),
        )
    ]
    if veto_end >= 0:
        history.extend(
            [
                dict(
                    id="third",
                    kind="grant",
                    actor="third",
                    decision="Review",
                    at=iso(0),
                    until=iso(veto_end),
                ),
                dict(
                    id="objection",
                    kind="object",
                    grant="third",
                    at=iso(0),
                    basis=basis,
                    rationale="Hold",
                ),
            ]
        )
    for voter in ("first", "cover"):
        history.append(
            dict(
                id=f"vote-{voter}",
                kind="approve",
                grant=voter,
                at=iso(0),
                basis=basis,
                rationale="Fixture",
            )
        )
    if loss == "revoke":
        history.append(dict(id="end", kind="revoke", at=iso(1), grant="second", rationale="Retire"))
    elif loss == "withdraw":
        history.append(
            dict(id="end", kind="withdraw", at=iso(1), vote="vote-first", rationale="Pause")
        )
    elif loss:
        history.append(
            dict(id="end", kind="leave", at=iso(1), membership="member-" + loss, rationale="Exit")
        )
    if change == "retract":
        history.append(
            dict(
                id="change",
                kind="retract",
                at=iso(2),
                source="case",
                version="1",
                rationale="Reject",
            )
        )
    elif change:
        history.append(
            dict(
                id="change",
                kind="observe",
                at=iso(2),
                source="case",
                version="2",
                values={"ready": int(change == "revision")},
            )
        )
    return history


def expected(day, fixture, cover_end, veto_end, loss, change):
    # The day starts with calendar changes. Events follow, so a transient approval
    # at the start of the day can create a real duty even when the day ends in review.
    first_eligible = veto_end + 1
    last_eligible = min(
        cover_end, fixture.lifetime - 1, fixture.max_age, 1 if loss else 9, 2 if change else 9
    )
    duty = None
    if first_eligible <= min(day, last_eligible):
        duty = "OVERDUE" if day > first_eligible + fixture.due else "OPEN"
    if change and day >= 2:
        if change == "retract" or day - 2 > fixture.max_age:
            return "UNKNOWN", duty
        return ("BLOCKED" if change == "fail" else "REVIEW"), duty
    if day > fixture.max_age:
        return "UNKNOWN", duty
    if day <= veto_end and day < fixture.lifetime:
        return "BLOCKED", duty
    if day >= fixture.lifetime or day > cover_end or (loss and day >= 1):
        return "REVIEW", duty
    return "CURRENT", duty


def run():
    start_time = perf_counter()
    totals = Counter()
    for params in product((1, 2, 4, 6), (1, 3, 7), (1, 3)):
        fixture = CouncilFixture(*params)
        policy = Policy(str(params), frontend=fixture)
        prefix, basis = start(policy)
        for settings in product(
            (0, 2, 6),
            (-1, 0, 1, 3),
            (None, "revoke", "withdraw", "second", "cover"),
            (None, "retract", "fail", "revision"),
        ):
            events = scenario(prefix, basis, *settings)
            for day in range(8):
                result = policy.replay(events, iso(day))
                status = result["decisions"]["Review"]["status"]
                tasks = [item["status"] for item in result["obligations"].values()]
                decision, duty = expected(day, fixture, *settings)
                wanted = [] if duty is None else [duty]
                if status != decision or tasks != wanted:
                    raise AssertionError(
                        (params, settings, day, (decision, wanted), (status, tasks))
                    )
                if bool(result["attention"]) != bool(work_queue(result)["total"]):
                    raise AssertionError(("unrouted work", params, settings, day))
                totals[status] += 1
    print(
        f"Verified {sum(totals.values())} dated projections in {perf_counter() - start_time:.2f}s. {dict(totals)}"
    )


if __name__ == "__main__":
    run()
