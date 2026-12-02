"""The C4 diagrams of a generated project (spec 002, T085; FR-014; RS-08).

Three pure functions turn a resolved spec into Mermaid text: the context
diagram, and one container diagram per target (local, gcp). The text goes into
`docs/architecture.md` of the generated project. Contract:
specs/002-blueprint-spec-cli/contracts/c4-architecture.md.

Every service name comes from the resolution (principle II). The names written
here are the blueprint's (React, .NET) and the two external systems that no
catalog entry holds (GitHub, Google Cloud), as the contract lists them.

The output is deterministic: no date, no SHA, no path, no account identifier.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from celian.resolve import Resolution, ResolvedBrick

INDENT = "  "
# A label must not break the Mermaid syntax: no double quote, no brace (E11-6).
LABEL_SAFE = str.maketrans({'"': "'", "{": "(", "}": ")"})
FRONT_LABEL = "Front"
FRONT_TECH = "React, TypeScript"
API_LABEL = "API"
API_TECH = ".NET"
USER_LABEL = "Utilisateur du produit"
TEAM_LABEL = "Équipe du projet"
GITHUB_LABEL = "GitHub, dépôt et CI"
GOOGLE_CLOUD_LABEL = "Google Cloud"
GCP_PLAN_LABEL = "Applique le plan OpenTofu, depuis son poste, hors CELIAN"

# (brick, alias, kind): a database is drawn as ContainerDb, the others as Container.
SERVED_BRICKS = (
    ("gateway", "gateway", "container"),
    ("database", "database", "database"),
    ("cache", "cache", "database"),
    ("secrets", "secrets", "container"),
    ("gitops", "gitops", "container"),
    ("identity", "identity", "container"),
    ("test-mail", "test_mail", "container"),
)
# (source, target, label): drawn only when both ends are declared.
RELATIONS = (
    ("user", "gateway", "Appelle"),
    ("gateway", "front", "Route vers l'interface"),
    ("gateway", "api", "Route vers l'API"),
    ("front", "api", "Appelle l'API"),
    ("api", "database", "Lit et écrit"),
    ("api", "cache", "Met en cache"),
    ("api", "identity", "Vérifie l'identité"),
    ("identity", "database", "Stocke les comptes"),
    ("gitops", "github", "Lit le dépôt"),
)


def c4_context(spec: Mapping[str, Any], resolution: Resolution) -> str:
    """The context diagram: the users, the project, GitHub and, on gcp, Google Cloud."""
    _require_resolved(resolution)
    project = spec["project"]
    elements = [
        _element("Person", "user", USER_LABEL),
        _element("Person", "team", TEAM_LABEL),
        _element("System", "project", project["name"], project["description"]),
        _element("System_Ext", "github", GITHUB_LABEL),
    ]
    related = [
        _rel("user", "project", "Utilise"),
        _rel("team", "github", "Pousse le code et ouvre les PR"),
        _rel("github", "project", "Exécute la CI du projet"),
    ]
    if "gcp" in spec["targets"]:
        elements.append(_element("System_Ext", "gcp", GOOGLE_CLOUD_LABEL))
        related.append(_rel("team", "gcp", GCP_PLAN_LABEL))
    return _text(["C4Context", *elements, *related])


def c4_containers_local(spec: Mapping[str, Any], resolution: Resolution) -> str:
    """The container diagram of the local target: the cluster and what runs beside it."""
    return _containers(spec, resolution, "local")


def c4_containers_gcp(spec: Mapping[str, Any], resolution: Resolution) -> str:
    """The container diagram of the gcp target: the managed services sit outside the cluster."""
    return _containers(spec, resolution, "gcp")


def _containers(spec: Mapping[str, Any], resolution: Resolution, target: str) -> str:
    _require_resolved(resolution)
    if target not in spec["targets"]:
        raise ValueError(f"the spec does not target {target!r}: no container diagram for it")
    bricks = {one.brick: one for one in resolution.bricks if one.target == target}
    cluster = bricks["kubernetes-cluster"]
    inside = [
        _element("Container", "front", FRONT_LABEL, FRONT_TECH),
        _element("Container", "api", API_LABEL, API_TECH),
    ]
    outside: list[str] = []
    declared = {"user", "front", "api", "cluster"}
    for brick_name, alias, kind in SERVED_BRICKS:
        one = bricks.get(brick_name)
        if one is None or one.mode == "absent":
            continue
        keyword, is_inside = _keyword(kind, one)
        line = _element(keyword, alias, one.service, one.version)
        (inside if is_inside else outside).append(line)
        declared.add(alias)
    if target == "local":
        outside.extend(_mirrors(cluster))
        declared.update(_mirror_aliases(cluster))
    if "gitops" in declared:
        outside.append(_element("System_Ext", "github", GITHUB_LABEL))
        declared.add("github")
    lines = [
        "C4Container",
        _element("Person", "user", USER_LABEL),
        _element("Container_Boundary", "cluster", cluster.service) + " {",
        *(INDENT + line for line in inside),
        "}",
        *outside,
        *_relations(declared),
    ]
    return _text(lines)


def _keyword(kind: str, one: ResolvedBrick) -> tuple[str, bool]:
    """The Mermaid keyword of a brick, and whether it runs inside the cluster boundary.

    A managed service runs at the provider, outside the cluster.
    """
    managed = one.mode == "managed"
    if kind == "database":
        return ("ContainerDb_Ext" if managed else "ContainerDb"), not managed
    return ("Container_Ext" if managed else "Container"), not managed


def _mirrors(cluster: ResolvedBrick) -> list[str]:
    """The registry mirror, a companion of the local cluster (contract: local only)."""
    return [
        _element("Container_Ext", alias, companion.service, companion.version)
        for alias, companion in zip(_mirror_aliases(cluster), cluster.companions, strict=True)
    ]


def _mirror_aliases(cluster: ResolvedBrick) -> list[str]:
    return [
        "mirror" if index == 0 else f"mirror_{index + 1}"
        for index in range(len(cluster.companions))
    ]


def _relations(declared: set[str]) -> list[str]:
    return [
        _rel(source, target, label)
        for source, target, label in RELATIONS
        if source in declared and target in declared
    ]


def _require_resolved(resolution: Resolution) -> None:
    if not resolution.ok:
        raise ValueError("the resolution refuses the spec: no diagram is drawn")


def _element(keyword: str, alias: str, *fields: str | None) -> str:
    shown = [f'"{_label(one)}"' for one in fields if one]
    return f"{keyword}({', '.join([alias, *shown])})"


def _rel(source: str, target: str, label: str) -> str:
    return f'Rel({source}, {target}, "{_label(label)}")'


def _label(text: str) -> str:
    """One line, no double quote and no brace: a label must not break the Mermaid syntax."""
    flat = " ".join(text.split())
    return flat.translate(LABEL_SAFE)


def _text(lines: list[str]) -> str:
    return "\n".join(lines) + "\n"
