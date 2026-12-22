"""Portable, explicit review records for trusted lifecycle projects."""

import sys
from importlib.metadata import version
from pathlib import Path

from .events import day, parse
from .policy import Policy
from .project import load_source
from .records import fingerprint, read, require
from .sysml import LIBRARY

FORMAT = "institutional-review/1"


def environment():
    return {
        "compiler": version("institutional-compiler"),
        "opensysml": version("opensysml"),
        "python": sys.version.split()[0],
    }


def libraries():
    return {
        name: LIBRARY.with_name(name).read_text(encoding="utf-8")
        for name in ("Institutional.sysml", "Lifecycle.sysml", "Organization.sysml")
    }


def capture(project, as_of):
    """Include only the prefix available at the cutoff. Never edit the source project."""
    path = Path(project)
    require(path.is_dir(), "Expected a project directory")
    source = load_source(path)
    cutoff = day(as_of)
    records = read(path / "history.json")
    prefix = [records[i] for i, event in enumerate(parse(records)) if event.at <= cutoff]
    packet = Policy(source).replay(prefix, as_of)
    review = dict(
        format=FORMAT,
        runtime=environment(),
        libraries=libraries(),
        source=source,
        history=prefix,
        as_of=as_of,
        packet=packet,
    )
    return dict(content_id=fingerprint(review), review=review)


def verify(archive):
    """Check integrity and reproduce using the installed runtime, never archived code."""
    require(
        isinstance(archive, dict) and archive.keys() == {"content_id", "review"},
        "Invalid review archive",
    )
    review = archive["review"]
    require(
        isinstance(review, dict)
        and review.keys()
        == {"format", "runtime", "libraries", "source", "history", "as_of", "packet"}
        and review["format"] == FORMAT
        and isinstance(review["source"], str)
        and isinstance(review["packet"], dict)
        and isinstance(review["runtime"], dict),
        "Invalid review format",
    )
    require(archive["content_id"] == fingerprint(review), "Archive content identifier mismatch")
    cutoff = day(review["as_of"])
    require(
        all(event.at <= cutoff for event in parse(review["history"])),
        "Archive contains later events",
    )
    current = environment()
    require(review["libraries"] == libraries(), "Use the recorded SysML library versions")
    require(
        all(current[k] == review["runtime"].get(k) for k in ("compiler", "opensysml")),
        "Use the recorded compiler and OpenSysML versions",
    )
    packet = Policy(review["source"]).replay(review["history"], review["as_of"])
    prior = review["packet"]
    changed = sorted(
        key
        for key in packet.keys() | prior.keys()
        if key not in packet
        or key not in prior
        or fingerprint(packet[key]) != fingerprint(prior[key])
    )
    return dict(
        reproduced=not changed,
        changed_sections=changed,
        content_id=archive["content_id"],
        as_of=review["as_of"],
        runtime=current,
        recorded_runtime=review["runtime"],
        attention=packet["attention"],
    )
