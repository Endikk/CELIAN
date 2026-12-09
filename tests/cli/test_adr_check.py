"""`celian adr-check`: each field has its ADR, each ADR its field, and the facts are those of the catalog (spec 004, T009; FR-013; SC-005; RS-06).

The check reads `celian.spec.yaml`, `celian.lock.yaml` and `docs/adr/ADR-*.md`
of the project (R3, section 4, D4). Codes (contracts/cli-plugin.md): 0 the
correspondence is complete, 1 a gap, one line per gap, 2 the environment. A
code 1 always names a file that the agent wrote or may fix, so the loop of
`celian check` can correct it (FR-010).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from adr_testing import (
    ADR_DIR,
    EXPECTED,
    HOSTING_ADR,
    LOCK_FILE,
    PROFILE_ADR,
    SPEC_COPY,
    TARGETS_ADR,
    adr_check,
    adr_files,
    findings,
    options_of,
    rules,
    spec_data,
    tree,
    write_agent_text,
    written,
)
from celian_catalog_testing import build_catalog

COMBINATIONS = tuple(EXPECTED)
EXTRA_ADR = "ADR-007-extra.md"


def _adr(project: Path, name: str) -> Path:
    return project / ADR_DIR / name


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, old
    path.write_text(text.replace(old, new), encoding="utf-8")


def _extra_adr(project: Path, fields: list[str]) -> None:
    listed = "".join(f"  - {field}\n" for field in fields)
    text = f"---\nspec_fields:\n{listed}---\n\n# ADR-007. Note de l'agent\n\nTexte.\n"
    _adr(project, EXTRA_ADR).write_text(text, encoding="utf-8")


@pytest.mark.parametrize("combination", COMBINATIONS)
def test_adr_check_passes_when_the_adr_match_the_spec_and_the_catalog(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, combination: str
) -> None:
    project = written(capsys, tmp_path / "project", combination)

    result = adr_check(capsys, project)

    assert result.code == 0, result.err
    assert result.err == ""
    assert result.out.rstrip().splitlines()[-1].startswith("ok: ")


@pytest.mark.parametrize("combination", ("local-lite", "gcp-only"))
def test_adr_check_asks_for_the_context_and_the_consequences(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, combination: str
) -> None:
    project = written(capsys, tmp_path / "project", combination, agent=False)

    result = adr_check(capsys, project)

    assert result.code == 1
    assert rules(result.err) == {"adr-text"}
    assert len(findings(result.err)) == 2 * len(EXPECTED[combination])


def test_a_field_without_adr_is_a_code_1(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = written(capsys, tmp_path / "project", "both-standard")
    _adr(project, HOSTING_ADR["cache"]).unlink()

    result = adr_check(capsys, project)

    assert result.code == 1
    missing = [one for one in findings(result.err) if one["rule"] == "adr-missing"]
    assert [one["path"] for one in missing] == ["/hosting/cache"]
    assert HOSTING_ADR["cache"] in result.err


def test_a_project_without_any_adr_misses_every_field(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = written(capsys, tmp_path / "project", "local-standard")
    for path in (project / ADR_DIR).iterdir():
        path.unlink()

    result = adr_check(capsys, project)

    assert result.code == 1
    assert sorted(one["path"] for one in findings(result.err)) == ["/profile", "/targets"]


def test_an_adr_without_a_field_of_the_spec_is_a_code_1(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = written(capsys, tmp_path / "project", "both-standard")
    _extra_adr(project, ["/project/name"])

    result = adr_check(capsys, project)

    assert result.code == 1
    assert "adr-field" in rules(result.err)
    assert any(one["path"] == "/project/name" for one in findings(result.err))


@pytest.mark.parametrize(
    "text",
    (
        "# ADR-007. Sans en-tête\n",
        "---\nspec_fields: []\n---\n\n# ADR-007. Vide\n",
        "---\nspec_fields: [/targets, /targets]\n---\n\n# ADR-007. Doublon\n",
        "---\nspec_fields: [/targets]\nother: 1\n---\n\n# ADR-007. Clé inconnue\n",
        "---\nspec_fields: &a [/targets]\ncopy: *a\n---\n\n# ADR-007. Alias\n",
    ),
)
def test_an_adr_whose_header_names_no_field_is_a_code_1(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, text: str
) -> None:
    project = written(capsys, tmp_path / "project", "local-lite")
    _adr(project, EXTRA_ADR).write_text(text, encoding="utf-8")

    result = adr_check(capsys, project)

    assert result.code == 1
    assert "adr-header" in rules(result.err)
    assert EXTRA_ADR in result.err


def test_a_hosting_adr_in_a_project_without_gcp_is_a_code_1(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    on_gcp = written(capsys, tmp_path / "gcp", "gcp-only")
    project = written(capsys, tmp_path / "local", "local-standard")
    name = HOSTING_ADR["database"]
    _adr(project, name).write_bytes(_adr(on_gcp, name).read_bytes())

    result = adr_check(capsys, project)

    assert result.code == 1
    assert [(one["rule"], one["path"]) for one in findings(result.err)] == [
        ("adr-field", "/hosting/database")
    ]


def test_a_field_named_by_two_adr_is_a_code_1(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = written(capsys, tmp_path / "project", "local-standard")
    _extra_adr(project, ["/profile"])

    result = adr_check(capsys, project)

    assert result.code == 1
    duplicate = [one for one in findings(result.err) if one["rule"] == "adr-duplicate"]
    assert [one["path"] for one in duplicate] == ["/profile"]
    assert EXTRA_ADR in duplicate[0].group(0) and PROFILE_ADR in duplicate[0].group(0)


def test_a_renamed_adr_is_a_code_1(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    project = written(capsys, tmp_path / "project", "gcp-only")
    _adr(project, HOSTING_ADR["gateway"]).rename(_adr(project, "ADR-005-entree.md"))

    result = adr_check(capsys, project)

    assert result.code == 1
    assert "adr-name" in rules(result.err)
    assert HOSTING_ADR["gateway"] in result.err


def test_a_reason_written_again_is_a_code_1(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = written(capsys, tmp_path / "project", "both-standard")
    reason = spec_data("both-standard")["hosting"]["database"]["reason"]
    _edit(_adr(project, HOSTING_ADR["database"]), f"> {reason}\n", "> Une raison plus convaincante.\n")

    result = adr_check(capsys, project)

    assert result.code == 1
    assert [(one["rule"], one["path"]) for one in findings(result.err)] == [
        ("adr-reason", "/hosting/database")
    ]


def test_a_reason_changed_in_the_spec_after_the_adr_is_a_code_1(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = written(capsys, tmp_path / "project", "gcp-only")
    _edit(
        project / SPEC_COPY,
        "  cache:\n    mode: managed\n    reason: Seule option couverte par la matrice.",
        "  cache:\n    mode: managed\n    reason: Même moteur que sur le PC.",
    )

    result = adr_check(capsys, project)

    assert result.code == 1
    assert [(one["rule"], one["path"]) for one in findings(result.err)] == [
        ("adr-reason", "/hosting/cache")
    ]


def test_a_changed_license_is_a_code_1(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    project = written(capsys, tmp_path / "project", "both-standard")
    _edit(_adr(project, HOSTING_ADR["database"]), "Apache-2.0", "MIT")

    result = adr_check(capsys, project)

    assert result.code == 1
    assert rules(result.err) == {"adr-facts"}
    assert {one["file"] for one in findings(result.err)} == {f"docs/adr/{HOSTING_ADR['database']}"}


def test_a_changed_verification_date_is_a_code_1(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = written(capsys, tmp_path / "project", "local-lite")
    verified = options_of("kubernetes-cluster", "gcp")[0]["verified_on"]
    _edit(_adr(project, TARGETS_ADR), f"| {verified} |", "| 2099-01-01 |")

    result = adr_check(capsys, project)

    assert result.code == 1
    assert rules(result.err) == {"adr-facts"}


def test_a_changed_source_is_a_code_1(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    project = written(capsys, tmp_path / "project", "gcp-only")
    url = options_of("secrets", "gcp")[0]["sources"][0]["url"]
    _edit(_adr(project, HOSTING_ADR["secrets"]), url, "https://example.invalid/")

    result = adr_check(capsys, project)

    assert result.code == 1
    assert rules(result.err) == {"adr-facts"}


def test_text_outside_the_marked_lines_is_a_code_1(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = written(capsys, tmp_path / "project", "local-lite")
    _edit(_adr(project, PROFILE_ADR), "## Contexte\n\n", "## Contexte\n\nHors des marques.\n\n")

    result = adr_check(capsys, project)

    assert result.code == 1
    assert rules(result.err) == {"adr-layout"}


def test_a_removed_marked_line_is_a_code_1(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = written(capsys, tmp_path / "project", "local-lite")
    _edit(_adr(project, TARGETS_ADR), "<!-- celian:agent consequences -->\n", "")

    result = adr_check(capsys, project)

    assert result.code == 1
    assert rules(result.err) == {"adr-markers"}


def test_the_agent_may_write_markdown_inside_its_sections(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = written(capsys, tmp_path / "project", "both-lite", agent=False)
    texts = {
        "context": "### Ce qui a pesé\n\n- Une équipe de deux personnes.\n- Un client en Europe.",
        "consequences": "Positives :\n\n1. Rien à exploiter.\n\nNégatives :\n\n1. Dépendance au fournisseur.",
    }
    write_agent_text(project, texts)

    assert adr_check(capsys, project).code == 0


def test_adr_check_writes_nothing(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    project = written(capsys, tmp_path / "project", "both-standard")
    _adr(project, HOSTING_ADR["cache"]).unlink()
    before = tree(project)

    adr_check(capsys, project)

    assert tree(project) == before


def test_adr_check_with_another_catalog_than_the_lock_is_a_code_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = written(capsys, tmp_path / "project", "gcp-only")
    other = build_catalog(tmp_path / "catalog", "unchanged")

    result = adr_check(capsys, project, "--catalog", str(other))

    assert result.code == 2
    assert LOCK_FILE in result.err


def test_adr_check_of_a_folder_without_the_spec_is_a_code_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = written(capsys, tmp_path / "project", "local-lite")
    (project / SPEC_COPY).unlink()

    result = adr_check(capsys, project)

    assert result.code == 2
    assert SPEC_COPY in result.err


def test_an_adr_that_is_a_link_is_a_code_1(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    project = written(capsys, tmp_path / "project", "local-lite")
    target = _adr(project, PROFILE_ADR)
    outside = tmp_path / "outside.md"
    outside.write_bytes(target.read_bytes())
    target.unlink()
    target.symlink_to(outside)

    result = adr_check(capsys, project)

    assert result.code == 1
    assert "adr-file" in rules(result.err)
    # S47-9: the tech lead removes it; the agent that reads the finding does not.
    assert "remove it yourself" in result.err


def test_every_line_names_the_file_the_field_and_the_rule(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    project = written(capsys, tmp_path / "project", "both-standard")
    _adr(project, HOSTING_ADR["secrets"]).unlink()
    _extra_adr(project, ["/components/cache"])
    _edit(_adr(project, TARGETS_ADR), "Local et GCP", "Local, GCP")

    result = adr_check(capsys, project)

    assert result.code == 1
    found = findings(result.err)
    assert len(found) == len(result.err.splitlines())
    assert {one["rule"] for one in found} >= {"adr-missing", "adr-field"}
    assert all(one["file"].startswith("docs/adr") for one in found)
    assert adr_files(project)
