"""Team policies flow down the hierarchy. Membership never flows up it."""

from dataclasses import replace
from graphlib import TopologicalSorter

from .domain import Decision, Rule
from .events import day
from .frontend import Program
from .records import require


def scope(program: Program) -> tuple[Decision, ...]:
    teams, bindings = program.teams, program.role_teams
    graph = {}
    for name, team in teams.items():
        require(team.parent is None or team.parent in teams, f"{name}: unknown parent team")
        graph[name] = (team.parent,) if team.parent else ()
    for role, team_id in bindings.items():
        require(role in program.roles and team_id in teams, f"{role}: invalid team")
    require(len({team.label for team in teams.values()}) == len(teams), "Duplicate team labels")
    inherited: dict[str, tuple[Rule, ...]] = {}
    for name in TopologicalSorter(graph).static_order():
        team = teams[name]
        inherited[name] = (inherited[team.parent] if team.parent else ()) + team.rules
    decisions: list[Decision] = []
    for d in program.decisions:
        rules = (inherited[bindings[d.owner]] if d.owner in bindings else ()) + d.rules
        hard = tuple(r for r in rules if r.kind != "Convention")
        soft = d.conventions + tuple(r for r in rules if r.kind == "Convention")
        decisions.append(replace(d, rules=hard, conventions=soft))
    return tuple(decisions)


class Memberships:
    def __init__(self, policy):
        self.policy = policy
        self.entries = {}
        self.ended = set()

    def active(self, name, at):
        return (
            name in self.entries
            and name not in self.ended
            and at <= day(self.entries[name]["until"])
        )

    def apply(self, event):
        data = event.data
        if event.kind == "join":
            require(data["team"] in self.policy.teams, "Unknown team")
            require(day(data["until"]) >= event.at, "Expired membership")
            require(
                not any(
                    self.active(k, event.at)
                    and row["team"] == data["team"]
                    and row["actor"] == data["actor"]
                    for k, row in self.entries.items()
                ),
                "Duplicate active membership",
            )
            self.entries[event.id] = dict(data, since=event.at.isoformat())
        else:
            require(self.active(data["membership"], event.at), "Unknown or inactive membership")
            self.ended.add(data["membership"])

    def bind(self, role, actor, at, until):
        team = self.policy.role_teams.get(role)
        if not team:
            return None
        for name, row in self.entries.items():
            if row["team"] == team and row["actor"] == actor and self.active(name, at):
                require(until <= day(row["until"]), "Authorization outlives membership")
                return name
        raise ValueError(f"{actor}: active membership of {team} required for {role}")

    def report(self, at):
        return {k: v for k, v in self.entries.items() if self.active(k, at)}
