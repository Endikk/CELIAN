"""The reading of a blueprint `copier.yml` for the guards (spec 002; ADR-002, condition 6).

The file is composed by the strict loader, never constructed, and the node
tree is checked: a key written with an escape, or a tag set by a `%TAG`
directive, escapes a search in the raw text but not this reading.
"""

from __future__ import annotations

import pytest
from celian.copier_config import ALLOWED_KEYS, read_config, special_entries

PLAIN = "_subdirectory: blueprints/saas-b2b\n_skip_if_exists:\n  - /README.md\nname:\n  type: str\n"


def test_the_allowed_keys_are_the_two_of_the_root_copier_yml() -> None:
    assert ALLOWED_KEYS == frozenset({"_subdirectory", "_skip_if_exists"})


def test_a_plain_config_has_no_problem_and_names_its_subdirectory() -> None:
    config = read_config(PLAIN)

    assert config.problems == ()
    assert config.subdirectory == "blueprints/saas-b2b"


def test_without_a_subdirectory_the_folder_is_the_root() -> None:
    assert read_config("name:\n  type: str\n").subdirectory == "."


def test_the_subdirectory_is_read_in_the_tree_even_when_its_key_is_escaped() -> None:
    config = read_config('"\\x5fsubdirectory": other/folder/\n')

    assert config.subdirectory == "other/folder"
    assert config.problems == ()


@pytest.mark.parametrize(
    "text",
    ["_tasks:\n  - echo\n", '"\\x5ftasks":\n  - echo\n', "'_tasks':\n  - echo\n", '"\\u005fmigrations": []\n'],
    ids=["plain", "double-quoted-escape", "single-quoted", "unicode-escape"],
)
def test_an_executable_key_is_refused_however_it_is_written(text: str) -> None:
    config = read_config(text)

    assert len(config.problems) == 1
    assert config.problems[0].startswith("sets _")


@pytest.mark.parametrize("key", ["_templates_suffix", "_jinja_extensions", "_envops", "_exclude", "_answers_file"])
def test_any_other_underscore_key_is_refused(key: str) -> None:
    assert read_config(f"{key}: x\n").problems == (f"sets {key}",)


def test_a_key_that_only_starts_like_an_option_is_kept() -> None:
    assert read_config("my_tasks:\n  type: str\n").problems == ()


def test_a_nested_underscore_key_is_not_a_top_level_option() -> None:
    assert read_config("name:\n  _tasks: nope\n").problems == ()


def test_an_include_tag_is_refused() -> None:
    config = read_config("more: !include more.yml\n")

    assert config.problems == ("uses the tag !include",)


def test_a_tag_set_by_a_tag_directive_is_refused() -> None:
    text = "%TAG !e! tag:example.com,2000:\n---\nmore: !e!include more.yml\n"

    assert read_config(text).problems == ("uses the tag tag:example.com,2000:include",)


def test_a_standard_tag_is_allowed() -> None:
    assert read_config("name: !!str 12\nflag: !!bool 'yes'\n").problems == ()


def test_a_merge_key_cannot_bring_an_option_in() -> None:
    text = "base: &base\n  _tasks:\n    - echo\n<<: *base\n"

    problems = read_config(text).problems

    assert problems
    assert any("yaml-merge-key" in problem or "yaml-alias" in problem for problem in problems)


def test_a_duplicate_key_is_refused() -> None:
    assert read_config("a: 1\na: 2\n").problems


def test_a_document_that_is_not_a_mapping_is_refused() -> None:
    assert read_config("- a\n- b\n").problems == ("is not a mapping at its top level",)


@pytest.mark.parametrize("text", ["", "---\n---\n", "a: 1\n---\nb: 2\n"], ids=["empty", "two-empty", "two-documents"])
def test_an_empty_or_multiple_document_is_refused(text: str) -> None:
    assert read_config(text).problems


def test_a_syntax_error_is_a_problem_not_an_exception() -> None:
    problems = read_config("a: [unclosed\n").problems

    assert len(problems) == 1
    assert "yaml-syntax" in problems[0]


def test_a_deep_document_is_a_problem_not_an_exception() -> None:
    problems = read_config("a: " + "[" * 5000 + "]" * 5000 + "\n").problems

    assert len(problems) == 1
    assert "yaml-depth" in problems[0]


def test_a_top_level_key_that_is_not_a_scalar_is_refused() -> None:
    assert read_config("? [a, b]\n: 1\n").problems == ("has a top-level key that is not a scalar",)


def test_special_entries_lists_the_links_and_the_submodules_of_a_listing() -> None:
    listing = (
        "100644 blob aaaa\ta.txt\0"
        "120000 blob bbbb\tlink\0"
        "160000 commit cccc\tsub module\0"
        "100755 blob dddd\tdir/with\ttab.sh\0"
        '120000 blob eeee\t"quoted\\303\\251"\0'
    )

    assert special_entries(listing) == [
        ("symbolic link", "link"),
        ("submodule", "sub module"),
        ("symbolic link", '"quoted\\303\\251"'),
    ]


@pytest.mark.parametrize(
    "text",
    [
        "a: !!python/object/apply:os.system ['echo x']\n",
        "a: !!python/name:os.system\n",
        "a: !!binary aGVsbG8=\n",
        "a: !!set {x}\n",
    ],
    ids=["python-apply", "python-name", "binary", "set"],
)
def test_a_yaml_tag_outside_the_closed_list_is_refused_and_named(text: str) -> None:
    problems = read_config(text).problems

    assert len(problems) == 1
    assert problems[0].startswith("uses the tag tag:yaml.org,2002:")


def test_the_tag_of_a_python_object_is_named_in_the_message() -> None:
    problems = read_config("a: !!python/object/apply:os.system ['echo x']\n").problems

    assert problems == ("uses the tag tag:yaml.org,2002:python/object/apply:os.system",)


def test_every_standard_tag_of_a_copier_yml_is_allowed() -> None:
    text = "a: 1\nb: 1.5\nc: true\nd: ~\ne: [x]\nf: {g: h}\ni: text\n"

    assert read_config(text).problems == ()


@pytest.mark.parametrize(
    "value",
    ["../x", "a/../b", "a/..", "..", "/etc", "\\etc", "C:\\x", "a\\..\\b"],
)
def test_a_subdirectory_that_escapes_or_is_absolute_is_refused(value: str) -> None:
    config = read_config(f"_subdirectory: '{value}'\n")

    assert len(config.problems) == 1
    assert config.problems[0].startswith("sets _subdirectory to ")
    assert config.subdirectory == "."


@pytest.mark.parametrize("text", ["_subdirectory: 5\n", "_subdirectory: true\n", "_subdirectory: ~\n"])
def test_a_subdirectory_that_is_not_a_string_is_refused(text: str) -> None:
    config = read_config(text)

    assert len(config.problems) == 1
    assert config.problems[0].startswith("sets _subdirectory to ")
    assert config.subdirectory == "."


def test_a_dotted_name_that_is_not_a_parent_segment_is_kept() -> None:
    config = read_config("_subdirectory: a/..b/c.d\n")

    assert config.problems == ()
    assert config.subdirectory == "a/..b/c.d"
