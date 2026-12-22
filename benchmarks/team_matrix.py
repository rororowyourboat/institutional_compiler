"""Independent finite oracle for the Payments example. No approvals or external writes."""

from collections import Counter
from itertools import product
from time import perf_counter

from institutional import Policy
from institutional.checks import check


def all_cases():
    return product(
        (None, 0, 1), (None, 1, 2), (None, 0, 1), (None, 0, 1), (None, 0, 1), (None, 1, 2)
    )


def run():
    policy = Policy.from_path("examples/teams")
    decision = policy.decisions["Ship"]
    counts = Counter()
    started = perf_counter()
    for freeze, staff, window, tests, friday, peers in all_cases():
        values = dict(
            freezeActive=freeze,
            onCallCount=staff,
            staffedWindow=window,
            testsPassed=tests,
            friday=friday,
            peerReviews=peers,
        )
        facts = {
            k: dict(value=v, version="test", source=policy.sources[k])
            for k, v in values.items()
            if v is not None
        }
        expected = {
            "Engineering::Freeze": "UNKNOWN" if freeze is None else "FAIL" if freeze else "PASS",
            "Payments::TwoOnCall": "UNKNOWN" if staff is None else "FAIL" if staff < 2 else "PASS",
            "Payments::DaytimeRelease": "UNKNOWN"
            if window is None
            else "PASS"
            if window
            else "DEPARTURE",
            "Ship::BuildPassed": "UNKNOWN" if tests is None else "PASS" if tests else "FAIL",
            "Payments::PreferSecondLook": "UNKNOWN"
            if friday is None or peers is None
            else "FAIL"
            if friday and peers < 2
            else "PASS",
        }
        actual = {
            rule.symbol: check(rule, facts, policy.sources, policy.evaluator)["outcome"]
            for rule in decision.rules + decision.conventions
        }
        if actual != expected:
            raise AssertionError((values, expected, actual))
        counts.update(actual.values())
    print(
        f"Verified {sum(counts.values())} outcomes over 729 combinations in "
        f"{perf_counter() - started:.2f}s. {dict(counts)}"
    )


if __name__ == "__main__":
    run()
