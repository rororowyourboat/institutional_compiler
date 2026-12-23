"""Shared vocabulary for linking, evaluating and explaining typed predicates."""

from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType


class Effect(Enum):
    REQUIRE = "require"
    FORBID = "forbid"
    ADVISE = "advise"
    JUSTIFY = "justify"
    FULFILL = "fulfill"


@dataclass(frozen=True)
class Predicate:
    package: str
    effect: Effect
    remedy: str


PREDICATES = MappingProxyType(
    {
        "Assumption": Predicate(
            "Institutional", Effect.REQUIRE, "Revisit the premise with its evidence owner"
        ),
        "Guard": Predicate(
            "Institutional", Effect.REQUIRE, "Revise the proposal to satisfy the guard"
        ),
        "Corroboration": Predicate(
            "Assurance", Effect.REQUIRE, "Check for shared origins and reconcile the observations"
        ),
        "Claim": Predicate(
            "Lifecycle", Effect.REQUIRE, "Review the claim and supporting observations"
        ),
        "Counterevidence": Predicate(
            "Lifecycle", Effect.FORBID, "Investigate the contradictory evidence"
        ),
        "Prohibition": Predicate(
            "Lifecycle", Effect.FORBID, "Stop the proposed action while the prohibition holds"
        ),
        "Capability": Predicate(
            "Lifecycle", Effect.REQUIRE, "Arrange the missing operational capability"
        ),
        "ResourceLimit": Predicate(
            "Lifecycle", Effect.REQUIRE, "Adjust requested resources or confirm additional capacity"
        ),
        "Completion": Predicate("Lifecycle", Effect.FULFILL, "Supply completion evidence"),
        "Convention": Predicate("Organization", Effect.ADVISE, "Consider the team's practice"),
        "ComplyOrExplain": Predicate(
            "Organization", Effect.JUSTIFY, "Each approver must explain the departure"
        ),
    }
)

DECISION_RULES = tuple(k for k, v in PREDICATES.items() if v.effect is not Effect.FULFILL)
BINDING_RULES = tuple(k for k in DECISION_RULES if PREDICATES[k].effect is not Effect.ADVISE)
