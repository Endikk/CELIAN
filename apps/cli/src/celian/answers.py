"""`celian answers`: from the answers of the interview to a valid spec (spec 004, T008; FR-003 to FR-007, FR-017).

Contract: specs/004-claude-code-plugin/contracts/cli-plugin.md. The command
reads the answers file of the session (`version`, `answers`, `updated_at`,
data-model.md) and the questions of questions.py, then, in this order:

- `--set ID=VALUE` writes the answer to a question of kind choice, and to no
  other (S40-6). The answers it makes stale are removed (FR-007), and an
  answer equal to the default it had before follows its source: renaming the
  project renames the repository that was proposed, never one that was typed;
- `--set-file ID` writes the answer to ID read from its file, once per call,
  after every `--set` (S39-2). The skill passes every text or list answer
  that way: the agent writes the text with the Write tool of Claude Code at
  the path that the last `--pending` printed, in the folder
  `.celian-answer-files` beside the answers file, and the command line
  carries the id and the delimiter, never the text nor a path: the CLI
  builds the path again (S40-1). Neither the shell nor its quoting sees the
  answer (answer_file.py);
- `--set-stdin ID` writes the answer to ID read on standard input, the same
  way (S37-1). The skill no longer uses it: the quotes of a here-document
  around the answer depended on the agent alone (S39-2). It stays for a
  person at a terminal;
- an answer holds one line, by any option: no field of the spec that a
  question fills accepts a line break (`line200` and the patterns of the
  schema), so the refusal comes with the question, not at `--out`;
- `--set-file` and `--set-stdin` ask for `--delimiter`, equal to the one the
  last `--pending` drew and kept in the answers file (S37-9): a token used
  once, which binds the answer to the question just shown. The file of
  `--set-file` is named after it, so each answer has a new file. An answer
  that holds the delimiter is refused, and spends it: the file no longer
  keeps it, so the next answer waits for a new `--pending` (S39-3);
- a refusal of a `--set-file` call that comes before its file is read says
  UNREAD, "left unread": the answer was not judged (S40-4);
- `--pending` makes the folder of the answer files at mode 0700, or closes it
  again, and refuses a link there (answer_file.py, S40-1); then it removes
  the files that earlier delimiters named, left unread (S40-4). It prints, as
  JSON, an object: `delimiter`, drawn by the `secrets` module at each call;
  `answer_file`, the absolute path of the file of the next free answer, that
  folder then the delimiter; `answered`, every answer of the file with the
  text of its question; and `questions`, the questions shown and not answered
  yet, in order, each with its default. The skill asks the first, sets it,
  and asks again, because a default can depend on the answer before it
  (FR-017);
- a `--pending` that writes no answer, on a file that already holds answers,
  prints `resumed:` on stderr (S37-7): the file can come from a cloned
  folder, written by someone else, so the skill shows `answered` to the tech
  lead before any question;
- every answer, typed or found in the file, is held to the form of the field
  it fills in the schema of the spec, and holds no control or format
  character (answer_form.py, S39-1). A file that fails is refused with code
  2, and nothing of what it holds is printed;
- `updated_at`, written back as found, is absent or of the one form that
  _now() writes (S40-5);
- `--out` writes the spec, then checks it as `celian validate` does. The file
  only replaces the previous one once the check passes.

The answers file and the spec are written in a temporary file of their
folder, drawn by mkstemp, then put in place by os.replace: no link is ever
followed. An answers file or a target of `--out` that is a link, a dead one
included, is refused (S37-4).

Codes: 0 done; 1 the answers give a refused spec, a missing answer included;
2 a file that cannot be read, an unknown question or a broken environment.

The GitHub account comes in by `--github-account`. The skill reads it with
`gh`; the CLI starts no process (verdict of [SECU] of 2026-12-05, E31-1).
"""

from __future__ import annotations

import json
import os
import re
import secrets
import sys
import tempfile
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from celian.answer_file import (
    AnswerFileRefused,
    AnswerFolderRefused,
    AnswerTooLong,
    answer_folder,
    prepare_folder,
    read_answer,
)
from celian.answer_form import AnswerForms, load_forms
from celian.catalog import ENTRY_SCHEMA_NAME, Catalog, CatalogUnavailable, load_catalog
from celian.check import check_spec
from celian.exitcodes import EXIT_ENVIRONMENT, EXIT_OK, EXIT_REFUSED
from celian.hosting import HostingAnswers, choose_all, has_choice
from celian.questions import (
    GITHUB_ACCOUNT,
    HOSTING_QUESTIONS,
    PLACEHOLDER,
    REPOSITORY_OWNER,
    Condition,
    Interview,
    Question,
    QuestionsUnavailable,
    load_interview,
)
from celian.strict_yaml import load_spec
from celian.validate import SchemaUnavailable, load_schema

ANSWERS_VERSION = 1
ANSWERS_KEYS = frozenset({"version", "answers", "updated_at", "delimiter"})
# The delimiter (S37-9), a token used once: a fixed prefix, then 16 bytes of
# `secrets.token_hex`, "each byte converted to two hex digits"
# (<https://docs.python.org/3/library/secrets.html>, Python 3.15.2, read on
# 2026-12-07). 128 bits that nobody can write in an answer before the CLI
# draws them; letters, digits and `_` only, none of which a shell reads.
DELIMITER_PREFIX = "CELIAN_ANSWER_"
DELIMITER_BYTES = 16
DELIMITER = re.compile(r"CELIAN_ANSWER_[0-9a-f]{32}")
# A GitHub login (S37-10; RS-15 of spec 002, page read again on 2026-12-07):
# "Usernames for user accounts on GitHub can only contain alphanumeric
# characters and dashes", "can't start or end with a dash", "can't contain two
# consecutive dashes", "must not exceed 39 characters"
# (<https://docs.github.com/en/enterprise-cloud@latest/admin/managing-iam/iam-configuration-reference/username-considerations-for-external-authentication>).
# Held to the whole value by fullmatch: `$` would let a final line break in.
ACCOUNT = re.compile(r"(?=[A-Za-z0-9-]{1,39}\Z)[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")
# The time of the last answer, as _now() writes it (S40-5):
# `datetime.now(UTC).isoformat(timespec="seconds")`, the form
# "YYYY-MM-DDTHH:MM:SS+HH:MM" of an aware time without microseconds, "+00:00"
# for UTC (<https://docs.python.org/3/library/datetime.html>, Python 3.15.2,
# read on 2026-12-07). A found file is written back with its updated_at as
# found, so nothing else comes in. `[0-9]`, not `\d`: ASCII digits only.
UPDATED_AT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\+00:00")
UPDATED_AT_FORM = "such as 2026-12-01T09:00:00+00:00, quoted"
NAME_MIN, NAME_MAX = 4, 20
TOP_ORDER = ("schema_version", "project", "targets", "profile", "gcp", "load", "components", "hosting")
PROJECT_ORDER = ("name", "description", "repository", "owners")
ANSWERS_HEADER = "# Réponses de l'entretien CELIAN, écrites par celian answers. Aucun secret.\n"
SPEC_HEADER = "# Spec du projet, écrite par celian answers depuis les réponses de l'entretien.\n"
NO_OPTION = "no option is covered and offered on gcp"
STALE = "no longer shown with the current answers"
NO_DEFAULT = "its default no longer holds: ask it again"
RESUMED = 'answer(s) already in the file, listed in "answered": show them before any question'
# The longest field a question fills is a list of 10 owners of 100 characters
# (schema/spec.schema.json): 4096 bytes leave room, and stop a file piped by
# mistake. The same bound holds for the file of `--set-file` (S39-2).
MAX_STDIN_BYTES = 4096
# What a refusal of a `--set-file` call says when the CLI did not read the
# file (S40-4): the answer was not judged, and the next `--pending` removes
# the file. The skill gives the same answer again at the new path.
UNREAD = "--set-file: the file of the answer is left unread"
# The mode of the answers file and of the spec: neither holds a secret.
FILE_MODE = 0o644
LINE_BREAKS = ("\n", "\r")


class AnswersRefused(Exception):
    """The answers file or an answer cannot be used: exit code 2."""


class DelimiterSpent(AnswersRefused):
    """An answer holds the delimiter: it is shown, so it serves no more (S39-3)."""


@dataclass(frozen=True)
class AnswersRequest:
    answers: Path
    questions: Path
    schema: Path
    catalog: Path
    assignments: tuple[str, ...] = ()
    # The questions of `--set-stdin`, and what standard input held when one is given.
    stdin_questions: tuple[str, ...] = ()
    stdin_data: bytes | None = None
    # The questions of `--set-file ID` (S39-2, S40-1).
    file_questions: tuple[str, ...] = ()
    # The delimiter that the last `--pending` drew, given with a free answer (S37-9).
    delimiter: str | None = None
    pending: bool = False
    out: Path | None = None
    github_account: str | None = None


@dataclass(frozen=True)
class AnswersFile:
    """What the answers file holds: the answers, the delimiter waiting, the time of the last answer."""

    answers: dict[str, Any]
    delimiter: str | None = None
    updated_at: str | None = None


@dataclass(frozen=True)
class Context:
    github_account: str | None
    folder: str
    has_choice: bool
    # The form of each answer, from the fields of the spec (S39-1).
    forms: AnswerForms


@dataclass(frozen=True)
class State:
    """The questions shown, in order, with the answers kept and the default of each."""

    shown: tuple[Question, ...]
    kept: Mapping[str, Any]
    defaults: Mapping[str, Any]
    stale: tuple[str, ...]

    def pending(self) -> tuple[Question, ...]:
        return tuple(one for one in self.shown if one.id not in self.kept)


@dataclass(frozen=True)
class BuiltSpec:
    data: dict[str, Any]
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


def run(request: AnswersRequest) -> int:
    free = request.stdin_questions or request.file_questions
    asked = request.assignments or free or request.pending
    if not asked and request.out is None:
        print("error: give --set, --set-file, --set-stdin, --pending or --out", file=sys.stderr)
        return EXIT_ENVIRONMENT
    try:
        interview = load_interview(request.questions)
        catalog = load_catalog(request.catalog, request.schema.parent / ENTRY_SCHEMA_NAME)
        context = _context(request, interview, catalog)
        refuse_links(request)
        stored = read_answers(request.answers, interview, context.forms)
        assignments = _assignments_or_spent(request, interview, stored)
        answers = stored.answers
        if assignments:
            answers, dropped = apply_assignments(interview, answers, assignments, context)
        else:
            dropped = tuple((name, STALE) for name in evaluate(interview, answers, context).stale)
        if request.pending:
            _prepare_folder(request.answers)
        delimiter = next_delimiter(request, stored.delimiter)
        if assignments or delimiter != stored.delimiter:
            updated_at = _now() if assignments else stored.updated_at
            write_answers(request.answers, interview, AnswersFile(answers, delimiter, updated_at))
        if request.pending and not assignments and stored.answers:
            print(f"resumed: {request.answers}: {len(stored.answers)} {RESUMED}", file=sys.stderr)
        for name, why in dropped:
            print(f"dropped: {name}: {why}", file=sys.stderr)
        state = evaluate(interview, answers, context)
        if request.pending:
            document = pending_document(
                state, delimiter, answered_view(interview, answers), request.answers
            )
            print(json.dumps(document, ensure_ascii=False, indent=2))
        if request.out is not None:
            return _write_spec(request, request.out, interview, catalog, state)
    except AnswersRefused as exc:
        print(f"error: {request.answers}: {exc}", file=sys.stderr)
        return EXIT_ENVIRONMENT
    except QuestionsUnavailable as exc:
        return _environment(exc.problems)
    except CatalogUnavailable as exc:
        return _environment(exc.problems)
    except (SchemaUnavailable, OSError) as exc:
        return _environment([str(exc)])
    return EXIT_OK


def _prepare_folder(answers: Path) -> None:
    """The folder of the answer files ready at mode 0700, before `--pending` writes or prints."""
    try:
        prepare_folder(answer_folder(answers), DELIMITER)
    except AnswerFolderRefused as exc:
        raise AnswersRefused(str(exc)) from exc


def _environment(problems: Sequence[str]) -> int:
    for problem in problems:
        print(f"environment: {problem}", file=sys.stderr)
    return EXIT_ENVIRONMENT


def _context(request: AnswersRequest, interview: Interview, catalog: Catalog) -> Context:
    account = request.github_account
    if account is not None and not ACCOUNT.fullmatch(account):
        raise AnswersRefused(f"{account!r} is not a GitHub account")
    folder = request.answers.resolve().parent.name
    forms = load_forms(load_schema(request.schema), interview)
    return Context(account, folder, has_choice(catalog, interview.bricks), forms)


# The answers file.


def refuse_links(request: AnswersRequest) -> None:
    """The answers file and the target of `--out` are regular files or absent, never a link (S37-4).

    A cloned folder could point them at a file of the account; a dead link
    would create its target. Both are refused before anything is read.
    """
    if request.answers.is_symlink():
        raise AnswersRefused("the answers file is a symbolic link: give a regular file")
    if request.out is not None and request.out.is_symlink():
        raise AnswersRefused(f"--out {request.out} is a symbolic link: give a regular file")


def read_answers(path: Path, interview: Interview, forms: AnswerForms) -> AnswersFile:
    """The answers file, each answer held to the form of its field (S39-1).

    The file can come from a cloned folder, written by anyone, and `--pending`
    shows its answers to the agent: a refusal names the rule that failed,
    never a value, a key or a line of the file.
    """
    if path.is_symlink():
        raise AnswersRefused("the answers file is a symbolic link: give a regular file")
    if not path.exists():
        return AnswersFile({})
    loaded = load_spec(path, path.name)
    if loaded.findings:
        rules = ", ".join(sorted({finding.rule for finding in loaded.findings}))
        raise AnswersRefused(f"the file is not one strict YAML mapping ({rules})")
    data = loaded.data
    if not isinstance(data, Mapping) or not {"version", "answers"} <= set(data) <= ANSWERS_KEYS:
        raise AnswersRefused(f"the file must hold {sorted(ANSWERS_KEYS)} and nothing else")
    if data["version"] != ANSWERS_VERSION:
        raise AnswersRefused("the version of the file is unknown: this CLI reads 1")
    found = data["answers"]
    if not isinstance(found, Mapping):
        raise AnswersRefused("answers must be a mapping of question ids")
    for name, value in found.items():
        question = interview.get(name) if isinstance(name, str) else None
        if question is None:
            raise AnswersRefused("the file holds an answer to no question of the interview")
        _check_answer(question, value, forms)
    delimiter = data.get("delimiter")
    if delimiter is not None and not (isinstance(delimiter, str) and DELIMITER.fullmatch(delimiter)):
        raise AnswersRefused("delimiter is not one that --pending draws")
    if "updated_at" in data and not _written_time(data["updated_at"]):
        raise AnswersRefused(f"updated_at is not a time that the CLI writes, {UPDATED_AT_FORM}")
    return AnswersFile(dict(found), delimiter, data.get("updated_at"))


def _written_time(value: Any) -> bool:
    """VALUE is a text of the one form that _now() writes, and a real time (S40-5)."""
    if not (isinstance(value, str) and UPDATED_AT.fullmatch(value)):
        return False
    try:
        datetime.fromisoformat(value)
    except ValueError:
        return False
    return True


def write_answers(path: Path, interview: Interview, stored: AnswersFile) -> None:
    answers = stored.answers
    ordered = {one.id: answers[one.id] for one in interview.questions if one.id in answers}
    data: dict[str, Any] = {"version": ANSWERS_VERSION}
    if stored.updated_at is not None:
        data["updated_at"] = stored.updated_at
    data["answers"] = ordered
    if stored.delimiter is not None:
        data["delimiter"] = stored.delimiter
    temporary = _temporary(path, ".tmp", ANSWERS_HEADER + _dump(data))
    try:
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _temporary(path: Path, suffix: str, text: str) -> Path:
    """TEXT in a new file of the folder of PATH, drawn by mkstemp (S37-4).

    os.replace then renames it over PATH: a link found there is replaced,
    never followed, as adr_project._write and the lock of update.py do
    (E22-12). A failure leaves no temporary file.
    """
    handle, name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=suffix, dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            os.fchmod(stream.fileno(), FILE_MODE)
            stream.write(text)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    return temporary


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _dump(data: Mapping[str, Any]) -> str:
    return yaml.safe_dump(dict(data), allow_unicode=True, sort_keys=False, width=1000)


def _question(interview: Interview, name: Any) -> Question:
    question = interview.get(name) if isinstance(name, str) else None
    if question is None:
        raise AnswersRefused(f"unknown question {name!r}")
    return question


def _check_answer(question: Question, value: Any, forms: AnswerForms) -> None:
    """VALUE fits QUESTION, typed (parse_value) as found in the file (S37-7, S39-1)."""
    problem = forms.problem(question, value)
    if problem is not None:
        raise AnswersRefused(f"{question.id}: the value is not a valid answer: {problem}")


def parse_value(question: Question, raw: str, forms: AnswerForms) -> Any:
    value = raw.strip()
    if any(mark in value for mark in LINE_BREAKS):
        raise AnswersRefused(f"{question.id}: an answer holds one line, without a line break")
    parsed: Any = value
    if question.kind == "list":
        parsed = [item.strip() for item in value.split(",") if item.strip()]
    _check_answer(question, parsed, forms)
    return parsed


# Shown questions, defaults, stale answers.


def evaluate(interview: Interview, answers: Mapping[str, Any], context: Context) -> State:
    values: dict[str, Any] = {}
    shown: list[Question] = []
    defaults: dict[str, Any] = {}
    kept: dict[str, Any] = {}
    for question in interview.questions:
        if not all(_holds(one, interview, values, context) for one in question.when):
            continue
        shown.append(question)
        defaults[question.id] = _default(question, values, context)
        if question.id in answers:
            kept[question.id] = answers[question.id]
        values[question.id] = kept.get(question.id, defaults[question.id])
    stale = tuple(one.id for one in interview.questions if one.id in answers and one.id not in kept)
    return State(tuple(shown), kept, defaults, stale)


def _holds(
    condition: Condition, interview: Interview, values: Mapping[str, Any], context: Context
) -> bool:
    if condition.kind == "has-choice":
        return context.has_choice
    question = interview.get(condition.question)
    value = values.get(condition.question)
    if question is None or value is None:
        return False
    spec_value = question.spec_value(value)
    if condition.kind == "contains":
        return isinstance(spec_value, list) and condition.value in spec_value
    return spec_value != condition.value


def _default(question: Question, values: Mapping[str, Any], context: Context) -> Any:
    default = question.default
    if default.from_folder:
        return name_from_folder(context.folder) or default.fallback
    if default.template is None:
        return list(default.literal) if isinstance(default.literal, tuple) else default.literal
    if isinstance(default.template, tuple):
        filled = [_fill(text, values, context) for text in default.template]
        return None if any(one is None for one in filled) else filled
    return _fill(default.template, values, context)


def _fill(template: str, values: Mapping[str, Any], context: Context) -> str | None:
    missing = False

    def replace(match: re.Match[str]) -> str:
        nonlocal missing
        found = _placeholder(match[1], values, context)
        missing = missing or not found
        return found or ""

    filled = PLACEHOLDER.sub(replace, template)
    return None if missing else filled


def _placeholder(name: str, values: Mapping[str, Any], context: Context) -> str | None:
    if name == GITHUB_ACCOUNT:
        return context.github_account
    if name == REPOSITORY_OWNER:
        repository = values.get("repository")
        if not isinstance(repository, str) or "/" not in repository:
            return None
        return repository.split("/", 1)[0] or None
    value = values.get(name)
    return value if isinstance(value, str) and value else None


def name_from_folder(folder: str) -> str | None:
    """The folder name set to the pattern of a project name, or None when too short."""
    plain = unicodedata.normalize("NFKD", folder).encode("ascii", "ignore").decode().lower()
    hyphenated = re.sub(r"[^a-z0-9]+", "-", plain)
    trimmed = re.sub(r"^[^a-z]+", "", hyphenated)[:NAME_MAX].rstrip("-")
    return trimmed if len(trimmed) >= NAME_MIN else None


# --set, --set-file and --set-stdin


def _assignments_or_spent(
    request: AnswersRequest, interview: Interview, stored: AnswersFile
) -> tuple[tuple[str, str], ...]:
    """The answers to write; a delimiter shown in an answer leaves the file first (S39-3)."""
    try:
        return requested_assignments(request, stored.delimiter, interview)
    except DelimiterSpent:
        write_answers(request.answers, interview, AnswersFile(stored.answers, None, stored.updated_at))
        raise


def requested_assignments(
    request: AnswersRequest, waiting: str | None, interview: Interview
) -> tuple[tuple[str, str], ...]:
    """The answers to write, (question id, raw value): each `--set` in order, then the free one.

    `waiting` is the delimiter the last `--pending` drew, kept in the answers file.
    A free answer comes by `--set-file` (S39-2) or `--set-stdin` (S37-1), one per call.
    A refusal of a `--set-file` call before its file is read says UNREAD (S40-4).
    """
    try:
        pairs, name, delimiter = _checked_request(request, waiting, interview)
    except AnswersRefused as exc:
        if request.file_questions:
            raise AnswersRefused(f"{UNREAD}: {exc}") from exc
        raise
    if name is None or delimiter is None:
        return pairs
    if request.stdin_questions:
        raw = stdin_bytes(request.stdin_data)
    else:
        raw = _file_bytes(request.answers, delimiter)
    return (*pairs, (name, decode_answer(raw, delimiter)))


def _checked_request(
    request: AnswersRequest, waiting: str | None, interview: Interview
) -> tuple[tuple[tuple[str, str], ...], str | None, str | None]:
    """The `--set` pairs, the question of the free answer and its delimiter, before any read."""
    pairs = tuple(_choice_assignment(text, interview) for text in request.assignments)
    name = _free_question(request)
    if name is None:
        if request.delimiter is not None:
            raise AnswersRefused("--delimiter goes with --set-file or --set-stdin, and only with them")
        return pairs, None, None
    if any(name == other for other, _ in pairs):
        raise AnswersRefused(f"{name} is answered by --set and by a free answer: give one")
    return pairs, name, check_delimiter(request.delimiter, waiting)


def _free_question(request: AnswersRequest) -> str | None:
    """The question of the free answer of the call, by `--set-file` or `--set-stdin`."""
    if len(request.stdin_questions) + len(request.file_questions) > 1:
        raise AnswersRefused(
            "--set-file or --set-stdin is given more than once: one free answer per call"
        )
    if request.stdin_questions:
        return request.stdin_questions[0]
    if request.file_questions:
        return _file_question(request.file_questions[0])
    return None


def _file_question(name: str) -> str:
    """The id of `--set-file`, alone: the CLI finds the file itself (S40-1)."""
    if not name or "=" in name or "/" in name:
        raise AnswersRefused(
            "--set-file takes the id of the question alone: the CLI reads the file "
            "that the last --pending named"
        )
    return name


def _file_bytes(answers: Path, delimiter: str) -> bytes:
    """The bytes of the file of the answer, built from the answers file and the delimiter (S40-1)."""
    try:
        return read_answer(answer_folder(answers), delimiter, MAX_STDIN_BYTES)
    except AnswerTooLong as exc:
        raise AnswersRefused(str(exc)) from exc
    except AnswerFileRefused as exc:
        raise AnswersRefused(f"{UNREAD}: {exc}") from exc


def check_delimiter(given: str | None, waiting: str | None) -> str:
    """The delimiter of a free answer, once it is the one the last `--pending` drew (S37-9)."""
    if given is None:
        raise AnswersRefused(
            "--set-file and --set-stdin need --delimiter: the delimiter that the last "
            "--pending printed"
        )
    if waiting is None:
        raise AnswersRefused(
            "no delimiter is waiting: run --pending, then give --delimiter the one it prints"
        )
    # The pattern first: compare_digest takes ASCII text only.
    if DELIMITER.fullmatch(given) is None or not secrets.compare_digest(given, waiting):
        raise AnswersRefused(
            "--delimiter is not the one the last --pending printed: run --pending again"
        )
    return given


def next_delimiter(request: AnswersRequest, waiting: str | None) -> str | None:
    """A new delimiter for each `--pending`; a free answer uses the waiting one up."""
    if request.pending:
        return DELIMITER_PREFIX + secrets.token_hex(DELIMITER_BYTES)
    if request.stdin_questions or request.file_questions:
        return None
    return waiting


def _choice_assignment(text: str, interview: Interview) -> tuple[str, str]:
    """`--set ID=VALUE` for a question of kind choice (S40-6).

    The value of a choice is closed: the `id` of one of its entries. A text or
    a list goes by `--set-file`, or by `--set-stdin` at a terminal, never on a
    command line where a shell would read it first (S37-1). An id that no
    question has is left to the refusal that names it.
    """
    name, raw = split_assignment(text)
    question = interview.get(name)
    if question is not None and question.kind != "choice":
        raise AnswersRefused(
            f"--set takes a choice only: {name} is a question of kind {question.kind}, "
            "give it by --set-file, or by --set-stdin at a terminal"
        )
    return name, raw


def split_assignment(text: str) -> tuple[str, str]:
    name, separator, raw = text.partition("=")
    if not separator:
        raise AnswersRefused(f"--set {text!r}: write ID=VALUE")
    return name, raw


def stdin_bytes(data: bytes | None) -> bytes:
    """Standard input, refused when it holds no byte at all (S37-11)."""
    raw = data or b""
    # A here-document ends each of its lines: one empty line is the empty
    # answer given on purpose, while no byte at all means that no here-document
    # came, or that one closed early. The file of `--set-file` has no such
    # rule: an empty file is the empty answer.
    if not raw:
        raise AnswersRefused(
            "standard input is empty: give the answer in a here-document, "
            "one empty line for an empty answer"
        )
    return raw


def decode_answer(raw: bytes, delimiter: str) -> str:
    """The text of a free answer, from standard input or from its file."""
    if len(raw) > MAX_STDIN_BYTES:
        raise AnswersRefused(f"the answer holds more than {MAX_STDIN_BYTES} bytes")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AnswersRefused("the answer is not UTF-8 text") from exc
    if delimiter in text:
        raise DelimiterSpent(
            "the answer holds the delimiter, so the delimiter is spent: run --pending again"
        )
    return text


def apply_assignments(
    interview: Interview,
    answers: Mapping[str, Any],
    assignments: Sequence[tuple[str, str]],
    context: Context,
) -> tuple[dict[str, Any], tuple[tuple[str, str], ...]]:
    """Apply each (id, raw value) in turn; return the answers and the (id, why) of those dropped."""
    current = dict(answers)
    dropped: list[tuple[str, str]] = []
    for name, raw in assignments:
        question = _question(interview, name)
        before = evaluate(interview, current, context)
        if name not in before.defaults:
            raise AnswersRefused(f"question {name!r} is not shown with the current answers")
        changed = {**current, name: parse_value(question, raw, context.forms)}
        updated, reset = _follow(interview, current, changed, name, before, context)
        after = evaluate(interview, updated, context)
        dropped.extend((one, NO_DEFAULT) for one in reset)
        dropped.extend((one, STALE) for one in after.stale)
        current = {key: value for key, value in updated.items() if key in after.kept}
    return current, tuple(dropped)


def _follow(
    interview: Interview,
    previous: Mapping[str, Any],
    updated: dict[str, Any],
    changed: str,
    before: State,
    context: Context,
) -> tuple[dict[str, Any], tuple[str, ...]]:
    """Move each answer that still held its old default to its new default.

    A question no longer shown is left to the stale answers. A question still
    shown whose default is gone, or no longer fits its field (S39-1: a longer
    name makes a GCP project id over 30 characters), loses its answer, so that
    it is asked again and the file never holds what the next call refuses.
    """
    reset: list[str] = []
    for question in interview.questions:
        old = before.defaults.get(question.id)
        if question.id == changed or old is None or previous.get(question.id) != old:
            continue
        now = evaluate(interview, updated, context).defaults
        if question.id not in now:
            continue
        updated = {key: value for key, value in updated.items() if key != question.id}
        if now[question.id] is None or context.forms.problem(question, now[question.id]):
            reset.append(question.id)
        else:
            updated[question.id] = now[question.id]
    return updated, tuple(reset)


# --pending


def pending_view(state: State) -> list[dict[str, Any]]:
    view: list[dict[str, Any]] = []
    for question in state.pending():
        item: dict[str, Any] = {
            "id": question.id,
            "text": question.text,
            "effect": question.effect,
            "kind": question.kind,
            "default": state.defaults[question.id],
            "spec_field": question.spec_field,
        }
        if question.rule is not None:
            item["rule"] = question.rule
        if question.choices:
            item["choices"] = [{"id": one.id, "label": one.label} for one in question.choices]
        view.append(item)
    return view


def answered_view(interview: Interview, answers: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every answer of the file, in the order of the questions, with the text of its question (S37-7).

    An answer that the current answers do not show is listed too: a later
    answer can show its question again, and the answer with it.
    """
    return [
        {"id": one.id, "text": one.text, "value": answers[one.id]}
        for one in interview.questions
        if one.id in answers
    ]


def pending_document(
    state: State, delimiter: str | None, answered: list[dict[str, Any]], answers: Path
) -> dict[str, Any]:
    """What `--pending` prints: the delimiter and the file of the next free answer, the answers, the questions left."""
    answer_file = None if delimiter is None else str(answer_folder(answers) / delimiter)
    return {
        "delimiter": delimiter,
        "answer_file": answer_file,
        "answered": answered,
        "questions": pending_view(state),
    }


# --out


def build_spec(interview: Interview, state: State, catalog: Catalog, shown: str) -> BuiltSpec:
    data: dict[str, Any] = {"schema_version": interview.constants["schema_version"]}
    for question in state.shown:
        if question.id in HOSTING_QUESTIONS:
            continue
        value = question.spec_value(state.kept[question.id])
        if value in ("", []):
            continue
        _place(data, question.spec_field.split("."), value)
    data["components"] = dict(interview.constants["components"])
    errors: list[str] = []
    warnings: list[str] = []
    if "gcp" in data.get("targets", []):
        choices = choose_all(catalog, interview, _hosting_answers(interview, state))
        data["hosting"] = {}
        for brick, choice in choices.items():
            if choice is None:
                errors.append(f"error: {shown}: /hosting/{brick}: [hosting] {NO_OPTION}")
                continue
            data["hosting"][brick] = {"mode": choice.mode, "reason": choice.reason}
            if choice.rule == "R0c":
                warnings.append(f"warning: hosting {brick}: {choice.reason}")
    return BuiltSpec(_ordered(data), tuple(errors), tuple(warnings))


def _place(data: dict[str, Any], parts: list[str], value: Any) -> None:
    head, *rest = parts
    if not rest:
        data[head] = value
        return
    child = data.setdefault(head, {})
    _place(child, rest, value)


def _ordered(data: Mapping[str, Any]) -> dict[str, Any]:
    top = {key: data[key] for key in TOP_ORDER if key in data}
    if "project" in top:
        project = top["project"]
        top["project"] = {key: project[key] for key in PROJECT_ORDER if key in project}
    return top


def _hosting_answers(interview: Interview, state: State) -> HostingAnswers:
    chosen: dict[str, str] = {}
    for name, (attribute, _) in HOSTING_QUESTIONS.items():
        question = interview.get(name)
        literal = question.default.literal if question is not None else None
        chosen[attribute] = state.kept.get(name, literal)
    return HostingAnswers(**chosen)


def _write_spec(
    request: AnswersRequest, out: Path, interview: Interview, catalog: Catalog, state: State
) -> int:
    missing = state.pending()
    for question in missing:
        print(f"missing: {question.id}", file=sys.stderr)
    if missing:
        return EXIT_REFUSED
    built = build_spec(interview, state, catalog, str(out))
    for line in (*built.errors, *built.warnings):
        print(line, file=sys.stderr)
    if built.errors:
        return EXIT_REFUSED
    if not out.parent.is_dir():
        return _environment([f"the folder of the spec does not exist: {out.parent}"])
    temporary = _temporary(out, ".celian-tmp", SPEC_HEADER + _dump(built.data))
    try:
        checked = check_spec(temporary, str(out), request.schema, request.catalog)
        for line in checked.lines:
            print(line, file=sys.stderr)
        if checked.code != EXIT_OK or checked.resolution is None:
            return checked.code
        temporary.replace(out)
    finally:
        temporary.unlink(missing_ok=True)
    bricks = checked.resolution.brick_count
    print(f"ok: {out}: written from {request.answers}, valid, {bricks} bricks resolved")
    return EXIT_OK
