"""Track independent commitments across later changes to the triggering decision."""

from .checks import check
from .events import after
from .records import require, validate_records


class Register:
    def __init__(self, policy):
        self.policy = policy
        self.items = {}
        self.triggered = set()

    def activate(self, reports, event):
        for duty in self.policy.duties.values():
            row = reports[duty.trigger]
            key = (duty.name, row["basis"])
            if row["status"] != "CURRENT" or key in self.triggered:
                continue
            self.triggered.add(key)
            name = f"{duty.name}@{event.id}"
            self.items[name] = dict(
                name=duty.name,
                task=duty.task,
                responsible=duty.responsible,
                decision=duty.trigger,
                basis=row["basis"],
                trigger_event=event.id,
                opened=event.at.isoformat(),
                due=after(event.at, duty.due_days).isoformat(),
                attempts=[],
                completed=None,
            )

    def fulfill(self, event):
        data = event.data
        item = self.items.get(data["obligation"])
        require(item and not item["completed"], "Obligation is unknown or already complete")
        duty = self.policy.duties[item["name"]]
        facts = data["evidence"]
        inputs = {i for r in duty.rules for i in r.inputs}
        validate_records(facts, inputs, {"source", "version", "value"})
        versions = {}
        for fact in facts.values():
            require(
                versions.setdefault(fact["source"], fact["version"]) == fact["version"],
                "Mixed completion evidence versions",
            )
        checks = [check(r, facts, self.policy.sources, self.policy.evaluator) for r in duty.rules]
        item["attempts"].append(
            dict(
                id=event.id,
                at=event.at.isoformat(),
                actor=data["actor"],
                evidence=facts,
                checks=checks,
            )
        )
        if all(c["outcome"] == "PASS" for c in checks):
            item["completed"] = event.at.isoformat()

    def report(self, at):
        rows = {}
        for name, item in self.items.items():
            if item["completed"]:
                status = "LATE" if item["completed"] > item["due"] else "FULFILLED"
            else:
                status = "OVERDUE" if at.isoformat() > item["due"] else "OPEN"
            rows[name] = dict(item, status=status)
        return rows
