"""The CLI loader and the catalog loader refuse the same files (spec 002, T023; FR-004; RS-07; E4-1).

apps/cli/src/celian/strict_yaml.py repeats the logic of scripts/catalog/catalog_yaml.py:
the CLI ships as a package, the catalog check runs in a hook without it. This
test replays the structural refusal cases on both loaders so that the two do
not drift apart in silence.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from celian.strict_yaml import load_spec

REPO = Path(__file__).resolve().parents[2]
CATALOG_SCRIPTS = REPO / "scripts" / "catalog"
if str(CATALOG_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(CATALOG_SCRIPTS))

from catalog_yaml import load_entry, trailing_newline_findings  # noqa: E402

CATALOG_INVALID = REPO / "tests" / "catalog" / "invalid"
CATALOG_ROOT = "(root)"

# The CLI names "several documents" on its own; the catalog loader reports the
# PyYAML error. Both refuse: the paths agree, only this rule differs.
RULE_ALIASES = {("/", "multiple-documents"): ("(root)", "yaml-syntax")}

INLINE_CASES = {
    "duplicate-key": "id: one\nname: x\nid: two\n",
    "alias": "a: &shared value\nb: *shared\n",
    "merge-key": "base: {a: 1}\nchild:\n  <<: {a: 2}\n",
    "syntax": "id: [unclosed\n",
    "two-documents": "id: one\n---\nid: two\n",
    "python-tag": "id: !!python/object/apply:os.system ['true']\n",
    "trailing-newline": "reason: |\n  one line\n",
}


def _catalog_side(path: Path) -> list[tuple[str, str]]:
    loaded = load_entry(path, path.name)
    findings = list(loaded.findings)
    if not findings:
        findings = list(trailing_newline_findings(loaded.data, path.name))
    return sorted((finding.path, finding.rule) for finding in findings)


def _cli_side(path: Path) -> list[tuple[str, str]]:
    loaded = load_spec(path, path.name)
    return sorted((finding.path, finding.rule) for finding in loaded.findings)


def _as_catalog(problems: list[tuple[str, str]]) -> list[tuple[str, str]]:
    converted = []
    for path, rule in problems:
        converted.append(RULE_ALIASES.get((path, rule)) or (path.strip("/") or CATALOG_ROOT, rule))
    return sorted(converted)


def _structure_refusals() -> list[Path]:
    return [path for path in sorted(CATALOG_INVALID.glob("*.yaml")) if _catalog_side(path)]


def test_the_catalog_corpus_holds_structure_cases() -> None:
    names = {path.name for path in _structure_refusals()}

    assert "trailing-newline.yaml" in names


@pytest.mark.parametrize("path", _structure_refusals(), ids=lambda path: path.name)
def test_a_catalog_structure_refusal_is_refused_by_the_cli_loader(path: Path) -> None:
    assert _as_catalog(_cli_side(path)) == _catalog_side(path)


@pytest.mark.parametrize("name", sorted(INLINE_CASES))
def test_an_inline_case_is_refused_on_both_sides_at_the_same_place(
    name: str, tmp_path: Path
) -> None:
    path = tmp_path / f"{name}.yaml"
    path.write_text(INLINE_CASES[name], encoding="utf-8")

    assert _catalog_side(path), "the catalog loader accepts a case that it should refuse"
    assert _as_catalog(_cli_side(path)) == _catalog_side(path)


def test_a_file_that_is_not_utf8_is_refused_on_both_sides(tmp_path: Path) -> None:
    path = tmp_path / "utf16.yaml"
    path.write_bytes("id: one\n".encode("utf-16"))

    assert _as_catalog(_cli_side(path)) == _catalog_side(path) == [(CATALOG_ROOT, "file-encoding")]


@pytest.mark.parametrize("text", ["id: one\n", "a:\n  - 1\n  - 2\n"], ids=["scalar", "list"])
def test_a_plain_document_is_accepted_on_both_sides(text: str, tmp_path: Path) -> None:
    path = tmp_path / "plain.yaml"
    path.write_text(text, encoding="utf-8")

    assert _catalog_side(path) == []
    assert _cli_side(path) == []
