"""Immutable intermediate representation shared by adapters and passes."""

from dataclasses import dataclass

SCALARS = ("Integer", "Boolean", "String")
Scalar = int | bool | str


@dataclass(frozen=True)
class Rule:
    symbol: str
    kind: str
    inputs: tuple[str, ...]
    note: str = ""
    input_types: tuple[str, ...] = ()


@dataclass(frozen=True)
class Decision:
    name: str
    purpose: str
    owner: str
    reviewer: str
    requires: tuple[str, ...]
    rules: tuple[Rule, ...]
    pools: tuple[str, ...] = ()
    conventions: tuple[Rule, ...] = ()
    completions: tuple[str, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class Mandate:
    name: str
    decision: str
    quorum: int
    valid_days: int
    max_age_days: int


@dataclass(frozen=True)
class Obligation:
    name: str
    trigger: str
    responsible: str
    task: str
    due_days: int
    rules: tuple[Rule, ...]


@dataclass(frozen=True)
class ExceptionPermit:
    name: str
    subject: str
    guard: str
    authorizer: str


@dataclass(frozen=True)
class Team:
    name: str
    label: str
    parent: str | None
    rules: tuple[Rule, ...]
