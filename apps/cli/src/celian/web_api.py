"""The API of `celian web`: the path of the plugin, as calls to the functions of the CLI (lot 8 of phase 5).

Same files as the plugin, in the folder where `celian web` starts:
`celian-answers.yaml` holds the answers, `celian-spec.yaml` the spec. An answer
comes as JSON and goes to `apply_assignments`, held to the form of its field
by answer_form.py, as `--set` and `--set-file` do; nothing typed in the page
reaches a shell or a command line. The routes, in the order of the page:

- `GET /api/interview`: every question shown, answered or not, each with its
  default, the explanation of its options from the catalog, the option
  recommended by apps/web/recommendations.yaml and, for a free question, its
  `proposals` (web_proposals.py, apps/web/proposals.yaml);
- `POST /api/answer` `{id, value}`: one answer; a refusal comes with the
  message of the CLI, which ends with the rule of the field (E43-4);
- `POST /api/validate`: `celian answers --out celian-spec.yaml`, which writes
  the spec and checks it as `celian validate` does;
- `POST /api/generate` `{destination}`: `celian generate`, into an absolute
  folder that is absent or empty;
- `POST /api/adr`: `celian adr-write`, each section of the agent filled by
  the rules of adr_draft.py;
- `POST /api/check`, then `GET /api/check`: `celian check` in a thread, its
  report as is, `install` included; the page starts nothing;
- `POST /api/commit`: `celian commit`. No GitHub repository is created: the
  page shows the commands that send the project, for the tech lead to run.

One lock serialises the calls, so two tabs never write the answers file at
once; the check runs outside it. The commands that print (`answers --out`,
`generate`) run with their output captured under that lock: the lines come
back in the reply.
"""

from __future__ import annotations

import contextlib
import io
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from celian import project_check
from celian.adr_draft import draft
from celian.adr_project import AdrRequest, write_adrs
from celian.answer_form import load_forms
from celian.answers import (
    AnswersFile,
    AnswersRefused,
    AnswersRequest,
    Context,
    State,
    _now,
    apply_assignments,
    evaluate,
    pending_view,
    read_answers,
    write_answers,
)
from celian.answers import run as run_answers
from celian.catalog import (
    DEFAULT_CATALOG,
    ENTRY_SCHEMA_NAME,
    Catalog,
    CatalogUnavailable,
    load_catalog,
)
from celian.commit import commit_project
from celian.exitcodes import EXIT_ENVIRONMENT, EXIT_OK
from celian.generate import SPEC_COPY, GenerateRequest, generate
from celian.hosting import has_choice
from celian.questions import DEFAULT_QUESTIONS, Interview, QuestionsUnavailable, load_interview
from celian.recommend import (
    DEFAULT_RULES,
    Rule,
    RulesUnavailable,
    load_rules,
    option_notes,
    recommend,
)
from celian.strict_yaml import load_spec
from celian.validate import DEFAULT_SCHEMA, REPO_ROOT, SchemaUnavailable, load_schema
from celian.web_proposals import (
    DEFAULT_PROPOSALS,
    Proposals,
    ProposalsUnavailable,
    load_proposals,
    propose,
)

ANSWERS_FILE = "celian-answers.yaml"
SPEC_FILE = "celian-spec.yaml"
ADR_GLOB = ("docs", "adr", "ADR-*.md")
OK, ACCEPTED, REFUSED, CONFLICT, BROKEN = 200, 202, 422, 409, 500


@dataclass(frozen=True)
class Settings:
    """Where the session lives and what it reads; the defaults are those of the CLI."""

    workdir: Path
    schema: Path = DEFAULT_SCHEMA
    catalog: Path = DEFAULT_CATALOG
    questions: Path = DEFAULT_QUESTIONS
    rules: Path = DEFAULT_RULES
    proposals: Path = DEFAULT_PROPOSALS
    blueprint: Path = REPO_ROOT
    # The login that `gh api user` gives the plugin; the CLI starts no process, so the
    # page has one only when its caller passes it. Without it, `repository` has no default.
    github_account: str | None = None


@dataclass(frozen=True)
class Reply:
    status: int
    body: Mapping[str, Any]


@dataclass(frozen=True)
class Loaded:
    interview: Interview
    catalog: Catalog
    context: Context
    rules: tuple[Rule, ...]
    proposals: Proposals


@dataclass
class Api:
    settings: Settings
    project: Path | None = None
    check: dict[str, Any] = field(default_factory=lambda: {"status": "idle"})
    lock: threading.Lock = field(default_factory=threading.Lock)

    @property
    def answers_path(self) -> Path:
        return self.settings.workdir / ANSWERS_FILE

    @property
    def spec_path(self) -> Path:
        return self.settings.workdir / SPEC_FILE

    def handle(self, method: str, route: str, body: Mapping[str, Any] | None) -> Reply:
        routes: dict[tuple[str, str], Callable[[Mapping[str, Any]], Reply]] = {
            ("GET", "/api/interview"): lambda _: self.interview(),
            ("POST", "/api/answer"): self.answer,
            ("POST", "/api/validate"): lambda _: self.validate(),
            ("POST", "/api/generate"): self.generate,
            ("POST", "/api/adr"): lambda _: self.adr(),
            ("POST", "/api/check"): lambda _: self.start_check(),
            ("GET", "/api/check"): lambda _: Reply(OK, dict(self.check)),
            ("POST", "/api/commit"): lambda _: self.commit(),
        }
        action = routes.get((method, route))
        if action is None:
            return Reply(404, {"error": "route inconnue"})
        with self.lock:
            try:
                return action(body or {})
            except AnswersRefused as exc:
                return Reply(REFUSED, {"error": str(exc)})
            except (QuestionsUnavailable, CatalogUnavailable) as exc:
                return Reply(BROKEN, {"error": "\n".join(exc.problems)})
            except (RulesUnavailable, ProposalsUnavailable, SchemaUnavailable, OSError) as exc:
                return Reply(BROKEN, {"error": str(exc)})

    # The interview.

    def _load(self) -> Loaded:
        settings = self.settings
        interview = load_interview(settings.questions)
        catalog = load_catalog(settings.catalog, settings.schema.parent / ENTRY_SCHEMA_NAME)
        forms = load_forms(load_schema(settings.schema), interview)
        folder = self.answers_path.resolve().parent.name
        context = Context(settings.github_account, folder, has_choice(catalog, interview.bricks), forms)
        rules = load_rules(settings.rules, interview)
        proposals = load_proposals(settings.proposals, interview)
        return Loaded(interview, catalog, context, rules, proposals)

    def interview(self, dropped: tuple[str, ...] = ()) -> Reply:
        loaded = self._load()
        stored = read_answers(self.answers_path, loaded.interview, loaded.context.forms)
        state = evaluate(loaded.interview, stored.answers, loaded.context)
        values = {one.id: state.kept.get(one.id, state.defaults[one.id]) for one in state.shown}
        questions = [
            _with_proposals(_with_choices(item, loaded, values), loaded, values, state.defaults)
            for item in _every_question(state)
        ]
        for item in questions:
            item["answered"] = item["id"] in state.kept
            if item["answered"]:
                item["value"] = state.kept[item["id"]]
        return Reply(
            OK,
            {
                "questions": questions,
                "progress": {"answered": len(state.kept), "total": len(state.shown)},
                "dropped": list(dropped),
                "project": str(self.project) if self.project is not None else None,
            },
        )

    def answer(self, body: Mapping[str, Any]) -> Reply:
        name, value = body.get("id"), body.get("value")
        if not isinstance(name, str) or not isinstance(value, str):
            return Reply(REFUSED, {"error": "id et value sont deux textes", "field": name})
        loaded = self._load()
        stored = read_answers(self.answers_path, loaded.interview, loaded.context.forms)
        try:
            answers, dropped = apply_assignments(
                loaded.interview, stored.answers, ((name, value),), loaded.context
            )
        except AnswersRefused as exc:
            return Reply(REFUSED, {"error": str(exc), "field": name})
        written = AnswersFile(answers, stored.delimiter, _now())
        write_answers(self.answers_path, loaded.interview, written)
        return self.interview(tuple(dict.fromkeys(one for one, _ in dropped)))

    # The spec, the project, its ADR.

    def validate(self) -> Reply:
        settings = self.settings
        request = AnswersRequest(
            answers=self.answers_path,
            questions=settings.questions,
            schema=settings.schema,
            catalog=settings.catalog,
            out=self.spec_path,
        )
        code, lines = _captured(lambda: run_answers(request))
        body: dict[str, Any] = {"code": code, "lines": lines}
        if code == EXIT_OK:
            body["spec"] = self.spec_path.read_text(encoding="utf-8")
        return Reply(OK if code == EXIT_OK else REFUSED, body)

    def generate(self, body: Mapping[str, Any]) -> Reply:
        given = body.get("destination")
        if not isinstance(given, str) or not given or not Path(given).is_absolute():
            message = "le dossier du projet est un chemin absolu, absent ou vide"
            return Reply(REFUSED, {"code": EXIT_ENVIRONMENT, "lines": [message]})
        if not self.spec_path.is_file():
            return Reply(CONFLICT, {"error": "écrivez et validez d'abord la spec"})
        # Its result would be shown for the new project (S46-3).
        if self.check.get("status") == "running":
            return Reply(CONFLICT, {"error": "attendez la fin des vérifications en cours"})
        settings = self.settings
        destination = Path(given)
        request = GenerateRequest(
            spec=self.spec_path,
            destination=destination,
            blueprint_ref=None,
            source=settings.blueprint,
            celian_root=settings.blueprint,
            schema=settings.schema,
            catalog=settings.catalog,
        )
        code, lines = _captured(lambda: generate(request))
        if code != EXIT_OK:
            return Reply(REFUSED, {"code": code, "lines": lines})
        self.project = destination.resolve()
        self.check = {"status": "idle"}
        return Reply(OK, {"code": code, "lines": lines, "project": str(self.project)})

    def adr(self) -> Reply:
        if self.project is None:
            return Reply(CONFLICT, {"error": "générez d'abord le projet"})
        settings = self.settings
        request = AdrRequest(self.project, settings.schema, settings.catalog, settings.questions)
        outcome = write_adrs(request, draft=draft)
        body: dict[str, Any] = {"code": outcome.code, "lines": [*outcome.err, *outcome.out]}
        if outcome.code != EXIT_OK:
            return Reply(REFUSED, body)
        folder = self.project.joinpath(*ADR_GLOB[:-1])
        body["files"] = [
            {"name": path.name, "text": path.read_text(encoding="utf-8")}
            for path in sorted(folder.glob(ADR_GLOB[-1]))
        ]
        return Reply(OK, body)

    # The check, in the background, and the first commit.

    def start_check(self) -> Reply:
        if self.project is None:
            return Reply(CONFLICT, {"error": "générez d'abord le projet"})
        if self.check.get("status") == "running":
            return Reply(CONFLICT, {"error": "les vérifications tournent déjà"})
        self.check = {"status": "running"}
        threading.Thread(target=self._run_check, args=(self.project,), daemon=True).start()
        return Reply(ACCEPTED, dict(self.check))

    def _run_check(self, project: Path) -> None:
        try:
            outcome = project_check.check_project(project)
            result = {"status": "done", "code": outcome.code, "report": outcome.report}
        # The last place that sees a failure of the thread: without it, the page waits forever.
        except Exception as exc:  # noqa: BLE001
            result = {"status": "done", "code": EXIT_ENVIRONMENT, "report": None, "error": str(exc)}
        with self.lock:
            self.check = result

    def commit(self) -> Reply:
        if self.project is None:
            return Reply(CONFLICT, {"error": "générez d'abord le projet"})
        outcome = commit_project(self.project)
        body: dict[str, Any] = {"code": outcome.code, "lines": [*outcome.err, *outcome.out]}
        if outcome.code != EXIT_OK:
            return Reply(REFUSED, body)
        body.update(project=str(self.project), repository=_repository(self.project))
        return Reply(OK, body)


def _every_question(state: State) -> list[dict[str, Any]]:
    """The view of `--pending` for each question shown, answered or not."""
    return pending_view(State(state.shown, {}, state.defaults, ()))


def _with_choices(
    item: dict[str, Any], loaded: Loaded, values: Mapping[str, Any]
) -> dict[str, Any]:
    question = loaded.interview.get(item["id"])
    if question is None or question.kind != "choice":
        return item
    notes = option_notes(question, loaded.catalog)
    for choice in item["choices"]:
        choice["why"] = list(notes.get(choice["id"], ()))
    rule = recommend(loaded.rules, loaded.interview, question.id, values, loaded.context)
    if rule is not None:
        item["recommended"] = {"choice": rule.choice, "reason": rule.reason, "rule": rule.id}
    return item


def _with_proposals(
    item: dict[str, Any], loaded: Loaded, values: Mapping[str, Any], defaults: Mapping[str, Any]
) -> dict[str, Any]:
    """The proposals of a free question, when it has any: the page shows them above its field."""
    question = loaded.interview.get(item["id"])
    if question is None:
        return item
    default = defaults[question.id]
    found = propose(loaded.proposals, loaded.interview, question, values, default, loaded.context)
    if found:
        item["proposals"] = found
    return item

def _captured(action: Callable[[], int]) -> tuple[int, list[str]]:
    """The exit code of a command of the CLI, and the lines it printed, errors first.

    shortcut: redirect_stdout swaps sys.stdout for the whole process, so a line that
    another thread prints meanwhile lands in this reply (S46-4); nothing leaves the
    the machine. Pass a stream to the commands if that ever matters.
    """
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = action()
    printed = (*err.getvalue().splitlines(), *out.getvalue().splitlines())
    return code, [line for line in printed if line]


def _repository(project: Path) -> str | None:
    """`project.repository` of the copy of the spec in the project, when it has one."""
    loaded = load_spec(project / SPEC_COPY, SPEC_COPY)
    data = loaded.data if isinstance(loaded.data, Mapping) else {}
    found = data.get("project", {}).get("repository") if not loaded.findings else None
    return found if isinstance(found, str) else None
