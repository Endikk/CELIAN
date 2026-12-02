"""Load the catalog into typed entries (spec 002, T046; FR-008; ADR-009).

`catalog/*.yaml` is read with the strict loader of the spec, then checked
against the entry schema (version 2 accepts version 1 entries). The result keeps
only what the resolution needs: who declares the brick, the abstract value it
serves, and for each target the service, version, status, the choice fields and
the open fields. A catalog that cannot be read is an environment problem, not
a problem of the spec (exit code 2).

The date rules, the license allowlist and the links to the ADR stay in the
catalog check (scripts/catalog/): this loader does not repeat them.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from celian.strict_yaml import load_spec
from celian.validate import REPO_ROOT, SchemaUnavailable, load_schema

DEFAULT_CATALOG = REPO_ROOT / "catalog"
ENTRY_SCHEMA_NAME = "catalog-entry.schema.json"
DEFAULT_ENTRY_SCHEMA = REPO_ROOT / "schema" / ENTRY_SCHEMA_NAME
MAX_REASON = 300


class CatalogUnavailable(Exception):
    """The catalog cannot be read or is invalid: one line per problem."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class PendingItem:
    """An open field. Without `blocking` in the file, it blocks (H14)."""

    topic: str
    owner: str
    blocking: bool = True
    reason: str | None = None


@dataclass(frozen=True)
class Companion:
    """A component run along with the service of an option.

    `profiles` lists the profiles of the spec that need it; None means that
    every combination running the option needs it (ADR-022).
    """

    service: str
    version: str
    pending: tuple[PendingItem, ...] = ()
    profiles: tuple[str, ...] | None = None


@dataclass(frozen=True)
class Option:
    """One option of a target: `oss`, `managed` or `absent`.

    `validation` and `offered` only mean something on gcp. A single managed
    option may leave them out in the file (catalog/README.md): it then counts
    as covered and offered.
    """

    kind: str
    service: str | None
    version: str | None
    status: str | None
    validation: str = "covered"
    offered: bool = True
    pending: tuple[PendingItem, ...] = ()
    companions: tuple[Companion, ...] = ()
    verified_on: str | None = None


@dataclass(frozen=True)
class Entry:
    id: str
    declared_by: str
    abstract_value: str | None
    local: Option | None
    gcp: tuple[Option, ...]


@dataclass(frozen=True)
class Catalog:
    entries: Mapping[str, Entry]

    def get(self, brick: str) -> Entry | None:
        return self.entries.get(brick)


def load_catalog(directory: Path, schema_path: Path = DEFAULT_ENTRY_SCHEMA) -> Catalog:
    if not directory.is_dir():
        raise CatalogUnavailable([f"catalog directory not found: {directory}"])
    files = sorted(directory.glob("*.yaml"))
    if not files:
        raise CatalogUnavailable([f"no catalog entry (*.yaml) in {directory}"])
    validator = _validator(schema_path)
    entries: dict[str, Entry] = {}
    problems: list[str] = []
    for path in files:
        found, data = _read(path, validator)
        problems.extend(found)
        if data is not None:
            entries[path.stem] = _entry(data)
    if problems:
        raise CatalogUnavailable(problems)
    return Catalog(entries)


def _validator(schema_path: Path) -> Draft202012Validator:
    try:
        schema = load_schema(schema_path)
    except SchemaUnavailable as exc:
        raise CatalogUnavailable([f"catalog entry schema unavailable: {exc}"]) from exc
    return Draft202012Validator(schema, format_checker=FormatChecker())


def _read(path: Path, validator: Draft202012Validator) -> tuple[list[str], Any]:
    loaded = load_spec(path, path.name)
    if loaded.findings:
        return [_line(f.file, f.path, f.rule, f.message) for f in loaded.findings], None
    failures = sorted(
        validator.iter_errors(loaded.data),
        key=lambda failure: ("/" + "/".join(map(str, failure.absolute_path)), failure.message),
    )
    if failures:
        found = [
            _line(
                path.name,
                "/" + "/".join(map(str, failure.absolute_path)),
                str(failure.validator),
                " ".join(failure.message.split())[:MAX_REASON],
            )
            for failure in failures
        ]
        return found, None
    if loaded.data["id"] != path.stem:
        message = f"id {loaded.data['id']!r} differs from the file name {path.stem!r}"
        return [_line(path.name, "/id", "id", message)], None
    return [], loaded.data


def _line(file: str, path: str, rule: str, message: str) -> str:
    return f"catalog {file}: {path}: [{rule}] {message}"


def _entry(data: Mapping[str, Any]) -> Entry:
    targets = data["targets"]
    gcp = targets.get("gcp")
    options = gcp if isinstance(gcp, list) else ([gcp] if gcp is not None else [])
    local = targets.get("local")
    return Entry(
        id=data["id"],
        declared_by=data["declared_by"],
        abstract_value=data.get("abstract_value"),
        local=_option(local) if local is not None else None,
        gcp=tuple(_option(one) for one in options),
    )


def _option(data: Mapping[str, Any]) -> Option:
    return Option(
        kind=data["type"],
        service=data.get("service"),
        version=data.get("version"),
        status=data.get("status"),
        validation=data.get("validation", "covered"),
        offered=data.get("offered", True),
        pending=_pending(data.get("pending", [])),
        companions=tuple(_companion(one) for one in data.get("companions", [])),
        verified_on=data.get("verified_on"),
    )


def _companion(data: Mapping[str, Any]) -> Companion:
    profiles = data.get("profiles")
    return Companion(
        data["service"],
        data["version"],
        _pending(data.get("pending", [])),
        tuple(profiles) if profiles is not None else None,
    )


def _pending(items: list[Mapping[str, Any]]) -> tuple[PendingItem, ...]:
    return tuple(
        PendingItem(
            topic=item["topic"],
            owner=item["owner"],
            blocking=item.get("blocking", True),
            reason=item.get("blocking_reason"),
        )
        for item in items
    )
