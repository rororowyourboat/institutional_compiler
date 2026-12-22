"""Adapter boundary for supplying declarations and their predicate evaluator."""

from dataclasses import dataclass
from typing import Protocol

from .checks import Evaluator
from .domain import Decision, Mandate, Obligation


@dataclass(frozen=True)
class Program:
    revision: str
    decisions: tuple[Decision, ...]
    sources: dict[str, str]
    mandates: dict[str, Mandate]
    duties: dict[str, Obligation]
    roles: dict[str, str]
    evaluator: Evaluator


class Frontend(Protocol):
    def lower(self, source: str) -> Program: ...
