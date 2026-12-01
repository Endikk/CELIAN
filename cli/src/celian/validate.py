"""Validate a project spec: strict YAML, then the schema, in one pass (spec 002, T026).

Every error comes out together, sorted by path. Nothing is written. The schema
is 2020-12 with the format checker on, so `format` asserts (RS-06).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import SchemaError

from celian.findings import Finding, error, pointer
from celian.rules import reason_of
from celian.strict_yaml import load_spec

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SCHEMA = REPO_ROOT / "schema" / "spec.schema.json"


class SchemaUnavailable(Exception):
    """The schema cannot be read or is not a valid 2020-12 schema: an environment problem."""


def load_schema(path: Path) -> Mapping[str, Any]:
    try:
        schema = json.loads(path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
    except (OSError, UnicodeDecodeError) as exc:
        raise SchemaUnavailable(f"schema not readable: {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise SchemaUnavailable(f"schema is not JSON: {path}: {exc}") from exc
    except SchemaError as exc:
        message = f"schema is not a valid 2020-12 schema: {path}: {exc.message}"
        raise SchemaUnavailable(message) from exc
    if not isinstance(schema, Mapping):
        raise SchemaUnavailable(f"schema is not a JSON object: {path}")
    return schema


def validate_spec(spec: Path, shown: str, schema: Mapping[str, Any]) -> tuple[Finding, ...]:
    loaded = load_spec(spec, shown)
    if loaded.findings:
        return loaded.findings
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    findings = [
        error(shown, pointer(failure.absolute_path), str(failure.validator), reason_of(failure))
        for failure in validator.iter_errors(loaded.data)
    ]
    return tuple(sorted(findings, key=lambda finding: (finding.path, finding.rule)))
