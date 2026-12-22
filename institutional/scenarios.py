"""Executable examples that policy owners can write without Python."""

from .events import day
from .records import nonempty, require


def outcomes(packet):
    """Only expose stable policy outcomes, never diagnostic prose or fingerprints."""
    result = {
        "decisions": {},
        "obligations": {k: v["status"] for k, v in packet["obligations"].items()},
        "attention": packet["attention"],
        "rules": {},
        "conventions": {},
    }
    for name, row in packet["decisions"].items():
        result["decisions"][name] = row["status"]
        for source, target in (("checks", "rules"), ("conventions", "conventions")):
            for check in row[source]:
                result[target][f"{name}/{check['rule']}"] = check["outcome"]
    return result


def differences(expected, actual):
    require(
        isinstance(expected, dict) and expected and expected.keys() <= actual.keys(),
        f"Expected one or more of {', '.join(actual)}",
    )
    errors = []
    for section, wanted in expected.items():
        if section == "attention":
            require(
                isinstance(wanted, list) and all(nonempty(x) for x in wanted),
                "attention must be a list of IDs",
            )
            if sorted(wanted) != sorted(actual[section]):
                errors.append(dict(path=section, expected=wanted, actual=actual[section]))
            continue
        require(isinstance(wanted, dict) and wanted, f"{section}: expected nonempty object")
        for name, value in wanted.items():
            require(nonempty(value), f"{section}.{name}: expected a status")
            found = actual[section].get(name)
            if found != value:
                errors.append(dict(path=f"{section}.{name}", expected=value, actual=found))
    return errors


def run_cases(policy, history, cases, *, coverage=False):
    tracker = Coverage(policy) if coverage else None
    require(isinstance(cases, list) and cases, "Expected a nonempty cases array")
    require(isinstance(history, list), "History must be an array")
    results, names = [], set()
    for i, case in enumerate(cases):
        require(
            isinstance(case, dict)
            and {"name", "as_of", "expect"}
            <= case.keys()
            <= {"name", "as_of", "expect", "through", "append"},
            f"Invalid case {i}",
        )
        name = case["name"]
        require(nonempty(name) and name not in names, f"Invalid or duplicate case name {name}")
        names.add(name)
        try:
            cutoff = day(case["as_of"])
            base = history
            if "through" in case:
                matches = [
                    i
                    for i, event in enumerate(history)
                    if isinstance(event, dict) and event.get("id") == case["through"]
                ]
                require(len(matches) == 1, "Expected one matching through event")
                base = history[: matches[0] + 1]
                require(day(base[-1].get("at")) <= cutoff, "through event is after cutoff")
            extra = case.get("append", [])
            require(
                isinstance(extra, list)
                and all(isinstance(e, dict) and day(e.get("at")) <= cutoff for e in extra),
                "Expected events through cutoff",
            )
            packet = policy.replay(base + extra, case["as_of"])
            actual = outcomes(packet)
            errors = differences(case["expect"], actual)
            if tracker:
                tracker.record(actual, case["expect"], not errors)
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from error
        results.append(dict(name=name, passed=not errors, differences=errors))
    result = dict(policy=policy.revision, passed=all(r["passed"] for r in results), cases=results)
    if tracker:
        result["coverage"] = tracker.report()
    return result


def render_cases(result):
    lines = []
    for case in result["cases"]:
        lines.append(f"{'PASS' if case['passed'] else 'FAIL'}  {case['name']}")
        for error in case["differences"]:
            lines.append(f"  {error['path']} expected {error['expected']}, got {error['actual']}")
    if "coverage" in result:
        lines.append(render_coverage(result["coverage"]))
    return "\n".join(lines)


class Coverage:
    """Track outcomes explicitly asserted in passing cases, separately from observations."""

    def __init__(self, policy):
        self.entries = {}
        for item in policy.decisions.values():
            for section, rules in (("rules", item.rules), ("conventions", item.conventions)):
                for rule in rules:
                    self.entries[(section, f"{item.name}/{rule.symbol}")] = {
                        "kind": rule.kind,
                        "seen": set(),
                        "asserted": set(),
                    }

    def record(self, actual, expected, passed):
        for (section, key), entry in self.entries.items():
            value = actual[section][key]
            entry["seen"].add(value)
            if passed and key in expected.get(section, {}):
                entry["asserted"].add(value)

    def report(self):
        rows = {}
        for (_, key), entry in sorted(self.entries.items()):
            covered = entry["asserted"]
            gaps = []
            if "PASS" not in covered:
                gaps.append("satisfied")
            if not covered.intersection({"FAIL", "PENDING", "EXCEPTED", "DEPARTURE"}):
                gaps.append("unsatisfied")
            if "UNKNOWN" not in covered:
                gaps.append("unknown")
            rows[key] = dict(
                kind=entry["kind"],
                seen=sorted(entry["seen"]),
                asserted=sorted(covered),
                untested=gaps,
            )
        return rows


def render_coverage(rows):
    lines = ["", "Decision rule outcomes at case cutoffs"]
    for rule, row in rows.items():
        seen = ", ".join(row["seen"]) or "none"
        asserted = ", ".join(row["asserted"]) or "none"
        gaps = ", ".join(row["untested"]) or "none"
        lines.append(f"{rule} · seen {seen} · asserted {asserted} · untested {gaps}")
    return "\n".join(lines)
