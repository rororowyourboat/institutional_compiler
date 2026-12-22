"""Approval strategies used by the shared decision pass."""
from typing import Protocol

from .domain import Decision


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
