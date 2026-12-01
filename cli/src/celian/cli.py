"""Command line of CELIAN (spec 002, FR-017).

Two commands and no other: `validate` and `generate`. The scaffold answers
"not delivered yet" with exit code 2 until steps 4 and 7 wire them.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

COMMANDS = ("validate", "generate")
EXIT_ENVIRONMENT = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="celian")
    subcommands = parser.add_subparsers(dest="command", required=True)
    for name in COMMANDS:
        subcommands.add_parser(name)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    print(f"celian {args.command}: pas encore livrée", file=sys.stderr)
    return EXIT_ENVIRONMENT
