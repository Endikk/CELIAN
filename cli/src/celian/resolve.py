"""Resolve a valid spec against the catalog (spec 002, T047; FR-006, FR-008; US-013; principles I and IV).

For every brick the spec asks for and every target it aims at, the catalog
gives one option, or the resolution refuses with the rule that says why
(data-model.md, "Resolution"). The resolution reads the catalog only: no service
name comes from the spec. A case that no rule classifies is refused
(`unclassified`), never guessed.

The result is all or nothing: one refusal and no brick comes out, so that
`generate` never starts from a half-resolved spec.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from celian.catalog import Catalog, Companion, Entry, Option, PendingItem
from celian.combinations import combination_findings
from celian.findings import Finding, Severity, error, has_errors

TARGET_ORDER = ("local", "gcp")
HOSTING_KIND = {"managed": "managed", "self-hosted": "oss"}


@dataclass(frozen=True)
class ResolvedCompanion:
    service: str
    version: str


@dataclass(frozen=True)
class ResolvedBrick:
    brick: str
    target: str
    mode: str
    option_index: int
    service: str | None
    version: str | None
    companions: tuple[ResolvedCompanion, ...]


@dataclass(frozen=True)
class Resolution:
    bricks: tuple[ResolvedBrick, ...]
    findings: tuple[Finding, ...]

    @property
    def ok(self) -> bool:
        return not has_errors(self.findings)

    @property
    def brick_count(self) -> int:
        return len({one.brick for one in self.bricks})


@dataclass(frozen=True)
class _Demand:
    brick: str
    target: str
    mode: str | None  # hosting mode on gcp, for a brick the spec declares
    declared: bool
    path: str

    @property
    def label(self) -> str:
        return f"{self.brick} on {self.target}"


def resolve(spec: Mapping[str, Any], catalog: Catalog, shown: str) -> Resolution:
    refused = combination_findings(spec, shown)
    if refused:
        return Resolution((), refused)
    findings: list[Finding] = []
    components = spec.get("components")
    if not isinstance(components, Mapping):
        message = "components must be a mapping of bricks"
        return Resolution((), (error(shown, "/components", "unclassified", message),))
    declared = _declared_bricks(components, catalog, shown, findings)
    bricks: list[ResolvedBrick] = []
    for demand in _demands(spec, declared):
        brick, found = _resolve_one(demand, catalog, shown)
        findings.extend(found)
        if brick is not None:
            bricks.append(brick)
    ordered = tuple(sorted(findings, key=_order))
    return Resolution(() if has_errors(ordered) else tuple(bricks), ordered)


def _order(finding: Finding) -> tuple[str, str, str, str]:
    return (finding.path, finding.rule, finding.severity.value, finding.message)


def _declared_bricks(
    components: Mapping[str, Any], catalog: Catalog, shown: str, findings: list[Finding]
) -> list[str]:
    """The bricks whose abstract value the catalog serves; refuse the others once."""
    kept: list[str] = []
    for brick in sorted(components):
        entry = catalog.get(brick)
        value = components[brick]
        if entry is None or _serves(entry, value):
            kept.append(brick)
            continue
        served = entry.abstract_value or "no abstract value"
        message = f"{value!r} is not served by the catalog entry {brick!r}, which serves {served}"
        findings.append(error(shown, f"/components/{brick}", "abstract-value", message))
    return kept


def _serves(entry: Entry, value: Any) -> bool:
    return entry.declared_by == "spec" and entry.abstract_value == value


def _demands(spec: Mapping[str, Any], declared: list[str]) -> list[_Demand]:
    targets = [name for name in TARGET_ORDER if name in spec["targets"]]
    profile = spec.get("profile")
    hosting = spec.get("hosting") or {}
    demands: list[_Demand] = []
    for target in targets:
        for brick in declared:
            demands.append(_declared_demand(brick, target, hosting))
        index = spec["targets"].index(target)
        for brick in _deduced(target, profile):
            demands.append(_Demand(brick, target, None, False, f"/targets/{index}"))
    return demands


def _declared_demand(brick: str, target: str, hosting: Mapping[str, Any]) -> _Demand:
    if target == "local":
        return _Demand(brick, target, None, True, f"/components/{brick}")
    chosen = hosting.get(brick) if isinstance(hosting, Mapping) else None
    mode = chosen.get("mode") if isinstance(chosen, Mapping) else None
    if not isinstance(mode, str):
        return _Demand(brick, target, None, True, f"/hosting/{brick}")
    return _Demand(brick, target, mode, True, f"/hosting/{brick}/mode")


def _deduced(target: str, profile: str | None) -> list[str]:
    """Bricks the target and the profile bring along (contracts/spec-v1.md, H7)."""
    bricks = ["kubernetes-cluster"]
    if target == "gcp" or profile == "standard":
        bricks.append("gitops")
    if target == "local" and profile == "standard":
        bricks.extend(["identity", "test-mail"])
    return bricks


def _resolve_one(
    demand: _Demand, catalog: Catalog, shown: str
) -> tuple[ResolvedBrick | None, list[Finding]]:
    entry = catalog.get(demand.brick)
    if entry is None:
        return None, [_refuse(shown, demand, "no-entry", "the catalog has no entry for this brick")]
    if demand.declared and demand.target == "gcp" and demand.mode is None:
        message = f"{demand.label}: the spec gives no hosting mode"
        return None, [error(shown, demand.path, "unclassified", message)]
    if not demand.declared and entry.declared_by == "spec":
        message = "a brick the target brings along is declared by the spec in the catalog"
        return None, [_refuse(shown, demand, "unclassified", message)]
    chosen = _choose(entry, demand, shown)
    if isinstance(chosen, Finding):
        return None, [chosen]
    index, option = chosen
    mode = _mode_of(option, demand.target)
    if mode is None:
        message = f"a {option.kind!r} option cannot serve this target"
        return None, [_refuse(shown, demand, "unclassified", message)]
    refusals = _refusals(option, demand, shown)
    if refusals:
        return None, refusals
    warnings = _warnings(option, demand, shown)
    return _brick(demand, mode, index, option), warnings


def _choose(entry: Entry, demand: _Demand, shown: str) -> tuple[int, Option] | Finding:
    if demand.target == "local":
        if entry.local is None:
            return _refuse(shown, demand, "no-entry", "the entry has no local target")
        return 0, entry.local
    if demand.declared:
        return _choose_hosted(entry, demand, shown)
    return _choose_deduced(entry, demand, shown)


def _choose_hosted(entry: Entry, demand: _Demand, shown: str) -> tuple[int, Option] | Finding:
    kind = HOSTING_KIND.get(demand.mode or "")
    if kind is None:
        return _refuse(shown, demand, "unclassified", f"unknown hosting mode {demand.mode!r}")
    matches = [(i, one) for i, one in enumerate(entry.gcp) if one.kind == kind]
    if not matches:
        message = f"the entry has no {kind!r} option on gcp for the mode {demand.mode!r}"
        return _refuse(shown, demand, "no-entry", message)
    if len(matches) > 1:
        message = f"the entry has {len(matches)} {kind!r} options on gcp: none is chosen by guess"
        return _refuse(shown, demand, "unclassified", message)
    return matches[0]


def _choose_deduced(entry: Entry, demand: _Demand, shown: str) -> tuple[int, Option] | Finding:
    if not entry.gcp:
        return _refuse(shown, demand, "no-entry", "the entry has no gcp target")
    if len(entry.gcp) == 1:
        return 0, entry.gcp[0]
    usable = [(i, one) for i, one in enumerate(entry.gcp) if _is_usable(one)]
    if len(usable) == 1:
        return usable[0]
    if not usable:
        return 0, entry.gcp[0]
    message = f"{len(usable)} options are covered and offered: none is chosen by guess"
    return _refuse(shown, demand, "unclassified", message)


def _is_usable(option: Option) -> bool:
    return option.validation == "covered" and option.offered


def _mode_of(option: Option, target: str) -> str | None:
    if target == "local":
        return "oss" if option.kind == "oss" else None
    return {"managed": "managed", "oss": "self-hosted", "absent": "absent"}.get(option.kind)


def _refusals(option: Option, demand: _Demand, shown: str) -> list[Finding]:
    found: list[Finding] = []
    if option.status is not None and option.status != "active":
        message = f"status is {option.status!r}: only 'active' resolves"
        found.append(_refuse(shown, demand, "status", message))
    if option.validation != "covered":
        message = "the validation matrix does not cover this option"
        found.append(_refuse(shown, demand, "not-covered", message))
    elif not option.offered:
        found.append(_refuse(shown, demand, "not-offered", "the catalog does not offer this option"))
    found.extend(_blocking(option, demand, shown))
    return found


def _blocking(option: Option, demand: _Demand, shown: str) -> list[Finding]:
    found: list[Finding] = []
    stopping = [item for item in option.pending if item.blocking]
    if stopping:
        message = f"open fields that block (principle IV): {_names(stopping)}"
        found.append(_refuse(shown, demand, "pending", message))
    for companion in option.companions:
        stopping = [item for item in companion.pending if item.blocking]
        if stopping:
            message = f"companion {companion.service} has open fields that block: {_names(stopping)}"
            found.append(_refuse(shown, demand, "pending", message))
    return found


def _warnings(option: Option, demand: _Demand, shown: str) -> list[Finding]:
    found: list[Finding] = []
    soft = [item for item in option.pending if not item.blocking]
    if soft:
        message = f"open fields that do not block: {_names(soft)}"
        found.append(_warn(shown, demand, message))
    for companion in option.companions:
        soft = [item for item in companion.pending if not item.blocking]
        if soft:
            message = f"companion {companion.service} has open fields that do not block: {_names(soft)}"
            found.append(_warn(shown, demand, message))
    return found


def _names(items: list[PendingItem]) -> str:
    return ", ".join(f"{item.topic} ({item.owner})" for item in items)


def _refuse(shown: str, demand: _Demand, rule: str, message: str) -> Finding:
    return error(shown, demand.path, rule, f"{demand.label}: {message}")


def _warn(shown: str, demand: _Demand, message: str) -> Finding:
    return Finding(Severity.WARNING, shown, demand.path, "pending", f"{demand.label}: {message}")


def _brick(demand: _Demand, mode: str, index: int, option: Option) -> ResolvedBrick:
    return ResolvedBrick(
        brick=demand.brick,
        target=demand.target,
        mode=mode,
        option_index=index,
        service=option.service,
        version=option.version,
        companions=tuple(_companion(one) for one in option.companions),
    )


def _companion(companion: Companion) -> ResolvedCompanion:
    return ResolvedCompanion(companion.service, companion.version)
