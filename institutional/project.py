"""Create a small local project and resolve the directory convention."""

from importlib.resources import files
from pathlib import Path


def initialize(directory: Path):
    template = files("institutional").joinpath("starter")
    contents = {
        name: template.joinpath(name).read_text(encoding="utf-8")
        for name in ("policy.sysml", "history.json")
    }
    directory.mkdir(parents=True, exist_ok=False)
    for name, text in contents.items():
        with (directory / name).open("x", encoding="utf-8") as output:
            output.write(text)


def resolve(args):
    if args.policy.is_dir():
        directory = args.policy
        args.policy = directory / "policy.sysml"
        if args.as_of and not args.history:
            args.history = directory / "history.json"
