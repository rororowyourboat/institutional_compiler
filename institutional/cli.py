"""Compile a SysML v2 decision profile into a review packet."""

import argparse
import json
import shlex
import sys
from importlib.metadata import version
from pathlib import Path

import opensysml

from .analysis import compare, format_comparison, format_impact, impact
from .archive import capture, verify
from .events import day
from .explain import explain, format_explanation, format_timeline
from .handbook import handbook
from .policy import Policy
from .project import initialize
from .queue import render_queue, work_queue
from .records import read, require
from .render import format_departures, render
from .scenarios import render_cases, run_cases
from .schema import schema
from .trial import render_trial, trial


def init_command(argv):
    parser = argparse.ArgumentParser(
        prog="ic init", description="Create a new local policy project"
    )
    parser.add_argument("directory", type=Path)
    directory = parser.parse_args(argv).directory
    try:
        initialize(directory)
    except OSError as error:
        print(f"Could not create project: {error}", file=sys.stderr)
        return 2
    print(f"Created {directory}. Try ic {shlex.quote(str(directory))} --as-of 2026-01-01")
    return 0


def trial_command(argv):
    parser = argparse.ArgumentParser(
        prog="ic trial",
        description="Compare raw decision checks on baseline evidence without carrying votes forward",
    )
    parser.add_argument("baseline", type=Path, help="Project with history.json")
    parser.add_argument("proposal", type=Path, help="Proposed project or SysML file")
    parser.add_argument("--as-of", required=True, metavar="YYYY-MM-DD")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = trial(
            Policy.from_path(args.baseline),
            Policy.from_path(args.proposal),
            read(args.baseline / "history.json"),
            args.as_of,
        )
    except (ValueError, OSError, opensysml.OpenSysMLError) as exc:
        print(f"Trial failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2) if args.json else render_trial(report))
    return 0


def test_command(argv):
    parser = argparse.ArgumentParser(prog="ic test", description="Run project acceptance cases")
    parser.add_argument("project", type=Path)
    parser.add_argument(
        "--coverage", action="store_true", help="Compare observed and asserted rule outcomes"
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = run_cases(
            Policy.from_path(args.project),
            read(args.project / "history.json"),
            read(args.project / "cases.json"),
            coverage=args.coverage,
        )
    except (ValueError, OSError, opensysml.OpenSysMLError) as exc:
        print(f"Case evaluation failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2) if args.json else render_cases(result))
    return int(not result["passed"])


def archive_command(command, argv):
    parser = argparse.ArgumentParser(
        prog=f"ic {command}",
        description=(
            "Export a complete local review, including sensitive records, to standard output"
            if command == "archive"
            else "Reproduce a trusted local archive with the installed compiler"
        ),
    )
    if command == "archive":
        parser.add_argument("project", type=Path)
        parser.add_argument("--as-of", required=True, metavar="YYYY-MM-DD")
    else:
        parser.add_argument("archive", type=Path)
    args = parser.parse_args(argv)
    try:
        if command == "archive":
            result = capture(args.project, args.as_of)
            code = 0
        else:
            result = verify(read(args.archive))
            code = int(not result["reproduced"])
    except (ValueError, OSError, opensysml.OpenSysMLError) as exc:
        print(f"Archive error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return code


def parse_review(argv):
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
        epilog="""Examples
  ic init my-team
  ic test my-team --coverage
  ic trial my-team proposed --as-of 2026-01-01
  ic my-team --handbook
  ic my-team --as-of 2026-01-01 --queue
  ic policy.sysml facts.json --approvals approvals.json --json
  ic archive my-team --as-of 2026-01-01 > review.json
  ic verify review.json

Review exit codes
  0  No pending work or successful static query
  1  Pending work in the full packet
  2  Invalid input or compilation failure""",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {version('institutional-compiler')}"
    )
    parser.add_argument("policy", type=Path, help="SysML file or project directory")
    parser.add_argument("facts", type=Path, nargs="?", help="Snapshot of evidence in JSON")
    views = parser.add_mutually_exclusive_group()
    views.add_argument(
        "--departures",
        action="store_true",
        help="List historical comply-or-explain votes and their reasons",
    )
    views.add_argument("--queue", action="store_true", help="Group outstanding work by cause")
    parser.add_argument("--limit", type=int, metavar="N", help="Show the first N queue items")
    views.add_argument(
        "--explain", metavar="ID", help="Trace a decision or obligation to next steps"
    )
    views.add_argument(
        "--timeline", action="store_true", help="Show changes over time during replay"
    )
    views.add_argument("--impact", metavar="TYPE:ID", help="Trace possible impact, e.g. source:ci")
    views.add_argument("--since", metavar="YYYY-MM-DD", help="Compare with an earlier replay date")
    views.add_argument(
        "--schema", choices=("history", "approvals", "facts"), help="Print JSON Schema for inputs"
    )
    views.add_argument("--handbook", action="store_true", help="Generate a Markdown policy guide")
    views.add_argument("--inspect", action="store_true", help="Print the linked policy as JSON")
    parser.add_argument("--approvals", type=Path, help="Snapshot approvals JSON")
    parser.add_argument("--history", type=Path, help="Replay lifecycle events from a JSON array")
    parser.add_argument("--as-of", metavar="YYYY-MM-DD", help="Inclusive history cutoff")
    parser.add_argument("--previous", type=Path, help="Earlier facts under the same policy")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.policy.is_dir() and args.as_of and not args.history:
        args.history = args.policy / "history.json"
    return args


def validate_options(args):
    if args.limit is not None:
        require(args.queue and args.limit > 0, "--limit requires --queue and a positive value")
    if args.departures or args.timeline or args.since is not None:
        require(args.history, "Use a project with --as-of, or supply --history and --as-of")
    for option in ("impact", "explain"):
        require(getattr(args, option) != "", f"--{option} expects an identifier")
    snapshot = args.facts or args.approvals or args.previous
    if args.handbook or args.inspect or args.impact or args.schema:
        require(not (snapshot or args.history or args.as_of), "Static queries take only a model")
        require(not (args.handbook and args.json), "--handbook emits Markdown")
        return "static"
    if args.history or args.as_of is not None:
        require(args.history and args.as_of, "Supply both --history and --as-of")
        require(not snapshot, "History cannot be combined with snapshots")
        cutoff = day(args.as_of)
        if args.since is not None:
            require(day(args.since) <= cutoff, "--since must not follow --as-of")
        return "history"
    require(args.facts, "Supply facts, a project with --as-of, or --inspect")
    return "snapshot"


def static_view(policy, args):
    if args.handbook:
        return handbook(policy)
    if args.impact:
        result = impact(policy, args.impact)
        return json.dumps(result, indent=2) if args.json else format_impact(result)
    model = schema(policy, args.schema) if args.schema else policy.describe()
    return json.dumps(model, indent=2)


def review_view(packet, args, earlier=None):
    if args.queue:
        result = work_queue(packet, args.limit)
        return json.dumps(result, indent=2) if args.json else render_queue(result)
    if args.explain:
        result = explain(packet, args.explain)
        return json.dumps(result, indent=2) if args.json else format_explanation(result)
    if earlier is not None:
        result = compare(earlier, packet)
        return json.dumps(result, indent=2) if args.json else format_comparison(result)
    if args.departures:
        return (
            json.dumps(packet["departures"], indent=2) if args.json else format_departures(packet)
        )
    if args.timeline:
        return json.dumps(packet["timeline"], indent=2) if args.json else format_timeline(packet)
    return json.dumps(packet, indent=2) if args.json else render(packet)


def review(args):
    mode = validate_options(args)
    policy = Policy.from_path(args.policy)
    if mode == "static":
        return 0, static_view(policy, args)
    earlier = None
    if mode == "history":
        events = read(args.history)
        packet = policy.replay(events, args.as_of)
        if args.since:
            earlier = policy.replay(events, args.since)
    else:
        packet = policy.compile(
            read(args.facts),
            read(args.approvals) if args.approvals else {},
            read(args.previous) if args.previous else None,
        )
    return int(bool(packet["attention"])), review_view(packet, args, earlier)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("archive", "verify"):
        return archive_command(argv[0], argv[1:])
    if argv and argv[0] == "trial":
        return trial_command(argv[1:])
    if argv and argv[0] == "test":
        return test_command(argv[1:])
    if argv and argv[0] == "init":
        return init_command(argv[1:])
    args = parse_review(argv)
    try:
        code, output = review(args)
    except (ValueError, OSError, opensysml.OpenSysMLError) as exc:
        print(f"Compilation failed: {exc}", file=sys.stderr)
        return 2
    print(output)
    return code
