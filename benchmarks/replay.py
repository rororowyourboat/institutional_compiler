"""Synthetic, in-memory replay workload. Never takes live inputs or emits approvals."""

import sys
from datetime import date, timedelta
from time import perf_counter

from institutional import Policy
from institutional.checks import Verdict
from institutional.domain import Decision, Mandate, Rule
from institutional.frontend import Program
from institutional.records import fingerprint


class Fixture:
    def lower(self, source):
        return Program(
            "fixture",
            (
                Decision(
                    "Demo",
                    "test",
                    "Reviewer",
                    "Reviewer",
                    (),
                    (Rule("Demo::Threshold", "Guard", ("amount",)),),
                ),
            ),
            {"amount": "record"},
            {"Demo": Mandate("Seat", "Demo", 1, 1, 1)},
            {},
            {"Reviewer": "Reviewer"},
            self,
        )

    def evaluate(self, symbol, arguments):
        return Verdict(True, "fixture", "synthetic")


fixture_policy = Policy("", frontend=Fixture())


def synthetic_history(n):
    start = date(2025, 1, 1)
    history = [
        dict(
            id="g",
            at=start.isoformat(),
            kind="grant",
            actor="Fixture",
            until="2199-12-31",
            decision="Demo",
        )
    ]
    for i in range(n):
        at = (start + timedelta(days=i)).isoformat()
        history.append(
            dict(
                id=f"f{i}",
                at=at,
                kind="observe",
                source="record",
                version=str(i),
                values={"amount": i % 10},
            )
        )
        basis = fingerprint(
            [
                "fixture",
                "Demo",
                {"amount": {"source": "record", "version": str(i), "value": i % 10}},
                {},
            ]
        )
        history.append(
            dict(id=f"a{i}", at=at, kind="approve", grant="g", basis=basis, rationale="synthetic")
        )
    return history


def benchmark(n):
    history = synthetic_history(n)
    start = perf_counter()
    packet = fixture_policy.replay(history, history[-1]["at"])
    elapsed = perf_counter() - start
    report = packet["decisions"]["Demo"]
    if report["status"] != "CURRENT" or len(report["recorded_approval"]["excluded"]) != n - 1:
        raise RuntimeError("Unexpected replay outcome")
    print(
        f"{len(history):>6} input events · {len(packet['timeline']):>6} transitions · {elapsed:.3f}s"
    )


if __name__ == "__main__":
    for n in map(int, sys.argv[1:] or [100, 500, 1000, 5000]):
        benchmark(n)
