"""Track independent commitments across later changes to the triggering decision."""

from .checks import check
from .events import after, day
from .records import require, validate_records


class Register:
    def __init__(self, policy, memberships):
        self.memberships = memberships
        self.policy = policy
        self.items = {}
        self.triggered = set()
        self.deadlines = {}
        self.receipts = set()

    def activate(self, reports, event):
        opened = []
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
                assignment=None,
                attempts=[],
                completed=None,
            )
            opened.append(name)
            self.deadlines.setdefault(self.items[name]["due"], []).append(name)
        return opened

    def assign(self, event):
        data = event.data
        item = self.items.get(data["obligation"])
        require(item and not item["completed"], "Cannot assign unknown or completed obligation")
        require(data["role"] == item["responsible"], "Assignment requires responsible role")
        require(day(data["until"]) >= event.at, "Assignment expired")
        membership = self.memberships.bind(
            data["role"], data["actor"], event.at, day(data["until"])
        )
        item["assignment"] = dict(
            id=event.id, actor=data["actor"], until=data["until"], membership=membership
        )

    def fulfill(self, event):
        data = event.data
        item = self.items.get(data["obligation"])
        require(item and not item["completed"], "Obligation is unknown or already complete")
        assignment = item["assignment"]
        require(
            assignment
            and (
                not assignment["membership"]
                or self.memberships.active(assignment["membership"], event.at)
            )
            and assignment["actor"] == data["actor"]
            and event.at <= day(assignment["until"]),
            "An active assignment is required",
        )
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
        receipts = set(versions.items())
        require(not receipts & self.receipts, "Completion receipt has already been used")
        self.receipts.update(receipts)
        checks = [check(r, facts, self.policy.sources, self.policy.evaluator) for r in duty.rules]
        item["attempts"].append(
            dict(
                id=event.id,
                at=event.at.isoformat(),
                actor=data["actor"],
                assignment=assignment["id"],
                evidence=facts,
                checks=checks,
            )
        )
        if all(c["outcome"] == "PASS" for c in checks):
            item["completed"] = event.at.isoformat()

    def status(self, name, at):
        item = self.items[name]
        if item["completed"]:
            return "LATE" if item["completed"] > item["due"] else "FULFILLED"
        return "OVERDUE" if at.isoformat() > item["due"] else "OPEN"

    def transitions(self, event, opened):
        changes = {name: "OPEN" for name in opened}
        if event.kind == "clock":
            yesterday = after(event.at, -1).isoformat()
            for name in self.deadlines.get(yesterday, []):
                if not self.items[name]["completed"]:
                    changes[name] = "OVERDUE"
        elif event.kind == "fulfill":
            name = event.data["obligation"]
            if self.items[name]["completed"]:
                changes[name] = self.status(name, event.at)
        return changes

    def report(self, at):
        rows = {}
        for name, item in self.items.items():
            status = self.status(name, at)
            assignment = item["assignment"]
            if (
                assignment
                and assignment["membership"]
                and not self.memberships.active(assignment["membership"], at)
            ):
                assignment = None
            rows[name] = dict(item, status=status, assignment=assignment)
        return rows
