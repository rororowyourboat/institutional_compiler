"""Compatibility entry point for existing scripts and just recipes."""

from institutional.cli import main
from institutional.policy import Policy
from institutional.records import fingerprint, read, unique
from institutional.render import render

__all__ = ["Policy", "fingerprint", "main", "read", "render", "unique"]

if __name__ == "__main__":
    raise SystemExit(main())
