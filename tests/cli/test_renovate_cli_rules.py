"""Update rules of renovate.json for the dependencies of apps/cli/ (spec 002, T008).

Principle VI (7 days). The syntax of each key was read in the documentation of
Renovate on 2026-12-01 (research RS-09).

The ceiling of Copier and the floor of Jinja2 (ADR-002, condition 2) are
`allowedVersions` entries of renovate.json, as the S23 policy accepts them in
CELIAN (renovate_rules, shared with the golden repo, spec 002, T008). The
bounds of apps/cli/pyproject.toml are tested in test_packaging.py ; here, the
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
    assert any(re.search(_regex_of(item), "apps/cli/requirements.lock") for item in patterns)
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

PYPROJECT = REPO / "apps" / "cli" / "pyproject.toml"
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
        "apps/cli/pyproject.toml",
        "apps/cli/requirements.lock",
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


# Dependencies of the blueprint that stay on a branch until a decision moves
# them by hand. Syntax read in the documentation of Renovate on 2026-12-05:
# allowedVersions is "a version range or regex pattern", a regex begins and
# ends with "/" (https://docs.renovatebot.com/configuration-options/), and the
# identifier of the NuGet datasource is "nuget"
# (https://docs.renovatebot.com/modules/datasource/nuget/).

BLUEPRINT = REPO / "blueprints" / "saas-b2b"
GUARD_KEYS = {"description", "matchDatasources", "matchPackageNames", "allowedVersions"}


def _catches(rule: dict[str, Any], name: str) -> bool:
    for pattern in rule.get("matchPackageNames", []):
        if pattern.startswith("/") and pattern.endswith("/"):
            if re.search(_regex_of(pattern), name):
                return True
        elif pattern.lower() == name.lower():
            return True
    return False


def _version_rule(names: list[str], datasource: str) -> dict[str, Any]:
    rules = [
        rule
        for rule in RULES
        if "allowedVersions" in rule
        and datasource in rule.get("matchDatasources", [])
        and all(_catches(rule, name) for name in names)
    ]
    assert len(rules) == 1, f"one allowedVersions entry for {names[0]} expected, found {len(rules)}"
    return rules[0]


def _allows(rule: dict[str, Any], version: str) -> bool:
    return re.search(_regex_of(rule["allowedVersions"]), version) is not None


def _front_nginx_tag() -> str:
    text = (BLUEPRINT / "src" / "front" / "Dockerfile").read_text(encoding="utf-8")
    found = re.search(r"^FROM nginx:(\S+?)@sha256:", text, re.MULTILINE)
    assert found, "src/front/Dockerfile of the blueprint names no nginx image"
    return found.group(1)


def _api_npgsql_version() -> str:
    text = (BLUEPRINT / "src" / "Api" / "Api.csproj").read_text(encoding="utf-8")
    found = re.search(r'<PackageReference Include="Npgsql" Version="([^"]+)"', text)
    assert found, "src/Api/Api.csproj of the blueprint references no Npgsql"
    return found.group(1)


NGINX_NAMES = ["nginx", "library/nginx", "docker.io/library/nginx"]


def test_nginx_stays_on_the_stable_branch() -> None:
    rule = _version_rule(NGINX_NAMES, "docker")

    assert set(rule) == GUARD_KEYS
    assert "BENCH-005" in rule["description"]
    assert _allows(rule, _front_nginx_tag())
    assert _allows(rule, "1.30.8-alpine-slim")
    assert _allows(rule, "1.32.0-alpine-slim")


def test_nginx_refuses_the_mainline_branch_another_variant_and_another_major() -> None:
    rule = _version_rule(NGINX_NAMES, "docker")

    for refused in (
        "1.31.10-alpine-slim",
        "1.29.8-alpine-slim",
        "1.30.8-alpine",
        "1.30.8",
        "2.0.0-alpine-slim",
    ):
        assert not _allows(rule, refused), refused


def test_npgsql_stays_on_its_major_10() -> None:
    rule = _version_rule(["Npgsql"], "nuget")

    assert set(rule) == GUARD_KEYS
    assert "ADR-024" in rule["description"]
    assert _allows(rule, _api_npgsql_version())
    assert _allows(rule, "10.0.5")
    for refused in ("11.0.0", "100.0.0", "9.0.4"):
        assert not _allows(rule, refused), refused
