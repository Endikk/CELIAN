"""Loading the catalog into typed entries (spec 002, T046; FR-008; ADR-009).

The CLI reads `catalog/*.yaml` with the strict loader and the entry schema v2.
A catalog that cannot be read is an environment problem, exit code 2: the
spec is not at fault.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from celian import catalog
from celian.catalog import CatalogUnavailable, PendingItem, load_catalog
from celian_catalog_testing import REAL_CATALOG, REPO, build_catalog


def _database_entry(tmp_path: Path) -> dict[str, object]:
    path = build_catalog(tmp_path / "base")
    loaded: dict[str, object] = yaml.safe_load((path / "database.yaml").read_text("utf-8"))
    return loaded


def _write(directory: Path, name: str, text: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(text, encoding="utf-8")


def test_the_default_catalog_is_the_one_of_the_repository() -> None:
    assert catalog.DEFAULT_CATALOG == REPO / "catalog"


def test_the_real_catalog_loads_with_one_entry_per_file() -> None:
    loaded = load_catalog(REAL_CATALOG)

    files = sorted(path.stem for path in REAL_CATALOG.glob("*.yaml"))
    assert sorted(loaded.entries) == files


def test_a_brick_declared_by_the_spec_carries_its_abstract_value() -> None:
    loaded = load_catalog(REAL_CATALOG)

    assert loaded.entries["database"].declared_by == "spec"
    assert loaded.entries["database"].abstract_value == "postgres"
    assert loaded.entries["identity"].declared_by == "target"
    assert loaded.entries["identity"].abstract_value is None


def test_a_list_of_two_options_keeps_its_order_and_its_states() -> None:
    database = load_catalog(REAL_CATALOG).entries["database"]

    kinds = [(one.kind, one.validation, one.offered) for one in database.gcp]
    assert kinds == [("managed", "covered", True), ("oss", "not-covered", False)]


def test_a_single_managed_option_without_the_choice_fields_is_covered_and_offered() -> None:
    gateway = load_catalog(REAL_CATALOG).entries["gateway"]

    [only] = gateway.gcp
    assert (only.kind, only.validation, only.offered) == ("managed", "covered", True)


def test_the_local_option_carries_the_companions_of_the_target() -> None:
    cluster = load_catalog(REAL_CATALOG).entries["kubernetes-cluster"]

    assert cluster.local is not None
    assert [one.service for one in cluster.local.companions] == ["zot"]
    assert [item.topic for item in cluster.local.companions[0].pending] == [
        "mirror-layout",
        "nonroot-uid",
    ]



def test_an_absent_target_is_an_option_without_service_nor_version() -> None:
    mail = load_catalog(REAL_CATALOG).entries["test-mail"]

    [none] = mail.gcp
    assert (none.kind, none.service, none.version, none.status) == ("absent", None, None, None)


def test_a_missing_directory_is_refused_and_named(tmp_path: Path) -> None:
    with pytest.raises(CatalogUnavailable) as raised:
        load_catalog(tmp_path / "nowhere")

    assert "nowhere" in str(raised.value)


def test_an_empty_directory_is_refused(tmp_path: Path) -> None:
    tmp_path.mkdir(exist_ok=True)

    with pytest.raises(CatalogUnavailable) as raised:
        load_catalog(tmp_path)

    assert "no catalog entry" in str(raised.value)


def test_an_entry_that_the_schema_refuses_is_named_with_its_file_and_path(tmp_path: Path) -> None:
    broken = _database_entry(tmp_path)
    broken["targets"] = {"local": 1}
    _write(tmp_path / "bad", "database.yaml", yaml.safe_dump(broken))

    with pytest.raises(CatalogUnavailable) as raised:
        load_catalog(tmp_path / "bad")

    assert "database.yaml" in str(raised.value)
    assert "/targets" in str(raised.value)


def test_a_duplicate_key_is_refused_by_the_strict_loader(tmp_path: Path) -> None:
    _write(tmp_path / "dup", "database.yaml", "id: database\nid: other\n")

    with pytest.raises(CatalogUnavailable) as raised:
        load_catalog(tmp_path / "dup")

    assert "duplicate-key" in str(raised.value)


def test_an_id_that_differs_from_the_file_name_is_refused(tmp_path: Path) -> None:
    good = build_catalog(tmp_path / "good")
    text = (good / "database.yaml").read_text(encoding="utf-8")
    _write(tmp_path / "renamed", "other.yaml", text)

    with pytest.raises(CatalogUnavailable) as raised:
        load_catalog(tmp_path / "renamed")

    assert "other.yaml" in str(raised.value)
    assert "id" in str(raised.value)


def test_every_problem_comes_out_in_one_pass(tmp_path: Path) -> None:
    _write(tmp_path / "two", "a.yaml", "id: a\nid: b\n")
    _write(tmp_path / "two", "b.yaml", "id: [unclosed\n")

    with pytest.raises(CatalogUnavailable) as raised:
        load_catalog(tmp_path / "two")

    assert len(raised.value.problems) >= 2
    assert any("a.yaml" in line for line in raised.value.problems)
    assert any("b.yaml" in line for line in raised.value.problems)


def test_an_unreadable_entry_schema_is_refused(tmp_path: Path) -> None:
    broken = tmp_path / "schema.json"
    broken.write_text("{not json", encoding="utf-8")

    with pytest.raises(CatalogUnavailable) as raised:
        load_catalog(REAL_CATALOG, broken)

    assert "schema" in str(raised.value)


# Open fields (H14; decision of the DSI of 2026-12-02, E5b-1, E5a-24, E5a-27).

CLOSED_BY_DECISION = [
    ("cache", "gcp", "token-producer"),
    ("cache", "gcp", "auth-policy"),
    ("cache", "gcp", "psc-ports"),
    ("identity", "local", "quay-via-zot"),
    ("identity", "local", "chemin-interne-api"),
    ("identity", "local", "networkpolicy-kind"),
]

# Decision of Lucas of 2026-12-03 (E5a-36, ADR-022): these three fields stop the
# use of Identity Platform, whose resources the OpenTofu layer does not hold.
# No combination pulls identity on gcp, so no rendering changes.
BLOCKING_BY_DECISION = [
    ("identity", "gcp", "parcours-reel"),
    ("identity", "gcp", "ressources-opentofu"),
    ("identity", "gcp", "acces-noeuds-prives"),
]


def _open_fields(brick: str, target: str) -> dict[str, PendingItem]:
    entry = load_catalog(REAL_CATALOG).entries[brick]
    options = [entry.local] if target == "local" else list(entry.gcp)
    return {
        item.topic: item
        for option in options
        if option is not None
        for item in option.pending
    }


@pytest.mark.parametrize(("brick", "target", "topic"), CLOSED_BY_DECISION)
def test_the_fields_that_stopped_the_golden_repo_do_not_block_any_more(
    brick: str, target: str, topic: str
) -> None:
    item = _open_fields(brick, target)[topic]

    assert item.blocking is False
    assert item.reason


@pytest.mark.parametrize(("brick", "target", "topic"), BLOCKING_BY_DECISION)
def test_the_fields_that_stop_identity_platform_block_again(
    brick: str, target: str, topic: str
) -> None:
    item = _open_fields(brick, target)[topic]

    assert item.blocking is True
    assert item.reason is None


def test_the_mirror_layout_of_the_companion_does_not_block_any_more() -> None:
    cluster = load_catalog(REAL_CATALOG).entries["kubernetes-cluster"]
    assert cluster.local is not None
    mirror, nonroot = cluster.local.companions[0].pending

    assert (mirror.topic, mirror.blocking) == ("mirror-layout", False)
    assert mirror.reason
    assert nonroot.blocking is False


def test_an_open_field_without_blocking_blocks_in_a_loaded_catalog(tmp_path: Path) -> None:
    directory = build_catalog(tmp_path / "blocker", "database-blocking-pending")

    database = load_catalog(directory).entries["database"]

    [item] = database.gcp[0].pending
    assert item.blocking is True


def test_a_companion_without_profiles_is_needed_by_every_profile() -> None:
    cluster = load_catalog(REAL_CATALOG).entries["kubernetes-cluster"]
    assert cluster.local is not None

    assert cluster.local.companions[0].profiles is None
