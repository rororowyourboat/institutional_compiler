"""Immutable intermediate representation shared by adapters and passes."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    symbol: str
    kind: str
    inputs: tuple[str, ...]


@dataclass(frozen=True)
class Decision:
    name: str
    purpose: str
    owner: str
    reviewer: str
    requires: tuple[str, ...]
    rules: tuple[Rule, ...]
