"""Command line of CELIAN (spec 002, FR-017; spec 003, T018; spec 004, T005, T008, T010, T013, T015).

Ten commands and no other: `validate`, `generate`, `update`, `doctor`, `web`,
`answers`, `adr-write`, `adr-check`, `check` and `commit`.

`validate` reads the spec, checks it against the schema, then resolves it
against the catalog (T048). `generate` does the same, then renders the
blueprint (T061, contracts/cli.md). Exit codes: 0 done, 1 the spec is refused,
2 the environment refuses (a tool below its floor, a guard, a schema or a
catalog that cannot be read, the destination, Copier).

`update` brings a generated project to a later commit of the blueprint
(specs/003-validation-pipeline/contracts/cli-update.md). Same codes, plus 3:
the update is written and conflicts are left to resolve.

`doctor` looks for the tools of the full path on the PATH, before the
interview, and starts none of them
(specs/004-claude-code-plugin/contracts/cli-plugin.md). Exit codes: 0 every
tool is found, 2 a tool is missing or the list cannot be read.

`web` serves the path of the plugin as a page on 127.0.0.1, for the folder
where it starts, until Ctrl+C (web_server.py, lot 8 of phase 5). Code 0.

`answers` turns the answers of the interview into a spec, then checks it as
`validate` does (specs/004-claude-code-plugin/contracts/cli-plugin.md). Codes:
0 done, 1 the answers give a refused spec or miss an answer, 2 a file that
cannot be read, an unknown question, the environment. The GitHub account comes
in by `--github-account`: the command starts no process. A free answer comes
in by `--set-file ID`, from the file that the last `--pending` named, which
the agent writes with the Write tool, never through the shell (S39-2), in a
folder at mode 0700 beside the answers file (S40-1); or by `--set-stdin`, on
standard input (S37-1); either with `--delimiter`, the token that the last
`--pending` drew (S37-9).

`adr-write` writes the factual part of the ADR of a generated project, one per
field of the spec that changes the architecture; `adr-check` checks that each
field has its ADR, each ADR its field, and that the facts are those of the
catalog (specs/004-claude-code-plugin/contracts/cli-plugin.md). Codes: 0 done,
1 the spec is refused or an ADR differs, 2 the environment.

`check` runs the checks of a generated project, entries of the closed table of
toolrun.py, and keeps the count of the corrections
(specs/004-claude-code-plugin/contracts/cli-plugin.md). Codes: 0 every check
passes, 1 only a file of the agent fails, 2 the environment, 3 a person must act.

`commit` makes the first commit of a generated project, with its hooks, once
the last `check` passed on the current tree (same contract). Codes: 0 the
commit is made, 2 the environment, 3 no pass for the current tree, or a
person must act.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from celian.catalog import DEFAULT_CATALOG, ENTRY_SCHEMA_NAME
from celian.check import check_spec
from celian.doctor import DEFAULT_PREREQUISITES, diagnose
from celian.exitcodes import EXIT_CONFLICT, EXIT_ENVIRONMENT, EXIT_OK, EXIT_REFUSED
from celian.questions import DEFAULT_QUESTIONS
from celian.validate import DEFAULT_SCHEMA, REPO_ROOT

COMMANDS = (
    "validate",
    "generate",
    "update",
    "doctor",
    "web",
    "answers",
    "adr-write",
    "adr-check",
    "check",
    "commit",
)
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
    doctor = subcommands.add_parser(
        "doctor", help="look for the tools of the full path on the PATH, run none of them"
    )
    doctor.add_argument(
        "--prerequisites",
        type=Path,
        default=DEFAULT_PREREQUISITES,
        help="the list of tools (default: apps/plugin/data/prerequisites.yaml of the repository)",
    )
    web = subcommands.add_parser(
        "web",
        help="serve the interview of the current folder as a page on 127.0.0.1, until Ctrl+C",
    )
    web.add_argument(
        "--github-account",
        type=_github_account,
        help="your GitHub account, for the proposals of the repository and owners",
    )
    _add_answers(subcommands)
    _add_adr(subcommands)
    _add_project_commands(subcommands)
    return parser


def _add_project_commands(
    subcommands: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    check = subcommands.add_parser(
        "check", help="run the checks of a generated project and count the corrections"
    )
    check.add_argument("project", help="the root of the generated project")
    check.add_argument("--json", action="store_true", help="print the report as JSON")
    commit = subcommands.add_parser(
        "commit", help="make the first commit of a generated project once its check passed"
    )
    commit.add_argument("project", help="the root of the generated project")


def _add_answers(subcommands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    answers = subcommands.add_parser(
        "answers", help="turn the answers of the interview into a spec"
    )
    answers.add_argument("answers", type=Path, help="the answers file of the session, YAML")
    answers.add_argument(
        "--set",
        dest="assignments",
        action="append",
        default=[],
        metavar="ID=CHOICE",
        help=(
            "write the answer to a question of kind choice, the id of one of its "
            "choices; may repeat (a text or a list goes by --set-file or --set-stdin)"
        ),
    )
    answers.add_argument(
        "--set-file",
        dest="file_questions",
        action="append",
        default=[],
        metavar="ID",
        help=(
            "write the answer to ID read from the file that the last --pending named "
            "(answer_file), then remove the file; the way of the plugin for a free text or "
            "list, never through the shell; once per call"
        ),
    )
    answers.add_argument(
        "--set-stdin",
        dest="stdin_questions",
        action="append",
        default=[],
        metavar="ID",
        help=(
            "write the answer to ID read on standard input, one line, after every --set; "
            "once per call, never with --set-file"
        ),
    )
    answers.add_argument(
        "--delimiter",
        metavar="DELIMITER",
        help=(
            "with --set-file or --set-stdin: the delimiter that the last --pending printed; "
            "it serves once"
        ),
    )
    shown = answers.add_mutually_exclusive_group()
    shown.add_argument(
        "--pending", action="store_true", help="print the questions left to ask, as JSON"
    )
    shown.add_argument("--out", type=Path, help="write the spec there, once it is valid")
    answers.add_argument(
        "--github-account",
        help="the GitHub account the skill read, for the defaults of the repository and owners",
    )
    answers.add_argument(
        "--questions",
        type=Path,
        default=DEFAULT_QUESTIONS,
        help="the questions (default: apps/plugin/data/questions.yaml of the repository)",
    )
    _add_shared_options(answers)


def _add_adr(subcommands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    helps = {
        "adr-write": "write the factual part of the ADR of a generated project",
        "adr-check": "check that the ADR of a generated project match its spec and the catalog",
    }
    for name, help_text in helps.items():
        adr = subcommands.add_parser(name, help=help_text)
        adr.add_argument("project", type=Path, help="the folder of the generated project")
        adr.add_argument(
            "--questions",
            type=Path,
            default=DEFAULT_QUESTIONS,
            help="the questions (default: apps/plugin/data/questions.yaml of the repository)",
        )
        _add_shared_options(adr)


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
    if args.command == "doctor":
        return _doctor(args.prerequisites)
    if args.command == "web":
        return _web(args.github_account)
    if args.command in ("adr-write", "adr-check"):
        return _adr(args)
    if args.command == "answers":
        return _answers(args)
    if args.command == "check":
        return _check(Path(args.project), as_json=args.json)
    if args.command == "commit":
        return _commit(Path(args.project))
    return _generate(args)


def _github_account(value: str) -> str:
    """The same form as answers --github-account (S37-10)."""
    from celian.answers import ACCOUNT

    if not ACCOUNT.fullmatch(value):
        raise argparse.ArgumentTypeError(f"{value!r} is not a GitHub account")
    return value


def _web(github_account: str | None) -> int:
    from celian import web_server

    return web_server.serve(Path.cwd(), github_account=github_account)


def _commit(project: Path) -> int:
    from celian.commit import commit_project

    outcome = commit_project(project)
    for line in outcome.err:
        print(line, file=sys.stderr)
    for line in outcome.out:
        print(line)
    return outcome.code


def _adr(args: argparse.Namespace) -> int:
    from celian.adr_project import AdrRequest, check_adrs, write_adrs

    request = AdrRequest(args.project, args.schema, args.catalog, args.questions)
    outcome = write_adrs(request) if args.command == "adr-write" else check_adrs(request)
    for line in outcome.err:
        print(line, file=sys.stderr)
    for line in outcome.out:
        print(line)
    return outcome.code


def _check(project: Path, *, as_json: bool) -> int:
    from celian.project_check import check_project, render_text

    outcome = check_project(project)
    if as_json:
        print(json.dumps(outcome.report, ensure_ascii=False, indent=2))
        return outcome.code
    out, err = render_text(outcome.report)
    for line in err:
        print(line, file=sys.stderr)
    for line in out:
        print(line)
    return outcome.code


def _answers(args: argparse.Namespace) -> int:
    from celian.answers import AnswersRequest, run

    stdin_questions = tuple(args.stdin_questions)
    stdin_data = _read_stdin() if stdin_questions else None
    return run(
        AnswersRequest(
            answers=args.answers,
            questions=args.questions,
            schema=args.schema,
            catalog=args.catalog,
            assignments=tuple(args.assignments),
            stdin_questions=stdin_questions,
            stdin_data=stdin_data,
            file_questions=tuple(args.file_questions),
            delimiter=args.delimiter,
            pending=args.pending,
            out=args.out,
            github_account=args.github_account,
        )
    )


def _read_stdin() -> bytes:
    """Standard input, one byte past the bound so that a longer input shows; no bytes when closed."""
    from celian.answers import MAX_STDIN_BYTES

    # Python leaves sys.stdin at None when the process starts without descriptor 0.
    if sys.stdin is None:
        return b""
    return sys.stdin.buffer.read(MAX_STDIN_BYTES + 1)


def _doctor(prerequisites: Path) -> int:
    diagnosis = diagnose(prerequisites, str(prerequisites))
    for line in diagnosis.err:
        print(line, file=sys.stderr)
    for line in diagnosis.out:
        print(line)
    return diagnosis.code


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
