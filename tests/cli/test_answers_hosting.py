"""Hosting rules of the interview, R0 to R4 (spec 004, T006; FR-006; US-013; RS-05; R3, section 2.3).

For every brick, the first rule that applies gives the mode and the reason:

| Rule | Condition | Mode |
| --- | --- | --- |
| R0 | one proposable option, no compliance constraint | that option |
| R0c | one proposable option, managed, compliance constraint | managed |
| R1 | compliance constraint | self-hosted |
| R2 | the team operates no brick | managed |
| R2b | the team operates only stateless bricks, the brick keeps data | managed |
| R3 | priority to less lock-in | self-hosted |
| R4 | otherwise | managed |

An option is proposable when it is covered and offered. The real catalog has
one per brick, so the rules are proven on catalogs of test (decision of Lucas
of 2026-12-05): typed ones for the full table, and a copy of the real catalog
with both options covered for the run through the command line.
"""

from __future__ import annotations

import importlib
import itertools
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from answers_testing import (
    ACCOUNT,
    HOSTING_IDS,
    MAX_QUESTIONS,
    QUESTIONS,
    accept_defaults,
    answers_file,
    pending,
    read_yaml,
    run,
    set_answer,
)
from celian import cli
from celian.catalog import Catalog, load_catalog
from celian_catalog_testing import REAL_CATALOG, build_catalog, catalog_of, entry, option

BRICKS = ("database", "cache", "gateway", "secrets")
COMPLIANCE = ("no", "yes")
OPERATIONS = ("none", "stateless", "all")
PRIORITY = ("less-operations", "less-lock-in")
MANAGED, SELF_HOSTED = "managed", "self-hosted"
MAX_REASON = 200
R0_START = "Seule option couverte"

# (compliance, operations, priority) -> mode and rule of database (keeps data),
# cache (keeps nothing) and gateway (one managed option). Written by hand from
# the table of R3, section 2.3, not computed.
EXPECTED: dict[tuple[str, str, str], dict[str, tuple[str, str]]] = {
    **{
        ("yes", operations, priority): {
            "database": (SELF_HOSTED, "R1"),
            "cache": (SELF_HOSTED, "R1"),
            "gateway": (MANAGED, "R0c"),
        }
        for operations in OPERATIONS
        for priority in PRIORITY
    },
    ("no", "none", "less-operations"): {
        "database": (MANAGED, "R2"),
        "cache": (MANAGED, "R2"),
        "gateway": (MANAGED, "R0"),
    },
    ("no", "none", "less-lock-in"): {
        "database": (MANAGED, "R2"),
        "cache": (MANAGED, "R2"),
        "gateway": (MANAGED, "R0"),
    },
    ("no", "stateless", "less-operations"): {
        "database": (MANAGED, "R2b"),
        "cache": (MANAGED, "R4"),
        "gateway": (MANAGED, "R0"),
    },
    ("no", "stateless", "less-lock-in"): {
        "database": (MANAGED, "R2b"),
        "cache": (SELF_HOSTED, "R3"),
        "gateway": (MANAGED, "R0"),
    },
    ("no", "all", "less-operations"): {
        "database": (MANAGED, "R4"),
        "cache": (MANAGED, "R4"),
        "gateway": (MANAGED, "R0"),
    },
    ("no", "all", "less-lock-in"): {
        "database": (SELF_HOSTED, "R3"),
        "cache": (SELF_HOSTED, "R3"),
        "gateway": (MANAGED, "R0"),
    },
}
ALL_ANSWERS = sorted(itertools.product(COMPLIANCE, OPERATIONS, PRIORITY))


@pytest.fixture
def hosting() -> ModuleType:
    return importlib.import_module("celian.hosting")


@pytest.fixture
def interview() -> Any:
    return importlib.import_module("celian.questions").load_interview(QUESTIONS)


def _two_options(brick: str) -> Any:
    return entry(
        brick,
        gcp=(option("managed", f"Fake{brick}Managed", "1"), option("oss", f"Fake{brick}Oss", "1")),
    )


def _one_managed(brick: str) -> Any:
    return entry(brick, gcp=(option("managed", f"Fake{brick}Managed", None),))


def _test_catalog() -> Catalog:
    return catalog_of(
        _two_options("database"), _two_options("cache"), _one_managed("gateway"), _one_managed("secrets")
    )


def _choose(hosting: ModuleType, interview: Any, catalog: Catalog, answers: tuple[str, str, str]) -> Any:
    compliance, operations, priority = answers
    chosen = hosting.HostingAnswers(compliance=compliance, operations=operations, priority=priority)
    return hosting.choose_all(catalog, interview, chosen)


# The rules on typed catalogs.


def test_the_table_covers_every_combination_of_answers() -> None:
    assert sorted(EXPECTED) == ALL_ANSWERS
    assert len(ALL_ANSWERS) == 12


@pytest.mark.parametrize("answers", ALL_ANSWERS)
def test_each_answer_gives_the_mode_and_the_rule_of_the_table(
    answers: tuple[str, str, str], hosting: ModuleType, interview: Any
) -> None:
    choices = _choose(hosting, interview, _test_catalog(), answers)

    found = {brick: (choices[brick].mode, choices[brick].rule) for brick in EXPECTED[answers]}

    assert found == EXPECTED[answers]
    assert sorted(choices) == sorted(BRICKS)
    assert (choices["secrets"].mode, choices["secrets"].rule) == EXPECTED[answers]["gateway"]


@pytest.mark.parametrize("answers", ALL_ANSWERS)
def test_the_reason_is_the_one_the_data_gives_for_the_rule(
    answers: tuple[str, str, str], hosting: ModuleType, interview: Any
) -> None:
    choices = _choose(hosting, interview, _test_catalog(), answers)

    for choice in choices.values():
        assert choice.reason == interview.hosting.reasons[choice.rule]


@pytest.mark.parametrize("answers", ALL_ANSWERS)
def test_the_mode_is_always_a_proposable_option(
    answers: tuple[str, str, str], hosting: ModuleType, interview: Any
) -> None:
    catalog = _test_catalog()
    choices = _choose(hosting, interview, catalog, answers)

    for brick, choice in choices.items():
        assert choice.mode in hosting.proposable_modes(catalog, brick)


def test_a_single_self_hosted_option_is_kept(hosting: ModuleType, interview: Any) -> None:
    catalog = catalog_of(
        entry("database", gcp=(option("oss", "FakeOperator", "1"),)),
        _two_options("cache"),
        _one_managed("gateway"),
        _one_managed("secrets"),
    )

    without = _choose(hosting, interview, catalog, ("no", "none", "less-operations"))["database"]
    constrained = _choose(hosting, interview, catalog, ("yes", "none", "less-operations"))["database"]

    assert (without.mode, without.rule) == (SELF_HOSTED, "R0")
    assert (constrained.mode, constrained.rule) == (SELF_HOSTED, "R1")


@pytest.mark.parametrize(
    "second",
    [
        option("oss", "FakeOperator", "1", validation="not-covered", offered=False),
        option("oss", "FakeOperator", "1", validation="covered", offered=False),
    ],
)
def test_an_option_not_covered_or_not_offered_is_never_proposed(
    second: Any, hosting: ModuleType, interview: Any
) -> None:
    catalog = catalog_of(
        entry("database", gcp=(option("managed", "FakeSql", "18"), second)),
        _two_options("cache"),
        _one_managed("gateway"),
        _one_managed("secrets"),
    )

    choice = _choose(hosting, interview, catalog, ("yes", "all", "less-lock-in"))["database"]

    assert hosting.proposable_modes(catalog, "database") == (MANAGED,)
    assert (choice.mode, choice.rule) == (MANAGED, "R0c")


def test_every_reason_fits_one_line_of_the_spec(interview: Any) -> None:
    reasons = interview.hosting.reasons

    assert sorted(reasons) == ["R0", "R0c", "R1", "R2", "R2b", "R3", "R4"]
    for reason in reasons.values():
        assert reason == reason.strip() and reason
        assert "\n" not in reason and len(reason) <= MAX_REASON
    assert reasons["R0"].startswith(R0_START)


def test_the_database_keeps_data_and_the_cache_does_not(interview: Any) -> None:
    stateful = interview.hosting.stateful

    assert stateful["database"] is True
    assert stateful["cache"] is False
    assert sorted(stateful) == sorted(BRICKS)


# The real catalog: one proposable option per brick (MVP).


def _proposable_in_the_file(brick: str) -> tuple[str, ...]:
    """Read the YAML of the real catalog, without the loader of the CLI."""
    gcp = read_yaml(REAL_CATALOG / f"{brick}.yaml")["targets"]["gcp"]
    options = gcp if isinstance(gcp, list) else [gcp]
    kinds = {"managed": MANAGED, "oss": SELF_HOSTED}
    found = []
    for one in options:
        alone_managed = len(options) == 1 and one["type"] == "managed" and "validation" not in one
        if alone_managed or (one.get("validation") == "covered" and one.get("offered") is True):
            found.append(kinds[one["type"]])
    return tuple(found)


@pytest.mark.parametrize("brick", BRICKS)
def test_the_proposable_options_are_those_of_the_real_catalog(
    brick: str, hosting: ModuleType
) -> None:
    catalog = load_catalog(REAL_CATALOG)

    assert hosting.proposable_modes(catalog, brick) == _proposable_in_the_file(brick)


def test_with_the_real_catalog_every_brick_is_managed_as_the_only_covered_option(
    hosting: ModuleType, interview: Any
) -> None:
    catalog = load_catalog(REAL_CATALOG)
    choices = _choose(hosting, interview, catalog, ("no", "none", "less-operations"))

    assert not hosting.has_choice(catalog, BRICKS)
    for choice in choices.values():
        assert (choice.mode, choice.rule) == (MANAGED, "R0")
        assert choice.reason.startswith(R0_START)


# Through the command line, on a copy of the catalog with two covered options.


@pytest.fixture
def two_options(tmp_path: Path) -> tuple[str, ...]:
    catalog = build_catalog(tmp_path / "catalog-two-options", "two-covered-options")
    return (*ACCOUNT, "--catalog", str(catalog))


def _validate(capsys: pytest.CaptureFixture[str], spec: Path, extra: tuple[str, ...]) -> int:
    catalog = extra[extra.index("--catalog") + 1]
    code = cli.main(["validate", "--catalog", catalog, str(spec)])
    capsys.readouterr()
    return code


def test_with_two_options_the_hosting_questions_show_on_gcp(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], two_options: tuple[str, ...]
) -> None:
    answers = answers_file(tmp_path / "notes")

    first = [question["id"] for question in pending(capsys, answers, two_options)]
    assert set_answer(capsys, answers, "hosting-operations", "stateless", two_options).code == 0
    then = [question["id"] for question in pending(capsys, answers, two_options)]

    assert first[-2:] == ["hosting-compliance", "hosting-operations"]
    assert "hosting-priority" not in first
    assert then[-1] == "hosting-priority"


def test_with_two_options_and_the_pc_only_no_hosting_question_shows(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], two_options: tuple[str, ...]
) -> None:
    answers = answers_file(tmp_path / "notes")

    asked = accept_defaults(capsys, answers, {"targets": "local"}, two_options)

    assert not set(asked) & set(HOSTING_IDS)


def test_with_two_options_the_longest_path_stays_within_twelve_questions(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], two_options: tuple[str, ...]
) -> None:
    answers = answers_file(tmp_path / "notes")

    asked = accept_defaults(capsys, answers, {"hosting-operations": "all"}, two_options)

    assert asked[-3:] == list(HOSTING_IDS)
    assert len(asked) <= MAX_QUESTIONS


def test_the_interview_gives_a_hybrid_spec_that_passes_validate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], two_options: tuple[str, ...]
) -> None:
    answers = answers_file(tmp_path / "notes")
    accept_defaults(
        capsys,
        answers,
        {"hosting-operations": "stateless", "hosting-priority": "less-lock-in"},
        two_options,
    )
    spec = tmp_path / "celian.spec.yaml"

    written = run(capsys, str(answers), "--out", str(spec), *two_options)
    hosting = read_yaml(spec)["hosting"]
    reasons = read_yaml(QUESTIONS)["hosting"]["reasons"]

    assert written.code == 0, written.err
    assert hosting["cache"] == {"mode": SELF_HOSTED, "reason": reasons["R3"]}
    assert hosting["database"] == {"mode": MANAGED, "reason": reasons["R2b"]}
    assert hosting["gateway"] == {"mode": MANAGED, "reason": reasons["R0"]}
    assert _validate(capsys, spec, two_options) == 0


def test_a_compliance_constraint_left_unheld_is_warned(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], two_options: tuple[str, ...]
) -> None:
    answers = answers_file(tmp_path / "notes")
    accept_defaults(capsys, answers, {"hosting-compliance": "yes"}, two_options)
    spec = tmp_path / "celian.spec.yaml"

    written = run(capsys, str(answers), "--out", str(spec), *two_options)
    hosting = read_yaml(spec)["hosting"]

    assert written.code == 0, written.err
    assert hosting["database"]["mode"] == SELF_HOSTED
    assert hosting["gateway"]["mode"] == MANAGED
    assert "warning: hosting gateway:" in written.err
    assert "warning: hosting secrets:" in written.err
    assert _validate(capsys, spec, two_options) == 0
