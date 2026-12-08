"""The floors of the tools the CLI relies on (spec 002, T027; FR-017; ADR-002, condition 1).

The floors are those of apps/cli/pyproject.toml, checked there by a test. Versions
are read with importlib.metadata, never by importing the tool.
"""

from __future__ import annotations

import importlib.metadata
import sys

from packaging.version import InvalidVersion, Version

PYTHON_FLOOR = (3, 12)
COPIER_FLOOR = "9.19.1"
JINJA2_FLOOR = "3.1.6"

_metadata_version = importlib.metadata.version


def python_version() -> tuple[int, int, int]:
    return (sys.version_info.major, sys.version_info.minor, sys.version_info.micro)


def installed_version(name: str) -> str | None:
    try:
        return _metadata_version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def problems() -> list[str]:
    """One line per tool below its floor, or missing. Empty when all is well."""
    found: list[str] = []
    python = python_version()
    if python[:2] < PYTHON_FLOOR:
        floor = ".".join(str(part) for part in PYTHON_FLOOR)
        found.append(f"Python {'.'.join(map(str, python))} is below the minimum {floor}")
    for label, name, floor in (
        ("Copier", "copier", COPIER_FLOOR),
        ("Jinja2", "jinja2", JINJA2_FLOOR),
    ):
        found.extend(_package_problem(label, name, floor))
    return found


def _package_problem(label: str, name: str, floor: str) -> list[str]:
    version = installed_version(name)
    if version is None:
        return [f"{label} is not installed: the minimum is {floor}"]
    try:
        below = Version(version) < Version(floor)
    except InvalidVersion:
        return [f"{label} {version} is not a version that can be compared with {floor}"]
    return [f"{label} {version} is below the minimum {floor}"] if below else []
