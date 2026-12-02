"""Command line of CELIAN (spec 002, FR-017).

Two commands and no other: `validate` and `generate`. `generate` answers "not
delivered yet" with exit code 2 until step 7 wires it.

`validate` reads the spec, checks it against the schema, then resolves it
against the catalog (T048). Exit codes: 0 the spec is valid and resolved, 1 the
spec is refused, 2 the environment refuses (a tool below its floor, a schema or
a catalog that cannot be read).
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from celian import environment
from celian.catalog import (
    DEFAULT_CATALOG,
    ENTRY_SCHEMA_NAME,
    CatalogUnavailable,
    load_catalog,
)
from celian.findings import Finding, has_errors
from celian.resolve import resolve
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
        help=(
            "the spec schema (default: schema/spec.schema.json of the repository); "
            f"the catalog entry schema {ENTRY_SCHEMA_NAME} is read from the same folder"
        ),
    )
    validate.add_argument(
        "--catalog",
        type=Path,
        default=DEFAULT_CATALOG,
        help="the catalog directory (default: catalog/ of the repository)",
    )
    subcommands.add_parser("generate")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "validate":
        return _validate(args.spec, args.schema, args.catalog)
    print(f"celian {args.command}: not delivered yet", file=sys.stderr)
    return EXIT_ENVIRONMENT


def _validate(spec: str, schema_path: Path, catalog_path: Path) -> int:
    problems = environment.problems()
    if problems:
        return _environment_refused(problems)
    try:
        schema = load_schema(schema_path)
        catalog = load_catalog(catalog_path, schema_path.parent / ENTRY_SCHEMA_NAME)
    except SchemaUnavailable as exc:
        return _environment_refused([str(exc)])
    except CatalogUnavailable as exc:
        return _environment_refused(exc.problems)
    checked = validate_spec(Path(spec), spec, schema)
    findings: list[Finding] = list(checked.findings)
    bricks = 0
    warnings: list[str] = []
    if not has_errors(findings):
        resolution = resolve(checked.data, catalog, spec)
        findings.extend(resolution.findings)
        bricks = resolution.brick_count
        warnings = [one.render() for one in resolution.open_fields]
    for line in [*(finding.render() for finding in findings), *warnings]:
        print(line, file=sys.stderr)
    if has_errors(findings):
        return EXIT_REFUSED
    print(f"ok: {spec}: valid, {bricks} bricks resolved")
    return EXIT_OK


def _environment_refused(problems: Sequence[str]) -> int:
    for problem in problems:
        print(f"environment: {problem}", file=sys.stderr)
    return EXIT_ENVIRONMENT
