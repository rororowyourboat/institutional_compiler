"""Generate a bounded hypothetical model. No user text is evaluated as SysML."""

from functools import lru_cache
from pathlib import Path
from string import Template

from institutional import Policy, work_queue
from institutional.records import require

TEMPLATE = Template(Path(__file__).with_name("order.sysml.in").read_text())
TEAMS = ["Purchasing", "Finance", "Controls"]
STEPS = ["ApproveSupplier", "PlaceOrder", "PayInvoice"]
FIELDS = {
    "minimum": (70, 0, 100),
    "limit": (1000, 1, 1000000),
    "reviews": (1, 1, 5),
    "days": (3, 1, 14),
    "rating": (85, 0, 100),
    "order": (950, 1, 1000000),
    "invoice": (950, 1, 1000000),
    "peers": (1, 0, 5),
}
CHOICES = {
    "review_kind": ["Guard", "Convention"],
    "purchasing_parent": ["Controls", "Finance", "Independent"],
    "finance_parent": ["Independent", "Controls", "Purchasing"],
    "buyer_team": TEAMS,
    "payer_team": ["Finance", "Purchasing", "Controls"],
    "buyer_member": TEAMS + ["None"],
    "payer_member": ["Finance", "Purchasing", "Controls", "None"],
    "receipt": ["Full", "Partial", "Missing"],
    "votes": ["Simulate eligible votes", "Withhold all votes"],
}
DEFAULTS = {k: v[0] for k, v in (FIELDS | CHOICES).items()}
OPTIONAL = {"rating", "order", "invoice", "peers"}
DATE = "2026-06-01"
UNTIL = "2026-06-30"


def validate(data):
    require(
        isinstance(data, dict) and data.keys() == DEFAULTS.keys(), "Expected the sandbox controls"
    )
    for key, (_, lo, hi) in FIELDS.items():
        v = data[key]
        if v is None and key in OPTIONAL:
            continue
        require(type(v) is int and lo <= v <= hi, f"{key} must be an integer from {lo} to {hi}")
    for key, options in CHOICES.items():
        require(data[key] in options, f"Invalid choice for {key}")
    require(
        not (data["purchasing_parent"] == "Finance" and data["finance_parent"] == "Purchasing"),
        "Team cycle. Purchasing and Finance cannot report to each other.",
    )


def render_source(d):
    parents = {"Purchasing": d["purchasing_parent"], "Finance": d["finance_parent"]}

    def inherited(team):
        while team in parents:
            team = parents[team]
        return team == "Controls"

    def parent(team):
        return "" if parents[team] == "Independent" else f"ref part parent : {parents[team]};"

    used = any(inherited(d[k]) for k in ("buyer_team", "payer_team"))
    return TEMPLATE.substitute(
        d,
        purchasing_parent=parent("Purchasing"),
        finance_parent=parent("Finance"),
        review_source="""part def ReviewFile :> EvidenceSource {
    attribute :>> sourceId = "reviews";
    attribute peerReviews : Integer;
}"""
        if used
        else "",
        mandates="\n".join(
            f"""part def {name}Seat :> Mandate {{
    ref part :>> subjectDecision : {name};
    attribute :>> quorum = 1;
    attribute :>> validDays = 14;
    attribute :>> maxAgeDays = 14;
}}"""
            for name in STEPS
        ),
    )


@lru_cache(maxsize=8)
def compile_policy(source):
    return Policy(source)


def simulate(d):
    validate(d)
    source = render_source(d)
    policy = compile_policy(source)
    events = []

    def add(kind, id, **values):
        events.append(dict(kind=kind, id=id, at=DATE, **values))

    for field, setting in [
        ("rating", "rating"),
        ("orderUSD", "order"),
        ("invoiceUSD", "invoice"),
        ("peerReviews", "peers"),
    ]:
        if field in policy.sources and d[setting] is not None:
            add(
                "observe",
                field,
                source=policy.sources[field],
                version="sample",
                values={field: d[setting]},
            )
    seats = {}
    for name, actor, member in zip(
        STEPS, ["Sam", "Lee", "Alex"], [None, d["buyer_member"], d["payer_member"]], strict=True
    ):
        team = policy.role_teams.get(policy.decisions[name].owner)
        if member and member != "None":
            add("join", "join" + name, team=member, actor=actor, until=UNTIL)
        eligible = member == team
        seats[name] = dict(actor=actor, member=member, eligible=eligible)
        if eligible:
            add("grant", "seat" + name, actor=actor, decision=name, until=UNTIL)
    # Generate new fictional votes only after the compiler has issued a basis.
    for name in STEPS:
        if d["votes"] != CHOICES["votes"][0] or not seats[name]["eligible"]:
            continue
        basis = policy.replay(events, DATE)["decisions"][name]["basis"]
        if basis is None:
            continue
        add("approve", name, grant="seat" + name, basis=basis, rationale="Hypothetical vote")
        if name == "PlaceOrder":
            obligation = "CheckDelivery@PlaceOrder"
            add(
                "assign",
                "assign",
                obligation=obligation,
                role="Warehouse",
                actor="Pat",
                until=UNTIL,
            )
            if d["receipt"] != "Missing":
                add(
                    "fulfill",
                    "receipt",
                    obligation=obligation,
                    actor="Pat",
                    evidence={
                        "received": dict(
                            source="warehouse", version="sample", value=d["receipt"] == "Full"
                        )
                    },
                )
    packet = policy.replay(events, "2026-06-04")
    paths = {}
    for name, role in [("PlaceOrder", "Buyer"), ("PayInvoice", "Payer")]:
        team = policy.role_teams[role]
        lineage = [team]
        while parent := policy.teams[lineage[0]].parent:
            lineage.insert(0, parent)
        paths[name] = lineage + [role]
    return dict(packet=packet, seats=seats, source=source, queue=work_queue(packet), paths=paths)
