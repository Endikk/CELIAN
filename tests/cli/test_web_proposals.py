"""The proposals of the web page for a free question (lot C of phase 5).

For a question of kind text or list, `celian.web_proposals` builds the answers
that CELIAN proposes: the default first, then what apps/web/proposals.yaml
derives from the answers before the question. Each one passes the validation
of the typed answer, or it is not shown. The regions come with a source and a
date in the data file.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from adr_testing import QUESTIONS, SCHEMA
from celian.answer_form import load_forms
from celian.answers import Context, evaluate
from celian.questions import Interview, load_interview
from celian.validate import load_schema
from celian.web_proposals import ProposalsUnavailable, load_proposals, propose

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "apps" / "web" / "proposals.yaml"
ACCOUNT = "Endikk"


@pytest.fixture(scope="module")
def interview() -> Interview:
    return load_interview(QUESTIONS)


def both_label(interview: Interview) -> str:
    """The label of the choice local-and-gcp, whatever its wording in questions.yaml."""
    targets = next(one for one in interview.questions if one.id == "targets")
    return next(choice.label for choice in targets.choices if choice.id == "local-and-gcp")


def _context(interview: Interview, account: str | None = ACCOUNT) -> Context:
    forms = load_forms(load_schema(SCHEMA), interview)
    return Context(account, "essai2", False, forms)


def _proposed(
    interview: Interview,
    question: str,
    answers: dict[str, Any],
    *,
    account: str | None = ACCOUNT,
    path: Path = DATA,
) -> list[dict[str, Any]]:
    context = _context(interview, account)
    state = evaluate(interview, answers, context)
    values = {one.id: state.kept.get(one.id, state.defaults[one.id]) for one in state.shown}
    asked = interview.get(question)
    assert asked is not None
    return propose(
        load_proposals(path, interview),
        interview,
        asked,
        values,
        state.defaults[question],
        context,
    )


BOTH = {"targets": "local-and-gcp", "profile": "standard", "project-name": "essai2"}


def test_the_default_comes_first_and_is_marked_as_proposed_by_celian(
    interview: Interview,
) -> None:
    found = _proposed(interview, "project-name", {"targets": "local"})

    assert [(one["value"], one["default"]) for one in found] == [("essai2", True)]


def test_a_repository_is_proposed_from_the_account_and_the_project_name(
    interview: Interview,
) -> None:
    found = _proposed(interview, "repository", BOTH)

    assert [one["value"] for one in found] == ["Endikk/essai2"]
    assert found[0]["default"] is True


def test_without_an_account_no_repository_is_proposed(interview: Interview) -> None:
    assert _proposed(interview, "repository", BOTH, account=None) == []


def test_the_owner_follows_the_account_of_the_repository_answered(interview: Interview) -> None:
    found = _proposed(interview, "owners", {**BOTH, "repository": "acme/essai2"})

    assert [one["value"] for one in found] == ["@acme"]


def test_the_gcp_project_id_is_the_name_with_prod(interview: Interview) -> None:
    found = _proposed(interview, "gcp-project-id", BOTH)

    assert [one["value"] for one in found] == ["essai2-prod"]


def test_the_default_region_comes_first_then_european_regions_with_where_data_lives(
    interview: Interview,
) -> None:
    found = _proposed(interview, "gcp-region", BOTH)

    values = [one["value"] for one in found]
    assert values[0] == "europe-west9"
    assert found[0]["default"] is True
    assert len(values) == len(set(values))
    assert 3 <= len(values) <= 8
    assert all(re.fullmatch(r"europe-[a-z]+\d{1,2}", one) for one in values)
    assert all(one["note"] and "donnée" in one["note"] for one in found)
    assert not any(one["default"] for one in found[1:])


def test_a_region_answered_before_stays_a_proposal_and_the_default_still_leads(
    interview: Interview,
) -> None:
    found = _proposed(interview, "gcp-region", {**BOTH, "gcp-region": "europe-west3"})

    assert found[0]["value"] == "europe-west9"
    assert "europe-west3" in [one["value"] for one in found]


def test_the_description_lines_describe_the_architecture_from_the_answers(
    interview: Interview,
) -> None:
    found = _proposed(interview, "project-description", BOTH)

    lines = [one["value"] for one in found]
    assert lines[0] == "Application SaaS B2B essai2."
    assert found[0]["default"] is True
    assert len(lines) >= 2
    assert all(len(one) <= 200 and "\n" not in one for one in lines)
    assert all("essai2" in one for one in lines)
    targets = load_proposals(DATA, interview).phrases["targets"]["local-and-gcp"]
    assert any(targets in one for one in lines)
    assert not any(one["default"] for one in found[1:])


def test_the_description_is_asked_after_the_choices_that_shape_the_architecture(
    interview: Interview,
) -> None:
    ids = [one.id for one in interview.questions]

    assert ids.index("project-description") > max(ids.index("profile"), ids.index("load"))


def test_the_proposed_description_changes_with_the_load_answered(interview: Interview) -> None:
    phrases = load_proposals(DATA, interview).phrases["load"]

    small = [one["value"] for one in _proposed(interview, "project-description", {**BOTH, "load": "small"})]
    large = [one["value"] for one in _proposed(interview, "project-description", {**BOTH, "load": "large"})]

    assert any(phrases["large"] in one for one in large)
    assert not any(phrases["large"] in one for one in small)
    assert any(phrases["small"] in one for one in small)


def test_a_local_project_gets_a_description_with_its_profile_and_no_load(
    interview: Interview,
) -> None:
    phrases = load_proposals(DATA, interview).phrases
    answers = {"targets": "local", "profile": "lite", "project-name": "essai2"}

    lines = [one["value"] for one in _proposed(interview, "project-description", answers)]

    assert any(phrases["profile"]["lite"] in one for one in lines)
    assert not any(any(text in one for text in phrases["load"].values()) for one in lines)


@pytest.mark.parametrize(
    ("phrases", "refused"),
    [
        ("  load: {tiny: pour personne}\n", "tiny"),
        ('  hosting-compliance: {"no": sans contrainte}\n', "hosting-compliance"),
        ("  project-name: {essai2: un nom}\n", "project-name"),
    ],
)
def test_a_phrase_for_no_choice_before_the_description_is_refused(
    interview: Interview, tmp_path: Path, phrases: str, refused: str
) -> None:
    data = tmp_path / "proposals.yaml"
    data.write_text(
        "version: 1\nregions: []\ndescriptions: []\nphrases:\n" + phrases, encoding="utf-8"
    )

    with pytest.raises(ProposalsUnavailable, match=refused):
        load_proposals(data, interview)


def test_a_line_that_needs_a_missing_answer_is_left_out(interview: Interview) -> None:
    context = _context(interview)
    asked = interview.get("project-description")
    assert asked is not None

    found = propose(load_proposals(DATA, interview), interview, asked, {}, "Un texte.", context)

    assert [one["value"] for one in found] == ["Un texte."]


def test_a_choice_question_gets_no_proposals(interview: Interview) -> None:
    assert _proposed(interview, "targets", {}) == []


def test_a_list_proposal_is_sent_as_the_text_the_page_posts(interview: Interview) -> None:
    found = _proposed(interview, "owners", {**BOTH, "repository": "acme/essai2"})

    assert isinstance(found[0]["value"], str)


def test_a_proposal_that_fails_the_validation_of_the_typed_answer_is_not_shown(
    interview: Interview,
) -> None:
    # An account that ends with a dash makes "-x-/essai2" refused by the field.
    assert _proposed(interview, "repository", BOTH, account="-x-") == []


def test_any_answer_before_the_description_can_be_read_without_code(
    interview: Interview, tmp_path: Path
) -> None:
    data = tmp_path / "proposals.yaml"
    data.write_text(
        "version: 1\nregions: []\ndescriptions:\n"
        '  - "{project-name} : cibles {targets}."\n',
        encoding="utf-8",
    )

    found = _proposed(interview, "project-description", BOTH, path=data)

    assert found[-1]["value"] == f"essai2 : cibles {both_label(interview)}."


@pytest.mark.parametrize(
    "template",
    ["{unknown} sert à rien.", "{hosting-compliance} se pose après la description."],
)
def test_a_template_that_reads_no_earlier_question_is_refused(
    interview: Interview, tmp_path: Path, template: str
) -> None:
    data = tmp_path / "proposals.yaml"
    data.write_text(
        f'version: 1\nregions: []\ndescriptions:\n  - "{template}"\n', encoding="utf-8"
    )

    with pytest.raises(ProposalsUnavailable, match="descriptions"):
        load_proposals(data, interview)


def test_a_region_that_is_not_a_region_name_is_refused(
    interview: Interview, tmp_path: Path
) -> None:
    data = tmp_path / "proposals.yaml"
    data.write_text(
        "version: 1\ndescriptions: []\nregions:\n"
        "  - {id: Paris, place: Paris, residence: Les données restent à Paris.}\n",
        encoding="utf-8",
    )

    with pytest.raises(ProposalsUnavailable, match="Paris"):
        load_proposals(data, interview)


def test_the_regions_of_the_file_carry_their_source_and_the_date_it_was_read() -> None:
    text = DATA.read_text(encoding="utf-8")
    comments = "\n".join(line for line in text.splitlines() if line.lstrip().startswith("#"))

    assert re.search(r"https://(docs\.)?cloud\.google\.com/\S*(regions|locations)", comments)
    assert re.search(r"\d{4}-\d{2}-\d{2}", comments)
    assert "\u2014" not in text
