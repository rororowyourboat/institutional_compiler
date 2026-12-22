"""Compile a SysML v2 decision profile into a review packet."""

import argparse
import json
import sys
from pathlib import Path

import opensysml

from .analysis import compare, format_comparison, format_impact, impact
from .events import day
from .explain import explain, format_explanation, format_timeline
from .policy import Policy
from .records import read, require
from .render import render


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Exit 0 means no pending work, 1 means review needed, 2 means invalid input.",
    )
    parser.add_argument("policy", type=Path)
    parser.add_argument("facts", type=Path, nargs="?")
    views = parser.add_mutually_exclusive_group()
    views.add_argument(
        "--explain", metavar="ID", help="Trace a decision or obligation to next steps"
    )
    views.add_argument(
        "--timeline", action="store_true", help="Show changes over time during replay"
    )
    views.add_argument("--impact", metavar="TYPE:ID", help="Trace possible impact, e.g. source:ci")
    views.add_argument("--since", metavar="YYYY-MM-DD", help="Compare with an earlier replay date")
    views.add_argument("--inspect", action="store_true", help="Print the linked policy as JSON")
    parser.add_argument("--approvals", type=Path, help="Snapshot approvals JSON")
    parser.add_argument("--history", type=Path, help="Replay lifecycle events from a JSON array")
    parser.add_argument("--as-of", metavar="YYYY-MM-DD", help="Inclusive history cutoff")
    parser.add_argument("--previous", type=Path, help="Earlier facts under the same policy")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        require(not args.timeline or args.history, "--timeline requires --history")
        require(not args.since or args.history, "--since requires --history")
        policy = Policy(args.policy.read_text(encoding="utf-8"))
        if args.history or args.as_of:
            require(args.history and args.as_of, "Supply both --history and --as-of")
            require(
                not (args.facts or args.previous or args.approvals or args.inspect or args.impact),
                "History cannot be combined with snapshots or inspection",
            )
            history = read(args.history)
            packet = policy.replay(history, args.as_of)
        elif args.inspect or args.impact:
            require(
                not (args.facts or args.previous or args.approvals),
                "Static queries take only a model",
            )
            if args.impact:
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
        if args.explain:
            result = explain(packet, args.explain)
            output = json.dumps(result, indent=2) if args.json else format_explanation(result)
        elif args.since:
            require(day(args.since) <= day(args.as_of), "--since must not follow --as-of")
            result = compare(policy.replay(history, args.since), packet)
            output = json.dumps(result, indent=2) if args.json else format_comparison(result)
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
