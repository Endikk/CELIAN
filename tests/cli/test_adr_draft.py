"""The text of the ADR written by rules, without an agent (lot 8, web version).

`adr_draft.draft` fills each block `celian:agent` that adr.py leaves empty,
from the spec, the questions and the catalog alone; `write_adrs` takes it as
`draft`. On the five combinations, the filled ADR pass `celian adr-check`, and
their text holds no em dash, no empty block and no name of the team of CELIAN.
A text already written between the marks is kept.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from adr_testing import (
    AGENT_SECTIONS,
    EXPECTED,
    HOSTING_ADR,
    INTERNAL,
    QUESTIONS,
    SCHEMA,
    TARGETS_ADR,
    adr_check,
    adr_files,
    agent_text,
    make_project,
    options_of,
    spec_data,
    write_agent_text,
)
from celian import adr_draft
from celian.adr_project import AdrRequest, write_adrs
from celian_catalog_testing import REAL_CATALOG

COMBINATIONS = tuple(EXPECTED)
EM_DASH = "\u2014"


def _request(project: Path) -> AdrRequest:
    return AdrRequest(project, SCHEMA, REAL_CATALOG, QUESTIONS)


def _drafted(folder: Path, combination: str) -> Path:
    project = make_project(folder, combination)
    outcome = write_adrs(_request(project), draft=adr_draft.draft)
    assert outcome.code == 0, outcome.err
    return project


@pytest.mark.parametrize("combination", COMBINATIONS)
def test_the_drafted_adr_pass_adr_check(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, combination: str
) -> None:
    project = _drafted(tmp_path / "project", combination)

    result = adr_check(capsys, project)

    assert result.code == 0, result.err


@pytest.mark.parametrize("combination", COMBINATIONS)
def test_the_drafted_text_has_no_em_dash_no_empty_block_and_no_team_name(
    tmp_path: Path, combination: str
) -> None:
    project = _drafted(tmp_path / "project", combination)

    files = adr_files(project)

    assert sorted(files) == sorted(EXPECTED[combination])
    for name, text in files.items():
        assert EM_DASH not in text, name
        for section in AGENT_SECTIONS:
            block = agent_text(text, section)
            assert block.strip(), (name, section)
            assert not INTERNAL.search(block), (name, section, block)


@pytest.mark.parametrize("combination", COMBINATIONS)
def test_the_drafted_text_is_plain_markdown(tmp_path: Path, combination: str) -> None:
    project = _drafted(tmp_path / "project", combination)

    for name, text in adr_files(project).items():
        for section in AGENT_SECTIONS:
            lines = agent_text(text, section).split("\n")
            assert all(line == line.rstrip() for line in lines), (name, section)
            assert "\n\n\n" not in "\n".join(lines), (name, section)
            for index, line in enumerate(lines):
                opens_a_list = line.startswith("- ") and not lines[index - 1].startswith("- ")
                if index and opens_a_list:
                    assert lines[index - 1] == "", (name, section, line)


def test_the_text_comes_from_the_spec_the_answers_and_the_catalog(tmp_path: Path) -> None:
    project = _drafted(tmp_path / "project", "both-standard")
    files = adr_files(project)
    name = spec_data("both-standard")["project"]["name"]
    kind = options_of("kubernetes-cluster", "local")[0]
    managed, operator = options_of("database", "gcp")

    targets = files[TARGETS_ADR]
    database = files[HOSTING_ADR["database"]]

    assert f"`{name}`" in agent_text(targets, "context")
    assert "Local et GCP" in agent_text(targets, "context")
    assert f"kind {kind['version']}" in agent_text(targets, "consequences")
    assert managed["service"] in agent_text(database, "consequences")
    assert f"{operator['service']} est écartée" in agent_text(database, "consequences")


def test_a_text_already_written_between_the_marks_is_kept(tmp_path: Path) -> None:
    project = make_project(tmp_path / "project", "local-lite")
    assert write_adrs(_request(project)).code == 0
    write_agent_text(project, {"context": "Contexte de l'équipe.", "consequences": "- Une."})

    assert write_adrs(_request(project), draft=adr_draft.draft).code == 0

    for text in adr_files(project).values():
        assert agent_text(text, "context").strip() == "Contexte de l'équipe."
        assert agent_text(text, "consequences").strip() == "- Une."
