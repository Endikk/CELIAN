"""Structure of the Mermaid C4 text (spec 002, T084; FR-014; H10).

Nothing is rendered: the text is read line by line with the check of
contracts/c4-architecture.md, "Test de structure". Whether GitHub draws the
diagrams is not tested here (T088). The last tests prove that the check
refuses broken text, so a check that accepts everything fails the suite.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

import pytest
from celian.c4 import c4_context, c4_containers_gcp, c4_containers_local
from celian.catalog import load_catalog
from celian.resolve import Resolution, resolve
from celian.strict_yaml import load_spec
from celian_catalog_testing import REAL_CATALOG, REPO, spec

SHOWN = "spec.yaml"
GOLDEN = REPO / "schema" / "examples" / "valid" / "golden.yaml"
# contracts/c4-architecture.md, "Syntaxe permise" (Mermaid, read 2026-12-01).
PERMITTED = frozenset(
    {
        "C4Context",
        "C4Container",
        "Person",
        "Person_Ext",
        "System",
        "System_Ext",
        "SystemDb",
        "Container",
        "ContainerDb",
        "Container_Ext",
        "ContainerDb_Ext",
        "Container_Boundary",
        "System_Boundary",
        "Rel",
        "BiRel",
        "UpdateLayoutConfig",
    }
)
ELEMENTS = frozenset(
    {
        "Person",
        "System",
        "System_Ext",
        "SystemDb",
        "Container",
        "ContainerDb",
        "Container_Ext",
        "ContainerDb_Ext",
        "Container_Boundary",
    }
)
RELATIONS = frozenset({"Rel", "BiRel"})
STATEMENT = re.compile(r"^(\w+)\((.*)\)\s*(\{)?$")
TOKEN = re.compile(r'"[^"]*"|[^,"]+')
ALIAS = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
COMBINATIONS: dict[str, Mapping[str, Any]] = {
    "local-lite": spec(("local",), "lite"),
    "local-standard": spec(("local",), "standard"),
    "both-lite": spec(("local", "gcp"), "lite"),
    "both-standard": spec(("local", "gcp"), "standard"),
    "gcp-only": spec(("gcp",), None),
}
LOCAL_COMBINATIONS = ("local-lite", "local-standard", "both-lite", "both-standard")
GCP_COMBINATIONS = ("both-lite", "both-standard", "gcp-only")


def _args(body: str) -> list[str]:
    return [token.strip() for token in TOKEN.findall(body) if token.strip()]


def check(text: str, diagram: str) -> list[str]:
    """The problems of one diagram block. An empty list means the block passes."""
    problems: list[str] = []
    lines = text.splitlines()
    if not lines or lines[0] != diagram:
        problems.append(f"the first word is not {diagram!r}")
    declared: set[str] = set()
    depth = 0
    for number, line in enumerate(lines[1:], start=2):
        stripped = line.strip()
        if not stripped:
            problems.append(f"line {number}: empty line")
            continue
        if stripped == "}":
            depth -= 1
            if depth < 0:
                problems.append(f"line {number}: a boundary closes twice")
            continue
        match = STATEMENT.match(stripped)
        if match is None:
            problems.append(f"line {number}: not one statement, a label may span two lines")
            continue
        keyword, body, opening = match.group(1), match.group(2), match.group(3)
        if keyword not in PERMITTED:
            problems.append(f"line {number}: keyword {keyword!r} is not permitted")
        if stripped.count('"') % 2:
            problems.append(f"line {number}: unbalanced quotes")
        if opening:
            depth += 1
            if keyword != "Container_Boundary":
                problems.append(f"line {number}: {keyword!r} cannot open a block")
        elif "{" in stripped or "}" in stripped:
            problems.append(f"line {number}: a brace outside a boundary opening")
        problems.extend(_declarations(number, keyword, body, declared))
    if depth != 0:
        problems.append("a boundary is never closed")
    return problems


def _declarations(number: int, keyword: str, body: str, declared: set[str]) -> list[str]:
    args = _args(body)
    if keyword in ELEMENTS:
        alias = args[0] if args else ""
        if not ALIAS.match(alias):
            return [f"line {number}: alias {alias!r} is not an ASCII identifier"]
        if alias in declared:
            return [f"line {number}: alias {alias!r} is declared twice"]
        declared.add(alias)
        return []
    if keyword in RELATIONS:
        missing = [alias for alias in args[:2] if alias not in declared]
        if len(args) < 3 or missing:
            return [f"line {number}: relation to undeclared {missing or 'elements'}"]
    return []


def _resolved(name: str) -> tuple[Mapping[str, Any], Resolution]:
    data = COMBINATIONS[name]
    result = resolve(data, load_catalog(REAL_CATALOG), SHOWN)
    assert result.ok, [one.render() for one in result.findings]
    return data, result


# The generated text passes the check, on the five combinations.


@pytest.mark.parametrize("name", sorted(COMBINATIONS))
def test_context_block_passes_the_structure_check(name: str) -> None:
    data, result = _resolved(name)

    assert check(c4_context(data, result), "C4Context") == []


@pytest.mark.parametrize("name", LOCAL_COMBINATIONS)
def test_local_container_block_passes_the_structure_check(name: str) -> None:
    data, result = _resolved(name)

    assert check(c4_containers_local(data, result), "C4Container") == []


@pytest.mark.parametrize("name", GCP_COMBINATIONS)
def test_gcp_container_block_passes_the_structure_check(name: str) -> None:
    data, result = _resolved(name)

    assert check(c4_containers_gcp(data, result), "C4Container") == []


def test_golden_spec_renders_blocks_that_pass_the_check() -> None:
    loaded = load_spec(GOLDEN, "golden.yaml")
    assert loaded.findings == ()
    result = resolve(loaded.data, load_catalog(REAL_CATALOG), "golden.yaml")
    assert result.ok, [one.render() for one in result.findings]

    assert check(c4_context(loaded.data, result), "C4Context") == []
    assert check(c4_containers_local(loaded.data, result), "C4Container") == []
    assert check(c4_containers_gcp(loaded.data, result), "C4Container") == []


# The check bites: broken text is refused.

BROKEN: list[tuple[str, str, str]] = [
    (
        "wrong first word",
        "C4Context",
        'C4Container\nContainer(api, "API", "Python")',
    ),
    (
        "keyword outside the permitted list",
        "C4Container",
        'C4Container\nUpdateElementStyle(api, $bgColor="red")',
    ),
    (
        "relation to an undeclared alias",
        "C4Container",
        'C4Container\nContainer(front, "Front", "React")\nRel(front, api, "Appelle")',
    ),
    (
        "alias declared twice",
        "C4Container",
        'C4Container\nContainer(api, "API", "Python")\nContainer(api, "Autre", "Go")',
    ),
    (
        "label over two lines",
        "C4Container",
        'C4Container\nContainer(api, "API",\n"Python")',
    ),
    (
        "unbalanced quotes",
        "C4Container",
        'C4Container\nContainer(api, "API, "Python")',
    ),
    (
        "brace inside a label",
        "C4Container",
        'C4Container\nContainer(api, "API {x}", "Python")',
    ),
    (
        "boundary never closed",
        "C4Container",
        'C4Container\nContainer_Boundary(cluster, "kind") {\nContainer(api, "API", "Python")',
    ),
]


@pytest.mark.parametrize(
    ("case", "diagram", "text"), BROKEN, ids=[case for case, _, _ in BROKEN]
)
def test_the_check_refuses_broken_text(case: str, diagram: str, text: str) -> None:
    assert check(text, diagram) != []
