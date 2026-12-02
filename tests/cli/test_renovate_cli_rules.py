"""Update rules of renovate.json for the dependencies of cli/ (spec 002, T008).

Principle VI (7 days). The syntax of each key was read in the documentation of
Renovate on 2026-12-01 (research RS-09).

The ceiling of Copier and the floor of Jinja2 (ADR-002, condition 2) are
`allowedVersions` entries of renovate.json, as the S23 policy accepts them in
CELIAN (renovate_rules, shared with the golden repo, spec 002, T008). The
bounds of cli/pyproject.toml are tested in test_packaging.py ; here, the
rules of renovate.json must say the same thing as the bounds, and no rule may
let Renovate move a bound.
"""


from __future__ import annotations

import json
import re
import tomllib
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


# The rules of T008 (E1-4; policy S23, golden/saas-b2b/policy/renovate_rules.rego).

PYPROJECT = REPO / "cli" / "pyproject.toml"
CLI_GROUP = "celian cli"


def _bound(requirement: str, pattern: str) -> str:
    with PYPROJECT.open("rb") as handle:
        dependencies = tomllib.load(handle)["project"]["dependencies"]
    [text] = [item for item in dependencies if item.lower().startswith(requirement)]
    found = re.search(pattern, text)
    assert found, text
    return found.group(1)


def _rules_for(name: str) -> list[dict[str, Any]]:
    return [rule for rule in RULES if name in rule.get("matchPackageNames", [])]


def test_copier_stays_below_the_ceiling_of_pyproject() -> None:
    [rule] = _rules_for("copier")

    assert rule["allowedVersions"] == "<" + _bound("copier", r"<\s*([0-9.]+)")
    assert set(rule) == {"description", "matchPackageNames", "allowedVersions"}


def test_jinja2_stays_at_the_floor_of_pyproject() -> None:
    [rule] = _rules_for("jinja2")

    assert rule["allowedVersions"] == ">=" + _bound("jinja2", r">=\s*([0-9.]+)")
    assert set(rule) == {"description", "matchPackageNames", "allowedVersions"}


def test_the_lock_the_pyproject_and_the_hook_pins_move_in_one_group() -> None:
    grouped = [rule for rule in RULES if rule.get("groupName") == CLI_GROUP]

    by_manager = {tuple(rule["matchManagers"]): rule for rule in grouped}
    assert set(by_manager) == {("pep621", "pip-compile"), ("pre-commit",)}
    assert by_manager[("pep621", "pip-compile")]["matchFileNames"] == [
        "cli/pyproject.toml",
        "cli/requirements.lock",
    ]
    assert by_manager[("pre-commit",)]["matchDepTypes"] == ["pre-commit-python"]


def test_no_other_rule_sets_a_group_for_the_python_packages() -> None:
    names = [rule.get("groupName") for rule in RULES if "groupName" in rule]

    assert names.count(CLI_GROUP) == 2
    for rule in RULES:
        if rule.get("groupName") == CLI_GROUP:
            assert "matchPackageNames" not in rule


def test_the_description_of_the_replace_rule_no_longer_says_the_policy_forbids_the_bounds() -> None:
    rule = next(item for item in RULES if item.get("matchManagers") == ["pep621"])

    assert "forbids an allowedVersions" not in rule["description"]
    assert "fails tests/cli instead" not in rule["description"]
