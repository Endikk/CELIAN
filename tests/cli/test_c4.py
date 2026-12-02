"""The C4 diagrams of a generated project (spec 002, T083; FR-014; SC-007).

The contract is specs/002-blueprint-spec-cli/contracts/c4-architecture.md. The
functions take a resolved spec and return Mermaid text. Service names come from
the resolution, so a catalog with other names gives other names.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from celian import c4 as c4_module
from celian.c4 import c4_context, c4_containers_gcp, c4_containers_local
from celian.catalog import Catalog, Option
from celian.findings import error
from celian.resolve import Resolution, resolve
from celian_catalog_testing import full_catalog, option, spec

SHOWN = "spec.yaml"
DECLARATION = re.compile(r"^\s*(\w+)\((\w+),")
RELATION = re.compile(r"^\s*Rel\((\w+), (\w+),")
LOCAL_COMBINATIONS = ("local-lite", "local-standard", "both-lite", "both-standard")
GCP_COMBINATIONS = ("both-lite", "both-standard", "gcp-only")
COMBINATIONS: dict[str, Mapping[str, Any]] = {
    "local-lite": spec(("local",), "lite"),
    "local-standard": spec(("local",), "standard"),
    "both-lite": spec(("local", "gcp"), "lite"),
    "both-standard": spec(("local", "gcp"), "standard"),
    "gcp-only": spec(("gcp",), None),
}
PRODUCT_NAMES = ("Postgres", "PostgreSQL", "Redis", "Keycloak", "Mailpit", "Envoy", "Flux", "GKE")


def _resolved(name: str, catalog: Catalog | None = None) -> tuple[Mapping[str, Any], Resolution]:
    data = COMBINATIONS[name]
    result = resolve(data, catalog or full_catalog(), SHOWN)
    assert result.ok, [one.render() for one in result.findings]
    return data, result


def _declared(text: str) -> dict[str, str]:
    """Alias to keyword, for every element declared in the text."""
    found: dict[str, str] = {}
    for line in text.splitlines():
        match = DECLARATION.match(line)
        if match and match.group(1) != "Rel":
            found[match.group(2)] = match.group(1)
    return found


def _relations(text: str) -> set[tuple[str, str]]:
    matches = (RELATION.match(line) for line in text.splitlines())
    return {(one.group(1), one.group(2)) for one in matches if one is not None}


def _depths(text: str) -> dict[str, int]:
    """Nesting depth of each declared alias: 0 outside every boundary, 1 inside the cluster."""
    depth = 0
    found: dict[str, int] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if stripped == "}":
            depth -= 1
            continue
        match = DECLARATION.match(line)
        if match and match.group(1) != "Rel":
            found[match.group(2)] = depth
        if stripped.endswith("{"):
            depth += 1
    return found


def _outside(text: str) -> set[str]:
    return {alias for alias, depth in _depths(text).items() if depth == 0}


def _inside(text: str) -> set[str]:
    return {alias for alias, depth in _depths(text).items() if depth == 1}


def _expected_local(name: str) -> tuple[dict[str, str], set[tuple[str, str]]]:
    declared = {
        "user": "Person",
        "cluster": "Container_Boundary",
        "front": "Container",
        "api": "Container",
        "gateway": "Container",
        "database": "ContainerDb",
        "cache": "ContainerDb",
        "secrets": "Container",
        "mirror": "Container_Ext",
    }
    related = {
        ("user", "gateway"),
        ("gateway", "front"),
        ("gateway", "api"),
        ("front", "api"),
        ("api", "database"),
        ("api", "cache"),
    }
    if name.endswith("standard"):
        declared |= {
            "gitops": "Container",
            "identity": "Container",
            "test_mail": "Container",
            "github": "System_Ext",
        }
        related |= {("gitops", "github"), ("api", "identity"), ("identity", "database")}
    return declared, related


GCP_DECLARED = {
    "user": "Person",
    "cluster": "Container_Boundary",
    "front": "Container",
    "api": "Container",
    "gateway": "Container_Ext",
    "database": "ContainerDb_Ext",
    "cache": "ContainerDb_Ext",
    "secrets": "Container_Ext",
    "gitops": "Container_Ext",
    "github": "System_Ext",
}
GCP_RELATED = {
    ("user", "gateway"),
    ("gateway", "front"),
    ("gateway", "api"),
    ("front", "api"),
    ("api", "database"),
    ("api", "cache"),
    ("gitops", "github"),
}


def _catalog_with(
    brick: str, local: Option | None = None, gcp: tuple[Option, ...] | None = None
) -> Catalog:
    base = full_catalog()
    changes: dict[str, Any] = {}
    if local is not None:
        changes["local"] = local
    if gcp is not None:
        changes["gcp"] = gcp
    return Catalog({**base.entries, brick: replace(base.entries[brick], **changes)})


# The context diagram.


@pytest.mark.parametrize("name", sorted(COMBINATIONS))
def test_context_declares_the_project_and_its_outside_systems(name: str) -> None:
    data, result = _resolved(name)
    text = c4_context(data, result)

    assert text.splitlines()[0] == "C4Context"
    assert 'System(project, "demo-spec", "Test.")' in text.splitlines()
    expected = {"user": "Person", "team": "Person", "project": "System", "github": "System_Ext"}
    if "gcp" in data["targets"]:
        expected["gcp"] = "System_Ext"
    assert _declared(text) == expected


@pytest.mark.parametrize("name", sorted(COMBINATIONS))
def test_context_relations_follow_the_contract(name: str) -> None:
    data, result = _resolved(name)
    related = {("user", "project"), ("team", "github"), ("github", "project")}
    if "gcp" in data["targets"]:
        related.add(("team", "gcp"))

    assert _relations(c4_context(data, result)) == related


# The container diagrams, one per target.


@pytest.mark.parametrize("name", LOCAL_COMBINATIONS)
def test_local_containers_declare_the_bricks_of_the_local_target(name: str) -> None:
    data, result = _resolved(name)
    text = c4_containers_local(data, result)
    declared, related = _expected_local(name)

    assert text.splitlines()[0] == "C4Container"
    assert _declared(text) == declared
    assert _relations(text) == related


@pytest.mark.parametrize("name", GCP_COMBINATIONS)
def test_gcp_containers_declare_the_bricks_of_the_gcp_target(name: str) -> None:
    data, result = _resolved(name)
    text = c4_containers_gcp(data, result)

    assert text.splitlines()[0] == "C4Container"
    assert _declared(text) == GCP_DECLARED
    assert _relations(text) == GCP_RELATED


def test_local_containers_refuse_a_spec_without_local_target() -> None:
    data, result = _resolved("gcp-only")

    with pytest.raises(ValueError):
        c4_containers_local(data, result)


def test_gcp_containers_refuse_a_spec_without_gcp_target() -> None:
    data, result = _resolved("local-lite")

    with pytest.raises(ValueError):
        c4_containers_gcp(data, result)


def test_a_refused_resolution_renders_nothing() -> None:
    data = COMBINATIONS["local-lite"]
    refused = Resolution((), (error(SHOWN, "/", "combination", "refused"),))

    with pytest.raises(ValueError):
        c4_context(data, refused)
    with pytest.raises(ValueError):
        c4_containers_local(data, refused)


# Placement: a managed service runs at the provider, outside the cluster boundary.


def test_gcp_managed_services_sit_outside_the_cluster_boundary() -> None:
    data, result = _resolved("gcp-only")
    text = c4_containers_gcp(data, result)

    assert _outside(text) == {
        "user",
        "cluster",
        "gateway",
        "database",
        "cache",
        "secrets",
        "gitops",
        "github",
    }
    assert _inside(text) == {"front", "api"}


def test_local_services_all_sit_inside_the_cluster_but_the_mirror() -> None:
    data, result = _resolved("local-standard")
    text = c4_containers_local(data, result)

    assert _outside(text) == {"user", "cluster", "mirror", "github"}
    assert _inside(text) == {
        "front",
        "api",
        "gateway",
        "database",
        "cache",
        "secrets",
        "gitops",
        "identity",
        "test_mail",
    }


def test_the_cluster_boundary_is_named_by_the_cluster_service() -> None:
    local_data, local_result = _resolved("local-lite")
    gcp_data, gcp_result = _resolved("gcp-only")

    assert 'Container_Boundary(cluster, "FakeKind"' in c4_containers_local(
        local_data, local_result
    )
    assert 'Container_Boundary(cluster, "FakeGke"' in c4_containers_gcp(gcp_data, gcp_result)


def test_self_hosted_cache_on_gcp_is_a_database_inside_the_cluster() -> None:
    catalog = _catalog_with("cache", gcp=(option("oss", "Alpha Cache", "9.1.4"),))
    data = spec(("gcp",), None, modes={"cache": "self-hosted"})
    result = resolve(data, catalog, SHOWN)
    assert result.ok, [one.render() for one in result.findings]

    text = c4_containers_gcp(data, result)

    assert 'ContainerDb(cache, "Alpha Cache", "9.1.4"' in text
    assert _depths(text)["cache"] == 1


def test_the_mirror_is_a_companion_of_the_local_cluster_only() -> None:
    local_data, local_result = _resolved("local-lite")
    gcp_data, gcp_result = _resolved("gcp-only")

    assert 'Container_Ext(mirror, "FakeMirror"' in c4_containers_local(local_data, local_result)
    assert "mirror" not in c4_containers_gcp(gcp_data, gcp_result)


# Names come from the resolved catalog, never from the module.


def test_service_names_come_from_the_resolution() -> None:
    catalog = _catalog_with(
        "database",
        local=option(service="Alpha Store", version="1.0"),
        gcp=(option("managed", "Alpha Sql", "18"),),
    )
    data, result = _resolved("both-standard", catalog)
    local = c4_containers_local(data, result)
    gcp = c4_containers_gcp(data, result)

    assert 'ContainerDb(database, "Alpha Store"' in local
    assert 'ContainerDb_Ext(database, "Alpha Sql"' in gcp
    assert "FakeDb" not in local + gcp
    assert "FakeSql" not in local + gcp


def test_the_module_source_names_no_product() -> None:
    # A substring test on the output would not do: "Flux" sits inside the fake "FakeFlux".
    source = Path(c4_module.__file__).read_text(encoding="utf-8")

    for banned in PRODUCT_NAMES:
        assert re.search(rf"\b{banned}\b", source) is None, banned


def test_the_gcp_project_id_and_region_never_appear() -> None:
    data, result = _resolved("gcp-only")
    texts = (
        c4_context(data, result),
        c4_containers_gcp(data, result),
    )

    for text in texts:
        assert "celian-demo-spec" not in text
        assert "europe-west9" not in text


# Labels and determinism.


def test_labels_escape_quotes_braces_and_line_breaks() -> None:
    original, result = _resolved("gcp-only")
    description = 'Dit "oui" {non}\nsur deux lignes'
    data = {**original, "project": {**original["project"], "description": description}}
    expected = 'System(project, "demo-spec", "Dit \'oui\' (non) sur deux lignes")'

    assert expected in c4_context(data, result).splitlines()


@pytest.mark.parametrize("name", sorted(COMBINATIONS))
def test_output_is_the_same_on_every_call(name: str) -> None:
    data, result = _resolved(name)

    assert c4_context(data, result) == c4_context(data, result)
    if "local" in data["targets"]:
        assert c4_containers_local(data, result) == c4_containers_local(data, result)
    if "gcp" in data["targets"]:
        assert c4_containers_gcp(data, result) == c4_containers_gcp(data, result)
