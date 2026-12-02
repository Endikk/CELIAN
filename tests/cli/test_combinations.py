"""The five combinations of targets and profile that the MVP offers (spec 002, T045; FR-005; H8).

The schema already refuses most of these cases. The resolution refuses them
again on its own, so that it never trusts the schema for what it relies on
(principle I, fail closed).
"""

from __future__ import annotations

from typing import Any

import pytest
from celian.combinations import ALLOWED, combination_findings
from celian.findings import Severity
from celian_catalog_testing import spec

SHOWN = "spec.yaml"


@pytest.mark.parametrize(
    ("targets", "profile"),
    [
        (("local",), "lite"),
        (("local",), "standard"),
        (("local", "gcp"), "lite"),
        (("gcp", "local"), "standard"),
        (("gcp",), None),
    ],
    ids=["local-lite", "local-standard", "both-lite", "both-standard", "gcp-only"],
)
def test_the_five_combinations_are_accepted(targets: tuple[str, ...], profile: str | None) -> None:
    assert combination_findings(spec(targets, profile), SHOWN) == ()


def test_there_are_exactly_five_combinations() -> None:
    assert len(ALLOWED) == 5


@pytest.mark.parametrize(
    ("targets", "profile", "where"),
    [
        (("gcp",), "lite", "/profile"),
        (("gcp",), "standard", "/profile"),
        (("local",), None, "/profile"),
        (("local", "gcp"), None, "/profile"),
        (("local",), "full", "/profile"),
        ((), None, "/targets"),
        (("gcp", "gcp"), None, "/targets"),
        (("aws",), None, "/targets"),
    ],
    ids=[
        "gcp-with-lite",
        "gcp-with-standard",
        "local-without-profile",
        "both-without-profile",
        "unknown-profile",
        "no-target",
        "duplicate-target",
        "target-outside-the-matrix",
    ],
)
def test_any_other_combination_is_refused_with_its_path(
    targets: tuple[str, ...], profile: str | None, where: str
) -> None:
    data = spec(targets, profile)
    if "local" not in targets and profile is not None:
        data["profile"] = profile

    findings = combination_findings(data, SHOWN)

    assert [(finding.path, finding.rule) for finding in findings] == [(where, "combination")]
    assert findings[0].severity is Severity.ERROR


def test_hosting_on_a_local_only_spec_is_refused() -> None:
    data = spec(("local",), "lite")
    data["hosting"] = {"database": {"mode": "managed", "reason": "Test."}}

    findings = combination_findings(data, SHOWN)

    assert [(finding.path, finding.rule) for finding in findings] == [("/hosting", "combination")]
    assert "gcp" in findings[0].message


def test_a_spec_that_is_not_a_mapping_is_refused_not_crashed() -> None:
    bad: Any = ["local"]

    findings = combination_findings(bad, SHOWN)

    assert [(finding.path, finding.rule) for finding in findings] == [("/", "combination")]


def test_the_message_names_the_combination_that_was_asked() -> None:
    findings = combination_findings(spec(("gcp",), None) | {"profile": "lite"}, SHOWN)

    assert "gcp" in findings[0].message
    assert "lite" in findings[0].message
