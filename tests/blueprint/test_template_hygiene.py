"""Hygiene of the blueprint templates (spec 002, T064; FR-009, FR-010; RS-02; ADR-002, condition 6; S23).

Part 1 runs each rule on the real blueprint and on the real `copier.yml`.
Part 2 runs each rule on a small broken tree, so that a rule that stops
failing is noticed.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from hygiene_support import (
    all_problems,
    digest_problems,
    execution_problems,
    name_problems,
    syntax_problems,
)
from inventory_support import REPO_ROOT

BLUEPRINT = REPO_ROOT / "blueprints" / "saas-b2b"
COPIER = REPO_ROOT / "copier.yml"
DIGEST = "@sha256:" + "a" * 64


def _none(problems: list[str]) -> None:
    assert problems == [], "\n".join(problems[:40]) + f"\n({len(problems)} in all)"


def _config() -> str:
    assert COPIER.is_file(), "copier.yml is missing at the root of the repository"
    return COPIER.read_text(encoding="utf-8")


# Part 1: the real blueprint.


def test_copier_yml_names_the_blueprint_folder_and_runs_nothing() -> None:
    config = yaml.safe_load(_config())
    assert config["_subdirectory"] == "blueprints/saas-b2b"
    assert not ({"_tasks", "_migrations", "_jinja_extensions"} & set(config))


def test_the_phase_0_folders_are_gone() -> None:
    assert [name for name in ("common", "local", "gcp") if (BLUEPRINT / name).exists()] == []


def test_the_answers_file_template_exists() -> None:
    assert (BLUEPRINT / "{{_copier_conf.answers_file}}.jinja").is_file()


def test_every_template_holds_a_variable_or_a_condition() -> None:
    _none(syntax_problems(BLUEPRINT))


def test_the_suffix_stays_out_of_the_conditions_and_the_folders() -> None:
    _none(name_problems(BLUEPRINT))


def test_nothing_executable_in_copier_yml_or_the_templates() -> None:
    _none(execution_problems(_config(), BLUEPRINT))


def test_no_template_holds_an_image_digest() -> None:
    _none(digest_problems(BLUEPRINT))


# Part 2: each rule fails on a broken tree.


def _write(root: Path, name: str, text: str = "{{ project_name }}\n") -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_a_template_without_syntax_is_reported(tmp_path: Path) -> None:
    _write(tmp_path, "plain.txt.jinja", "no variable here\n")
    _write(tmp_path, "good.txt.jinja")
    assert syntax_problems(tmp_path) == ["plain.txt.jinja: a .jinja file holds no variable and no condition"]


def test_a_condition_alone_is_enough(tmp_path: Path) -> None:
    _write(tmp_path, "cond.txt.jinja", "{% if 'gcp' in targets %}x{% endif %}\n")
    assert syntax_problems(tmp_path) == []


def test_the_suffix_inside_a_condition_of_a_name_is_reported(tmp_path: Path) -> None:
    _write(tmp_path, "{% if 'gcp' in targets %}gcp.yml.jinja{% endif %}", "x\n")
    assert len(name_problems(tmp_path)) == 1


def test_a_folder_with_the_suffix_is_reported(tmp_path: Path) -> None:
    _write(tmp_path, "folder.jinja/file.txt", "x\n")
    assert any("folder" in problem for problem in name_problems(tmp_path))


def test_a_conditional_folder_without_the_suffix_is_fine(tmp_path: Path) -> None:
    _write(tmp_path, "{% if 'gcp' in targets %}gcp{% endif %}/main.tf", "x\n")
    _write(tmp_path, "{{_copier_conf.answers_file}}.jinja", "{{ _copier_answers }}\n")
    assert name_problems(tmp_path) == []


@pytest.mark.parametrize("key", ["_tasks", "_migrations", "_jinja_extensions"])
def test_an_executable_key_is_reported_in_the_config_and_in_a_template(tmp_path: Path, key: str) -> None:
    assert execution_problems(f"{key}:\n  - x\n", tmp_path) == [f"copier.yml names {key}"]
    _write(tmp_path, "a.txt.jinja", f"{{{{ x }}}} {key}\n")
    assert execution_problems("project_name:\n  type: str\n", tmp_path) == [f"a.txt.jinja names {key}"]


def test_a_longer_name_that_contains_a_key_is_not_reported(tmp_path: Path) -> None:
    _write(tmp_path, "a.txt.jinja", "{{ x }} my_tasks_list\n")
    assert execution_problems("project_name:\n  type: str\n", tmp_path) == []


def test_the_suffix_key_and_include_are_reported(tmp_path: Path) -> None:
    assert execution_problems("_templates_suffix: .tpl\n", tmp_path) == ["copier.yml sets _templates_suffix"]
    assert execution_problems("a: !include other.yml\n", tmp_path) == ["copier.yml uses !include"]


def test_a_digest_in_a_template_is_reported_and_in_a_plain_file_is_not(tmp_path: Path) -> None:
    _write(tmp_path, "image.yaml.jinja", f"{{{{ project_name }}}} x{DIGEST}\n")
    _write(tmp_path, "plain.yaml", f"x{DIGEST}\n")
    assert digest_problems(tmp_path) == ["image.yaml.jinja: a .jinja file holds an image digest"]


def test_all_problems_gathers_every_rule(tmp_path: Path) -> None:
    _write(tmp_path, "plain.txt.jinja", f"x{DIGEST} _tasks\n")
    assert len(all_problems("", tmp_path)) == 3
