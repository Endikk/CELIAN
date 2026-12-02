"""The zot registry mirror is a companion of the local cluster entry (T038, ADR-011).

The facts are read on 2026-12-01 from the upstream sources recorded in the
entry. The companion carries the fields of an oss target and passes the same
checks; these tests pin the facts that the ADR relies on.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ENTRY = Path(__file__).resolve().parents[2] / "catalog" / "kubernetes-cluster.yaml"
READ_ON = "2026-12-01"


def zot() -> dict[str, Any]:
    entry = yaml.safe_load(ENTRY.read_text(encoding="utf-8"))
    companions = entry["targets"]["local"].get("companions", [])
    matches = [item for item in companions if item.get("service") == "zot"]
    assert len(matches) == 1, "the local target must list zot exactly once as a companion"
    return matches[0]


def test_zot_is_a_companion_of_the_local_target() -> None:
    assert zot()["version"] == "2.1.23"


def test_zot_is_apache_2_0_under_the_cncf_sandbox() -> None:
    companion = zot()
    assert companion["license"] == "Apache-2.0"
    assert companion["governance"]["model"] == "foundation"
    assert companion["governance"]["body"] == "CNCF"
    assert "Sandbox" in companion["governance"]["detail"]
    assert companion["status"] == "active"


def test_zot_release_is_the_one_of_adr_011() -> None:
    companion = zot()
    assert companion["last_release_on"] == "2026-11-02"
    assert companion["decisions"]["adr"] == ["ADR-011"]
    assert companion["decisions"]["bench"] == ["BENCH-010"]


def test_zot_dates_are_the_day_of_the_check() -> None:
    companion = zot()
    read_ons = [source["read_on"] for source in companion["sources"]]
    assert set(read_ons) == {READ_ON}
    assert companion["verified_on"] == READ_ON
