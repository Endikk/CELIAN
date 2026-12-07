"""A found answers file is shown before it is taken up (spec 004, S37-7; FR-017).

The skill start takes `celian-answers.yaml` of the current folder as an
interview that stopped midway, and asks only the questions left (FR-017). A
cloned folder can hold such a file, written by someone else, with a
repository and owners (`CODEOWNERS`) that the interview would not ask again.
The CLI keeps the resume, and says what it takes up:

- `--pending` prints `answered`, every answer the file holds, in the order of
  the questions, each with the text of its question, so that the skill shows
  them to the tech lead and asks whether they are theirs before any question.
  An answer that the current answers do not show is listed too: a later
  answer can show its question again, and the answer with it;
- a `--pending` that writes no answer, the call that starts or resumes the
  interview, prints `resumed: <file>: N answer(s) ...` on stderr when the
  file already holds answers;
- an answer of the file that holds a line break is refused, code 2, as one
  typed (S37-1);
- `updated_at` is absent, or a text of the one form that the CLI writes,
  `datetime.now(UTC).isoformat(timespec="seconds")`, such as
  2026-12-01T09:00:00+00:00: the CLI writes the field back as it found it, so
  nothing else comes in, and the refusal prints none of it (S40-5).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from answers_testing import ACCOUNT, answers_file, pending_document, raw_questions, run, set_answer

TEXTS = {question["id"]: question["text"] for question in raw_questions()}


def _found_file(folder: Path, answers: dict[str, object]) -> Path:
    """An answers file as a cloned folder could hold it."""
    path = answers_file(folder)
    data = {"version": 1, "updated_at": "2026-12-01T09:00:00+00:00", "answers": answers}
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def test_a_new_interview_has_no_answer_to_show_and_no_resume(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")

    result = run(capsys, str(answers), "--pending", *ACCOUNT)

    assert result.code == 0, result.err
    assert json.loads(result.out)["answered"] == []
    assert "resumed:" not in result.err


def test_a_found_file_is_signalled_and_its_answers_are_listed_in_order(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _found_file(
        tmp_path / "clone",
        {"repository": "someone/elsewhere", "targets": "local", "owners": ["@someone"]},
    )

    result = run(capsys, str(answers), "--pending", *ACCOUNT)

    assert result.code == 0, result.err
    resumed = [line for line in result.err.splitlines() if line.startswith("resumed: ")]
    assert len(resumed) == 1, result.err
    assert str(answers) in resumed[0] and "3 answer(s)" in resumed[0]
    assert json.loads(result.out)["answered"] == [
        {"id": "targets", "text": TEXTS["targets"], "value": "local"},
        {"id": "repository", "text": TEXTS["repository"], "value": "someone/elsewhere"},
        {"id": "owners", "text": TEXTS["owners"], "value": ["@someone"]},
    ]


def test_an_answer_not_shown_now_is_listed_all_the_same(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _found_file(tmp_path / "clone", {"targets": "local", "gcp-project-id": "elsewhere-1"})

    result = run(capsys, str(answers), "--pending", *ACCOUNT)

    assert result.code == 0, result.err
    assert "2 answer(s)" in result.err
    answered = json.loads(result.out)["answered"]
    assert [one["id"] for one in answered] == ["targets", "gcp-project-id"]
    assert answered[1]["value"] == "elsewhere-1"


def test_the_resume_still_asks_only_the_questions_left(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _found_file(tmp_path / "clone", {"targets": "local", "project-name": "demo"})

    questions = pending_document(capsys, answers, ACCOUNT)["questions"]

    assert [question["id"] for question in questions][:1] == ["project-description"]
    assert {"targets", "project-name"}.isdisjoint(question["id"] for question in questions)


def test_a_call_that_writes_an_answer_is_no_resume(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    assert set_answer(capsys, answers, "targets", "local").code == 0

    result = set_answer(capsys, answers, "profile", "lite", ("--pending", *ACCOUNT))

    assert result.code == 0, result.err
    assert "resumed:" not in result.err
    assert [one["id"] for one in json.loads(result.out)["answered"]] == ["targets", "profile"]


@pytest.mark.parametrize(
    "found",
    [{"project-description": "une\ndeux"}, {"owners": ["@octo", "@acme\n@evil"]}],
)
def test_a_found_answer_on_several_lines_is_refused(
    found: dict[str, object], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _found_file(tmp_path / "clone", found)

    result = run(capsys, str(answers), "--pending", *ACCOUNT)

    assert result.code == 2
    assert result.out == ""


# updated_at has the one form that the CLI writes, or the file is refused (S40-5).

MARK = "marque"


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(f"updated_at: '{MARK}'", id="text"),
        pytest.param("updated_at: '2026-12-01T09:00:00Z'", id="zulu"),
        pytest.param("updated_at: '2026-12-01 09:00:00+00:00'", id="blank-separator"),
        pytest.param("updated_at: '2026-12-01T09:00:00.5+00:00'", id="fraction"),
        pytest.param("updated_at: '2026-12-01T09:00:00+02:00'", id="other-offset"),
        pytest.param("updated_at: '2026-13-41T09:00:00+00:00'", id="no-such-day"),
        pytest.param(f"updated_at: '2026-12-01T09:00:00+00:00 {MARK}'", id="text-after"),
        pytest.param("updated_at: 2026-12-01T09:00:00+00:00", id="yaml-timestamp"),
        pytest.param("updated_at: 20261201", id="number"),
        pytest.param("updated_at: null", id="null"),
        pytest.param(f"updated_at: ['{MARK}']", id="list"),
        pytest.param(f"updated_at: {{{MARK}: {MARK}}}", id="mapping"),
    ],
)
def test_a_found_file_whose_updated_at_is_not_the_form_the_cli_writes_is_refused(
    line: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The CLI writes the field back as it found it: only its own form comes in."""
    answers = answers_file(tmp_path / "clone")
    answers.write_text(f"version: 1\n{line}\nanswers:\n  targets: local\n", encoding="utf-8")
    before = answers.read_bytes()

    result = run(capsys, str(answers), "--pending", *ACCOUNT)

    assert result.code == 2
    assert result.out == ""
    assert "Traceback" not in result.err
    assert MARK not in result.err
    assert "updated_at" in result.err
    assert answers.read_bytes() == before


@pytest.mark.parametrize(
    "line",
    [
        pytest.param("", id="absent"),
        pytest.param("updated_at: '2026-12-01T09:00:00+00:00'\n", id="cli-form"),
    ],
)
def test_a_found_file_without_updated_at_or_with_the_form_of_the_cli_is_taken_up(
    line: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "clone")
    answers.write_text(f"version: 1\n{line}answers:\n  targets: local\n", encoding="utf-8")

    result = run(capsys, str(answers), "--pending", *ACCOUNT)

    assert result.code == 0, result.err
    assert "resumed:" in result.err
