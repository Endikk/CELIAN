"""Update rules of renovate.json for the dependencies of cli/ (spec 002, T008).

Principle VI (7 days) and ADR-002, condition 2 (Copier below 10, Jinja2 floor).
The syntax of each key was read in the documentation of Renovate on 2026-12-01
(research RS-09).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
CONFIG: dict[str, Any] = json.loads((REPO / "renovate.json").read_text(encoding="utf-8"))
RULES: list[dict[str, Any]] = CONFIG["packageRules"]


def _rules_for_package(name: str) -> list[dict[str, Any]]:
    return [rule for rule in RULES if name in rule.get("matchPackageNames", [])]


def _regex_of(pattern: str) -> str:
    assert pattern.startswith("/") and pattern.endswith("/")
    return pattern[1:-1]


def test_delay_of_7_days_is_kept() -> None:
    assert CONFIG["minimumReleaseAge"] == "7 days"
    assert CONFIG["vulnerabilityAlerts"]["minimumReleaseAge"] is None


def test_pip_compile_manager_reads_the_lock() -> None:
    patterns = CONFIG["pip-compile"]["managerFilePatterns"]
    assert any(re.search(_regex_of(item), "cli/requirements.lock") for item in patterns)
    assert not any(re.search(_regex_of(item), "golden/saas-b2b/x.lock") for item in patterns)


def test_copier_stays_below_10() -> None:
    rules = _rules_for_package("copier")
    assert [rule["allowedVersions"] for rule in rules] == ["<10"]


def test_jinja2_never_goes_below_its_floor() -> None:
    rules = _rules_for_package("jinja2")
    assert [rule["allowedVersions"] for rule in rules] == [">=3.1.6"]


def test_floors_of_pyproject_are_not_bumped() -> None:
    rules = [
        rule
        for rule in RULES
        if "pep621" in rule.get("matchManagers", []) and "rangeStrategy" in rule
    ]
    assert [rule["rangeStrategy"] for rule in rules] == ["replace"]


def test_lock_and_pyproject_move_in_one_group() -> None:
    rules = [
        rule
        for rule in RULES
        if {"pip-compile", "pep621"} <= set(rule.get("matchManagers", []))
        and rule.get("groupName")
    ]
    assert len(rules) == 1
    assert "cli/**" in rules[0]["matchFileNames"]
