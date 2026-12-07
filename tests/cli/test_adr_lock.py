"""The lock dates the catalog that the ADR cite (spec 004, T010; ENF-06; risk R2 of R3).

`celian.lock.yaml` kept only the commit of the blueprint, while the CLI reads
`catalog/` of its own clone: a source cited by an ADR could point at another
state of the catalog than the one read (R3, section 3.2). The lock now carries
the SHA-256 fingerprint of the catalog files and the date of their most recent
verification. `celian adr-write` and `celian adr-check` refuse a catalog whose
fingerprint differs (code 2).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml
from adr_testing import LOCK_FILE
from celian import generate as generate_module
from celian_catalog_testing import REAL_CATALOG, build_catalog
from generate_testing import make_blueprint, request

DIGEST = re.compile(r"[0-9a-f]{64}")


def _latest_verification(directory: Path) -> str:
    """The most recent `verified_on` of the options of every target, read from the YAML."""
    dates: list[str] = []
    for path in sorted(directory.glob("*.yaml")):
        targets = yaml.safe_load(path.read_text(encoding="utf-8"))["targets"]
        for found in targets.values():
            options = found if isinstance(found, list) else [found]
            dates.extend(option["verified_on"] for option in options)
    return max(dates)


@pytest.mark.usefixtures("isolated_environment")
def test_the_lock_of_generate_dates_the_catalog_it_read(tmp_path: Path) -> None:
    blueprint = make_blueprint(tmp_path / "work")

    assert generate_module.generate(request(blueprint, tmp_path / "out")) == 0

    lock = yaml.safe_load((tmp_path / "out" / LOCK_FILE).read_text(encoding="utf-8"))
    stamp = lock["catalog"]
    assert set(stamp) == {"sha256", "verified_on"}
    assert DIGEST.fullmatch(stamp["sha256"])
    assert stamp["verified_on"] == _latest_verification(REAL_CATALOG)
    assert list(lock) == ["blueprint_sha", "schema_version", "catalog", "bricks"]


def test_the_fingerprint_follows_the_bytes_of_the_catalog(tmp_path: Path) -> None:
    from celian.catalog import catalog_digest

    first = build_catalog(tmp_path / "first", "unchanged")
    same = build_catalog(tmp_path / "same", "unchanged")
    changed = build_catalog(tmp_path / "changed", "database-not-offered")

    assert catalog_digest(first) == catalog_digest(same)
    assert catalog_digest(first) != catalog_digest(changed)
    assert DIGEST.fullmatch(catalog_digest(REAL_CATALOG))


def test_a_renamed_catalog_file_changes_the_fingerprint(tmp_path: Path) -> None:
    from celian.catalog import catalog_digest

    first = build_catalog(tmp_path / "first", "unchanged")
    renamed = build_catalog(tmp_path / "renamed", "unchanged")
    (renamed / "cache.yaml").rename(renamed / "cache-copy.yaml")

    assert catalog_digest(first) != catalog_digest(renamed)
