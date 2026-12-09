"""Helpers shared by the tests of `celian answers` (spec 004, T006).

`accept_defaults` answers the way the skill of the plugin does: it asks for the
pending questions, answers the first one with its default (or with a value the
test chooses), then asks again, because a default can depend on an earlier
answer. Every call goes through `cli.main`, the same entry point as the
command line. A choice goes by `--set`; a text or a list by the file that
`--pending` names, then `--set-file`, since the CLI refuses `--set` for them
(S40-6).
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
import yaml
from celian import cli

REPO = Path(__file__).resolve().parents[2]
QUESTIONS = REPO / "apps" / "plugin" / "data" / "questions.yaml"

# RS-04 of specs/004-claude-code-plugin/research.md, plus the load, with the
# description moved after the choices that shape the architecture (phase 5).
DEFAULT_ORDER = (
    "targets",
    "project-name",
    "profile",
    "repository",
    "owners",
    "gcp-project-id",
    "gcp-region",
    "load",
    "project-description",
)
HOSTING_IDS = ("hosting-compliance", "hosting-operations", "hosting-priority")
ACCOUNT = ("--github-account", "octo")
MAX_QUESTIONS = 12
MAX_ROUNDS = 30

# The five combinations of combinations.py: the answer to `targets`, then `profile`.
COMBINATIONS: dict[str, tuple[str, str | None]] = {
    "local-lite": ("local", "lite"),
    "local-standard": ("local", "standard"),
    "both-lite": ("local-and-gcp", "lite"),
    "both-standard": ("local-and-gcp", "standard"),
    "gcp-only": ("gcp", None),
}


@dataclass(frozen=True)
class Run:
    code: int
    out: str
    err: str


def run(capsys: pytest.CaptureFixture[str], *args: str) -> Run:
    code = cli.main(["answers", *args])
    captured = capsys.readouterr()
    return Run(code, captured.out, captured.err)


def pending_document(
    capsys: pytest.CaptureFixture[str], answers: Path, extra: Sequence[str] = ()
) -> dict[str, Any]:
    """The JSON object that `--pending` prints: the delimiter and the questions left (S37-9)."""
    result = run(capsys, str(answers), "--pending", *extra)
    assert result.code == 0, result.err
    loaded: dict[str, Any] = json.loads(result.out)
    return loaded


def pending(
    capsys: pytest.CaptureFixture[str], answers: Path, extra: Sequence[str] = ()
) -> list[dict[str, Any]]:
    questions: list[dict[str, Any]] = pending_document(capsys, answers, extra)["questions"]
    return questions


def delimiter(
    capsys: pytest.CaptureFixture[str], answers: Path, extra: Sequence[str] = ()
) -> str:
    """The delimiter that a new `--pending` prints, for the next `--set-stdin`."""
    value: str = pending_document(capsys, answers, extra)["delimiter"]
    return value


def as_argument(value: Any) -> str:
    if isinstance(value, list):
        return ",".join(value)
    assert isinstance(value, str), value
    return value


def goes_by_set(question: str) -> bool:
    """A choice goes by `--set`, and so does an id the interview does not know (S40-6)."""
    kinds = {one["id"]: one["kind"] for one in raw_questions()}
    return kinds.get(question, "choice") == "choice"


def set_free(
    capsys: pytest.CaptureFixture[str],
    answers: Path,
    document: Mapping[str, Any],
    question: str,
    value: Any,
    extra: Sequence[str] = (),
) -> Run:
    """A text or a list written at the `answer_file` of DOCUMENT, then given by `--set-file`.

    DOCUMENT is what the last `--pending` printed (S39-2, S40-1), as the skill
    writes the answer with the Write tool.
    """
    Path(document["answer_file"]).write_text(as_argument(value) + "\n", encoding="utf-8")
    drawn = document["delimiter"]
    return run(capsys, str(answers), "--set-file", question, "--delimiter", drawn, *extra)


def set_answer(
    capsys: pytest.CaptureFixture[str],
    answers: Path,
    question: str,
    value: Any,
    extra: Sequence[str] = (),
) -> Run:
    """One answer as the skill gives it: a choice by `--set`, a text or a list by its file (S40-6)."""
    if goes_by_set(question):
        return run(capsys, str(answers), "--set", f"{question}={as_argument(value)}", *extra)
    document = pending_document(capsys, answers, [one for one in extra if one != "--pending"])
    return set_free(capsys, answers, document, question, value, extra)


def accept_defaults(
    capsys: pytest.CaptureFixture[str],
    answers: Path,
    overrides: Mapping[str, Any] | None = None,
    extra: Sequence[str] = ACCOUNT,
) -> list[str]:
    """Answer every pending question, in order; return the ids asked."""
    chosen = dict(overrides or {})
    asked: list[str] = []
    for _ in range(MAX_ROUNDS):
        document = pending_document(capsys, answers, extra)
        questions = document["questions"]
        if not questions:
            return asked
        first = questions[0]
        value = chosen.get(first["id"], first["default"])
        assert value is not None, f"{first['id']} has no default"
        if goes_by_set(first["id"]):
            result = set_answer(capsys, answers, first["id"], value, extra)
        else:
            result = set_free(capsys, answers, document, first["id"], value, extra)
        assert result.code == 0, result.err
        asked.append(first["id"])
    pytest.fail("the interview does not end")


def combination_overrides(combination: str) -> dict[str, str]:
    targets, profile = COMBINATIONS[combination]
    chosen = {"targets": targets}
    if profile is not None:
        chosen["profile"] = profile
    return chosen


def answers_file(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "celian-answers.yaml"


def read_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def raw_questions() -> list[dict[str, Any]]:
    loaded = read_yaml(QUESTIONS)
    questions: list[dict[str, Any]] = loaded["questions"]
    return questions
