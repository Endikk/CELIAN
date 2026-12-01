"""Command line of CELIAN (spec 002, FR-017).

Two commands and no other: `validate` and `generate`. `generate` answers "not
delivered yet" with exit code 2 until step 7 wires it.

Exit codes: 0 the spec is valid, 1 the spec is refused, 2 the environment
refuses (a tool below its floor, a schema that cannot be read).
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from celian import environment
from celian.findings import has_errors
from celian.validate import DEFAULT_SCHEMA, SchemaUnavailable, load_schema, validate_spec

COMMANDS = ("validate", "generate")
EXIT_OK = 0
EXIT_REFUSED = 1
EXIT_ENVIRONMENT = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="celian")
    subcommands = parser.add_subparsers(dest="command", required=True)
    validate = subcommands.add_parser("validate", help="check a project spec, write nothing")
    validate.add_argument("spec", help="the project spec, a YAML file")
    validate.add_argument(
        "--schema",
        type=Path,
        default=DEFAULT_SCHEMA,
        help="the spec schema (default: schema/spec.schema.json of the repository)",
    )
    subcommands.add_parser("generate")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "validate":
        return _validate(args.spec, args.schema)
    print(f"celian {args.command}: pas encore livrée", file=sys.stderr)
    return EXIT_ENVIRONMENT


def _validate(spec: str, schema_path: Path) -> int:
    problems = environment.problems()
    if problems:
        return _environment_refused(problems)
    try:
        schema = load_schema(schema_path)
    except SchemaUnavailable as exc:
        return _environment_refused([str(exc)])
    findings = validate_spec(Path(spec), spec, schema)
    for finding in findings:
        print(finding.render(), file=sys.stderr)
    if has_errors(findings):
        return EXIT_REFUSED
    print(f"ok: {spec}: valid")
    return EXIT_OK


def _environment_refused(problems: Sequence[str]) -> int:
    for problem in problems:
        print(f"environment: {problem}", file=sys.stderr)
    return EXIT_ENVIRONMENT
