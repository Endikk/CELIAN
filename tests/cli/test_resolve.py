"""Resolving a spec against the catalog (spec 002, T044; FR-006, FR-008; US-013; principles I and IV).

The catalogs here are typed and carry invented service names: a name that
shows up in a result can only have come from the catalog.
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from celian.catalog import Catalog, Companion, Entry, Option, PendingItem
from celian.findings import Finding, Severity
from celian.resolve import ResolvedBrick, ResolvedCompanion, Resolution, resolve
from celian_catalog_testing import (
    BRICK_VALUES,
    SERVICE_NAMES,
    absent,
    catalog_of,
    entry,
    full_catalog,
    option,
    spec,
)

SHOWN = "spec.yaml"
BLOCKER = PendingItem("blocker", "OPS")
SOFT = PendingItem("soft", "OPS", blocking=False, reason="Ne change rien a l'usage.")


def _with(catalog: Catalog, brick: str, **changes: object) -> Catalog:
    return Catalog({**catalog.entries, brick: replace(catalog.entries[brick], **changes)})


def _rules(
    findings: tuple[Finding, ...], severity: Severity = Severity.ERROR
) -> list[tuple[str, str]]:
    return [(item.path, item.rule) for item in findings if item.severity is severity]


def _fields(result: Resolution) -> list[tuple[str, str, str, str]]:
    return [(one.brick, one.target, one.field, one.owner) for one in result.open_fields]


def _pick(bricks: tuple[ResolvedBrick, ...], brick: str, target: str) -> ResolvedBrick:
    [found] = [one for one in bricks if (one.brick, one.target) == (brick, target)]
    return found


# What gets resolved.


def test_a_full_spec_resolves_every_brick_on_every_target() -> None:
    result = resolve(spec(), full_catalog(), SHOWN)

    assert result.findings == ()
    assert sorted((one.brick, one.target) for one in result.bricks) == sorted(
        [(brick, "local") for brick in (*BRICK_VALUES, "kubernetes-cluster", "gitops")]
        + [("identity", "local"), ("test-mail", "local")]
        + [(brick, "gcp") for brick in (*BRICK_VALUES, "kubernetes-cluster", "gitops")]
    )


@pytest.mark.parametrize(
    ("targets", "profile", "expected"),
    [
        (("local",), "lite", {"database", "cache", "gateway", "secrets", "kubernetes-cluster"}),
        (
            ("local",),
            "standard",
            {"database", "cache", "gateway", "secrets", "kubernetes-cluster"}
            | {"gitops", "identity", "test-mail"},
        ),
        (
            ("gcp",),
            None,
            {"database", "cache", "gateway", "secrets", "kubernetes-cluster", "gitops"},
        ),
    ],
    ids=["local-lite", "local-standard", "gcp-only"],
)
def test_the_bricks_deduced_from_the_target_and_the_profile(
    targets: tuple[str, ...], profile: str | None, expected: set[str]
) -> None:
    result = resolve(spec(targets, profile), full_catalog(), SHOWN)

    assert {one.brick for one in result.bricks} == expected


def test_identity_and_test_mail_never_resolve_on_gcp() -> None:
    result = resolve(spec(("gcp",), None), full_catalog(), SHOWN)

    assert [one for one in result.bricks if one.brick in ("identity", "test-mail")] == []


def test_gitops_resolves_on_gcp_in_lite_and_not_on_local_in_lite() -> None:
    result = resolve(spec(("local", "gcp"), "lite"), full_catalog(), SHOWN)

    assert {(one.brick, one.target) for one in result.bricks if one.brick == "gitops"} == {
        ("gitops", "gcp")
    }


# The option that is kept.


def test_a_local_brick_takes_the_oss_option_of_the_catalog() -> None:
    result = resolve(spec(("local",), "lite"), full_catalog(), SHOWN)

    assert _pick(result.bricks, "database", "local") == ResolvedBrick(
        "database", "local", "oss", 0, "FakeDb", "18.7", ()
    )


def test_a_managed_mode_takes_the_managed_option_and_its_index() -> None:
    result = resolve(spec(("gcp",), None), full_catalog(), SHOWN)

    assert _pick(result.bricks, "database", "gcp") == ResolvedBrick(
        "database", "gcp", "managed", 0, "FakeSql", "18", ()
    )


def test_a_self_hosted_mode_takes_the_oss_option_when_it_is_covered_and_offered() -> None:
    covered = option("oss", "FakeOperator", "1.30.2")
    catalog = _with(full_catalog(), "database", gcp=(option("managed", "FakeSql", "18"), covered))

    result = resolve(spec(("gcp",), None, {"database": "self-hosted"}), catalog, SHOWN)

    assert result.findings == ()
    assert _pick(result.bricks, "database", "gcp") == ResolvedBrick(
        "database", "gcp", "self-hosted", 1, "FakeOperator", "1.30.2", ()
    )


def test_a_single_option_has_index_zero() -> None:
    result = resolve(spec(("gcp",), None), full_catalog(), SHOWN)

    assert _pick(result.bricks, "gateway", "gcp").option_index == 0


def test_the_companions_of_the_local_cluster_come_with_it() -> None:
    result = resolve(spec(("local",), "lite"), full_catalog(), SHOWN)

    assert _pick(result.bricks, "kubernetes-cluster", "local").companions == (
        ResolvedCompanion("FakeMirror", "1.2.3"),
    )


def test_a_deduced_brick_on_gcp_takes_its_covered_and_offered_option() -> None:
    result = resolve(spec(("gcp",), None), full_catalog(), SHOWN)

    assert _pick(result.bricks, "gitops", "gcp").service == "FakeConfigSync"


def test_an_absent_line_resolves_as_the_absent_mode_without_service() -> None:
    catalog = _with(full_catalog(), "gitops", gcp=(absent(),))

    result = resolve(spec(("gcp",), None), catalog, SHOWN)

    assert _pick(result.bricks, "gitops", "gcp") == ResolvedBrick(
        "gitops", "gcp", "absent", 0, None, None, ()
    )


def test_no_service_name_comes_from_the_spec() -> None:
    forged = spec(values={"database": "FakeSql"})

    result = resolve(forged, full_catalog(), SHOWN)

    assert _rules(result.findings) == [("/components/database", "abstract-value")]
    assert {one.service for one in result.bricks if one.service} <= SERVICE_NAMES


def test_every_service_of_a_result_is_one_of_the_catalog() -> None:
    result = resolve(spec(), full_catalog(), SHOWN)

    services = {one.service for one in result.bricks if one.service}
    assert services <= SERVICE_NAMES
    assert "FakeSql" in services


def test_the_resolution_leaves_the_spec_as_it_was() -> None:
    data = spec()
    before = repr(data)

    resolve(data, full_catalog(), SHOWN)

    assert repr(data) == before


# The refusals, one per rule.


def test_no_entry_when_the_catalog_lacks_the_brick() -> None:
    entries = dict(full_catalog().entries)
    del entries["cache"]

    result = resolve(spec(("gcp",), None), Catalog(entries), SHOWN)

    assert _rules(result.findings) == [("/hosting/cache/mode", "no-entry")]
    assert "cache" in result.findings[0].message


def test_no_entry_for_a_local_brick_is_named_on_the_component() -> None:
    entries = dict(full_catalog().entries)
    del entries["cache"]

    result = resolve(spec(("local",), "lite"), Catalog(entries), SHOWN)

    assert _rules(result.findings) == [("/components/cache", "no-entry")]


def test_no_entry_when_the_entry_has_no_local_target() -> None:
    catalog = _with(full_catalog(), "database", local=None)

    result = resolve(spec(("local",), "lite"), catalog, SHOWN)

    assert _rules(result.findings) == [("/components/database", "no-entry")]


def test_no_entry_when_the_mode_has_no_option_on_gcp() -> None:
    catalog = _with(full_catalog(), "gateway")

    result = resolve(spec(("gcp",), None, {"gateway": "self-hosted"}), catalog, SHOWN)

    assert _rules(result.findings) == [("/hosting/gateway/mode", "no-entry")]
    assert "self-hosted" in result.findings[0].message


def test_no_entry_for_a_deduced_brick_that_the_catalog_lacks() -> None:
    entries = dict(full_catalog().entries)
    del entries["kubernetes-cluster"]

    result = resolve(spec(("gcp",), None), Catalog(entries), SHOWN)

    assert _rules(result.findings) == [("/targets/0", "no-entry")]


@pytest.mark.parametrize(
    "served",
    ["mysql", None],
    ids=["another-value", "no-value-served"],
)
def test_abstract_value_when_the_entry_does_not_serve_the_value(served: str | None) -> None:
    catalog = _with(full_catalog(), "database", abstract_value=served)

    result = resolve(spec(("local",), "lite"), catalog, SHOWN)

    assert _rules(result.findings) == [("/components/database", "abstract-value")]
    assert "postgres" in result.findings[0].message


def test_abstract_value_when_the_entry_is_declared_by_the_target() -> None:
    catalog = _with(full_catalog(), "database", declared_by="target")

    result = resolve(spec(("local",), "lite"), catalog, SHOWN)

    assert _rules(result.findings) == [("/components/database", "abstract-value")]


def test_status_when_the_option_is_not_active() -> None:
    catalog = _with(full_catalog(), "database", local=option(status="maintenance"))

    result = resolve(spec(("local",), "lite"), catalog, SHOWN)

    assert _rules(result.findings) == [("/components/database", "status")]
    assert "maintenance" in result.findings[0].message


def test_not_covered_when_self_hosted_asks_for_an_option_the_matrix_does_not_cover() -> None:
    result = resolve(spec(("gcp",), None, {"database": "self-hosted"}), full_catalog(), SHOWN)

    assert _rules(result.findings) == [("/hosting/database/mode", "not-covered")]
    assert result.bricks == ()


def test_not_offered_when_the_option_is_covered_but_not_proposed() -> None:
    hidden = option("managed", "FakeSql", "18", offered=False)
    catalog = _with(full_catalog(), "database", gcp=(hidden,))

    result = resolve(spec(("gcp",), None), catalog, SHOWN)

    assert _rules(result.findings) == [("/hosting/database/mode", "not-offered")]


def test_pending_when_an_open_field_blocks() -> None:
    blocked = option(service="FakeDb", version="18.7", pending=(BLOCKER,))
    catalog = _with(full_catalog(), "database", local=blocked)

    result = resolve(spec(("local",), "lite"), catalog, SHOWN)

    assert _rules(result.findings) == [("/components/database", "pending")]
    assert "blocker" in result.findings[0].message
    assert "OPS" in result.findings[0].message


def test_an_open_field_blocks_by_default() -> None:
    assert PendingItem("topic", "OPS").blocking is True


def test_a_non_blocking_open_field_warns_and_the_brick_still_resolves() -> None:
    soft = option(service="FakeDb", version="18.7", pending=(SOFT,))
    catalog = _with(full_catalog(), "database", local=soft)

    result = resolve(spec(("local",), "lite"), catalog, SHOWN)

    assert _rules(result.findings) == []
    assert result.findings == ()
    assert _fields(result) == [("database", "local", "soft", "OPS")]
    assert _pick(result.bricks, "database", "local").service == "FakeDb"


def test_a_blocking_companion_stops_the_target_it_serves() -> None:
    mirror = Companion("FakeMirror", "1.2.3", pending=(BLOCKER,))
    cluster = option(service="FakeKind", version="0.33.0", companions=(mirror,))
    catalog = _with(full_catalog(), "kubernetes-cluster", local=cluster)

    result = resolve(spec(("local",), "lite"), catalog, SHOWN)

    assert _rules(result.findings) == [("/targets/0", "pending")]
    assert "FakeMirror" in result.findings[0].message


def test_a_non_blocking_companion_field_only_warns() -> None:
    mirror = Companion("FakeMirror", "1.2.3", pending=(SOFT,))
    cluster = option(service="FakeKind", version="0.33.0", companions=(mirror,))
    catalog = _with(full_catalog(), "kubernetes-cluster", local=cluster)

    result = resolve(spec(("local",), "lite"), catalog, SHOWN)

    assert _rules(result.findings) == []
    assert result.findings == ()
    assert _fields(result) == [("kubernetes-cluster", "local", "soft", "OPS")]


def test_every_refusal_comes_out_in_one_pass_sorted_by_path() -> None:
    catalog = _with(full_catalog(), "database", local=option(status="archived"))
    catalog = _with(catalog, "cache", local=option(status="maintenance"))

    result = resolve(spec(("local",), "lite"), catalog, SHOWN)

    assert _rules(result.findings) == [
        ("/components/cache", "status"),
        ("/components/database", "status"),
    ]


def test_a_refused_brick_is_not_in_the_resolved_list() -> None:
    catalog = _with(full_catalog(), "database", local=option(status="archived"))

    result = resolve(spec(("local",), "lite"), catalog, SHOWN)

    assert "database" not in {one.brick for one in result.bricks}
    assert result.ok is False


# Fail closed.


def test_a_kind_that_the_target_cannot_carry_is_refused_not_guessed() -> None:
    catalog = _with(full_catalog(), "database", local=option("managed", "FakeSql", "18"))

    result = resolve(spec(("local",), "lite"), catalog, SHOWN)

    assert _rules(result.findings) == [("/components/database", "unclassified")]


def test_an_unknown_kind_is_refused() -> None:
    catalog = _with(full_catalog(), "database", local=option("quantum", "FakeDb", "1"))

    result = resolve(spec(("local",), "lite"), catalog, SHOWN)

    assert _rules(result.findings) == [("/components/database", "unclassified")]


def test_two_options_of_the_same_mode_are_refused_not_guessed() -> None:
    twin = (option("managed", "FakeSql", "18"), option("managed", "FakeSql2", "18"))
    catalog = _with(full_catalog(), "database", gcp=twin)

    result = resolve(spec(("gcp",), None), catalog, SHOWN)

    assert _rules(result.findings) == [("/hosting/database/mode", "unclassified")]


def test_a_deduced_brick_with_two_usable_options_is_refused() -> None:
    both = (option("managed", "FakeConfigSync", None), option("oss", "FakeFlux", "2.10.1"))
    catalog = _with(full_catalog(), "gitops", gcp=both)

    result = resolve(spec(("gcp",), None), catalog, SHOWN)

    assert _rules(result.findings) == [("/targets/0", "unclassified")]


def test_a_deduced_brick_with_no_usable_option_says_why() -> None:
    hidden = (option("managed", "FakeConfigSync", None, validation="not-covered", offered=False),)
    catalog = _with(full_catalog(), "gitops", gcp=hidden)

    result = resolve(spec(("gcp",), None), catalog, SHOWN)

    assert _rules(result.findings) == [("/targets/0", "not-covered")]


def test_a_gcp_spec_without_a_mode_for_a_brick_is_refused() -> None:
    data = spec(("gcp",), None)
    del data["hosting"]["cache"]

    result = resolve(data, full_catalog(), SHOWN)

    assert ("/hosting/cache", "unclassified") in _rules(result.findings)


def test_a_combination_the_mvp_does_not_offer_resolves_nothing() -> None:
    data = spec(("gcp",), None)
    data["profile"] = "lite"

    result = resolve(data, full_catalog(), SHOWN)

    assert result.bricks == ()
    assert _rules(result.findings) == [("/profile", "combination")]


def test_hosting_on_a_local_only_spec_resolves_nothing() -> None:
    data = spec(("local",), "lite")
    data["hosting"] = {"database": {"mode": "managed", "reason": "Test."}}

    result = resolve(data, full_catalog(), SHOWN)

    assert result.bricks == ()
    assert _rules(result.findings) == [("/hosting", "combination")]


def test_an_empty_catalog_refuses_every_brick_with_no_entry() -> None:
    result = resolve(spec(("local",), "lite"), Catalog({}), SHOWN)

    assert {rule for _, rule in _rules(result.findings)} == {"no-entry"}
    assert len(_rules(result.findings)) == 5


def test_a_finding_renders_like_the_others() -> None:
    catalog = _with(full_catalog(), "database", local=option(status="archived"))

    result = resolve(spec(("local",), "lite"), catalog, SHOWN)

    [line] = [item.render() for item in result.findings]
    assert line.startswith("error: spec.yaml: /components/database: [status] ")


def test_the_entry_and_option_types_are_frozen() -> None:
    one: Entry = entry("x")
    two: Option = option()

    with pytest.raises(AttributeError):
        one.id = "y"  # type: ignore[misc]
    with pytest.raises(AttributeError):
        two.service = "z"  # type: ignore[misc]


# A companion is needed by a combination, or it only warns (E5b-3; ADR-022).


def _cluster_with(mirror: Companion) -> Catalog:
    cluster = option(service="FakeKind", version="0.33.0", companions=(mirror,))
    return _with(full_catalog(), "kubernetes-cluster", local=cluster)


def test_a_blocking_companion_for_the_profile_of_the_spec_refuses() -> None:
    mirror = Companion("FakeMirror", "1.2.3", pending=(BLOCKER,), profiles=("standard",))

    result = resolve(spec(("local",), "standard"), _cluster_with(mirror), SHOWN)

    assert _rules(result.findings) == [("/targets/0", "pending")]
    assert result.bricks == ()


def test_a_blocking_companion_the_profile_does_not_need_only_warns() -> None:
    mirror = Companion("FakeMirror", "1.2.3", pending=(BLOCKER,), profiles=("standard",))

    result = resolve(spec(("local",), "lite"), _cluster_with(mirror), SHOWN)

    assert result.findings == ()
    assert _fields(result) == [("kubernetes-cluster", "local", "blocker", "OPS")]
    assert _pick(result.bricks, "kubernetes-cluster", "local").service == "FakeKind"


def test_a_blocking_companion_without_profiles_is_needed_by_every_profile() -> None:
    mirror = Companion("FakeMirror", "1.2.3", pending=(BLOCKER,))

    for profile in ("lite", "standard"):
        result = resolve(spec(("local",), profile), _cluster_with(mirror), SHOWN)

        assert _rules(result.findings) == [("/targets/0", "pending")], profile


def test_a_blocking_field_of_the_option_itself_always_refuses() -> None:
    blocked = option(service="FakeKind", version="0.33.0", pending=(BLOCKER,))
    catalog = _with(full_catalog(), "kubernetes-cluster", local=blocked)

    result = resolve(spec(("local",), "lite"), catalog, SHOWN)

    assert _rules(result.findings) == [("/targets/0", "pending")]


# The open fields that do not block are listed for the generated README (E5b-1).


def test_the_open_fields_are_listed_by_brick_target_field_and_owner() -> None:
    soft_db = option(service="FakeDb", version="18.7", pending=(SOFT,))
    soft_cache = option(
        "managed",
        "FakeMemstore",
        "9.0",
        pending=(PendingItem("price", "FINOPS", blocking=False, reason="Cost only."),),
    )
    catalog = _with(full_catalog(), "database", local=soft_db)
    catalog = _with(catalog, "cache", gcp=(soft_cache,))

    result = resolve(spec(), catalog, SHOWN)

    assert result.findings == ()
    assert _fields(result) == [
        ("database", "local", "soft", "OPS"),
        ("cache", "gcp", "price", "FINOPS"),
    ]


def test_an_open_field_carries_the_reason_given_in_the_catalog() -> None:
    soft = option(service="FakeDb", version="18.7", pending=(SOFT,))
    catalog = _with(full_catalog(), "database", local=soft)

    result = resolve(spec(("local",), "lite"), catalog, SHOWN)

    [one] = result.open_fields
    assert one.reason == SOFT.reason
    assert one.companion is None


def test_an_open_field_of_a_companion_names_the_companion() -> None:
    mirror = Companion("FakeMirror", "1.2.3", pending=(SOFT,))

    result = resolve(spec(("local",), "lite"), _cluster_with(mirror), SHOWN)

    [one] = result.open_fields
    assert one.companion == "FakeMirror"


def test_an_open_field_renders_as_one_warning_line() -> None:
    soft = option(service="FakeDb", version="18.7", pending=(SOFT,))
    catalog = _with(full_catalog(), "database", local=soft)

    result = resolve(spec(("local",), "lite"), catalog, SHOWN)

    [one] = result.open_fields
    assert one.render() == "warning: database on local: soft open, owner OPS"


def test_a_refused_resolution_lists_no_open_field() -> None:
    soft = option(service="FakeDb", version="18.7", pending=(SOFT,), status="archived")
    catalog = _with(full_catalog(), "database", local=soft)

    result = resolve(spec(("local",), "lite"), catalog, SHOWN)

    assert result.ok is False
    assert result.open_fields == ()


def test_a_spec_without_open_fields_lists_none() -> None:
    result = resolve(spec(), full_catalog(), SHOWN)

    assert result.open_fields == ()
