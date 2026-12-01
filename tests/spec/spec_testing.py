"""Paths and helpers shared by the project spec tests (spec 002, step 3).

The schema is read from disk on every call: a missing or broken
schema/spec.schema.json fails the tests, it is never replaced by a copy.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator, FormatChecker

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = REPO_ROOT / "schema" / "spec.schema.json"
EXAMPLES_DIR = REPO_ROOT / "schema" / "examples"
VALID_DIR = EXAMPLES_DIR / "valid"
INVALID_DIR = EXAMPLES_DIR / "invalid"
CATALOG_DIR = REPO_ROOT / "catalog"

Finding = tuple[str, str]

_GOLDEN: dict[str, Any] = {
    "schema_version": 1,
    "project": {
        "name": "saas-b2b",
        "description": "Projet de reference du blueprint SaaS B2B de CELIAN.",
        "owners": ["@celian-owners"],
    },
    "targets": ["local", "gcp"],
    "profile": "standard",
    "gcp": {"project_id": "celian-golden-example", "region": "europe-west9"},
    "components": {
        "database": "postgres",
        "cache": "redis",
        "gateway": "gateway-api",
        "secrets": "kubernetes-secret",
    },
    "hosting": {
        brick: {"mode": "managed", "reason": "Seule option couverte par la matrice."}
        for brick in ("database", "cache", "gateway", "secrets")
    },
}


def golden_spec() -> dict[str, Any]:
    """A fresh, valid spec: tests change their own copy and nothing else."""
    return copy.deepcopy(_GOLDEN)


def load_schema() -> dict[str, Any]:
    with SCHEMA_PATH.open(encoding="utf-8") as handle:
        schema: dict[str, Any] = json.load(handle)
    return schema


def load_yaml(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _pointer(parts: Any) -> str:
    return "/" + "/".join(str(part) for part in parts)


def findings_of(instance: Any) -> list[Finding]:
    """Every (JSON pointer, keyword) the schema raises, sorted, in one pass.

    The root is "/". A `false` subschema carries no keyword in python-jsonschema,
    it is named "false" here.
    """
    validator = Draft202012Validator(load_schema(), format_checker=FormatChecker())
    return sorted(
        (_pointer(error.absolute_path), error.validator or "false")
        for error in validator.iter_errors(instance)
    )
