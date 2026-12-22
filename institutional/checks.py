"""Evidence binding and constraint polarity. The evaluator is replaceable."""

from dataclasses import dataclass
from typing import Protocol

from .domain import Rule, Scalar
from .records import require
from .rules import PREDICATES, Effect


@dataclass(frozen=True)
class Verdict:
    holds: bool | None
    engine: str
    diagnostic: str


class Evaluator(Protocol):
    def evaluate(self, symbol: str, arguments: dict[str, Scalar]) -> Verdict: ...


def check(rule: Rule, facts, sources, evaluator: Evaluator, stale=()):
    spec = PREDICATES[rule.kind]
    expected = {k: sources[k] for k in rule.inputs}
    result = dict(
        rule=rule.symbol,
        kind=rule.kind,
        note=rule.note,
        inputs=list(rule.inputs),
        expected_sources=expected,
        expected_truth=spec.effect is not Effect.FORBID,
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
    if rule.kind == "Corroboration":
        lineage = {source: facts[key].get("origins", []) for key, source in expected.items()}
        result["lineage"] = lineage
        unknown = sorted(k for k, v in lineage.items() if not v)
        if unknown:
            return dict(
                result, outcome="UNKNOWN", diagnostic="Missing origins for " + ", ".join(unknown)
            )
        seen: set[str] = set()
        shared: set[str] = set()
        for origins in lineage.values():
            shared.update(seen.intersection(origins))
            seen.update(origins)
        if shared:
            return dict(
                result, outcome="FAIL", diagnostic="Shared origins: " + ", ".join(sorted(shared))
            )
    verdict = evaluator.evaluate(rule.symbol, {k: facts[k]["value"] for k in rule.inputs})
    require(
        verdict.holds is None or type(verdict.holds) is bool,
        f"{rule.symbol}: invalid evaluator verdict",
    )
    outcome = "UNKNOWN"
    if verdict.holds is not None:
        outcome = "PASS" if verdict.holds == result["expected_truth"] else "FAIL"
    message = verdict.diagnostic
    if spec.effect is Effect.JUSTIFY and outcome == "FAIL":
        outcome = "DEPARTURE"
        message = spec.remedy
    if spec.effect is Effect.ADVISE and verdict.holds is not None:
        message = rule.note or ("Practice followed" if verdict.holds else "Practice not followed")
    if spec.effect is Effect.FORBID and verdict.holds is not None:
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
        self.results: dict[tuple[str, tuple[tuple[str, Scalar], ...]], Verdict] = {}

    def evaluate(self, symbol: str, arguments: dict[str, Scalar]) -> Verdict:
        key = (symbol, tuple(sorted(arguments.items())))
        if key not in self.results:
            self.results[key] = self.evaluator.evaluate(symbol, arguments)
        return self.results[key]
