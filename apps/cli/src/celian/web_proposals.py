"""The answers that the web page proposes for a free question (lot C of phase 5).

For a question of kind text or list, `propose` returns the proposals the page
shows above its "Autre" option: first the default that the CLI already
computes, marked as such, then what apps/web/proposals.yaml derives from the
answers before the question:

- `gcp-region`: a short list of regions, each with a sentence that says where
  the data lives;
- `project-description`: lines composed from the earlier answers, by templates
  whose `{id}` reads any question placed before the description; a choice reads
  as its phrase from `phrases`, or else as its label.

`repository`, `owners`, `gcp-project-id` and `project-name` have their default
only: it already derives from the account and the project name.

Each proposal goes through `parse_value`, the check of a typed answer, and one
that it refuses is not returned. The rule stays in Python, with the others.
The page only displays what comes back: `value` is the text it posts to
`/api/answer`, a list joined by ", " as a typed list would be.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from celian.answers import AnswersRefused, Context, parse_value
from celian.questions import Interview, Question
from celian.strict_yaml import load_spec
from celian.validate import REPO_ROOT

DEFAULT_PROPOSALS = REPO_ROOT / "apps" / "web" / "proposals.yaml"
FREE_KINDS = ("text", "list")
DESCRIPTION = "project-description"
REGION = "gcp-region"
REGION_ID = re.compile(r"[a-z]+-[a-z]+[0-9]{1,2}")
PLACEHOLDER = re.compile(r"\{([a-z][a-z0-9-]*)\}")
FILE_KEYS = frozenset({"version", "regions", "descriptions"})
OPTIONAL_KEYS = frozenset({"phrases"})
REGION_KEYS = frozenset({"id", "place", "residence"})


class ProposalsUnavailable(Exception):
    """The file of the proposals cannot be read or breaks a rule."""


@dataclass(frozen=True)
class Region:
    id: str
    place: str
    residence: str


@dataclass(frozen=True)
class Proposals:
    regions: tuple[Region, ...]
    descriptions: tuple[str, ...]
    phrases: Mapping[str, Mapping[str, str]]


def load_proposals(path: Path, interview: Interview) -> Proposals:
    loaded = load_spec(path, path.name)
    if loaded.findings:
        raise ProposalsUnavailable("; ".join(finding.render() for finding in loaded.findings))
    data = loaded.data
    _require(
        isinstance(data, Mapping) and FILE_KEYS <= set(data) <= FILE_KEYS | OPTIONAL_KEYS,
        "keys version, regions, descriptions, and phrases if any",
    )
    _require(data["version"] == 1, "version must be 1")
    regions = _list(data, "regions")
    descriptions = _list(data, "descriptions")
    found = tuple(_region(item) for item in regions)
    _require(len({one.id for one in found}) == len(found), "regions: an id is used twice")
    templates = tuple(_template(item, interview) for item in descriptions)
    return Proposals(found, templates, _phrases(data.get("phrases", {}), interview))


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ProposalsUnavailable(f"proposals: {message}")


def _list(data: Mapping[str, Any], key: str) -> list[Any]:
    _require(isinstance(data[key], list), f"{key} must be a list")
    return data[key]


def _region(item: Any) -> Region:
    _require(isinstance(item, Mapping) and set(item) == REGION_KEYS, "regions: bad keys")
    name, place, residence = item["id"], item["place"], item["residence"]
    _require(isinstance(name, str) and bool(REGION_ID.fullmatch(name)), f"regions: bad id {name!r}")
    for text in (place, residence):
        _require(isinstance(text, str) and bool(text) and "\n" not in text, f"regions: {name}: one line each")
    return Region(name, place, residence)


def _template(item: Any, interview: Interview) -> str:
    _require(isinstance(item, str) and bool(item), "descriptions: a template is a text")
    earlier = _before(interview, DESCRIPTION)
    for name in PLACEHOLDER.findall(item):
        _require(name in earlier, f"descriptions: {item!r} reads no question before {DESCRIPTION}: {name}")
    return item


def _phrases(data: Any, interview: Interview) -> Mapping[str, Mapping[str, str]]:
    """The words of each choice, by question: only a choice question before the description."""
    _require(isinstance(data, Mapping), "phrases must map a question to its choices")
    earlier = _before(interview, DESCRIPTION)
    for name, words in data.items():
        question = interview.get(name)
        if name not in earlier or question is None or question.kind != "choice":
            raise ProposalsUnavailable(
                f"proposals: phrases: {name} is no choice question before {DESCRIPTION}"
            )
        _require(isinstance(words, Mapping), f"phrases: {name} must map a choice to its words")
        for choice, text in words.items():
            _require(question.choice(choice) is not None, f"phrases: {name} has no choice {choice}")
            _require(
                isinstance(text, str) and bool(text) and "\n" not in text,
                f"phrases: {name}: {choice}: one line",
            )
    return data


def _before(interview: Interview, question_id: str) -> tuple[str, ...]:
    ids = tuple(one.id for one in interview.questions)
    return ids[: ids.index(question_id)] if question_id in ids else ()


def propose(
    proposals: Proposals,
    interview: Interview,
    question: Question,
    values: Mapping[str, Any],
    default: Any,
    context: Context,
) -> list[dict[str, Any]]:
    """The proposals for QUESTION, the default first; none for a choice question.

    VALUES holds the answer, or else the default, of each question shown. Only the
    questions before QUESTION are read.
    """
    if question.kind not in FREE_KINDS:
        return []
    earlier = {name: values[name] for name in _before(interview, question.id) if name in values}
    regions = {one.id: one for one in proposals.regions}
    found: dict[str, dict[str, Any]] = {}

    def add(value: str | None, label: str | None, note: str | None, is_default: bool) -> None:
        if value is None or value in found or not _accepted(question, value, context):
            return
        found[value] = {"value": value, "label": label or value, "note": note, "default": is_default}

    shown = _text(default)
    region = regions.get(shown or "")
    add(shown, _region_label(region), region.residence if region else None, True)
    for value, label, note in _extras(question, proposals, interview, earlier):
        add(value, label, note, False)
    return list(found.values())


def _extras(
    question: Question, proposals: Proposals, interview: Interview, earlier: Mapping[str, Any]
) -> list[tuple[str | None, str | None, str | None]]:
    builders: Mapping[str, Callable[[], list[tuple[str | None, str | None, str | None]]]] = {
        REGION: lambda: [(one.id, _region_label(one), one.residence) for one in proposals.regions],
        DESCRIPTION: lambda: [
            (_compose(text, interview, earlier, proposals.phrases), None, None)
            for text in proposals.descriptions
        ],
    }
    build = builders.get(question.id)
    return build() if build else []


def _region_label(region: Region | None) -> str | None:
    return f"{region.id}, {region.place}" if region else None


def _text(value: Any) -> str | None:
    if isinstance(value, list):
        return ", ".join(value) if value and all(isinstance(one, str) for one in value) else None
    return value if isinstance(value, str) and value else None


def _compose(
    template: str,
    interview: Interview,
    earlier: Mapping[str, Any],
    phrases: Mapping[str, Mapping[str, str]],
) -> str | None:
    """TEMPLATE filled from the answers before the question; None when one is missing."""
    missing = False

    def read(match: re.Match[str]) -> str:
        nonlocal missing
        found = _said(interview, match[1], earlier.get(match[1]), phrases.get(match[1], {}))
        missing = missing or found is None
        return found or ""

    filled = PLACEHOLDER.sub(read, template)
    return None if missing else filled


def _said(interview: Interview, name: str, value: Any, words: Mapping[str, str]) -> str | None:
    question = interview.get(name)
    if question is not None and question.kind == "choice":
        chosen = question.choice(value)
        return words.get(chosen.id, chosen.label) if chosen else None
    return _text(value)


def _accepted(question: Question, value: str, context: Context) -> bool:
    try:
        parse_value(question, value, context.forms)
    except AnswersRefused:
        return False
    return True
