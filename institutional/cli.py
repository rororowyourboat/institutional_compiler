"""Compile a SysML v2 decision profile into a review packet."""
import argparse
import json
import sys
from pathlib import Path

import opensysml

from .policy import Policy
from .records import read, require
from .render import render


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy", type=Path)
    parser.add_argument("facts", type=Path, nargs="?")
    parser.add_argument("--inspect", action="store_true", help="Print the linked policy as JSON")
    parser.add_argument("--approvals", type=Path)
    parser.add_argument("--previous", type=Path, help="Earlier facts under the same policy")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        policy = Policy(args.policy.read_text(encoding="utf-8"))
        if args.inspect:
            require(not (args.facts or args.previous or args.approvals), "--inspect takes only a model")
            print(json.dumps(policy.describe(), indent=2))
            return 0
        require(args.facts, "Supply facts or use --inspect")
        packet = policy.compile(read(args.facts), read(args.approvals) if args.approvals else {},
                                read(args.previous) if args.previous else None)
    except (ValueError, OSError, opensysml.OpenSysMLError) as exc:
        print(f"Compilation failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(packet, indent=2) if args.json else render(packet))
    return int(any(d["status"] != "CURRENT" for d in packet["decisions"].values()))
