"""The question "expected load" of the interview (decision of Lucas, 2026-12-09).

It is asked only with the gcp target, after the region, and it fills `load` at
the root of the spec. The plugin and the web interface read the same
questions.yaml, so one test on the data covers both.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from answers_testing import (
    ACCOUNT,
    accept_defaults,
    answers_file,
    combination_overrides,
    raw_questions,
    read_yaml,
    run,
    set_answer,
)
from celian import cli
from celian_catalog_testing import REAL_CATALOG

LABELS = {
    "small": "Moins de 50 utilisateurs, une équipe",
    "medium": "De 50 à 250 utilisateurs",
    "large": "Plus de 250 utilisateurs, ou service critique",
}
EM_DASH = "\u2014"


def _question() -> dict[str, object]:
    found = [one for one in raw_questions() if one["id"] == "load"]
    assert len(found) == 1, "questions.yaml holds one question `load`"
    return found[0]


def _spec(capsys: pytest.CaptureFixture[str], answers: Path, tmp_path: Path) -> dict[str, object]:
    spec = tmp_path / "celian.spec.yaml"
    written = run(capsys, str(answers), "--out", str(spec), *ACCOUNT)
    assert written.code == 0, written.err
    loaded: dict[str, object] = read_yaml(spec)
    return loaded


def test_the_question_is_a_choice_of_three_with_the_agreed_labels() -> None:
    question = _question()

    assert question["kind"] == "choice"
    assert question["spec_field"] == "load"
    assert {one["id"]: one["label"] for one in question["choices"]} == LABELS  # type: ignore[attr-defined]
    assert [one["id"] for one in question["choices"]] == list(LABELS)  # type: ignore[attr-defined]


def test_the_default_is_small_and_the_question_waits_for_gcp() -> None:
    question = _question()

    assert question["default"] == "small"
    assert question["when"] == ["targets contains gcp"]


def test_the_effect_is_plain_words_without_a_long_dash() -> None:
    question = _question()
    text = f"{question['text']} {question['effect']} " + " ".join(
        one["label"] for one in question["choices"]  # type: ignore[attr-defined]
    )

    assert len(str(question["effect"])) > 40
    assert EM_DASH not in text
    assert "REGIONAL" not in str(question["effect"])
    assert re.search(r"réplica|replica|haute disponibilit", str(question["effect"]), re.IGNORECASE)


def test_the_question_comes_right_after_the_region() -> None:
    ids = [one["id"] for one in raw_questions()]

    assert ids[ids.index("gcp-region") + 1] == "load"


@pytest.mark.parametrize("combination", ["local-lite", "local-standard"])
def test_a_local_only_interview_never_asks_it(
    combination: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")

    asked = accept_defaults(capsys, answers, combination_overrides(combination))

    assert "load" not in asked
    assert "load" not in _spec(capsys, answers, tmp_path)


@pytest.mark.parametrize("combination", ["both-lite", "both-standard", "gcp-only"])
def test_a_gcp_interview_asks_it_and_the_spec_keeps_the_default(
    combination: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")

    asked = accept_defaults(capsys, answers, combination_overrides(combination))

    assert "load" in asked
    assert _spec(capsys, answers, tmp_path)["load"] == "small"


@pytest.mark.parametrize("value", sorted(LABELS))
def test_each_choice_reaches_the_spec_and_passes_validate(
    value: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    overrides = {**combination_overrides("both-standard"), "load": value}
    accept_defaults(capsys, answers, overrides)

    spec = _spec(capsys, answers, tmp_path)
    checked = cli.main(["validate", "--catalog", str(REAL_CATALOG), str(tmp_path / "celian.spec.yaml")])
    capsys.readouterr()

    assert spec["load"] == value
    assert checked == 0


def test_the_load_is_written_after_the_gcp_block(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    accept_defaults(capsys, answers, {"load": "medium"})

    spec = _spec(capsys, answers, tmp_path)

    keys = list(spec)
    assert keys.index("gcp") < keys.index("load") < keys.index("components")


def test_leaving_the_gcp_target_drops_the_load(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    accept_defaults(capsys, answers, {"load": "large"})

    changed = set_answer(capsys, answers, "targets", "local", ACCOUNT)

    assert changed.code == 0, changed.err
    assert "dropped: load" in changed.err
    assert "load" not in read_yaml(answers)["answers"]
    assert "load" not in _spec(capsys, answers, tmp_path)
