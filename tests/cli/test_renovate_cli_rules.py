"""Update rules of renovate.json for the dependencies of cli/ (spec 002, T008).

Principle VI (7 days). The syntax of each key was read in the documentation of
Renovate on 2026-12-01 (research RS-09).

The ceiling of Copier and the floor of Jinja2 (ADR-002, condition 2) live in
cli/pyproject.toml, not in an `allowedVersions` rule: the S23 policy
(renovate_rules, shared with the golden repo) refuses any `allowedVersions` entry
outside its list, and a `groupName` outside its three groups (spec 002, tasks.md,
E1-4). The bounds themselves are tested in test_packaging.py. This file tests only
what Renovate is told to do: no rule may let it move a bound.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
CONFIG: dict[str, Any] = json.loads((REPO / "renovate.json").read_text(encoding="utf-8"))
RULES: list[dict[str, Any]] = CONFIG["packageRules"]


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


def test_floors_of_pyproject_are_not_bumped() -> None:
    rules = [
        rule
        for rule in RULES
        if "pep621" in rule.get("matchManagers", []) and "rangeStrategy" in rule
    ]
    assert [rule["rangeStrategy"] for rule in rules] == ["replace"]


def test_no_rule_overrides_the_range_strategy_of_a_bounded_package() -> None:
    assert "rangeStrategy" not in CONFIG
    for rule in RULES:
        if "rangeStrategy" in rule:
            assert rule.get("matchManagers") == ["pep621"]
            assert "matchPackageNames" not in rule
            assert "matchDepNames" not in rule


def test_replace_rule_does_not_claim_that_the_lock_never_moves() -> None:
    rule = next(item for item in RULES if item.get("matchManagers") == ["pep621"])
    description = rule["description"]
    assert "never raises a floor by itself" not in description
    assert "pip-compile" in description
