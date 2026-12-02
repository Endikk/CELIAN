"""Check a spec the way `validate` and `generate` both do (spec 002, T048, T060).

Environment floors, schema, rules, then resolution against the catalog. The
result carries what each command prints and what `generate` renders from. The
call writes nothing.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from celian import environment
from celian.catalog import ENTRY_SCHEMA_NAME, Catalog, CatalogUnavailable, load_catalog
from celian.exitcodes import EXIT_ENVIRONMENT, EXIT_OK, EXIT_REFUSED
from celian.findings import Finding, has_errors
from celian.resolve import Resolution, resolve
from celian.validate import SchemaUnavailable, load_schema, validate_spec


@dataclass(frozen=True)
class Checked:
    """Exit code, the lines for the error stream, and the data when the code is 0."""

    code: int
    lines: tuple[str, ...]
    data: Any = None
    resolution: Resolution | None = None
    catalog: Catalog | None = None


def check_spec(spec: Path, shown: str, schema_path: Path, catalog_path: Path) -> Checked:
    problems = environment.problems()
    if problems:
        return _environment_refused(problems)
    try:
        schema = load_schema(schema_path)
        catalog = load_catalog(catalog_path, schema_path.parent / ENTRY_SCHEMA_NAME)
    except SchemaUnavailable as exc:
        return _environment_refused([str(exc)])
    except CatalogUnavailable as exc:
        return _environment_refused(exc.problems)
    checked = validate_spec(spec, shown, schema)
    findings: list[Finding] = list(checked.findings)
    resolution: Resolution | None = None
    warnings: list[str] = []
    if not has_errors(findings):
        resolution = resolve(checked.data, catalog, shown)
        findings.extend(resolution.findings)
        warnings = [one.render() for one in resolution.open_fields]
    lines = tuple([*(finding.render() for finding in findings), *warnings])
    if has_errors(findings):
        return Checked(EXIT_REFUSED, lines)
    return Checked(EXIT_OK, lines, checked.data, resolution, catalog)


def _environment_refused(problems: Sequence[str]) -> Checked:
    return Checked(EXIT_ENVIRONMENT, tuple(f"environment: {problem}" for problem in problems))
