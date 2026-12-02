"""The strict YAML loader of the CLI (spec 002, T022; FR-004; ADR-001, condition 1; RS-07).

Each refusal comes with the key or the line at fault, and nothing in the file
is ever constructed or executed. The loader reads at most MAX_BYTES bytes.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from celian.findings import Severity
from celian.strict_yaml import MAX_BYTES, load_spec

DOCUMENT = "name: demo\nitems:\n  - one\n  - two\n"


def _load(tmp_path: Path, content: str | bytes, name: str = "spec.yaml"):  # noqa: ANN202
    path = tmp_path / name
    if isinstance(content, str):
        path.write_text(content, encoding="utf-8")
    else:
        path.write_bytes(content)
    return load_spec(path, name)


def _problems(loaded) -> list[tuple[str, str]]:  # noqa: ANN001
    return [(finding.path, finding.rule) for finding in loaded.findings]


def test_a_plain_document_is_loaded_without_findings(tmp_path: Path) -> None:
    loaded = _load(tmp_path, DOCUMENT)

    assert loaded.findings == ()
    assert loaded.data == {"name": "demo", "items": ["one", "two"]}


def test_a_duplicate_key_is_refused_with_both_lines(tmp_path: Path) -> None:
    loaded = _load(tmp_path, "a: 1\nb: 2\na: 3\n")

    assert _problems(loaded) == [("/a", "duplicate-key")]
    assert loaded.findings[0].message == "duplicate key 'a' on line 3, first on line 1"
    assert loaded.data is None


def test_a_nested_duplicate_key_is_refused_with_its_path(tmp_path: Path) -> None:
    loaded = _load(tmp_path, "outer:\n  inner: 1\n  inner: 2\n")

    assert _problems(loaded) == [("/outer/inner", "duplicate-key")]


def test_an_alias_is_refused_and_not_expanded(tmp_path: Path) -> None:
    loaded = _load(tmp_path, "a: &shared value\nb: *shared\n")

    assert _problems(loaded) == [("/b", "yaml-alias")]
    assert loaded.data is None


def test_nested_aliases_do_not_expand_into_a_huge_document(tmp_path: Path) -> None:
    text = (
        "a: &a [x, x, x, x, x, x, x, x, x]\n"
        "b: &b [*a, *a, *a, *a, *a, *a, *a, *a, *a]\n"
        "c: &c [*b, *b, *b, *b, *b, *b, *b, *b, *b]\n"
        "d: [*c, *c, *c, *c, *c, *c, *c, *c, *c]\n"
    )

    loaded = _load(tmp_path, text)

    assert loaded.data is None
    assert {rule for _, rule in _problems(loaded)} == {"yaml-alias"}


def test_a_merge_key_is_refused(tmp_path: Path) -> None:
    loaded = _load(tmp_path, "base: {a: 1}\nchild:\n  <<: {a: 2}\n")

    assert _problems(loaded) == [("/child/<<", "yaml-merge-key")]


@pytest.mark.parametrize(
    "tag",
    ["!!python/object/apply:pathlib.Path.touch", "!!python/name:os.system"],
    ids=["object-apply", "name"],
)
def test_a_python_tag_is_refused_and_never_constructed(tmp_path: Path, tag: str) -> None:
    marker = tmp_path / "constructed"
    text = f"a: {tag}\n  - !!python/object/apply:pathlib.Path ['{marker}']\n"

    loaded = _load(tmp_path, text)

    assert _problems(loaded) == [("/", "yaml-syntax")]
    assert not marker.exists()


def test_a_syntax_error_names_its_line(tmp_path: Path) -> None:
    loaded = _load(tmp_path, "a: [unclosed\n")

    assert _problems(loaded) == [("/", "yaml-syntax")]
    assert "line" in loaded.findings[0].message


def test_a_string_that_ends_with_a_line_break_is_refused(tmp_path: Path) -> None:
    loaded = _load(tmp_path, "reason: |\n  one line\n")

    assert _problems(loaded) == [("/reason", "trailing-newline")]


def test_a_trailing_line_break_deep_in_a_list_is_found(tmp_path: Path) -> None:
    loaded = _load(tmp_path, "a:\n  - fine\n  - |\n    broken\n")

    assert _problems(loaded) == [("/a/1", "trailing-newline")]


def test_a_block_that_strips_its_final_break_is_accepted(tmp_path: Path) -> None:
    loaded = _load(tmp_path, "reason: |-\n  one line\n")

    assert loaded.findings == ()
    assert loaded.data == {"reason": "one line"}


def test_a_file_that_is_not_utf8_is_refused(tmp_path: Path) -> None:
    loaded = _load(tmp_path, DOCUMENT.encode("utf-16"))

    assert _problems(loaded) == [("/", "file-encoding")]
    assert "UTF-8" in loaded.findings[0].message


def test_a_file_of_the_maximum_size_is_read(tmp_path: Path) -> None:
    body = b"a: 1\n"
    padding = b"#" * (MAX_BYTES - len(body) - 1) + b"\n"

    loaded = _load(tmp_path, body + padding)

    assert loaded.findings == ()
    assert loaded.data == {"a": 1}


def test_a_file_one_byte_over_the_maximum_is_refused(tmp_path: Path) -> None:
    body = b"a: 1\n"
    padding = b"#" * (MAX_BYTES - len(body)) + b"\n"

    loaded = _load(tmp_path, body + padding)

    assert _problems(loaded) == [("/", "file-size")]
    assert str(MAX_BYTES) in loaded.findings[0].message


def test_the_maximum_is_64_kib_as_the_contract_says() -> None:
    assert MAX_BYTES == 64 * 1024


@pytest.mark.parametrize("content", ["", "\n\n", "# only a comment\n"], ids=["empty", "blank", "comment"])
def test_a_document_without_content_is_refused(tmp_path: Path, content: str) -> None:
    loaded = _load(tmp_path, content)

    assert _problems(loaded) == [("/", "empty-document")]


def test_several_documents_are_refused(tmp_path: Path) -> None:
    loaded = _load(tmp_path, "a: 1\n---\nb: 2\n")

    assert _problems(loaded) == [("/", "multiple-documents")]
    assert loaded.data is None


def test_a_missing_file_is_a_finding_not_an_exception(tmp_path: Path) -> None:
    loaded = load_spec(tmp_path / "absent.yaml", "absent.yaml")

    assert _problems(loaded) == [("/", "file-read")]


def test_every_finding_is_an_error_with_the_shown_file_name(tmp_path: Path) -> None:
    loaded = _load(tmp_path, "a: 1\na: 2\n", name="mine.yaml")

    assert all(f.severity is Severity.ERROR and f.file == "mine.yaml" for f in loaded.findings)
    assert loaded.findings[0].render() == (
        "error: mine.yaml: /a: [duplicate-key] duplicate key 'a' on line 2, first on line 1"
    )


def test_a_deeply_nested_document_is_a_finding_not_a_traceback(tmp_path: Path) -> None:
    depth = 5000

    loaded = _load(tmp_path, "[" * depth + "]" * depth + "\n")

    assert loaded.data is None
    assert _problems(loaded) == [("/", "yaml-depth")]
    assert "nested" in loaded.findings[0].message
