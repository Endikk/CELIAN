"""Run Copier for `celian generate` (spec 002, T059; FR-010, FR-011; RS-03; ADR-002, conditions 5 and 7).

Copier is called as a library, with `run_copy`, `unsafe` false and no trust.
For the length of the call, `COPIER_SETTINGS_PATH` names a settings file in a
temporary folder that holds no `trust` list: no setting of the machine can
grant trust to a template (R-23). The variable is put back afterwards.

`copier_data` maps the spec and its resolution to the data of Copier, the list
of contracts/blueprint-layout.md. Every value is given, so Copier asks nothing.
The three C4 blocks (`c4_context`, `c4_containers_local`, `c4_containers_gcp`) come from
celian.c4 (T085, FR-014).
"""

from __future__ import annotations

import os
import re
import tempfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from copier import run_copy

from celian.c4 import c4_containers_gcp, c4_containers_local, c4_context
from celian.neutral import neutral_owner, neutral_reason
from celian.resolve import OpenField, Resolution, ResolvedBrick

SETTINGS_TEXT = "defaults: {}\n"
MAJOR = re.compile(r"\d+")
LINE = re.compile(r"\d+\.\d+")
MESSAGE_LIMIT = 500


class RenderFailed(Exception):
    """Copier stopped: the message is its own, on one line, without a stack trace."""


@contextmanager
def isolated_settings() -> Iterator[Path]:
    """Point Copier at a settings file without `trust`, then restore the variable."""
    with tempfile.TemporaryDirectory(prefix="celian-settings-") as folder:
        settings = Path(folder) / "settings.yml"
        settings.write_text(SETTINGS_TEXT, encoding="utf-8")
        previous = os.environ.get("COPIER_SETTINGS_PATH")
        os.environ["COPIER_SETTINGS_PATH"] = str(settings)
        try:
            yield settings
        finally:
            if previous is None:
                os.environ.pop("COPIER_SETTINGS_PATH", None)
            else:
                os.environ["COPIER_SETTINGS_PATH"] = previous


def render(source: Path, destination: Path, sha: str, data: Mapping[str, Any]) -> None:
    """Render the commit `sha` of `source` into `destination`, which must not exist yet."""
    with isolated_settings():
        try:
            run_copy(
                str(source),
                destination,
                data=dict(data),
                vcs_ref=sha,
                defaults=True,
                overwrite=False,
                quiet=True,
                unsafe=False,
            )
        except Exception as exc:  # noqa: BLE001 - Copier's own errors end as one line, code 2
            detail = " ".join(str(exc).split())[:MESSAGE_LIMIT]
            raise RenderFailed(f"{type(exc).__name__}: {detail}") from exc


def copier_data(
    spec: Mapping[str, Any], resolution: Resolution, extra: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """The data of Copier for a valid spec and its resolution."""
    project = spec["project"]
    targets = list(spec["targets"])
    data: dict[str, Any] = {
        "project_name": project["name"],
        "project_description": project.get("description", ""),
        "owners": list(project.get("owners", [])),
        "targets": targets,
        "resolved": resolved_options(resolution),
        "open_fields": [_open_field(one) for one in resolution.open_fields],
        **platform_values(resolution),
    }
    if "profile" in spec:
        data["profile"] = spec["profile"]
    if "repository" in project:
        data["repository"] = project["repository"]
    if "gcp" in targets:
        gcp = spec["gcp"]
        data["gcp_project_id"] = gcp["project_id"]
        data["gcp_region"] = gcp["region"]
    data.update(c4_blocks(spec, resolution))
    data.update(extra or {})
    return data


def resolved_options(resolution: Resolution) -> dict[str, dict[str, dict[str, Any]]]:
    """For each brick and each target: service, mode, version and companions."""
    resolved: dict[str, dict[str, dict[str, Any]]] = {}
    for brick in resolution.bricks:
        resolved.setdefault(brick.brick, {})[brick.target] = {
            "service": brick.service,
            "mode": brick.mode,
            "version": brick.version,
            "companions": [
                {"service": one.service, "version": one.version} for one in brick.companions
            ],
        }
    return resolved


def platform_values(resolution: Resolution) -> dict[str, str]:
    """The values of `platform.yaml` that the catalog serves, by the data-model rules.

    `kubernetes_minor` is not here: the catalog holds the version of the local
    cluster tool, not the Kubernetes minor, so the blueprint keeps it.
    """
    values: dict[str, str] = {}
    database = _version_of(resolution, "database")
    if database and (major := MAJOR.match(database)):
        values["postgres_major"] = major.group(0)
    cache = _version_of(resolution, "cache")
    if cache and (line := LINE.match(cache)):
        values["cache_engine_line"] = line.group(0)
    return values


def _version_of(resolution: Resolution, name: str) -> str | None:
    found: list[ResolvedBrick] = [one for one in resolution.bricks if one.brick == name]
    ordered = sorted(found, key=lambda one: one.target != "local")
    return next((one.version for one in ordered if one.version), None)


def _open_field(one: OpenField) -> dict[str, str | None]:
    return {
        "brick": one.brick,
        "target": one.target,
        "field": one.field,
        "owner": neutral_owner(one.owner),
        "reason": neutral_reason(one.reason),
        "companion": one.companion,
    }


def c4_blocks(spec: Mapping[str, Any], resolution: Resolution) -> dict[str, str]:
    """The Mermaid texts of celian.c4. A target the spec does not name gets an empty text."""
    targets = spec["targets"]
    return {
        "c4_context": c4_context(spec, resolution),
        "c4_containers_local": c4_containers_local(spec, resolution) if "local" in targets else "",
        "c4_containers_gcp": c4_containers_gcp(spec, resolution) if "gcp" in targets else "",
    }
