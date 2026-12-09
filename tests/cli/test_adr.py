"""`celian adr-write`: the factual part of the project ADR (spec 004, T009; FR-013; US-010, US-014; RS-06).

One ADR per field of the spec that changes the architecture: the targets with
the region, the profile, and one per brick with a hosting mode (R3, D3). Two
ADR for a PC alone, five for GCP alone, six for both. They live in `docs/adr/`
of the project. The CLI writes the facts from the spec and the catalog; the
agent of the plugin writes the context and the consequences between marked
lines, which a new run keeps.

Codes (contracts/cli-plugin.md): 0 written, 1 the spec is refused or an ADR
cannot be rewritten, 2 the environment (lock, catalog, folder).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from adr_testing import (
    ADR_DIR,
    AGENT_SECTIONS,
    COUNT,
    EXPECTED,
    HOSTING_ADR,
    INTERNAL,
    LOCK_FILE,
    PROFILE_ADR,
    SPEC_COPY,
    TARGETS_ADR,
    adr_files,
    adr_write,
    agent_text,
    begin_marker,
    facts_of,
    header,
    make_project,
    options_of,
    spec_data,
    tree,
    write_agent_text,
    written,
)
from answers_testing import raw_questions
from celian_catalog_testing import build_catalog

COMBINATIONS = tuple(EXPECTED)
WITH_GCP = ("both-lite", "both-standard", "gcp-only")
WITH_LOCAL = ("local-lite", "local-standard", "both-lite", "both-standard")
# The bricks that only the standard profile runs on the PC (resolve.py, H7).
STANDARD_ONLY = ("gitops", "identity", "test-mail")
EM_DASH = "\u2014"
# The title of each hosting ADR, its article contracted after "de" (E43-3).
HOSTING_TITLES = {
    "database": "H\u00e9bergement de la base de donn\u00e9es sur GCP",
    "cache": "H\u00e9bergement du cache sur GCP",
    "gateway": "H\u00e9bergement de la passerelle d'entr\u00e9e (Gateway API) sur GCP",
    "secrets": "H\u00e9bergement des secrets sur GCP",
}
# "de le", "de les", "\u00e0 le", "\u00e0 les": French writes du, des, au, aux.
UNCONTRACTED = re.compile(r"\b(?:de|\u00e0) (?:le|les)\b", re.IGNORECASE)


def _effects() -> dict[str, str]:
    return {question["id"]: question["effect"] for question in raw_questions()}


@pytest.mark.parametrize("combination", COMBINATIONS)
def test_adr_write_renders_two_five_or_six_adr(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, combination: str
) -> None:
    project = make_project(tmp_path / "project", combination)

    result = adr_write(capsys, project)

    assert result.code == 0, result.err
    assert tuple(adr_files(project)) == EXPECTED[combination]
    assert len(adr_files(project)) == COUNT[combination]
    assert result.out.rstrip().splitlines()[-1].startswith("ok: ")


@pytest.mark.parametrize("combination", COMBINATIONS)
def test_each_adr_opens_with_the_yaml_header_of_its_spec_fields(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, combination: str
) -> None:
    project = written(capsys, tmp_path / "project", combination, agent=False)
    targets = ["/targets", "/gcp/region"] if combination in WITH_GCP else ["/targets"]
    expected = {
        TARGETS_ADR: targets,
        PROFILE_ADR: ["/profile"],
        **{name: [f"/hosting/{brick}"] for brick, name in HOSTING_ADR.items()},
    }

    for name, text in adr_files(project).items():
        assert header(text) == {"spec_fields": expected[name]}, name


@pytest.mark.parametrize("combination", WITH_GCP)
def test_the_hosting_adr_repeats_the_reason_of_the_interview_word_for_word(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, combination: str
) -> None:
    project = written(capsys, tmp_path / "project", combination, agent=False)
    files = adr_files(project)

    for brick, chosen in spec_data(combination)["hosting"].items():
        text = files[HOSTING_ADR[brick]]
        assert f"\n> {chosen['reason']}\n" in text, brick
        assert f"`{chosen['mode']}`" in text, brick


@pytest.mark.parametrize("brick", tuple(HOSTING_ADR))
def test_the_hosting_adr_cites_each_option_of_the_catalog_with_its_facts(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, brick: str
) -> None:
    project = written(capsys, tmp_path / "project", "both-standard", agent=False)
    text = adr_files(project)[HOSTING_ADR[brick]]

    for option in options_of(brick, "gcp"):
        missing = [fact for fact in facts_of(option) if fact not in text]
        assert not missing, (option["service"], missing)


@pytest.mark.parametrize("brick", tuple(HOSTING_ADR))
def test_the_title_of_a_hosting_adr_contracts_the_article_of_its_brick(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, brick: str
) -> None:
    """"du cache", "des secrets": never "de le" nor "de les" (trial T022, E43-3)."""
    project = written(capsys, tmp_path / "project", "gcp-only", agent=False)
    text = adr_files(project)[HOSTING_ADR[brick]]

    title = next(line for line in text.splitlines() if line.startswith("# "))
    assert title.endswith(f". {HOSTING_TITLES[brick]}"), title


@pytest.mark.parametrize("combination", COMBINATIONS)
def test_no_adr_writes_an_article_that_french_contracts(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, combination: str
) -> None:
    project = written(capsys, tmp_path / "project", combination, agent=False)

    for name, text in adr_files(project).items():
        found = UNCONTRACTED.search(text)
        assert found is None, (name, found)


def test_the_targets_adr_cites_the_cluster_of_each_target(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = written(capsys, tmp_path / "project", "local-lite", agent=False)
    text = adr_files(project)[TARGETS_ADR]

    for target in ("local", "gcp"):
        for option in options_of("kubernetes-cluster", target):
            missing = [fact for fact in facts_of(option) if fact not in text]
            assert not missing, (target, missing)


@pytest.mark.parametrize("combination", ("local-lite", "local-standard"))
def test_the_profile_adr_cites_what_the_standard_profile_adds(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, combination: str
) -> None:
    project = written(capsys, tmp_path / "project", combination, agent=False)
    text = adr_files(project)[PROFILE_ADR]

    for brick in STANDARD_ONLY:
        missing = [fact for fact in facts_of(options_of(brick, "local")[0]) if fact not in text]
        assert not missing, (brick, missing)


def test_the_targets_adr_names_the_answer_the_region_and_their_effect(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    effects = _effects()
    project = written(capsys, tmp_path / "project", "both-lite", agent=False)
    text = adr_files(project)[TARGETS_ADR]

    assert f"> {effects['targets']}\n" in text
    assert f"> {effects['gcp-region']}\n" in text
    assert "`europe-west1`" in text
    assert "Local et GCP" in text


def test_a_targets_adr_without_gcp_names_no_region(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    effects = _effects()
    project = written(capsys, tmp_path / "project", "local-standard", agent=False)
    text = adr_files(project)[TARGETS_ADR]

    assert f"> {effects['targets']}\n" in text
    assert effects["gcp-region"] not in text
    assert "/gcp/region" not in text


@pytest.mark.parametrize(("combination", "profile"), (("local-lite", "lite"), ("both-standard", "standard")))
def test_the_profile_adr_names_the_answer_and_its_effect(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, combination: str, profile: str
) -> None:
    project = written(capsys, tmp_path / "project", combination, agent=False)
    text = adr_files(project)[PROFILE_ADR]

    assert f"> {_effects()['profile']}\n" in text
    assert f"`{profile}`" in text


@pytest.mark.parametrize("combination", COMBINATIONS)
def test_the_context_and_the_consequences_are_left_to_the_agent_between_marked_lines(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, combination: str
) -> None:
    project = written(capsys, tmp_path / "project", combination, agent=False)

    for name, text in adr_files(project).items():
        assert "\n## Contexte\n" in text and "\n## Conséquences\n" in text, name
        for section in AGENT_SECTIONS:
            assert text.count(begin_marker(section)) == 1, (name, section)
            assert agent_text(text, section).strip() == "", (name, section)


@pytest.mark.parametrize("combination", COMBINATIONS)
def test_no_name_of_the_team_of_celian_and_no_em_dash_in_the_adr(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, combination: str
) -> None:
    project = written(capsys, tmp_path / "project", combination, agent=False)

    for name, text in adr_files(project).items():
        assert not INTERNAL.search(text), (name, INTERNAL.search(text))
        assert EM_DASH not in text, name
        assert text.endswith("\n") and not text.endswith("\n\n"), name
        assert not any(line != line.rstrip() for line in text.splitlines()), name


def test_a_new_run_keeps_the_text_of_the_agent_and_restores_the_facts(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = written(capsys, tmp_path / "project", "both-standard")
    path = project / ADR_DIR / HOSTING_ADR["database"]
    filled = path.read_text(encoding="utf-8")
    path.write_text(filled.replace("Apache-2.0", "MIT"), encoding="utf-8")

    result = adr_write(capsys, project)

    assert result.code == 0, result.err
    assert path.read_text(encoding="utf-8") == filled
    assert "Contexte écrit par l'agent" in agent_text(filled, "context")


def test_adr_write_writes_only_under_docs_adr(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = make_project(tmp_path / "project", "both-standard")
    before = tree(project)

    assert adr_write(capsys, project).code == 0

    after = tree(project)
    assert {key: value for key, value in after.items() if not key.startswith("docs/adr/")} == before
    assert sorted(key for key in after if key.startswith("docs/")) == [
        f"docs/adr/{name}" for name in EXPECTED["both-standard"]
    ]


def test_adr_write_never_writes_through_a_link(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = make_project(tmp_path / "project", "local-lite")
    outside = tmp_path / "outside.md"
    outside.write_text("keep\n", encoding="utf-8")
    (project / ADR_DIR).mkdir(parents=True)
    link = project / ADR_DIR / TARGETS_ADR
    link.symlink_to(outside)

    result = adr_write(capsys, project)

    assert result.code == 1
    assert TARGETS_ADR in result.err
    assert outside.read_text(encoding="utf-8") == "keep\n"
    assert link.is_symlink()


def test_adr_write_refuses_a_docs_folder_that_is_a_link(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = make_project(tmp_path / "project", "local-lite")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (project / "docs").symlink_to(elsewhere)

    result = adr_write(capsys, project)

    assert result.code == 2
    assert list(elsewhere.iterdir()) == []


def test_adr_write_without_the_lock_is_a_code_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = make_project(tmp_path / "project", "gcp-only")
    (project / LOCK_FILE).unlink()

    result = adr_write(capsys, project)

    assert result.code == 2
    assert LOCK_FILE in result.err
    assert not (project / "docs").exists()


def test_adr_write_with_another_catalog_than_the_lock_is_a_code_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = make_project(tmp_path / "project", "gcp-only")
    other = build_catalog(tmp_path / "catalog", "unchanged")

    result = adr_write(capsys, project, "--catalog", str(other))

    assert result.code == 2
    assert LOCK_FILE in result.err and "catalog" in result.err
    assert not (project / "docs").exists()


def test_adr_write_with_a_refused_spec_is_a_code_1(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = make_project(tmp_path / "project", "gcp-only")
    spec = project / SPEC_COPY
    spec.write_text(spec.read_text(encoding="utf-8").replace("targets: [gcp]", "targets: [aws]"), "utf-8")

    result = adr_write(capsys, project)

    assert result.code == 1
    assert not (project / "docs").exists()


def test_the_marked_lines_survive_a_heading_written_by_the_agent(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = written(capsys, tmp_path / "project", "local-standard", agent=False)
    texts = {"context": "### Ce qui a pesé\n\nLe client exige un poste autonome.", "consequences": "Aucune."}
    write_agent_text(project, texts)
    filled = adr_files(project)

    assert adr_write(capsys, project).code == 0

    assert adr_files(project) == filled
