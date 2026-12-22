"""Adapter boundary for supplying declarations and their predicate evaluator."""

from dataclasses import dataclass, field
from typing import Protocol

from .checks import Evaluator
from .domain import Decision, ExceptionPermit, Mandate, Obligation, Team


@dataclass(frozen=True)
class Program:
    revision: str
    decisions: tuple[Decision, ...]
    sources: dict[str, str]
    mandates: dict[str, Mandate]
    duties: dict[str, Obligation]
    roles: dict[str, str]
    evaluator: Evaluator
    permits: tuple[ExceptionPermit, ...] = ()
    teams: dict[str, Team] = field(default_factory=dict)
    role_teams: dict[str, str] = field(default_factory=dict)
    field_types: dict[str, str] = field(default_factory=dict)


class Frontend(Protocol):
    def lower(self, source: str) -> Program: ...
