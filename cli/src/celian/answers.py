"""`celian answers`: from the answers of the interview to a valid spec (spec 004, T008; FR-003 to FR-007, FR-017).

Contract: specs/004-claude-code-plugin/contracts/cli-plugin.md. The command
reads the answers file of the session (`version`, `answers`, `updated_at`,
data-model.md) and the questions of questions.py, then, in this order:

- `--set ID=VALUE` writes one answer. The answers it makes stale are removed
  (FR-007), and an answer equal to the default it had before follows its
  source: renaming the project renames the repository that was proposed,
  never one that was typed;
- `--pending` prints, as JSON, the questions shown and not answered yet, in
  order, each with its default. The skill asks the first, sets it, and asks
  again, because a default can depend on the answer before it (FR-017);
- `--out` writes the spec, then checks it as `celian validate` does. The file
  only replaces the previous one once the check passes.

Codes: 0 done; 1 the answers give a refused spec, a missing answer included;
2 a file that cannot be read, an unknown question or a broken environment.

The GitHub account comes in by `--github-account`. The skill reads it with
`gh`; the CLI starts no process (verdict of [SECU] of 2026-12-05, E31-1).
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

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
from celian.validate import SchemaUnavailable

ANSWERS_VERSION = 1
ANSWERS_KEYS = frozenset({"version", "answers", "updated_at"})
ACCOUNT = re.compile(r"^(?=.{1,39}$)[A-Za-z0-9]+(-[A-Za-z0-9]+)*$")
NAME_MIN, NAME_MAX = 4, 20
TOP_ORDER = ("schema_version", "project", "targets", "profile", "gcp", "components", "hosting")
PROJECT_ORDER = ("name", "description", "repository", "owners")
ANSWERS_HEADER = "# Réponses de l'entretien CELIAN, écrites par celian answers. Aucun secret.\n"
SPEC_HEADER = "# Spec du projet, écrite par celian answers depuis les réponses de l'entretien.\n"
NO_OPTION = "no option is covered and offered on gcp"
STALE = "no longer shown with the current answers"
NO_DEFAULT = "its default no longer holds: ask it again"


class AnswersRefused(Exception):
    """The answers file or an answer cannot be used: exit code 2."""


@dataclass(frozen=True)
class AnswersRequest:
    answers: Path
    questions: Path
    schema: Path
    catalog: Path
    assignments: tuple[str, ...] = ()
    pending: bool = False
    out: Path | None = None
    github_account: str | None = None


@dataclass(frozen=True)
class Context:
    github_account: str | None
    folder: str
    has_choice: bool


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
    if not request.assignments and not request.pending and request.out is None:
        print("error: give --set, --pending or --out", file=sys.stderr)
        return EXIT_ENVIRONMENT
    try:
        interview = load_interview(request.questions)
        catalog = load_catalog(request.catalog, request.schema.parent / ENTRY_SCHEMA_NAME)
        context = _context(request, interview, catalog)
        answers = read_answers(request.answers, interview)
        if request.assignments:
            answers, dropped = apply_assignments(interview, answers, request.assignments, context)
            write_answers(request.answers, interview, answers)
        else:
            dropped = tuple((name, STALE) for name in evaluate(interview, answers, context).stale)
        for name, why in dropped:
            print(f"dropped: {name}: {why}", file=sys.stderr)
        state = evaluate(interview, answers, context)
        if request.pending:
            print(json.dumps(pending_view(state), ensure_ascii=False, indent=2))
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


def _environment(problems: Sequence[str]) -> int:
    for problem in problems:
        print(f"environment: {problem}", file=sys.stderr)
    return EXIT_ENVIRONMENT


def _context(request: AnswersRequest, interview: Interview, catalog: Catalog) -> Context:
    account = request.github_account
    if account is not None and not ACCOUNT.match(account):
        raise AnswersRefused(f"{account!r} is not a GitHub account")
    folder = request.answers.resolve().parent.name
    return Context(account, folder, has_choice(catalog, interview.bricks))


# The answers file.


def read_answers(path: Path, interview: Interview) -> dict[str, Any]:
    if not path.exists():
        return {}
    loaded = load_spec(path, path.name)
    if loaded.findings:
        raise AnswersRefused("; ".join(finding.render() for finding in loaded.findings))
    data = loaded.data
    if not isinstance(data, Mapping) or not {"version", "answers"} <= set(data) <= ANSWERS_KEYS:
        raise AnswersRefused(f"the file must hold {sorted(ANSWERS_KEYS)} and nothing else")
    if data["version"] != ANSWERS_VERSION:
        raise AnswersRefused(f"version {data['version']!r} is unknown: this CLI reads 1")
    found = data["answers"]
    if not isinstance(found, Mapping):
        raise AnswersRefused("answers must be a mapping of question ids")
    for name, value in found.items():
        _check_answer(_question(interview, name), value)
    return dict(found)


def write_answers(path: Path, interview: Interview, answers: Mapping[str, Any]) -> None:
    ordered = {one.id: answers[one.id] for one in interview.questions if one.id in answers}
    data = {
        "version": ANSWERS_VERSION,
        "updated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "answers": ordered,
    }
    path.write_text(ANSWERS_HEADER + _dump(data), encoding="utf-8")


def _dump(data: Mapping[str, Any]) -> str:
    return yaml.safe_dump(dict(data), allow_unicode=True, sort_keys=False, width=1000)


def _question(interview: Interview, name: Any) -> Question:
    question = interview.get(name) if isinstance(name, str) else None
    if question is None:
        raise AnswersRefused(f"unknown question {name!r}")
    return question


def _check_answer(question: Question, value: Any) -> None:
    if question.kind == "list":
        valid = isinstance(value, list) and all(isinstance(item, str) for item in value)
    elif question.kind == "choice":
        valid = question.choice(value) is not None
    else:
        valid = isinstance(value, str)
    if not valid:
        raise AnswersRefused(f"{question.id}: {value!r} is not a valid answer")


def parse_value(question: Question, raw: str) -> Any:
    if question.kind == "list":
        return [item.strip() for item in raw.split(",") if item.strip()]
    value = raw.strip()
    _check_answer(question, value)
    return value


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


# --set


def apply_assignments(
    interview: Interview, answers: Mapping[str, Any], assignments: Sequence[str], context: Context
) -> tuple[dict[str, Any], tuple[tuple[str, str], ...]]:
    """Apply each `--set` in turn; return the answers and the (id, why) of those dropped."""
    current = dict(answers)
    dropped: list[tuple[str, str]] = []
    for assignment in assignments:
        name, separator, raw = assignment.partition("=")
        if not separator:
            raise AnswersRefused(f"--set {assignment!r}: write ID=VALUE")
        question = _question(interview, name)
        before = evaluate(interview, current, context)
        if name not in before.defaults:
            raise AnswersRefused(f"question {name!r} is not shown with the current answers")
        changed = {**current, name: parse_value(question, raw)}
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
    shown whose default is gone loses its answer, so that it is asked again.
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
        if now[question.id] is None:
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
        if question.choices:
            item["choices"] = [{"id": one.id, "label": one.label} for one in question.choices]
        view.append(item)
    return view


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
    temporary = out.with_name(f".{out.name}.celian-tmp")
    try:
        temporary.write_text(SPEC_HEADER + _dump(built.data), encoding="utf-8")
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
