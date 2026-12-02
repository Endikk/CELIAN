"""Schema v2 of the catalog entry (ADR-014, ADR-011, ADR-013, H14; RS-10).

Version 2 adds the target type absent, the companions of an oss target, the
governance value individual, the standards jwt, openid-connect and smtp, the
abstract_value of an entry declared by the spec, and blocking on open items.
Entries in version 1 stay valid.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from catalog_findings import Finding, Severity
from check_catalog import Settings, run_check

WriteEntry = Callable[..., Path]

ABSENT_GCP: dict[str, Any] = {
    "type": "absent",
    "reason": "Google ne publie aucun serveur de mails de test managé.",
    "readme_gap": "Aucun serveur de mails de test sur GCP ; l'hôte SMTP est un réglage du projet",
    "verified_on": "2026-11-19",
    "sources": [{"url": "https://example.invalid/absent", "read_on": "2026-11-19"}],
    "decisions": {"adr": ["ADR-009"]},
}
COMPANION: dict[str, Any] = {
    "service": "Example Mirror",
    "version": "2.0.0",
    "license": "Apache-2.0",
    "governance": {"model": "foundation", "body": "Example Foundation"},
    "status": "active",
    "last_release_on": "2026-11-01",
    "verified_on": "2026-11-19",
    "sources": [{"url": "https://example.invalid/mirror", "read_on": "2026-11-19"}],
    "decisions": {"adr": ["ADR-009"]},
}
PENDING: dict[str, Any] = {"topic": "open-point", "owner": "OPS", "note": "Reste à trancher."}


def v2(entry: dict[str, Any], declared_by: str = "spec") -> dict[str, Any]:
    """The minimal entry as a version 2 entry, with the abstract_value it now needs."""
    out = {**entry, "schema_version": 2, "declared_by": declared_by}
    if declared_by == "spec":
        out["abstract_value"] = "example-value"
    return out


def with_absent_gcp(entry: dict[str, Any]) -> dict[str, Any]:
    out = v2(entry, "target")
    return {**out, "targets": {**out["targets"], "gcp": copy.deepcopy(ABSENT_GCP)}}


def check_on(day: date, path: Path, settings: Settings) -> list[Finding]:
    return run_check([path], replace(settings, today=day))


def error_paths(findings: list[Finding]) -> set[str]:
    return {f.path for f in findings if f.severity is Severity.ERROR}


def errors(findings: list[Finding]) -> list[tuple[str, str]]:
    return [(f.path, f.rule) for f in findings if f.severity is Severity.ERROR]


def warnings(findings: list[Finding]) -> list[tuple[str, str]]:
    return [(f.path, f.rule) for f in findings if f.severity is Severity.WARNING]


# Version and abstract_value


def test_version_one_entry_stays_valid(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    assert errors(run_check([write_entry(minimal_entry)], settings)) == []


def test_version_two_entry_declared_by_spec_with_abstract_value_passes(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    assert errors(run_check([write_entry(v2(minimal_entry))], settings)) == []


def test_version_two_entry_declared_by_spec_needs_abstract_value(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = v2(minimal_entry)
    del entry["abstract_value"]

    findings = run_check([write_entry(entry)], settings)

    assert error_paths(findings) == {"(root)"}


def test_version_two_entry_declared_by_target_refuses_abstract_value(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = {**v2(minimal_entry, "target"), "abstract_value": "example-value"}

    findings = run_check([write_entry(entry)], settings)

    assert error_paths(findings) == {"(root)"}


def test_abstract_value_is_a_brick_style_name(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = {**v2(minimal_entry), "abstract_value": "Not A Name"}

    findings = run_check([write_entry(entry)], settings)

    assert error_paths(findings) == {"abstract_value"}


def test_unknown_schema_version_is_refused(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = {**minimal_entry, "schema_version": 3}

    findings = run_check([write_entry(entry)], settings)

    assert error_paths(findings) == {"schema_version"}


# Target type absent (ADR-014, four rules)


def test_absent_gcp_target_of_a_target_brick_passes_without_standards_warning(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    findings = run_check([write_entry(with_absent_gcp(minimal_entry))], settings)

    assert errors(findings) == []
    assert ("targets", "standards") not in warnings(findings)


def test_absent_is_refused_on_local(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = v2(minimal_entry, "target")
    entry["targets"]["local"] = copy.deepcopy(ABSENT_GCP)

    findings = run_check([write_entry(entry)], settings)

    assert "targets/local/type" in error_paths(findings)


def test_absent_is_refused_for_a_brick_declared_by_the_spec(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = with_absent_gcp(minimal_entry)
    entry = {**entry, "declared_by": "spec", "abstract_value": "example-value"}

    findings = run_check([write_entry(entry)], settings)

    assert errors(findings) != []
    assert error_paths(findings) <= {"(root)", "targets", "targets/gcp"}


def test_absent_is_refused_inside_a_list_of_two_options(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = v2(minimal_entry, "target")
    managed = entry["targets"]["gcp"]
    entry["targets"]["gcp"] = [managed, copy.deepcopy(ABSENT_GCP)]

    findings = run_check([write_entry(entry)], settings)

    assert errors(findings) != []


@pytest.mark.parametrize("missing", ["reason", "readme_gap", "verified_on", "sources", "decisions"])
def test_absent_requires_its_fields(
    missing: str, minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = with_absent_gcp(minimal_entry)
    del entry["targets"]["gcp"][missing]

    findings = run_check([write_entry(entry)], settings)

    assert "targets/gcp" in error_paths(findings)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("service", "Example"),
        ("version", "1.0.0"),
        ("license", "Apache-2.0"),
        ("provider", "google"),
        ("governance", {"model": "single-vendor", "body": "Google"}),
        ("status", "active"),
        ("last_release_on", "2026-11-01"),
        ("standards", []),
        ("artifacts", []),
        ("managed_gap", "Aucun service managé."),
    ],
)
def test_absent_refuses_the_fields_of_a_running_service(
    field: str,
    value: Any,
    minimal_entry: dict[str, Any],
    write_entry: WriteEntry,
    settings: Settings,
) -> None:
    entry = with_absent_gcp(minimal_entry)
    entry["targets"]["gcp"][field] = value

    findings = run_check([write_entry(entry)], settings)

    assert "targets/gcp" in error_paths(findings)


def test_absent_reason_is_capped_at_500_characters(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = with_absent_gcp(minimal_entry)
    entry["targets"]["gcp"]["reason"] = "x" * 501

    findings = run_check([write_entry(entry)], settings)

    assert error_paths(findings) == {"targets/gcp/reason"}


def test_absent_readme_gap_holds_on_one_line(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = with_absent_gcp(minimal_entry)
    entry["targets"]["gcp"]["readme_gap"] = "Première ligne\nseconde ligne"

    findings = run_check([write_entry(entry)], settings)

    assert error_paths(findings) == {"targets/gcp/readme_gap"}


def test_absent_expires_after_six_months_like_the_other_targets(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    path = write_entry(with_absent_gcp(minimal_entry))

    findings = check_on(date(2027, 5, 19), path, settings)

    assert ("targets/gcp/verified_on", "stale-verification") in errors(findings)
    assert ("targets/gcp/sources/0/read_on", "stale-source") in errors(findings)


def test_absent_warns_in_its_last_month(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    path = write_entry(with_absent_gcp(minimal_entry))

    findings = check_on(date(2027, 4, 19), path, settings)

    assert errors(findings) == []
    assert ("targets/gcp/verified_on", "stale-verification") in warnings(findings)


def test_absent_checks_its_decision_links(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = with_absent_gcp(minimal_entry)
    entry["targets"]["gcp"]["decisions"] = {"adr": ["ADR-999"]}

    findings = run_check([write_entry(entry)], settings)

    assert ("targets/gcp/decisions/adr/0", "decision-link") in errors(findings)


# Companions of an oss target (ADR-011)


def with_companion(entry: dict[str, Any], **changes: Any) -> dict[str, Any]:
    out = v2(entry)
    out["targets"]["local"]["companions"] = [{**copy.deepcopy(COMPANION), **changes}]
    return out


def test_companion_of_a_local_target_passes(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    findings = run_check([write_entry(with_companion(minimal_entry))], settings)

    assert errors(findings) == []


def test_companion_of_a_self_hosted_cloud_option_passes(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = v2(minimal_entry)
    oss = {
        **copy.deepcopy(entry["targets"]["local"]),
        "choose_when": "Quand la portabilité compte plus que l'exploitation.",
        "validation": "not-covered",
        "offered": False,
        "companions": [copy.deepcopy(COMPANION)],
    }
    managed = {
        **entry["targets"]["gcp"],
        "choose_when": "Quand l'équipe ne veut pas exploiter la brique.",
        "validation": "covered",
        "offered": True,
    }
    entry["targets"]["gcp"] = [managed, oss]

    assert errors(run_check([write_entry(entry)], settings)) == []


def test_companion_is_refused_on_a_managed_target(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = v2(minimal_entry)
    entry["targets"]["gcp"]["companions"] = [copy.deepcopy(COMPANION)]

    findings = run_check([write_entry(entry)], settings)

    assert "targets/gcp" in error_paths(findings)


@pytest.mark.parametrize(
    "missing", ["service", "version", "license", "governance", "status", "last_release_on"]
)
def test_companion_requires_the_fields_of_an_oss_target(
    missing: str, minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = with_companion(minimal_entry)
    del entry["targets"]["local"]["companions"][0][missing]

    findings = run_check([write_entry(entry)], settings)

    assert "targets/local/companions/0" in error_paths(findings)


def test_companion_license_must_be_on_the_allowlist(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = with_companion(minimal_entry, license="BUSL-1.1")

    findings = run_check([write_entry(entry)], settings)

    assert ("targets/local/companions/0/license", "license") in errors(findings)


def test_companion_archived_status_fails_at_its_own_path(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = with_companion(minimal_entry, status="archived")

    findings = run_check([write_entry(entry)], settings)

    assert errors(findings) == [("targets/local/companions/0/status", "status")]


def test_companion_release_older_than_twelve_months_fails(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = with_companion(minimal_entry, last_release_on="2025-11-18")

    findings = run_check([write_entry(entry)], settings)

    assert errors(findings) == [("targets/local/companions/0/last_release_on", "release-age")]


def test_companion_expires_on_its_own_dates(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = with_companion(minimal_entry)
    entry["targets"]["local"]["verified_on"] = "2027-05-01"
    entry["targets"]["local"]["sources"][0]["read_on"] = "2027-05-01"
    entry["targets"]["gcp"]["verified_on"] = "2027-05-01"
    entry["targets"]["gcp"]["sources"][0]["read_on"] = "2027-05-01"

    findings = check_on(date(2027, 5, 19), write_entry(entry), settings)

    assert ("targets/local/companions/0/verified_on", "stale-verification") in errors(findings)
    assert ("targets/local/verified_on", "stale-verification") not in errors(findings)


def test_companion_future_date_fails(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = with_companion(minimal_entry, last_release_on="2026-12-31")

    findings = run_check([write_entry(entry)], settings)

    assert ("targets/local/companions/0/last_release_on", "future-date") in errors(findings)


def test_companion_pending_is_listed_at_its_path(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = with_companion(minimal_entry, pending=[copy.deepcopy(PENDING)])

    findings = run_check([write_entry(entry)], settings)

    assert errors(findings) == []
    assert ("targets/local/companions/0/pending", "pending") in warnings(findings)


# Governance individual, new standards


def test_governance_model_individual_is_accepted(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = v2(minimal_entry)
    entry["targets"]["local"]["governance"] = {"model": "individual", "body": "Example Author"}

    assert errors(run_check([write_entry(entry)], settings)) == []


def test_governance_model_outside_the_list_is_refused(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = v2(minimal_entry)
    entry["targets"]["local"]["governance"] = {"model": "hobbyist", "body": "Example Author"}

    findings = run_check([write_entry(entry)], settings)

    assert error_paths(findings) == {"targets/local/governance/model"}


def test_individual_is_refused_on_a_managed_target(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = v2(minimal_entry)
    entry["targets"]["gcp"]["governance"] = {"model": "individual", "body": "Example Author"}

    assert errors(run_check([write_entry(entry)], settings)) != []


@pytest.mark.parametrize("standard", ["jwt", "openid-connect", "smtp"])
def test_new_standards_are_accepted(
    standard: str, minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = v2(minimal_entry)
    entry["targets"]["local"]["standards"] = [standard]
    entry["targets"]["gcp"]["standards"] = [standard]

    findings = run_check([write_entry(entry)], settings)

    assert errors(findings) == []
    assert ("targets", "standards") not in warnings(findings)


def test_standard_outside_the_list_is_refused(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = v2(minimal_entry)
    entry["targets"]["local"]["standards"] = ["imap"]

    findings = run_check([write_entry(entry)], settings)

    assert error_paths(findings) == {"targets/local/standards/0"}


# Blocking on open items (H14)


def with_pending(entry: dict[str, Any], **item: Any) -> dict[str, Any]:
    out = v2(entry)
    out["targets"]["gcp"]["pending"] = [{**PENDING, **item}]
    return out


def test_open_item_without_blocking_passes_and_stays_a_warning(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    findings = run_check([write_entry(with_pending(minimal_entry))], settings)

    assert errors(findings) == []
    assert ("targets/gcp/pending", "pending") in warnings(findings)


def test_open_item_blocking_true_passes(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = with_pending(minimal_entry, blocking=True)

    assert errors(run_check([write_entry(entry)], settings)) == []


def test_open_item_blocking_false_with_a_reason_passes(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = with_pending(
        minimal_entry, blocking=False, blocking_reason="Le golden repo n'en dépend pas."
    )

    assert errors(run_check([write_entry(entry)], settings)) == []


def test_open_item_blocking_false_needs_a_reason(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = with_pending(minimal_entry, blocking=False)

    findings = run_check([write_entry(entry)], settings)

    assert error_paths(findings) == {"targets/gcp/pending/0"}


@pytest.mark.parametrize("blocking", [True, None])
def test_open_item_that_blocks_refuses_a_reason(
    blocking: bool | None,
    minimal_entry: dict[str, Any],
    write_entry: WriteEntry,
    settings: Settings,
) -> None:
    extra = {} if blocking is None else {"blocking": blocking}
    entry = with_pending(minimal_entry, blocking_reason="Une raison de trop.", **extra)

    findings = run_check([write_entry(entry)], settings)

    assert error_paths(findings) == {"targets/gcp/pending/0"}


def test_open_item_blocking_must_be_a_boolean(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = with_pending(minimal_entry, blocking="no")

    findings = run_check([write_entry(entry)], settings)

    assert error_paths(findings) == {"targets/gcp/pending/0/blocking"}


def test_open_item_reason_holds_on_one_line(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = with_pending(minimal_entry, blocking=False, blocking_reason="Deux\nlignes")

    findings = run_check([write_entry(entry)], settings)

    assert error_paths(findings) == {"targets/gcp/pending/0/blocking_reason"}


def test_pending_warning_tells_blocking_from_non_blocking(
    minimal_entry: dict[str, Any], write_entry: WriteEntry, settings: Settings
) -> None:
    entry = v2(minimal_entry)
    entry["targets"]["gcp"]["pending"] = [
        {**PENDING, "topic": "one", "blocking": True},
        {**PENDING, "topic": "two", "blocking": False, "blocking_reason": "Sans effet."},
    ]

    findings = run_check([write_entry(entry)], settings)

    (message,) = [f.message for f in findings if f.rule == "pending"]
    assert "one (OPS)" in message
    assert "1 blocking" in message
    assert "1 non-blocking" in message


# Profiles that need a companion (ADR-022, E5b-3)


@pytest.mark.parametrize("profiles", [["lite"], ["standard"], ["lite", "standard"]])
def test_companion_profiles_are_accepted(
    profiles: list[str],
    minimal_entry: dict[str, Any],
    write_entry: WriteEntry,
    settings: Settings,
) -> None:
    entry = with_companion(minimal_entry, profiles=profiles)

    findings = run_check([write_entry(entry)], settings)

    assert errors(findings) == []


@pytest.mark.parametrize(
    ("profiles", "where"),
    [
        ([], "profiles"),
        (["lite", "lite"], "profiles"),
        (["pro"], "profiles/0"),
        ("standard", "profiles"),
    ],
)
def test_companion_profiles_must_be_a_set_of_known_profiles(
    profiles: Any,
    where: str,
    minimal_entry: dict[str, Any],
    write_entry: WriteEntry,
    settings: Settings,
) -> None:
    entry = with_companion(minimal_entry, profiles=profiles)

    findings = run_check([write_entry(entry)], settings)

    assert error_paths(findings) == {f"targets/local/companions/0/{where}"}
