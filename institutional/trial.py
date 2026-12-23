"""Compare decision predicates on historical evidence, without transferring authority."""

from .checks import CachedEvaluator, check
from .events import day
from .history import Observations, Replay
from .records import require


def _checks(policy, baseline, observed, cutoff):
    # A field with a new meaning needs new evidence. Never coerce its old value.
    sample = Observations(policy)
    sample.observed = observed.observed.copy()
    sample.facts = {
        key: fact
        for key, fact in observed.facts.items()
        if policy.field_types.get(key) == baseline.field_types[key]
    }
    stale = sample.stale(cutoff)
    evaluator = CachedEvaluator(policy.evaluator)
    rows = {}
    for name, decision in policy.decisions.items():
        for rule in decision.rules + decision.conventions:
            result = check(rule, sample.facts, policy.sources, evaluator, stale[name])
            outcome = result["outcome"]
            if rule in decision.conventions:
                effect = "advice" if outcome != "PASS" else "none"
            else:
                effect = {
                    "PASS": "none",
                    "UNKNOWN": "evidence",
                    "FAIL": "violation",
                    "DEPARTURE": "explanation",
                }[outcome]
            rows[name, rule.symbol] = dict(
                kind=rule.kind, outcome=outcome, effect=effect, diagnostic=result["diagnostic"]
            )
    return rows


def trial(baseline, proposal, history, as_of):
    """Use a validated baseline prefix and compare raw checks before permits or votes."""
    require(baseline.mandates and proposal.mandates, "Trial requires two lifecycle policies")
    cutoff = day(as_of)
    replay = Replay(baseline, cutoff)
    packet = replay.run(history)
    before = _checks(baseline, baseline, replay.evidence, cutoff)
    after = _checks(proposal, baseline, replay.evidence, cutoff)
    changes = []
    for decision, rule in sorted(before.keys() | after.keys()):
        key = decision, rule
        left, right = before.get(key), after.get(key)
        if left and right and all(left[k] == right[k] for k in ("kind", "outcome", "effect")):
            continue
        changes.append(dict(decision=decision, rule=rule, before=left, after=right))
    return dict(
        format="institutional-trial/1",
        scope="decision_predicates_only",
        baseline=baseline.revision,
        proposal=proposal.revision,
        as_of=as_of,
        history_id=packet["history_id"],
        baseline_checks=len(before),
        proposed_checks=len(after),
        changes=changes,
    )


def render_trial(report):
    def describe(item):
        if not item:
            return "absent"
        return f"{item['kind']} {item['outcome']} ({item['effect']})"

    lines = [
        f"# Policy trial on {report['as_of']}",
        "Decision predicates only. Excludes permits, dependencies, votes and fulfillment.",
        f"Compared {report['baseline_checks']} existing and {report['proposed_checks']} proposed checks.",
    ]
    for row in report["changes"]:
        lines.append(
            f"- {row['decision']} · {row['rule']} · {describe(row['before'])} → {describe(row['after'])}"
        )
        if row["after"] and row["after"]["outcome"] == "UNKNOWN":
            lines.append("  " + row["after"]["diagnostic"])
    if not report["changes"]:
        lines.append("No change in rule kinds or outcomes on this sample.")
    return "\n".join(lines)
