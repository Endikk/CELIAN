"""Hygiene of the blueprint templates (spec 002, T064; FR-009, FR-010; RS-02; ADR-002, condition 6; S23).

Part 1 runs each rule on the real blueprint and on the real `copier.yml`.
Part 2 runs each rule on a small broken tree, so that a rule that stops
failing is noticed.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from celian.gitrun import run_git
from hygiene_support import (
    ALLOWED_DIGEST_LINES,
    all_problems,
    digest_problems,
    execution_problems,
    name_problems,
    special_entry_problems,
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
    assert execution_problems(f"{key}:\n  - x\n", tmp_path) == [f"copier.yml sets {key}"]
    _write(tmp_path, "a.txt.jinja", f"{{{{ x }}}} {key}\n")
    assert execution_problems("project_name:\n  type: str\n", tmp_path) == [f"a.txt.jinja names {key}"]


def test_a_longer_name_that_contains_a_key_is_not_reported(tmp_path: Path) -> None:
    _write(tmp_path, "a.txt.jinja", "{{ x }} my_tasks_list\n")
    assert execution_problems("project_name:\n  type: str\n", tmp_path) == []


def test_the_suffix_key_and_include_are_reported(tmp_path: Path) -> None:
    assert execution_problems("_templates_suffix: .tpl\n", tmp_path) == ["copier.yml sets _templates_suffix"]
    assert execution_problems("a: !include other.yml\n", tmp_path) == ["copier.yml uses the tag !include"]


def test_a_digest_in_a_template_is_reported_and_in_a_plain_file_is_not(tmp_path: Path) -> None:
    _write(tmp_path, "image.yaml.jinja", f"{{{{ project_name }}}} x{DIGEST}\n")
    _write(tmp_path, "plain.yaml", f"x{DIGEST}\n")
    assert digest_problems(tmp_path) == ["image.yaml.jinja: a .jinja file holds an image digest"]


def test_all_problems_gathers_every_rule(tmp_path: Path) -> None:
    _write(tmp_path, "plain.txt.jinja", f"x{DIGEST} _tasks\n")
    assert len(all_problems("project_name:\n  type: str\n", tmp_path)) == 3


# Part 3: what a search in the raw text of copier.yml misses.


@pytest.mark.parametrize(
    "config",
    ['"\\x5ftasks":\n  - echo\n', '"\\u005fmigrations": []\n', "'_jinja_extensions': [x]\n", "_envops: {}\n"],
    ids=["hex-escape", "unicode-escape", "single-quoted", "other-option"],
)
def test_an_option_written_with_an_escape_or_outside_the_white_list_is_reported(
    tmp_path: Path, config: str
) -> None:
    problems = execution_problems(config, tmp_path)

    assert len(problems) == 1
    assert problems[0].startswith("copier.yml sets _")


def test_a_tag_set_by_a_tag_directive_is_reported(tmp_path: Path) -> None:
    config = "%TAG !e! tag:example.com,2000:\n---\nmore: !e!include other.yml\n"

    assert execution_problems(config, tmp_path) == ["copier.yml uses the tag tag:example.com,2000:include"]


def test_an_unreadable_copier_yml_is_reported(tmp_path: Path) -> None:
    problems = execution_problems("a: [unclosed\n", tmp_path)

    assert len(problems) == 1
    assert "yaml-syntax" in problems[0]


def _repository(root: Path) -> None:
    run_git(root, "init", "-q", "-b", "main")
    run_git(root, "config", "user.email", "test@example.invalid")
    run_git(root, "config", "user.name", "test")


def test_a_link_and_a_submodule_in_the_index_are_reported(tmp_path: Path) -> None:
    _repository(tmp_path)
    _write(tmp_path, "blueprint/ok.txt", "x\n")
    (tmp_path / "blueprint" / "link.txt").symlink_to("/etc/hostname")
    run_git(tmp_path, "add", "-A")
    run_git(tmp_path, "update-index", "--add", "--cacheinfo", f"160000,{'a' * 40},blueprint/vendored")

    assert special_entry_problems(tmp_path, "blueprint") == [
        "blueprint/link.txt: a symbolic link (ADR-002, condition 6)",
        "blueprint/vendored: a submodule (ADR-002, condition 6)",
    ]


def test_a_link_outside_the_folder_is_not_reported(tmp_path: Path) -> None:
    _repository(tmp_path)
    _write(tmp_path, "blueprint/ok.txt", "x\n")
    (tmp_path / "elsewhere").symlink_to("blueprint")
    run_git(tmp_path, "add", "-A")

    assert special_entry_problems(tmp_path, "blueprint") == []


def test_the_real_blueprint_holds_no_link_and_no_submodule() -> None:
    _none(special_entry_problems(REPO_ROOT, "blueprints/saas-b2b"))


def test_a_digest_without_the_at_sign_is_reported(tmp_path: Path) -> None:
    _write(tmp_path, "data.rego.jinja", '{{ project_name }} {"digest": "sha256:' + "b" * 64 + '"}\n')

    assert digest_problems(tmp_path) == ["data.rego.jinja: a .jinja file holds an image digest"]


def test_a_short_hash_is_not_a_digest(tmp_path: Path) -> None:
    _write(tmp_path, "data.rego.jinja", '{{ project_name }} {"digest": "sha256:abc"}\n')

    assert digest_problems(tmp_path) == []


def test_the_two_named_test_inputs_are_allowed_and_no_other_line_is(tmp_path: Path) -> None:
    name = "policy/kustomize_sources_test.rego.jinja"
    allowed = sorted(line for path, line in ALLOWED_DIGEST_LINES if path == name)
    assert len(allowed) == 2
    _write(tmp_path, name, "{{ project_name }}\n" + "\n".join(f"\t{line}  " for line in allowed) + "\n")
    _write(tmp_path, "policy/other.rego.jinja", "{{ project_name }}\n" + allowed[0] + "\n")

    assert digest_problems(tmp_path) == ["policy/other.rego.jinja: a .jinja file holds an image digest"]
    _write(tmp_path, name, "{{ project_name }}\n" + allowed[0] + "\n" + 'x := "sha256:' + "c" * 64 + '"\n')
    assert digest_problems(tmp_path) == [
        "policy/kustomize_sources_test.rego.jinja: a .jinja file holds an image digest",
        "policy/other.rego.jinja: a .jinja file holds an image digest",
    ]
