"""Builders shared by the resolution tests (spec 002, T044 to T049).

Two kinds of catalogs, on purpose. The typed ones (`full_catalog`) never touch
YAML and carry invented service names, so a test can prove that a name comes
from the catalog and nowhere else. The YAML ones (`build_catalog`) start from
the real `catalog/` and lift every blocking open field, so that the CLI is
exercised on real entry shapes without the data decisions of E5a-27 (the
blocking fields that the golden repo seems to have closed) deciding the result.
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import yaml
from celian.catalog import Catalog, Companion, Entry, Option, PendingItem

REPO = Path(__file__).resolve().parents[2]
REAL_CATALOG = REPO / "catalog"

BRICK_VALUES = {
    "database": "postgres",
    "cache": "redis",
    "gateway": "gateway-api",
    "secrets": "kubernetes-secret",
}
SERVICE_NAMES = frozenset(
    {"FakeDb", "FakeSql", "FakeOperator", "FakeCache", "FakeMemstore", "FakeCacheChart"}
    | {"FakeGateway", "FakeGkeGateway", "FakeSecrets", "FakeSecretManager", "FakeKind"}
    | {"FakeGke", "FakeFlux", "FakeConfigSync", "FakeIdp", "FakeMail", "FakeMirror"}
)


def option(
    kind: str = "oss",
    service: str | None = "FakeService",
    version: str | None = "1.0.0",
    status: str | None = "active",
    validation: str = "covered",
    offered: bool = True,
    pending: tuple[PendingItem, ...] = (),
    companions: tuple[Companion, ...] = (),
) -> Option:
    return Option(kind, service, version, status, validation, offered, pending, companions)


def absent() -> Option:
    return option(kind="absent", service=None, version=None, status=None)


def entry(
    brick: str,
    declared_by: str = "spec",
    abstract_value: str | None = None,
    local: Option | None = None,
    gcp: tuple[Option, ...] = (),
) -> Entry:
    return Entry(brick, declared_by, abstract_value, local, gcp)


def catalog_of(*entries: Entry) -> Catalog:
    return Catalog({one.id: one for one in entries})


def full_catalog() -> Catalog:
    """The eight bricks of the data model, with invented service names."""
    return catalog_of(
        entry(
            "database",
            abstract_value="postgres",
            local=option(service="FakeDb", version="18.7"),
            gcp=(
                option("managed", "FakeSql", "18"),
                option("oss", "FakeOperator", "1.30.2", validation="not-covered", offered=False),
            ),
        ),
        entry(
            "cache",
            abstract_value="redis",
            local=option(service="FakeCache", version="9.1.4"),
            gcp=(
                option("managed", "FakeMemstore", "9.0"),
                option(
                    "oss", "FakeCacheChart", "1.0.0", validation="not-covered", offered=False
                ),
            ),
        ),
        entry(
            "gateway",
            abstract_value="gateway-api",
            local=option(service="FakeGateway", version="1.10.0"),
            gcp=(option("managed", "FakeGkeGateway", None),),
        ),
        entry(
            "secrets",
            abstract_value="kubernetes-secret",
            local=option(service="FakeSecrets", version=None),
            gcp=(option("managed", "FakeSecretManager", None),),
        ),
        entry(
            "kubernetes-cluster",
            declared_by="target",
            local=option(
                service="FakeKind",
                version="0.33.0",
                companions=(Companion("FakeMirror", "1.2.3"),),
            ),
            gcp=(option("managed", "FakeGke", "1.35"),),
        ),
        entry(
            "gitops",
            declared_by="target",
            local=option(service="FakeFlux", version="2.10.1"),
            gcp=(option("managed", "FakeConfigSync", None),),
        ),
        entry(
            "identity",
            declared_by="target",
            local=option(service="FakeIdp", version="26.8.2"),
            gcp=(option("managed", "FakeIdp", None, validation="not-covered", offered=False),),
        ),
        entry(
            "test-mail",
            declared_by="target",
            local=option(service="FakeMail", version="1.34.0"),
            gcp=(absent(),),
        ),
    )


def spec(
    targets: tuple[str, ...] = ("local", "gcp"),
    profile: str | None = "standard",
    modes: Mapping[str, str] | None = None,
    values: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """A spec as the schema accepts it, ready for the resolution."""
    chosen = {**BRICK_VALUES, **(values or {})}
    data: dict[str, Any] = {
        "schema_version": 1,
        "project": {"name": "demo-spec", "description": "Test.", "owners": ["@celian-owners"]},
        "targets": list(targets),
        "components": chosen,
    }
    if "local" in targets and profile is not None:
        data["profile"] = profile
    if "gcp" in targets:
        data["gcp"] = {"project_id": "celian-demo-spec", "region": "europe-west9"}
        wanted = {**{brick: "managed" for brick in BRICK_VALUES}, **(modes or {})}
        data["hosting"] = {
            brick: {"mode": mode, "reason": "Test."} for brick, mode in wanted.items()
        }
    return data


# Catalogs written as YAML, derived from the real one.

Entries = dict[str, dict[str, Any]]
Mutation = Callable[[Entries], None]


def _lift(node: Any) -> Any:
    """Drop every open field that blocks (blocking true, or absent), anywhere."""
    if isinstance(node, dict):
        lifted = {key: _lift(value) for key, value in node.items()}
        if isinstance(lifted.get("pending"), list):
            kept = [item for item in lifted["pending"] if item.get("blocking", True) is False]
            if kept:
                lifted["pending"] = kept
            else:
                del lifted["pending"]
        return lifted
    if isinstance(node, list):
        return [_lift(item) for item in node]
    return node


def _without_cache(entries: Entries) -> None:
    del entries["cache"]


def _database_not_offered(entries: Entries) -> None:
    entries["database"]["targets"]["gcp"][0]["offered"] = False


def _database_blocking_pending(entries: Entries) -> None:
    entries["database"]["targets"]["gcp"][0]["pending"] = [
        {"topic": "blocker-test", "owner": "OPS", "note": "Champ bloquant d'essai."}
    ]


MUTATIONS: dict[str, Mutation] = {
    "lifted": lambda entries: None,
    "without-cache": _without_cache,
    "database-not-offered": _database_not_offered,
    "database-blocking-pending": _database_blocking_pending,
}


def build_catalog(directory: Path, mutation: str = "lifted") -> Path:
    """Write the real catalog, blocking fields lifted, then one named change."""
    entries: Entries = {}
    for path in sorted(REAL_CATALOG.glob("*.yaml")):
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
        entries[path.stem] = _lift(copy.deepcopy(loaded))
    MUTATIONS[mutation](entries)
    directory.mkdir(parents=True, exist_ok=True)
    for brick, data in entries.items():
        text = yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=1000)
        (directory / f"{brick}.yaml").write_text(text, encoding="utf-8")
    return directory
