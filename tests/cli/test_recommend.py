"""Explanations and recommendations of the web page (lot 8).

The explanation of an option comes from the catalog. The recommendation of a
question comes from apps/web/recommendations.yaml: the first rule of the
question whose conditions hold, read on the answers before it. One test per
rule, and a test that no rule of the file goes without its test.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from adr_testing import QUESTIONS, SCHEMA, options_of
from celian.answer_form import AnswerForms
from celian.answers import Context
from celian.catalog import ENTRY_SCHEMA_NAME, load_catalog
from celian.questions import Interview, load_interview
from celian.recommend import Rule, RulesUnavailable, load_rules, option_notes, recommend
from celian_catalog_testing import REAL_CATALOG

REPO = Path(__file__).resolve().parents[2]
RULES = REPO / "apps" / "web" / "recommendations.yaml"
# The id of each rule that a test below exercises.
TESTED = frozenset({"targets-both", "profile-with-gcp", "profile-local-only"})


@pytest.fixture(scope="module")
def interview() -> Interview:
    return load_interview(QUESTIONS)


@pytest.fixture(scope="module")
def rules(interview: Interview) -> tuple[Rule, ...]:
    return load_rules(RULES, interview)


def _context() -> Context:
    return Context(None, "atelier", False, AnswerForms({}))


def _recommended(
    rules: tuple[Rule, ...], interview: Interview, question: str, values: dict[str, str]
) -> Rule | None:
    return recommend(rules, interview, question, values, _context())


def test_every_rule_of_the_file_has_its_test(rules: tuple[Rule, ...]) -> None:
    assert {rule.id for rule in rules} == TESTED


def test_targets_both(rules: tuple[Rule, ...], interview: Interview) -> None:
    found = _recommended(rules, interview, "targets", {})

    assert found is not None
    assert (found.id, found.choice) == ("targets-both", "local-and-gcp")
    assert found.reason


def test_profile_with_gcp(rules: tuple[Rule, ...], interview: Interview) -> None:
    found = _recommended(rules, interview, "profile", {"targets": "local-and-gcp"})

    assert found is not None
    assert (found.id, found.choice) == ("profile-with-gcp", "standard")


def test_profile_local_only(rules: tuple[Rule, ...], interview: Interview) -> None:
    found = _recommended(rules, interview, "profile", {"targets": "local"})

    assert found is not None
    assert (found.id, found.choice) == ("profile-local-only", "standard")


def test_a_text_question_gets_no_recommendation(
    rules: tuple[Rule, ...], interview: Interview
) -> None:
    assert _recommended(rules, interview, "project-name", {"targets": "local"}) is None


def test_a_rule_that_names_no_choice_of_its_question_is_refused(
    tmp_path: Path, interview: Interview
) -> None:
    broken = tmp_path / "recommendations.yaml"
    broken.write_text(
        "version: 1\nrules:\n  - id: wrong\n    question: profile\n"
        "    choice: huge\n    reason: Une raison.\n",
        encoding="utf-8",
    )

    with pytest.raises(RulesUnavailable, match="huge"):
        load_rules(broken, interview)


def test_the_options_are_explained_from_the_catalog(interview: Interview) -> None:
    catalog = load_catalog(REAL_CATALOG, SCHEMA.parent / ENTRY_SCHEMA_NAME)
    kind = options_of("kubernetes-cluster", "local")[0]
    gke = options_of("kubernetes-cluster", "gcp")[0]
    targets, profile = interview.get("targets"), interview.get("profile")
    assert targets is not None and profile is not None

    notes = option_notes(targets, catalog)
    profiles = option_notes(profile, catalog)

    assert any(f"{kind['service']} {kind['version']}" in note for note in notes["local"])
    assert not any(gke["service"] in note for note in notes["local"])
    assert len(notes["local-and-gcp"]) == 2
    assert {"Flux", "Keycloak", "Mailpit"} <= {
        word.strip(" :,.") for note in profiles["standard"] for word in note.split()
    }
    assert len(profiles["lite"]) == 1
