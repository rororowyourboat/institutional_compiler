"""Create a small local project and resolve the directory convention."""

import tomllib
from importlib.resources import files
from pathlib import Path

from .records import nonempty, require


def initialize(directory: Path):
    template = files("institutional").joinpath("starter")
    contents = {
        name: template.joinpath(name).read_text(encoding="utf-8")
        for name in ("policy.sysml", "history.json", "cases.json")
    }
    directory.mkdir(parents=True, exist_ok=False)
    for name, text in contents.items():
        with (directory / name).open("x", encoding="utf-8") as output:
            output.write(text)


def resolve(args):
    if args.policy.is_dir():
        directory = args.policy
        if args.as_of and not args.history:
            args.history = directory / "history.json"


def load_source(path: Path):
    """One file by default. An explicit manifest opts into ordered module composition."""
    if not path.is_dir():
        return path.read_text(encoding="utf-8")
    manifest = path / "institution.toml"
    if not manifest.exists():
        return (path / "policy.sysml").read_text(encoding="utf-8")
    config = tomllib.loads(manifest.read_text(encoding="utf-8"))
    require(config.keys() == {"modules"}, f"{manifest}: expected only modules")
    files = config["modules"]
    require(isinstance(files, list) and files, f"{manifest}: expected nonempty module list")
    source, seen = [], set()
    root = path.resolve()
    for name in files:
        require(nonempty(name), f"{manifest}: invalid module path")
        relative = Path(name)
        require(
            not relative.is_absolute() and relative.suffix == ".sysml",
            f"{manifest}: expected relative .sysml path",
        )
        module = (root / relative).resolve()
        require(module.is_relative_to(root), f"{manifest}: module outside project")
        require(module not in seen, f"{manifest}: duplicate module {name}")
        seen.add(module)
        source.append(module.read_text(encoding="utf-8"))
    return "\n".join(source)
