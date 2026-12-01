"""The --list-expiry output of the catalog check (SC-008, ADR-009 section 3; RS-11).

One line per dated field that expires, sorted by expiry date: the expiry date,
the entry, the JSON path of the field, the rule that expires it, and the date
of the field, separated by single spaces. The rules are those of the check:
six calendar months after verified_on and after each read_on, twelve after
last_release_on. A companion and an absent target are listed like any other
option. The digest dates of artifacts never expire and are not listed.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from check_catalog import main

WriteEntry = Callable[..., Path]

TODAY_ARGS = ["--today", "2026-11-19"]


def listed(
    capsys: pytest.CaptureFixture[str], *paths: Path, code: int = 0
) -> list[list[str]]:
    """Run the check with --list-expiry and split each output line into its fields."""
    exit_code = main(["--list-expiry", *TODAY_ARGS, *map(str, paths)])
    assert exit_code == code
    out = capsys.readouterr().out
    return [line.split(" ") for line in out.splitlines() if line]


def test_lists_every_expiring_date_of_an_entry_sorted_by_expiry(
    minimal_entry: dict[str, Any],
    write_entry: WriteEntry,
    capsys: pytest.CaptureFixture[str],
) -> None:
    rows = listed(capsys, write_entry(minimal_entry))

    assert rows == [
        ["2027-05-19", "minimal", "targets/gcp/sources/0/read_on", "stale-source", "2026-11-19"],
        ["2027-05-19", "minimal", "targets/gcp/verified_on", "stale-verification", "2026-11-19"],
        ["2027-05-19", "minimal", "targets/local/sources/0/read_on", "stale-source", "2026-11-19"],
        [
            "2027-05-19",
            "minimal",
            "targets/local/verified_on",
            "stale-verification",
            "2026-11-19",
        ],
        ["2027-11-01", "minimal", "targets/local/last_release_on", "release-age", "2026-11-01"],
    ]


def test_release_age_expires_twelve_months_after_the_release(
    minimal_entry: dict[str, Any],
    write_entry: WriteEntry,
    capsys: pytest.CaptureFixture[str],
) -> None:
    minimal_entry["targets"]["local"]["last_release_on"] = "2025-11-30"

    rows = listed(capsys, write_entry(minimal_entry))

    assert ["2026-11-30", "minimal", "targets/local/last_release_on", "release-age", "2025-11-30"] in rows
    assert rows[0][0] == "2026-11-30"


def test_sorts_across_entries_by_expiry_then_entry_then_path(
    minimal_entry: dict[str, Any],
    write_entry: WriteEntry,
    capsys: pytest.CaptureFixture[str],
) -> None:
    older = copy.deepcopy(minimal_entry)
    older["id"] = "older"
    for target in older["targets"].values():
        target["verified_on"] = "2026-10-01"
        target["sources"][0]["read_on"] = "2026-10-01"

    rows = listed(capsys, write_entry(minimal_entry), write_entry(older))

    keys = [(row[0], row[1], row[2]) for row in rows]
    assert keys == sorted(keys)
    assert rows[0][:2] == ["2027-04-01", "older"]


def test_each_source_expires_on_its_own_read_date(
    minimal_entry: dict[str, Any],
    write_entry: WriteEntry,
    capsys: pytest.CaptureFixture[str],
) -> None:
    minimal_entry["targets"]["gcp"]["sources"].append(
        {"url": "https://example.invalid/more", "read_on": "2026-10-20"}
    )

    rows = listed(capsys, write_entry(minimal_entry))

    assert ["2027-04-20", "minimal", "targets/gcp/sources/1/read_on", "stale-source", "2026-10-20"] in rows


def test_lists_the_options_of_a_cloud_list_at_their_own_path(
    minimal_entry: dict[str, Any],
    write_entry: WriteEntry,
    capsys: pytest.CaptureFixture[str],
) -> None:
    managed = {
        **minimal_entry["targets"]["gcp"],
        "choose_when": "Quand l'équipe ne veut pas exploiter la brique.",
        "validation": "covered",
        "offered": True,
    }
    oss = {
        **copy.deepcopy(minimal_entry["targets"]["local"]),
        "choose_when": "Quand la portabilité compte plus que l'exploitation.",
        "validation": "not-covered",
        "offered": False,
    }
    minimal_entry["targets"]["gcp"] = [managed, oss]

    paths = {row[2] for row in listed(capsys, write_entry(minimal_entry))}

    assert "targets/gcp/0/verified_on" in paths
    assert "targets/gcp/1/verified_on" in paths
    assert "targets/gcp/1/last_release_on" in paths


def test_lists_a_companion_at_its_own_path(
    minimal_entry: dict[str, Any],
    write_entry: WriteEntry,
    capsys: pytest.CaptureFixture[str],
) -> None:
    minimal_entry["schema_version"] = 2
    minimal_entry["abstract_value"] = "example-value"
    minimal_entry["targets"]["local"]["companions"] = [
        {
            "service": "Example Mirror",
            "version": "2.0.0",
            "license": "Apache-2.0",
            "governance": {"model": "foundation", "body": "Example Foundation"},
            "status": "active",
            "last_release_on": "2026-10-01",
            "verified_on": "2026-11-19",
            "sources": [{"url": "https://example.invalid/mirror", "read_on": "2026-11-19"}],
            "decisions": {"adr": ["ADR-009"]},
        }
    ]

    rows = listed(capsys, write_entry(minimal_entry))

    assert [
        "2027-10-01", "minimal", "targets/local/companions/0/last_release_on", "release-age", "2026-10-01"
    ] in rows
    assert [
        "2027-05-19", "minimal", "targets/local/companions/0/verified_on", "stale-verification", "2026-11-19"
    ] in rows


def test_lists_an_absent_target_without_release_date(
    minimal_entry: dict[str, Any],
    write_entry: WriteEntry,
    capsys: pytest.CaptureFixture[str],
) -> None:
    minimal_entry["schema_version"] = 2
    minimal_entry["declared_by"] = "target"
    minimal_entry["targets"]["gcp"] = {
        "type": "absent",
        "reason": "Aucun service managé ne joue ce rôle.",
        "readme_gap": "Aucun service sur GCP ; le réglage est au projet",
        "verified_on": "2026-11-19",
        "sources": [{"url": "https://example.invalid/absent", "read_on": "2026-11-19"}],
        "decisions": {"adr": ["ADR-009"]},
    }

    rows = [r for r in listed(capsys, write_entry(minimal_entry)) if r[2].startswith("targets/gcp")]

    assert [r[2:4] for r in rows] == [
        ["targets/gcp/sources/0/read_on", "stale-source"],
        ["targets/gcp/verified_on", "stale-verification"],
    ]


def test_artifact_digest_dates_are_not_listed(
    minimal_entry: dict[str, Any],
    write_entry: WriteEntry,
    capsys: pytest.CaptureFixture[str],
) -> None:
    minimal_entry["targets"]["local"]["artifacts"] = [
        {
            "platform": "linux-amd64",
            "sha256": "0" * 64,
            "source": "https://example.invalid/bin",
            "read_on": "2026-11-19",
        }
    ]

    rows = listed(capsys, write_entry(minimal_entry))

    assert all("artifacts" not in row[2] for row in rows)


def test_an_invalid_catalog_prints_its_findings_and_no_list(
    minimal_entry: dict[str, Any],
    write_entry: WriteEntry,
    capsys: pytest.CaptureFixture[str],
) -> None:
    minimal_entry["targets"]["local"]["status"] = "archived"
    path = write_entry(minimal_entry)

    exit_code = main(["--list-expiry", *TODAY_ARGS, str(path)])

    out = capsys.readouterr().out
    assert exit_code == 1
    assert "[status]" in out
    assert "stale-source" not in out


def test_without_the_option_the_output_is_unchanged(
    minimal_entry: dict[str, Any],
    write_entry: WriteEntry,
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main([*TODAY_ARGS, str(write_entry(minimal_entry))])

    out = capsys.readouterr().out
    assert exit_code == 0
    assert out.splitlines()[-1] == "1 catalog file checked: 0 errors, 1 warning"
