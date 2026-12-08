"""The questions of the interview, read from apps/plugin/data/questions.yaml (spec 004, T008; RS-04; data-model.md, "Question").

The file is read with the strict loader of the spec, then checked here. A file
that breaks a rule is an environment problem (exit code 2): the CLI never
guesses around a broken question. A condition or a template reads only a
question placed before it, so the answers can be evaluated in one pass, in
order.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from celian.strict_yaml import load_spec
from celian.validate import REPO_ROOT

DEFAULT_QUESTIONS = REPO_ROOT / "apps" / "plugin" / "data" / "questions.yaml"
KINDS = frozenset({"text", "choice", "list"})
QUESTION_ID = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
PLACEHOLDER = re.compile(r"\{([a-z][a-z0-9-]*)\}")
CONTAINS = re.compile(r"^([a-z][a-z0-9-]*) contains (\S+)$")
IS_NOT = re.compile(r"^([a-z][a-z0-9-]*) is not (\S+)$")
HAS_CHOICE = "hosting has a choice"
# Names a template may use that are not questions (see the head of questions.yaml).
GITHUB_ACCOUNT = "github-account"
REPOSITORY_OWNER = "repository-owner"
SPECIAL_NAMES = frozenset({GITHUB_ACCOUNT, REPOSITORY_OWNER})
RULES = ("R0", "R0c", "R1", "R2", "R2b", "R3", "R4")
MAX_LINE = 200
# The hosting questions, the field of HostingAnswers each one fills, and its
# choices: the rules of hosting.py read these values (R3, section 2.3).
HOSTING_QUESTIONS: Mapping[str, tuple[str, tuple[str, ...]]] = {
    "hosting-compliance": ("compliance", ("no", "yes")),
    "hosting-operations": ("operations", ("none", "stateless", "all")),
    "hosting-priority": ("priority", ("less-operations", "less-lock-in")),
}
QUESTION_KEYS = frozenset(
    {"id", "kind", "text", "choices", "default", "when", "effect", "spec_field", "rule"}
)
# The kinds whose answer is free, held to the form of its field: each says the
# rule of that field in words, which the refusal of an answer repeats (E43-4).
FREE_KINDS = frozenset({"text", "list"})
REQUIRED_KEYS = frozenset({"id", "kind", "text", "default", "effect", "spec_field"})


class QuestionsUnavailable(Exception):
    """The questions file cannot be read or breaks a rule: one line per problem."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Choice:
    id: str
    label: str
    value: Any


@dataclass(frozen=True)
class Condition:
    """`<question> contains <value>`, `<question> is not <value>`, or `hosting has a choice`."""

    kind: str
    question: str = ""
    value: str = ""


@dataclass(frozen=True)
class Default:
    """A literal, a template filled from earlier answers, or the name of the folder."""

    literal: Any = None
    template: Any = None
    from_folder: bool = False
    fallback: str | None = None


@dataclass(frozen=True)
class Question:
    id: str
    kind: str
    text: str
    effect: str
    spec_field: str
    default: Default
    choices: tuple[Choice, ...] = ()
    when: tuple[Condition, ...] = ()
    rule: str | None = None

    def choice(self, choice_id: Any) -> Choice | None:
        return next((one for one in self.choices if one.id == choice_id), None)

    def spec_value(self, answer: Any) -> Any:
        """The value the spec takes: a choice gives its `value`, or its id without one."""
        if self.kind == "choice":
            chosen = self.choice(answer)
            if chosen is None:
                return None
            return list(chosen.value) if isinstance(chosen.value, tuple) else chosen.value
        if self.kind == "list":
            return list(answer)
        return answer


@dataclass(frozen=True)
class HostingData:
    stateful: Mapping[str, bool]
    reasons: Mapping[str, str]


@dataclass(frozen=True)
class Interview:
    questions: tuple[Question, ...]
    constants: Mapping[str, Any]
    hosting: HostingData

    def get(self, question_id: str) -> Question | None:
        return next((one for one in self.questions if one.id == question_id), None)

    @property
    def bricks(self) -> tuple[str, ...]:
        return tuple(self.constants["components"])


def load_interview(path: Path = DEFAULT_QUESTIONS) -> Interview:
    loaded = load_spec(path, path.name)
    if loaded.findings:
        raise QuestionsUnavailable([finding.render() for finding in loaded.findings])
    data = loaded.data
    _require(isinstance(data, Mapping), path, "the file is not a mapping")
    keys = {"version", "constants", "questions", "hosting"}
    _require(set(data) == keys, path, f"the keys must be {sorted(keys)}")
    _require(data["version"] == 1, path, "version must be 1")
    constants = _constants(data["constants"], path)
    questions = _questions(data["questions"], path)
    hosting = _hosting(data["hosting"], tuple(constants["components"]), path)
    _check_hosting_questions(questions, path)
    return Interview(questions, constants, hosting)


def _require(condition: bool, path: Path, message: str) -> None:
    if not condition:
        raise QuestionsUnavailable([f"questions {path.name}: {message}"])


def _is_line(value: Any) -> bool:
    return isinstance(value, str) and bool(value) and value == value.strip() and "\n" not in value


def _constants(data: Any, path: Path) -> Mapping[str, Any]:
    _require(isinstance(data, Mapping), path, "constants must be a mapping")
    components = data.get("components")
    _require(
        isinstance(components, Mapping)
        and bool(components)
        and all(isinstance(key, str) and isinstance(value, str) for key, value in components.items()),
        path,
        "constants.components must map each brick to its abstract value",
    )
    _require(set(data) == {"schema_version", "components"}, path, "constants: unknown key")
    return dict(data)


def _questions(data: Any, path: Path) -> tuple[Question, ...]:
    _require(isinstance(data, list) and bool(data), path, "questions must be a non-empty list")
    found: list[Question] = []
    for item in data:
        found.append(_question(item, tuple(one.id for one in found), path))
    return tuple(found)


def _question(data: Any, earlier: tuple[str, ...], path: Path) -> Question:
    _require(isinstance(data, Mapping), path, "a question must be a mapping")
    name = data.get("id")
    _require(isinstance(name, str) and bool(QUESTION_ID.match(name)), path, f"bad id {name!r}")
    _require(name not in earlier, path, f"{name}: the id is used twice")
    _require(REQUIRED_KEYS <= set(data) <= QUESTION_KEYS, path, f"{name}: bad keys")
    kind = data["kind"]
    _require(kind in KINDS, path, f"{name}: kind must be one of {sorted(KINDS)}")
    for field in ("text", "effect", "spec_field"):
        _require(_is_line(data[field]), path, f"{name}: {field} must be one line of text")
    when = data.get("when", [])
    _require(isinstance(when, list), path, f"{name}: when must be a list of conditions")
    choices = _choices(data.get("choices"), kind, name, path)
    rule = data.get("rule")
    if kind in FREE_KINDS:
        _require(_is_line(rule), path, f"{name}: rule must say the form of the field in one line")
    else:
        _require(rule is None, path, f"{name}: only a text or list question has a rule")
    return Question(
        id=name,
        kind=kind,
        text=data["text"],
        effect=data["effect"],
        spec_field=data["spec_field"],
        default=_default(data["default"], kind, choices, earlier, name, path),
        choices=choices,
        when=tuple(_condition(one, earlier, name, path) for one in when),
        rule=rule,
    )


def _choices(data: Any, kind: str, name: str, path: Path) -> tuple[Choice, ...]:
    if kind != "choice":
        _require(data is None, path, f"{name}: only a choice question has choices")
        return ()
    _require(isinstance(data, list) and bool(data), path, f"{name}: choices must be a list")
    found: list[Choice] = []
    for item in data:
        _require(isinstance(item, Mapping), path, f"{name}: a choice must be a mapping")
        _require(set(item) <= {"id", "label", "value"}, path, f"{name}: bad choice keys")
        choice_id, label = item.get("id"), item.get("label")
        _require(isinstance(choice_id, str) and bool(choice_id), path, f"{name}: bad choice id")
        _require(_is_line(label), path, f"{name}: a choice needs a label")
        _require(all(one.id != choice_id for one in found), path, f"{name}: choice used twice")
        value = item.get("value", choice_id)
        found.append(Choice(choice_id, label, tuple(value) if isinstance(value, list) else value))
    return tuple(found)


def _default(
    data: Any, kind: str, choices: tuple[Choice, ...], earlier: tuple[str, ...], name: str, path: Path
) -> Default:
    if isinstance(data, Mapping) and "template" in data:
        template = data["template"]
        _require(set(data) == {"template"}, path, f"{name}: bad default keys")
        texts = template if isinstance(template, list) else [template]
        _require(all(isinstance(one, str) for one in texts), path, f"{name}: bad template")
        _require(isinstance(template, list) == (kind == "list"), path, f"{name}: template kind")
        for text in texts:
            for used in PLACEHOLDER.findall(text):
                known = used in earlier or used in SPECIAL_NAMES
                _require(known, path, f"{name}: the template reads {used!r}, not asked before")
        return Default(template=tuple(template) if isinstance(template, list) else template)
    if isinstance(data, Mapping):
        _require(data.get("from") == "folder", path, f"{name}: unknown default {dict(data)!r}")
        _require(set(data) <= {"from", "fallback"}, path, f"{name}: bad default keys")
        fallback = data.get("fallback")
        _require(fallback is None or _is_line(fallback), path, f"{name}: bad fallback")
        return Default(from_folder=True, fallback=fallback)
    if kind == "choice":
        _require(any(one.id == data for one in choices), path, f"{name}: default is no choice")
    elif kind == "list":
        _require(isinstance(data, list), path, f"{name}: the default of a list is a list")
        return Default(literal=tuple(data))
    else:
        _require(isinstance(data, str), path, f"{name}: the default of a text is a text")
    return Default(literal=data)


def _condition(text: Any, earlier: tuple[str, ...], name: str, path: Path) -> Condition:
    _require(isinstance(text, str), path, f"{name}: a condition is a text")
    if text == HAS_CHOICE:
        return Condition("has-choice")
    for kind, pattern in (("contains", CONTAINS), ("is-not", IS_NOT)):
        match = pattern.match(text)
        if match:
            _require(match[1] in earlier, path, f"{name}: the condition reads {match[1]!r}")
            return Condition(kind, match[1], match[2])
    raise QuestionsUnavailable([f"questions {path.name}: {name}: unknown condition {text!r}"])


def _hosting(data: Any, bricks: tuple[str, ...], path: Path) -> HostingData:
    _require(isinstance(data, Mapping), path, "hosting must be a mapping")
    _require(set(data) == {"stateful", "reasons"}, path, "hosting: the keys are stateful, reasons")
    stateful, reasons = data["stateful"], data["reasons"]
    _require(isinstance(stateful, Mapping), path, "hosting.stateful must be a mapping")
    _require(sorted(stateful) == sorted(bricks), path, "hosting.stateful: one entry per brick")
    _require(all(value in (True, False) for value in stateful.values()), path, "stateful: bool")
    _require(isinstance(reasons, Mapping), path, "hosting.reasons must be a mapping")
    _require(sorted(reasons) == sorted(RULES), path, f"hosting.reasons: exactly {list(RULES)}")
    for rule, reason in reasons.items():
        fits = _is_line(reason) and len(reason) <= MAX_LINE
        _require(fits, path, f"hosting.reasons.{rule}: one line of {MAX_LINE} characters at most")
    return HostingData(dict(stateful), dict(reasons))


def _check_hosting_questions(questions: tuple[Question, ...], path: Path) -> None:
    by_id = {one.id: one for one in questions}
    for name, (_, choice_ids) in HOSTING_QUESTIONS.items():
        question = by_id.get(name)
        found = tuple(one.id for one in question.choices) if question is not None else None
        _require(found == choice_ids, path, f"{name}: a choice question of {list(choice_ids)}")
