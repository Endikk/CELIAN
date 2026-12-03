"""Command line of CELIAN (spec 002, FR-017; spec 003, T018).

Three commands and no other: `validate`, `generate` and `update`.

`validate` reads the spec, checks it against the schema, then resolves it
against the catalog (T048). `generate` does the same, then renders the
blueprint (T061, contracts/cli.md). Exit codes: 0 done, 1 the spec is refused,
2 the environment refuses (a tool below its floor, a guard, a schema or a
catalog that cannot be read, the destination, Copier).

`update` brings a generated project to a later commit of the blueprint
(specs/003-validation-pipeline/contracts/cli-update.md). Same codes, plus 3:
the update is written and conflicts are left to resolve.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from celian.catalog import DEFAULT_CATALOG, ENTRY_SCHEMA_NAME
from celian.check import check_spec
from celian.exitcodes import EXIT_CONFLICT, EXIT_ENVIRONMENT, EXIT_OK, EXIT_REFUSED
from celian.validate import DEFAULT_SCHEMA, REPO_ROOT

COMMANDS = ("validate", "generate", "update")
DEFAULT_BLUEPRINT = REPO_ROOT
BLUEPRINT_REF_HELP = (
    "full 40-character commit SHA of the blueprint (default: HEAD of the repository)"
)

__all__ = ["COMMANDS", "EXIT_CONFLICT", "EXIT_ENVIRONMENT", "EXIT_OK", "EXIT_REFUSED", "main"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="celian")
    subcommands = parser.add_subparsers(dest="command", required=True)
    validate = subcommands.add_parser("validate", help="check a project spec, write nothing")
    validate.add_argument("spec", help="the project spec, a YAML file")
    _add_shared_options(validate)
    generate = subcommands.add_parser(
        "generate", help="render a project from a spec into a new folder"
    )
    generate.add_argument("spec", help="the project spec, a YAML file")
    generate.add_argument("destination", help="the folder to create, or an empty one")
    generate.add_argument("--blueprint-ref", help=BLUEPRINT_REF_HELP)
    _add_shared_options(generate)
    update = subcommands.add_parser(
        "update", help="bring a generated project to a later commit of the blueprint"
    )
    update.add_argument("project", help="the root of the Git repository of the generated project")
    update.add_argument("--blueprint-ref", help=BLUEPRINT_REF_HELP)
    _add_shared_options(update)
    return parser


def _add_shared_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--schema",
        type=Path,
        default=DEFAULT_SCHEMA,
        help=(
            "the spec schema (default: schema/spec.schema.json of the repository); "
            f"the catalog entry schema {ENTRY_SCHEMA_NAME} is read from the same folder"
        ),
    )
    parser.add_argument(
        "--catalog",
        type=Path,
        default=DEFAULT_CATALOG,
        help="the catalog directory (default: catalog/ of the repository)",
    )


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "validate":
        return _validate(args.spec, args.schema, args.catalog)
    if args.command == "update":
        return _update(args)
    return _generate(args)


def _validate(spec: str, schema_path: Path, catalog_path: Path) -> int:
    checked = check_spec(Path(spec), spec, schema_path, catalog_path)
    for line in checked.lines:
        print(line, file=sys.stderr)
    if checked.code != EXIT_OK or checked.resolution is None:
        return checked.code
    print(f"ok: {spec}: valid, {checked.resolution.brick_count} bricks resolved")
    return EXIT_OK


def _generate(args: argparse.Namespace) -> int:
    # Imported here: Copier takes a moment to load, and `validate` does not need it.
    from celian.generate import GenerateRequest, generate

    return generate(
        GenerateRequest(
            spec=Path(args.spec),
            destination=Path(args.destination),
            blueprint_ref=args.blueprint_ref,
            source=DEFAULT_BLUEPRINT,
            celian_root=DEFAULT_BLUEPRINT,
            schema=args.schema,
            catalog=args.catalog,
        )
    )


def _update(args: argparse.Namespace) -> int:
    # Imported here, like generate: Copier takes a moment to load.
    from celian.update import UpdateRequest, update

    return update(
        UpdateRequest(
            project=Path(args.project),
            blueprint_ref=args.blueprint_ref,
            celian_root=DEFAULT_BLUEPRINT,
            schema=args.schema,
            catalog=args.catalog,
        )
    )
