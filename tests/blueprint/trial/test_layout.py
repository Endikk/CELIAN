"""Layout trial of the blueprint (spec 002, T009; FR-009, FR-012; RS-01, RS-02; H3; ADR-002).

A copier.yml at the root with `_subdirectory` renders the sub-folder only.
Folders named by a condition exist or vanish with the targets. A file without
the `.jinja` suffix is copied as is, a `.jinja` file can hide foreign syntax
in a raw block, and a suffixed file hides its plain neighbour.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from trial_support import BASE_DATA, EXPECTED, FIXTURE, TemplateRepo

ANSWERS = ".copier-answers.yml"
OUTSIDE_THE_SUBDIRECTORY = ("docs", "specs", "blueprints", "copier.yml", "outside.md")
CONDITIONAL_FOLDERS = ("local", "gcp")


def diff_trees(expected: Path, actual: Path, *excluded: str) -> subprocess.CompletedProcess[str]:
    command = ["diff", "-r"]
    for name in (ANSWERS, *excluded):
        command += ["-x", name]
    return subprocess.run(
        [*command, str(expected), str(actual)], capture_output=True, text=True, check=False
    )


def test_subdirectory_renders_the_sub_folder_and_nothing_else(
    template: TemplateRepo, render: Callable[..., Path], tmp_path: Path
) -> None:
    dst = render(template, tmp_path / "out")

    names = {child.name for child in dst.iterdir()}
    assert names.isdisjoint(OUTSIDE_THE_SUBDIRECTORY), names
    assert (dst / "README.md").is_file()


@pytest.mark.parametrize(
    "targets",
    [["local", "gcp"], ["local"], ["gcp"], []],
    ids=["both", "local-only", "gcp-only", "none"],
)
def test_condition_named_folder_exists_only_when_the_condition_holds(
    template: TemplateRepo,
    render: Callable[..., Path],
    tmp_path: Path,
    targets: list[str],
) -> None:
    dst = render(template, tmp_path / "out", data={**BASE_DATA, "targets": targets})

    absent = [name for name in CONDITIONAL_FOLDERS if name not in targets]
    for name in CONDITIONAL_FOLDERS:
        assert (dst / name).is_dir() is (name in targets), name
    diff = diff_trees(EXPECTED / "both", dst, *absent)
    assert diff.returncode == 0, diff.stdout


def test_rendering_matches_the_expected_tree(
    template: TemplateRepo, render: Callable[..., Path], tmp_path: Path
) -> None:
    dst = render(template, tmp_path / "out")

    diff = diff_trees(EXPECTED / "both", dst)
    assert diff.returncode == 0, diff.stdout


@pytest.mark.parametrize("name", ["Taskfile.yml", "pipeline.yml"])
def test_file_without_the_suffix_is_copied_byte_for_byte(
    template: TemplateRepo, render: Callable[..., Path], tmp_path: Path, name: str
) -> None:
    source = FIXTURE / "blueprints" / "mini" / name
    assert "{{" in source.read_text(encoding="utf-8")

    dst = render(template, tmp_path / "out")

    assert (dst / name).read_bytes() == source.read_bytes()


def test_raw_block_keeps_the_foreign_syntax_of_a_template(
    template: TemplateRepo, render: Callable[..., Path], tmp_path: Path
) -> None:
    dst = render(template, tmp_path / "out")

    assert (dst / "deploy.yml").read_text(encoding="utf-8") == (
        "name: demo\nref: ${{ github.ref }}\n"
    )


def test_suffixed_file_hides_its_plain_neighbour(
    template: TemplateRepo, render: Callable[..., Path], tmp_path: Path
) -> None:
    dst = render(template, tmp_path / "out")

    assert (dst / "both.txt").read_text(encoding="utf-8") == "rendered for demo\n"
    assert not (dst / "both.txt.jinja").exists()
