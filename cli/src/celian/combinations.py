"""The combinations of targets and profile that the MVP offers (spec 002, T047; FR-005; H8).

The schema refuses most bad combinations already. The resolution checks them
again on its own and fails closed: it never relies on the schema for a fact it
depends on (principle I).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from celian.findings import ROOT_PATH, Finding, error

RULE = "combination"
LOCAL = frozenset({"local"})
GCP = frozenset({"gcp"})
BOTH = frozenset({"local", "gcp"})

# data-model.md, "Combinaison": five rows, no other.
ALLOWED: frozenset[tuple[frozenset[str], str | None]] = frozenset(
    {
        (LOCAL, "lite"),
        (LOCAL, "standard"),
        (BOTH, "lite"),
        (BOTH, "standard"),
        (GCP, None),
    }
)


def combination_findings(spec: Any, shown: str) -> tuple[Finding, ...]:
    if not isinstance(spec, Mapping):
        return (error(shown, ROOT_PATH, RULE, "the spec is not a mapping"),)
    targets = spec.get("targets")
    if not _is_target_list(targets):
        message = "targets must be a non-empty list of distinct names"
        return (error(shown, "/targets", RULE, message),)
    found: list[Finding] = []
    profile = spec.get("profile")
    chosen = frozenset(targets)
    if not _is_offered(chosen, profile):
        path = "/profile" if chosen <= BOTH else "/targets"
        message = (
            f"targets {sorted(chosen)} with profile {profile!r} is not a combination "
            f"the MVP offers: {_offered_text()}"
        )
        found.append(error(shown, path, RULE, message))
    if "hosting" in spec and "gcp" not in chosen:
        found.append(error(shown, "/hosting", RULE, "hosting is only allowed with the gcp target"))
    return tuple(sorted(found, key=lambda finding: finding.path))


def _is_target_list(targets: Any) -> bool:
    return (
        isinstance(targets, list)
        and bool(targets)
        and all(isinstance(name, str) for name in targets)
        and len(set(targets)) == len(targets)
    )


def _is_offered(targets: frozenset[str], profile: Any) -> bool:
    if profile is not None and not isinstance(profile, str):
        return False
    return (targets, profile) in ALLOWED


def _offered_text() -> str:
    rows = sorted((sorted(targets), profile) for targets, profile in ALLOWED)
    return ", ".join(f"{'+'.join(names)}/{profile or 'no profile'}" for names, profile in rows)
