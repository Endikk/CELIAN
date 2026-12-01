"""Update rules of renovate.json for the dependencies of cli/ (spec 002, T008).

Principle VI (7 days) and ADR-002, condition 2 (Copier below 10, Jinja2 floor).
The syntax of each key was read in the documentation of Renovate on 2026-12-01
(research RS-09).

The ceiling of Copier and the floor of Jinja2 live in cli/pyproject.toml, not in
an `allowedVersions` rule: the S23 policy (renovate_rules, shared with the golden
repo) refuses any `allowedVersions` entry outside its list, and a `groupName`
outside its three groups (spec 002, tasks.md, E1-4). A Renovate PR that moves a
bound fails test_packaging.py instead.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Any

from packaging.requirements import Requirement
from packaging.version import Version

REPO = Path(__file__).resolve().parents[2]
CONFIG: dict[str, Any] = json.loads((REPO / "renovate.json").read_text(encoding="utf-8"))
RULES: list[dict[str, Any]] = CONFIG["packageRules"]


def _regex_of(pattern: str) -> str:
    assert pattern.startswith("/") and pattern.endswith("/")
    return pattern[1:-1]


def _dependency(name: str) -> Requirement:
    with (REPO / "cli" / "pyproject.toml").open("rb") as handle:
        project: dict[str, Any] = tomllib.load(handle)["project"]
    found = [Requirement(text) for text in project["dependencies"]]
    return next(item for item in found if item.name == name)


def test_delay_of_7_days_is_kept() -> None:
    assert CONFIG["minimumReleaseAge"] == "7 days"
    assert CONFIG["vulnerabilityAlerts"]["minimumReleaseAge"] is None


def test_pip_compile_manager_reads_the_lock() -> None:
    patterns = CONFIG["pip-compile"]["managerFilePatterns"]
    assert any(re.search(_regex_of(item), "cli/requirements.lock") for item in patterns)
    assert not any(re.search(_regex_of(item), "golden/saas-b2b/x.lock") for item in patterns)


def test_floors_of_pyproject_are_not_bumped() -> None:
    rules = [
        rule
        for rule in RULES
        if "pep621" in rule.get("matchManagers", []) and "rangeStrategy" in rule
    ]
    assert [rule["rangeStrategy"] for rule in rules] == ["replace"]


def test_pyproject_holds_the_copier_ceiling_and_the_jinja2_floor() -> None:
    assert Version("9.19.1") in _dependency("copier").specifier
    assert Version("10.0.0") not in _dependency("copier").specifier
    assert Version("3.1.6") in _dependency("jinja2").specifier
    assert Version("3.1.5") not in _dependency("jinja2").specifier
