"""Command-line interface for nix-py-template."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from importlib.metadata import version


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nix-py-template",
        description="Python package template built with Nix, uv, and uv2nix.",
    )
    parser.add_argument(
        "--name",
        default="world",
        help="name to greet (default: %(default)s)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="print extra diagnostic output",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {version('nix-py-template')}",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    print(f"Hello, {args.name}!")
    if args.verbose:
        print("nix-py-template is running")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
