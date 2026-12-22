"""Compile a SysML v2 decision profile into a review packet."""

import argparse
import json
import shlex
import sys
from pathlib import Path

import opensysml

from .analysis import compare, format_comparison, format_impact, impact
from .archive import capture, verify
from .events import day
from .explain import explain, format_explanation, format_timeline
from .handbook import handbook
from .policy import Policy
from .project import initialize, resolve
from .queue import render_queue, work_queue
from .records import read, require
from .render import format_departures, render
from .scenarios import render_cases, run_cases
from .schema import schema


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


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("archive", "verify"):
        return archive_command(argv[0], argv[1:])
    if argv and argv[0] == "test":
        return test_command(argv[1:])
    if argv and argv[0] == "init":
        return init_command(argv[1:])
    parser = argparse.ArgumentParser(
        description=__doc__
        + " Use ic init DIRECTORY to start and ic test DIRECTORY to check cases. Use ic archive and ic verify to retain and replay a review.",
        epilog="Exit 0 means no pending work, 1 means review needed, 2 means invalid input.",
    )
    parser.add_argument("policy", type=Path, help="SysML file or project directory")
    parser.add_argument("facts", type=Path, nargs="?")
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
    resolve(args)
    try:
        require(args.limit is None or args.queue, "--limit requires --queue")
        require(not args.departures or args.history, "--departures requires --history")
        require(not args.timeline or args.history, "--timeline requires --history")
        require(not args.since or args.history, "--since requires --history")
        policy = Policy.from_path(args.policy)
        if args.handbook:
            require(
                not (
                    args.json
                    or args.facts
                    or args.history
                    or args.as_of
                    or args.previous
                    or args.approvals
                ),
                "--handbook expects only the model and emits Markdown",
            )
            print(handbook(policy))
            return 0
        if args.history or args.as_of:
            require(args.history and args.as_of, "Supply both --history and --as-of")
            require(
                not (
                    args.facts
                    or args.previous
                    or args.approvals
                    or args.inspect
                    or args.impact
                    or args.schema
                ),
                "History cannot be combined with snapshots or inspection",
            )
            history = read(args.history)
            packet = policy.replay(history, args.as_of)
        elif args.inspect or args.impact or args.schema:
            require(
                not (args.facts or args.previous or args.approvals),
                "Static queries take only a model",
            )
            if args.schema:
                print(json.dumps(schema(policy, args.schema), indent=2))
            elif args.impact:
                result = impact(policy, args.impact)
                print(json.dumps(result, indent=2) if args.json else format_impact(result))
            else:
                print(json.dumps(policy.describe(), indent=2))
            return 0
        else:
            require(args.facts, "Supply facts, --history with --as-of, or --inspect")
            packet = policy.compile(
                read(args.facts),
                read(args.approvals) if args.approvals else {},
                read(args.previous) if args.previous else None,
            )
        if args.queue:
            result = work_queue(packet, args.limit)
            output = json.dumps(result, indent=2) if args.json else render_queue(result)
        elif args.explain:
            result = explain(packet, args.explain)
            output = json.dumps(result, indent=2) if args.json else format_explanation(result)
        elif args.since:
            require(day(args.since) <= day(args.as_of), "--since must not follow --as-of")
            result = compare(policy.replay(history, args.since), packet)
            output = json.dumps(result, indent=2) if args.json else format_comparison(result)
        elif args.departures:
            output = (
                json.dumps(packet["departures"], indent=2)
                if args.json
                else format_departures(packet)
            )
        elif args.timeline:
            output = (
                json.dumps(packet["timeline"], indent=2) if args.json else format_timeline(packet)
            )
        else:
            output = json.dumps(packet, indent=2) if args.json else render(packet)
    except (ValueError, OSError, opensysml.OpenSysMLError) as exc:
        print(f"Compilation failed: {exc}", file=sys.stderr)
        return 2
    print(output)
    return int(bool(packet["attention"]))
