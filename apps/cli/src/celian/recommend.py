"""Why each option of a question exists, and which one to take (lot 8 of phase 5, web version).

`option_notes` explains the options of a choice from the catalog alone: the
cluster of each target for `targets`, the bricks a profile adds on the PC for
`profile`. `recommend` reads apps/web/recommendations.yaml: for a question, the
first rule whose conditions hold, on the answers before it, gives the choice
and its reason. A condition has the syntax of questions.yaml (`<id> contains
<value>`, `<id> is not <value>`, `hosting has a choice`) and reads only a
question placed before the one it serves.

The file is read with the strict loader of the spec. A file that breaks a rule
is refused as a whole: the page then shows no recommendation at all rather
than a wrong one.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from celian.adr import _added_bricks, _cluster_options
from celian.adr_draft import _lower_first
from celian.answers import Context, _holds
from celian.catalog import Catalog, Option
from celian.questions import (
    QUESTION_ID,
    Condition,
    Interview,
    Question,
    QuestionsUnavailable,
    _condition,
)
from celian.strict_yaml import load_spec
from celian.validate import REPO_ROOT

DEFAULT_RULES = REPO_ROOT / "apps" / "web" / "recommendations.yaml"
REQUIRED_KEYS = frozenset({"id", "question", "choice", "reason"})
RULE_KEYS = REQUIRED_KEYS | {"when"}
MAX_REASON = 300
PLACES = {"local": "Sur le PC", "gcp": "Sur GCP"}


class RulesUnavailable(Exception):
    """The file of the recommendations cannot be read or breaks a rule."""


@dataclass(frozen=True)
class Rule:
    id: str
    question: str
    choice: str
    reason: str
    when: tuple[Condition, ...] = ()


def load_rules(path: Path, interview: Interview) -> tuple[Rule, ...]:
    loaded = load_spec(path, path.name)
    if loaded.findings:
        raise RulesUnavailable("; ".join(finding.render() for finding in loaded.findings))
    data = loaded.data
    _require(isinstance(data, Mapping) and set(data) == {"version", "rules"}, "keys version, rules")
    _require(data["version"] == 1, "version must be 1")
    _require(isinstance(data["rules"], list), "rules must be a list")
    found: list[Rule] = []
    for item in data["rules"]:
        rule = _rule(item, interview, path)
        _require(all(one.id != rule.id for one in found), f"{rule.id}: the id is used twice")
        found.append(rule)
    return tuple(found)


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise RulesUnavailable(f"recommendations: {message}")


def _rule(item: Any, interview: Interview, path: Path) -> Rule:
    _require(isinstance(item, Mapping) and REQUIRED_KEYS <= set(item) <= RULE_KEYS, "bad keys")
    name, choice, reason = item["id"], item["choice"], item["reason"]
    _require(isinstance(name, str) and bool(QUESTION_ID.match(name)), f"bad id {name!r}")
    question = _choice_question(interview, item["question"], name)
    known = question.choice(choice) is not None
    _require(known, f"{name}: {choice!r} is no choice of {question.id}")
    fits = isinstance(reason, str) and 0 < len(reason) <= MAX_REASON and "\n" not in reason
    _require(fits, f"{name}: the reason is one line of {MAX_REASON} characters at most")
    when = item.get("when", [])
    _require(isinstance(when, list), f"{name}: when must be a list")
    earlier = tuple(one.id for one in interview.questions[: interview.questions.index(question)])
    try:
        conditions = tuple(_condition(text, earlier, name, path) for text in when)
    except QuestionsUnavailable as exc:
        raise RulesUnavailable(str(exc)) from exc
    return Rule(name, question.id, choice, reason, conditions)


def _choice_question(interview: Interview, question_id: Any, name: str) -> Question:
    question = interview.get(question_id) if isinstance(question_id, str) else None
    if question is None or question.kind != "choice":
        raise RulesUnavailable(f"recommendations: {name}: no choice question {question_id!r}")
    return question


def recommend(
    rules: tuple[Rule, ...],
    interview: Interview,
    question_id: str,
    values: Mapping[str, Any],
    context: Context,
) -> Rule | None:
    """The first rule of the question whose conditions hold on the answers before it."""
    for rule in rules:
        if rule.question == question_id and all(
            _holds(condition, interview, values, context) for condition in rule.when
        ):
            return rule
    return None


# Why each option exists, from the catalog.


def option_notes(question: Question, catalog: Catalog) -> dict[str, tuple[str, ...]]:
    """For each choice of `targets` or `profile`, the facts of the catalog behind it."""
    if question.id == "targets":
        clusters = _cluster_options(catalog)
        return {
            choice.id: tuple(
                _cluster_note(target, option)
                for target, option in clusters
                if target in _listed(choice.value)
            )
            for choice in question.choices
        }
    if question.id == "profile":
        added = _added_bricks(tuple(one.id for one in question.choices))
        return {key: _profile_notes(bricks, catalog) for key, bricks in added.items()}
    return {}


def _listed(value: Any) -> tuple[str, ...]:
    return (value,) if isinstance(value, str) else tuple(value)


def _cluster_note(target: str, option: Option) -> str:
    facts = option.facts
    name = f"{option.service} {option.version}" if option.version else str(option.service)
    kind = f"licence {facts.license}" if facts.license else "service managé"
    return f"{PLACES[target]} : {name}, {kind}, gouvernance {facts.governance_body}."


def _profile_notes(bricks: tuple[str, ...], catalog: Catalog) -> tuple[str, ...]:
    if not bricks:
        return ("N'ajoute aucune brique au socle commun aux profils.",)
    notes = []
    for brick in bricks:
        entry = catalog.get(brick)
        if entry is None or entry.local is None:
            continue
        short = (entry.local.service or brick).split(",")[0]
        role = f" : {_lower_first(entry.summary)}" if entry.summary else "."
        notes.append(f"Ajoute {short}{role}")
    return tuple(notes)
