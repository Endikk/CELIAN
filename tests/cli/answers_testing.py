"""Helpers shared by the tests of `celian answers` (spec 004, T006).

`accept_defaults` answers the way the skill of the plugin does: it asks for the
pending questions, answers the first one with its default (or with a value the
test chooses), then asks again, because a default can depend on an earlier
answer. Every call goes through `cli.main`, the same entry point as the
command line.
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
QUESTIONS = REPO / "plugin" / "data" / "questions.yaml"

# RS-04 of specs/004-claude-code-plugin/research.md, in this order.
DEFAULT_ORDER = (
    "targets",
    "project-name",
    "project-description",
    "profile",
    "repository",
    "owners",
    "gcp-project-id",
    "gcp-region",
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


def set_answer(
    capsys: pytest.CaptureFixture[str],
    answers: Path,
    question: str,
    value: Any,
    extra: Sequence[str] = (),
) -> Run:
    return run(capsys, str(answers), "--set", f"{question}={as_argument(value)}", *extra)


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
        questions = pending(capsys, answers, extra)
        if not questions:
            return asked
        first = questions[0]
        value = chosen.get(first["id"], first["default"])
        assert value is not None, f"{first['id']} has no default"
        result = set_answer(capsys, answers, first["id"], value, extra)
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
