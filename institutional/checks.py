"""Evidence binding and constraint polarity. The evaluator is replaceable."""

from dataclasses import dataclass
from typing import Protocol

from .domain import Rule


@dataclass(frozen=True)
class Verdict:
    holds: bool | None
    engine: str
    diagnostic: str


class Evaluator(Protocol):
    def evaluate(self, symbol: str, arguments: dict[str, int]) -> Verdict: ...


# A positive witness for either of these predicates defeats reliance.
NEGATIVE = {"Counterevidence", "Prohibition"}
LIFECYCLE_RULES = (
    "ComplyOrExplain",
    "Claim",
    "Counterevidence",
    "Prohibition",
    "Capability",
    "ResourceLimit",
)


def check(rule: Rule, facts, sources, evaluator: Evaluator, stale=()):
    expected = {k: sources[k] for k in rule.inputs}
    result = dict(
        rule=rule.symbol,
        kind=rule.kind,
        note=rule.note,
        inputs=list(rule.inputs),
        expected_sources=expected,
        expected_truth=rule.kind not in NEGATIVE,
    )
    problems = []
    for key, source in expected.items():
        if key not in facts:
            problems.append(f"Missing: {key}")
        elif facts[key]["source"] != source:
            problems.append(f"{key}: expected {source}, got {facts[key]['source']}")
        elif key in stale:
            problems.append(f"Stale: {key}")
    if problems:
        return dict(result, outcome="UNKNOWN", diagnostic=", ".join(problems))
    verdict = evaluator.evaluate(rule.symbol, {k: facts[k]["value"] for k in rule.inputs})
    outcome = "UNKNOWN"
    if verdict.holds is not None:
        outcome = "PASS" if verdict.holds == result["expected_truth"] else "FAIL"
    message = verdict.diagnostic
    if rule.kind == "ComplyOrExplain" and outcome == "FAIL":
        outcome = "DEPARTURE"
        message = "Each approver must explain the departure"
    if rule.kind == "Convention" and verdict.holds is not None:
        message = rule.note or ("Practice followed" if verdict.holds else "Practice not followed")
    if rule.kind in NEGATIVE and verdict.holds is not None:
        message = f"{rule.kind} detected" if verdict.holds else f"No {rule.kind.lower()} detected"
    return dict(
        result,
        outcome=outcome,
        observed_truth=verdict.holds,
        engine=verdict.engine,
        diagnostic=message,
        engine_detail=verdict.diagnostic,
    )


class CachedEvaluator:
    """Share pure predicate results within one replay, never across policy revisions."""

    def __init__(self, evaluator: Evaluator):
        self.evaluator = evaluator
        self.results = {}

    def evaluate(self, symbol, arguments):
        key = (symbol, tuple(sorted(arguments.items())))
        if key not in self.results:
            self.results[key] = self.evaluator.evaluate(symbol, arguments)
        return self.results[key]
