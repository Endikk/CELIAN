"""`celian answers` and the questions of the interview (spec 004, T006; FR-003 to FR-005, FR-007, FR-017; US-002, US-003; RS-04).

The questions live in `apps/plugin/data/questions.yaml`. `celian answers <answers>`
reads the answers file of the session and:

- `--set ID=VALUE` writes the answer to a choice, removes the answers it makes
  stale and moves the defaults that depend on it; a text or a list goes by
  `--set-file`, and `--set` on one is refused, code 2 (S40-6);
- `--pending` prints, as JSON, the questions shown and not answered yet, with
  their default;
- `--out <spec>` writes the spec, then checks it as `celian validate` does.

Codes (contracts/cli-plugin.md): 0 done, 1 the answers give a refused spec (a
missing answer included), 2 a file that cannot be read, an unknown question.

The GitHub account comes in by `--github-account`: the skill reads it with
`gh`, because the CLI starts no process but Git (E31-1).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml
from answers_testing import (
    ACCOUNT,
    COMBINATIONS,
    DEFAULT_ORDER,
    HOSTING_IDS,
    MAX_QUESTIONS,
    QUESTIONS,
    accept_defaults,
    answers_file,
    combination_overrides,
    pending,
    raw_questions,
    read_yaml,
    run,
    set_answer,
)
from celian import cli
from celian_catalog_testing import REAL_CATALOG

SECRET_WORDS = re.compile(
    r"secret|mot de passe|passw|jeton|token|\bcl[ée]s?\b|\bkey\b|api[_ -]?key|credential"
    r"|identifiants? de connexion",
    re.IGNORECASE,
)
R0_START = "Seule option couverte"


def _validate(capsys: pytest.CaptureFixture[str], spec: Path) -> int:
    code = cli.main(["validate", "--catalog", str(REAL_CATALOG), str(spec)])
    capsys.readouterr()
    return code


def _write_yaml(path: Path, data: object) -> None:
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def _complete(capsys: pytest.CaptureFixture[str], folder: Path, combination: str) -> Path:
    answers = answers_file(folder)
    accept_defaults(capsys, answers, combination_overrides(combination))
    return answers


# The data of the questions.


def test_the_default_questions_come_in_the_order_of_rs04() -> None:
    ids = [question["id"] for question in raw_questions()]

    assert tuple(ids[: len(DEFAULT_ORDER)]) == DEFAULT_ORDER
    assert tuple(ids[len(DEFAULT_ORDER) :]) == HOSTING_IDS


def test_the_hosting_questions_show_only_when_a_brick_has_a_choice() -> None:
    by_id = {question["id"]: question for question in raw_questions()}

    for question_id in HOSTING_IDS:
        conditions = by_id[question_id]["when"]
        assert "targets contains gcp" in conditions
        assert "hosting has a choice" in conditions
    assert "hosting-operations is not none" in by_id["hosting-priority"]["when"]


def test_every_question_has_a_text_an_effect_a_default_a_field_and_a_kind() -> None:
    for question in raw_questions():
        assert question["kind"] in {"text", "choice", "list"}, question["id"]
        assert "default" in question, question["id"]
        for field in ("text", "effect", "spec_field"):
            value = question[field]
            assert isinstance(value, str) and value.strip() == value and value, question["id"]
            assert "\n" not in value, question["id"]


def test_no_question_names_a_secret() -> None:
    found = []
    for question in raw_questions():
        texts = [question["id"], question["text"], question["effect"], question["spec_field"]]
        texts.extend(choice["label"] for choice in question.get("choices", []))
        found.extend(f"{question['id']}: {text}" for text in texts if SECRET_WORDS.search(text))
    assert not found, found


# The default path.


@pytest.mark.parametrize("combination", sorted(COMBINATIONS))
def test_the_defaults_give_a_spec_that_passes_validate(
    combination: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    asked = accept_defaults(capsys, answers, combination_overrides(combination))
    spec = tmp_path / "celian.spec.yaml"

    written = run(capsys, str(answers), "--out", str(spec), *ACCOUNT)

    assert written.code == 0, written.err
    assert len(asked) <= MAX_QUESTIONS
    assert _validate(capsys, spec) == 0


def test_the_default_path_asks_the_nine_questions_with_both_targets(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    asked = accept_defaults(capsys, answers_file(tmp_path / "notes"))

    assert tuple(asked) == DEFAULT_ORDER


@pytest.mark.parametrize("combination", ["both-standard", "gcp-only"])
def test_with_the_real_catalog_every_brick_is_managed_as_the_only_covered_option(
    combination: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    asked = accept_defaults(capsys, answers, combination_overrides(combination))
    spec = tmp_path / "celian.spec.yaml"
    assert run(capsys, str(answers), "--out", str(spec), *ACCOUNT).code == 0

    hosting = read_yaml(spec)["hosting"]

    assert not set(asked) & set(HOSTING_IDS)
    assert sorted(hosting) == ["cache", "database", "gateway", "secrets"]
    for entry in hosting.values():
        assert entry["mode"] == "managed"
        assert entry["reason"].startswith(R0_START)


def test_the_spec_names_no_service_and_carries_the_schema_version(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _complete(capsys, tmp_path / "notes", "both-standard")
    spec = tmp_path / "celian.spec.yaml"
    assert run(capsys, str(answers), "--out", str(spec), *ACCOUNT).code == 0

    data = read_yaml(spec)

    assert data["schema_version"] == 1
    assert data["components"] == {
        "database": "postgres",
        "cache": "redis",
        "gateway": "gateway-api",
        "secrets": "kubernetes-secret",
    }
    assert data["project"] == {
        "name": "notes",
        "description": "Application SaaS B2B notes.",
        "repository": "octo/notes",
        "owners": ["@octo"],
    }
    assert data["gcp"] == {"project_id": "notes-prod", "region": "europe-west9"}


def test_the_spec_is_the_same_on_every_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _complete(capsys, tmp_path / "notes", "both-lite")
    first, second = tmp_path / "first.yaml", tmp_path / "second.yaml"

    assert run(capsys, str(answers), "--out", str(first), *ACCOUNT).code == 0
    assert run(capsys, str(answers), "--out", str(second), *ACCOUNT).code == 0

    assert first.read_bytes() == second.read_bytes()


# Defaults.


def test_the_github_account_gives_the_defaults_of_the_repository_and_the_owners(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    questions = pending(capsys, answers_file(tmp_path / "notes"), ACCOUNT)
    defaults = {question["id"]: question["default"] for question in questions}

    assert defaults["repository"] == "octo/notes"
    assert defaults["owners"] == ["@octo"]


def test_without_a_github_account_the_repository_has_no_default(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")

    before = {q["id"]: q["default"] for q in pending(capsys, answers)}
    assert set_answer(capsys, answers, "repository", "acme/notes").code == 0
    after = {q["id"]: q["default"] for q in pending(capsys, answers)}

    assert before["repository"] is None
    assert before["owners"] is None
    assert after["owners"] == ["@acme"]


def test_a_github_account_that_is_not_one_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    result = run(capsys, str(answers_file(tmp_path / "notes")), "--pending", "--github-account", "a b")

    assert result.code == 2


@pytest.mark.parametrize(
    ("folder", "expected"),
    [
        ("notes", "notes"),
        ("Mon Projet", "mon-projet"),
        ("Développement CELIAN 2026", "developpement-celian"),
        ("2026_atelier", "atelier"),
        ("x", "mon-projet"),
        ("2026", "mon-projet"),
    ],
)
def test_the_default_name_comes_from_the_folder_of_the_answers(
    folder: str, expected: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    questions = pending(capsys, answers_file(tmp_path / folder), ACCOUNT)
    defaults = {question["id"]: question["default"] for question in questions}

    assert defaults["project-name"] == expected


def test_a_derived_default_follows_its_source(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _complete(capsys, tmp_path / "atelier", "both-standard")

    assert set_answer(capsys, answers, "project-name", "comptoir", ACCOUNT).code == 0
    kept = read_yaml(answers)["answers"]

    assert kept["project-description"] == "Application SaaS B2B comptoir."
    assert kept["repository"] == "octo/comptoir"
    assert kept["gcp-project-id"] == "comptoir-prod"
    assert kept["owners"] == ["@octo"]


def test_a_typed_answer_is_never_overwritten(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "atelier")
    accept_defaults(
        capsys,
        answers,
        {"project-description": "Suivi des stocks.", "repository": "acme/stock"},
    )

    assert set_answer(capsys, answers, "project-name", "comptoir", ACCOUNT).code == 0
    kept = read_yaml(answers)["answers"]

    assert kept["project-description"] == "Suivi des stocks."
    assert kept["repository"] == "acme/stock"
    assert kept["owners"] == ["@acme"]


# Stale and missing answers (FR-007, FR-017).


def test_a_stale_answer_is_removed_from_the_answers_and_the_spec(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _complete(capsys, tmp_path / "notes", "both-standard")

    changed = set_answer(capsys, answers, "targets", "local", ACCOUNT)
    spec = tmp_path / "celian.spec.yaml"
    written = run(capsys, str(answers), "--out", str(spec), *ACCOUNT)

    assert changed.code == 0, changed.err
    assert "dropped: gcp-project-id" in changed.err
    assert "dropped: gcp-region" in changed.err
    assert not {"gcp-project-id", "gcp-region"} & set(read_yaml(answers)["answers"])
    assert written.code == 0, written.err
    assert not {"gcp", "hosting"} & set(read_yaml(spec))
    assert _validate(capsys, spec) == 0


def test_a_stale_answer_written_by_hand_stays_out_of_the_spec(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _complete(capsys, tmp_path / "notes", "local-standard")
    data = read_yaml(answers)
    _write_yaml(answers, {**data, "answers": {**data["answers"], "gcp-region": "europe-west1"}})
    spec = tmp_path / "celian.spec.yaml"

    written = run(capsys, str(answers), "--out", str(spec), *ACCOUNT)

    assert written.code == 0, written.err
    assert "dropped: gcp-region" in written.err
    assert "gcp" not in read_yaml(spec)


def test_a_missing_answer_is_asked_again_and_blocks_the_spec(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = _complete(capsys, tmp_path / "notes", "both-standard")
    data = read_yaml(answers)
    kept = {key: value for key, value in data["answers"].items() if key != "owners"}
    _write_yaml(answers, {**data, "answers": kept})
    spec = tmp_path / "celian.spec.yaml"

    questions = pending(capsys, answers, ACCOUNT)
    written = run(capsys, str(answers), "--out", str(spec), *ACCOUNT)

    assert [question["id"] for question in questions] == ["owners"]
    assert written.code == 1
    assert "missing: owners" in written.err
    assert not spec.exists()


def test_a_session_resumes_on_the_questions_left(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    for question, value in (("targets", "gcp"), ("project-name", "notes")):
        assert set_answer(capsys, answers, question, value, ACCOUNT).code == 0

    left = [question["id"] for question in pending(capsys, answers, ACCOUNT)]

    assert left == [
        "project-description",
        "repository",
        "owners",
        "gcp-project-id",
        "gcp-region",
        "load",
    ]


def test_the_answers_file_holds_the_version_the_answers_and_the_date(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")

    assert set_answer(capsys, answers, "targets", "local", ACCOUNT).code == 0
    data = read_yaml(answers)

    assert sorted(data) == ["answers", "updated_at", "version"]
    assert data["version"] == 1
    assert data["answers"] == {"targets": "local"}
    assert isinstance(data["updated_at"], str) and data["updated_at"]


# Refusals.


def test_answers_that_give_a_refused_spec_exit_1_and_keep_the_previous_spec(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    # An empty repository leaves the owners without a default: they are typed.
    accept_defaults(capsys, answers, {"targets": "gcp", "repository": "", "owners": ["@octo"]})
    spec = tmp_path / "celian.spec.yaml"
    spec.write_text("previous\n", encoding="utf-8")

    written = run(capsys, str(answers), "--out", str(spec), *ACCOUNT)

    assert written.code == 1
    assert "repository" in written.err
    assert spec.read_text(encoding="utf-8") == "previous\n"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["celian.spec.yaml", "notes"]


def test_an_unknown_question_is_refused_with_code_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")

    result = set_answer(capsys, answers, "license", "MIT")

    assert result.code == 2
    assert "license" in result.err
    assert not answers.exists()


@pytest.mark.parametrize(
    ("question", "value"),
    [
        ("project-name", "notes"),
        ("project-description", "Suivi des stocks."),
        ("repository", "octo/notes"),
        ("owners", "@octo"),
        ("gcp-region", "europe-west9"),
    ],
)
def test_set_takes_a_choice_only(
    question: str, value: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """S40-6: a text or a list goes by --set-file, or by --set-stdin at a terminal."""
    answers = answers_file(tmp_path / "notes")

    result = run(capsys, str(answers), "--set", f"{question}={value}", "--pending", *ACCOUNT)

    assert result.code == 2
    assert result.out == ""
    assert "--set takes a choice only" in result.err
    assert question in result.err
    assert not answers.exists()
    assert not (answers.parent / ".celian-answer-files").exists()


def test_set_still_takes_a_choice(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    answers = answers_file(tmp_path / "notes")

    result = run(capsys, str(answers), "--set", "targets=local", "--set", "profile=lite")

    assert result.code == 0, result.err
    assert read_yaml(answers)["answers"] == {"targets": "local", "profile": "lite"}


def test_a_choice_outside_the_list_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")

    assert set_answer(capsys, answers, "targets", "aws").code == 2
    assert not answers.exists()


def test_a_question_that_is_not_shown_cannot_be_answered(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    assert set_answer(capsys, answers, "targets", "local").code == 0

    result = set_answer(capsys, answers, "gcp-region", "europe-west1")

    assert result.code == 2
    assert read_yaml(answers)["answers"] == {"targets": "local"}


@pytest.mark.parametrize(
    "content",
    [
        "answers: [\n",
        "version: 1\nanswers:\n  license: MIT\n",
        "version: 1\nanswers:\n  targets: aws\n",
        "version: 2\nanswers: {}\n",
        "version: 1\nanswers: {}\nextra: true\n",
        "version: 1\nanswers:\n  targets: local\n  targets: gcp\n",
    ],
)
def test_an_answers_file_that_cannot_be_read_is_refused_with_code_2(
    content: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = answers_file(tmp_path / "notes")
    answers.write_text(content, encoding="utf-8")

    result = run(capsys, str(answers), "--pending")

    assert result.code == 2


def test_answers_without_an_action_is_refused_with_code_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(capsys, str(answers_file(tmp_path / "notes"))).code == 2


def test_the_local_target_is_called_local_and_never_pc_or_on_premise() -> None:
    """Decision of 2026-12-09: `local` is a kind cluster on the machines of the user."""
    question = next(
        q for q in yaml.safe_load(QUESTIONS.read_text(encoding="utf-8"))["questions"] if q["id"] == "targets"
    )

    assert [c["label"] for c in question["choices"]] == ["Local et GCP", "Local seul", "GCP seul"]
    assert "en local" in question["text"]
    assert "kind" in question["effect"]
    assert "poste ou serveur" in question["effect"]
    shown = " ".join([question["text"], question["effect"], *(c["label"] for c in question["choices"])])
    assert not re.search(r"\bPC\b|on-premise", shown)
