"""Strict, ordered event envelope and calendar semantics."""

from copy import deepcopy
from dataclasses import dataclass
from datetime import date, timedelta
from heapq import heappop, heappush

from .records import identifier, nonempty, require

FIELDS = {
    "observe": "source version values",
    "retract": "source version rationale",
    "join": "team actor until",
    "leave": "membership rationale",
    "grant": "decision actor until",
    "delegate": "grant actor until",
    "revoke": "grant rationale",
    "approve": "grant basis rationale",
    "object": "grant basis rationale",
    "withdraw": "vote rationale",
    "assign": "obligation role actor until",
    "fulfill": "obligation actor evidence",
}


def day(text):
    require(nonempty(text), "Expected YYYY-MM-DD")
    try:
        value = date.fromisoformat(text)
    except ValueError:
        raise ValueError(f"Invalid date {text}, expected YYYY-MM-DD") from None
    require(value.isoformat() == text, f"Expected YYYY-MM-DD, got {text}")
    return value


def after(start, days):
    try:
        return start + timedelta(days=days)
    except OverflowError:
        raise ValueError("Calendar limit exceeded") from None


@dataclass(frozen=True)
class Event:
    id: str
    at: date
    kind: str
    data: dict


def parse(history):
    require(isinstance(history, list), "History must be an ordered JSON array")
    seen, last = set(), date.min
    for index, item in enumerate(history):
        require(isinstance(item, dict), f"Event {index}: expected object")
        name, kind = item.get("id"), item.get("kind")
        require(
            identifier(name) and name not in seen,
            f"Event {index}: missing, invalid or duplicate ID",
        )
        require(not name.startswith("clock:"), f"{name}: reserved event ID")
        require(nonempty(kind) and kind in FIELDS, f"{name}: unsupported event kind")
        fields = FIELDS[kind].split()
        if kind == "observe":
            fields.extend(k for k in ("origins", "observed_on") if k in item)
        if kind == "approve" and "departures" in item:
            fields.append("departures")
        require(
            item.keys() == {"id", "at", "kind", *fields},
            f"{name}: expected id, at, kind and {', '.join(fields)}",
        )
        at = day(item["at"])
        require(at >= last, f"{name}: history out of order")
        seen.add(name)
        last = at
        for key in fields:
            if key == "origins":
                origins = item[key]
                require(
                    isinstance(origins, list)
                    and origins
                    and all(identifier(k) for k in origins)
                    and len(origins) == len(set(origins)),
                    f"{name}: expected unique origin IDs",
                )
            elif key == "observed_on":
                require(day(item[key]) <= at, f"{name}: future observation date")
            elif key == "departures":
                reasons = item[key]
                require(
                    isinstance(reasons, dict)
                    and reasons
                    and all(nonempty(k) and nonempty(v) for k, v in reasons.items()),
                    f"{name}: expected nonempty departure reasons",
                )
            elif key in ("values", "evidence"):
                require(isinstance(item[key], dict) and item[key], f"{name}: expected {key} object")
            elif key in ("actor", "source", "version"):
                require(identifier(item[key]), f"{name}: invalid {key} identifier")
            else:
                require(nonempty(item[key]), f"{name}: expected nonempty {key}")
        yield Event(name, at, kind, {key: deepcopy(item[key]) for key in fields})


class Calendar:
    """Process inclusive deadlines at the start of the following day."""

    def __init__(self, cutoff):
        self.cutoff = cutoff
        self.pending = []
        self.scheduled = set()

    def expires(self, last_valid):
        if last_valid < self.cutoff and last_valid not in self.scheduled:
            self.scheduled.add(last_valid)
            heappush(self.pending, after(last_valid, 1))

    def advance(self, until):
        while self.pending and self.pending[0] <= until:
            at = heappop(self.pending)
            yield Event(f"clock:{at.isoformat()}", at, "clock", {})
