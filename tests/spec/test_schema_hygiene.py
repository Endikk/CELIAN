"""House rules of schema/spec.schema.json (T014; FR-001; ADR-001, conditions 3 and 4; US-012).

The rules are functions over a schema, so that a bad schema proves each one
can fail, and the real schema proves it passes.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from spec_testing import load_schema

DRAFT_2020_12 = "https://json-schema.org/draft/2020-12/schema"
SECRET_WORDS = re.compile(r"password|passwd|token|secret|key|credential", re.IGNORECASE)
# `secrets` names a brick (the secret-handling one), not a field that receives a
# secret. It is allowed in these two places only.
BRICK_NAME_EXCEPTIONS = {
    ("properties", "components", "properties"): {"secrets"},
    ("properties", "hosting", "properties"): {"secrets"},
}


def walk(node: Any, path: tuple[str, ...] = ()) -> Iterator[tuple[tuple[str, ...], dict[str, Any]]]:
    """Every mapping of the schema, with the keys that lead to it."""
    if isinstance(node, dict):
        yield path, node
        for key, child in node.items():
            yield from walk(child, (*path, str(key)))
    elif isinstance(node, list):
        for index, child in enumerate(node):
            yield from walk(child, (*path, str(index)))


def problems(schema: dict[str, Any]) -> list[str]:
    found: list[str] = []
    if schema.get("$schema") != DRAFT_2020_12:
        found.append(f"$schema is {schema.get('$schema')!r}, not 2020-12")
    version = schema.get("properties", {}).get("schema_version", {})
    if version.get("const") != 1 or "enum" in version:
        found.append("schema_version is not the constant 1")
    if "schema_version" not in schema.get("required", []):
        found.append("schema_version is not required")
    for path, node in walk(schema):
        where = "/".join(path) or "<root>"
        ref = node.get("$ref")
        if isinstance(ref, str) and not ref.startswith("#"):
            found.append(f"{where}: $ref {ref!r} is not local")
        if node.get("type") == "object" and node.get("additionalProperties") is not False:
            found.append(f"{where}: object without additionalProperties: false")
        if node.get("type") == "string" and not _string_is_bounded(node):
            found.append(f"{where}: string without pattern and maxLength")
        if path and path[-1] == "properties":
            allowed = BRICK_NAME_EXCEPTIONS.get(path, set())
            for name in node:
                if SECRET_WORDS.search(name) and name not in allowed:
                    found.append(f"{where}: property {name!r} suggests a secret")
    return found


def _string_is_bounded(node: dict[str, Any]) -> bool:
    if "enum" in node or "const" in node:
        return True
    return "pattern" in node and "maxLength" in node


def test_the_schema_has_no_problem() -> None:
    assert problems(load_schema()) == []


def test_the_schema_passes_check_schema() -> None:
    Draft202012Validator.check_schema(load_schema())


def test_a_wrong_draft_is_caught() -> None:
    schema = {"$schema": "http://json-schema.org/draft-07/schema#"}
    assert "$schema is 'http://json-schema.org/draft-07/schema#', not 2020-12" in problems(schema)


def test_a_remote_reference_is_caught() -> None:
    schema = {"properties": {"a": {"$ref": "https://example.com/a.json"}}}
    assert any("is not local" in line for line in problems(schema))


def test_a_local_reference_is_accepted() -> None:
    schema = {"properties": {"a": {"$ref": "#/$defs/a"}}}
    assert not any("is not local" in line for line in problems(schema))


def test_an_open_object_is_caught() -> None:
    assert any("additionalProperties" in line for line in problems({"type": "object"}))


def test_a_closed_object_is_accepted() -> None:
    closed = {"type": "object", "additionalProperties": False}
    assert not any("additionalProperties" in line for line in problems(closed))


def test_a_free_string_is_caught() -> None:
    assert any("pattern and maxLength" in line for line in problems({"type": "string"}))
    assert any(
        "pattern and maxLength" in line
        for line in problems({"type": "string", "pattern": "^a$"})
    )


def test_a_bounded_or_closed_string_is_accepted() -> None:
    for schema in (
        {"type": "string", "pattern": "^a$", "maxLength": 1},
        {"type": "string", "enum": ["a"]},
        {"type": "string", "const": "a"},
    ):
        assert not any("pattern and maxLength" in line for line in problems(schema))


@pytest.mark.parametrize("name", ["password", "api_token", "client_secret", "ssh_key", "Credentials"])
def test_a_property_that_suggests_a_secret_is_caught(name: str) -> None:
    schema = {"properties": {name: {"const": 1}}}
    assert any("suggests a secret" in line for line in problems(schema))


def test_the_brick_named_secrets_is_accepted_only_under_components_and_hosting() -> None:
    allowed = {"properties": {"components": {"properties": {"secrets": {"const": 1}}}}}
    refused = {"properties": {"project": {"properties": {"secrets": {"const": 1}}}}}
    assert not any("suggests a secret" in line for line in problems(allowed))
    assert any("suggests a secret" in line for line in problems(refused))


def test_a_version_that_is_not_a_constant_is_caught() -> None:
    schema = {"properties": {"schema_version": {"enum": [1, 2]}}, "required": ["schema_version"]}
    assert "schema_version is not the constant 1" in problems(schema)


def test_an_optional_version_is_caught() -> None:
    schema = {"properties": {"schema_version": {"const": 1}}}
    assert "schema_version is not required" in problems(schema)
