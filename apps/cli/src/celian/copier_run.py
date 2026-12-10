"""Run Copier for `celian generate` and `celian update` (spec 002, T059; spec 003, T018; FR-010, FR-011; RS-03; ADR-002, conditions 5 and 7).

Copier is called as a library, with `run_copy`, `unsafe` false and no trust.
For the length of the call, `COPIER_SETTINGS_PATH` names a settings file in a
temporary folder that holds no `trust` list: no setting of the machine can
grant trust to a template (R-23). The variable is put back afterwards.

The source given to Copier is the public address of CELIAN, which it writes
as `_src_path`. Each call runs in the Git context of celian.git_context, which
points that address at the clone, and with a cache of Copier of its own
(`COPIER_CACHE_DIR`), removed afterwards: no mirror is shared with a `copier`
run by hand (spec 003, T016; D26, RS-05).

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

from copier import run_copy, run_update

from celian.c4 import c4_containers_gcp, c4_containers_local, c4_context
from celian.git_context import CELIAN_URL, copier_git_environment
from celian.neutral import neutral_owner, neutral_reason
from celian.resolve import OpenField, Resolution, ResolvedBrick

SETTINGS_TEXT = "defaults: {}\n"
MAJOR = re.compile(r"\d+")
LINE = re.compile(r"\d+\.\d+")
MESSAGE_LIMIT = 500
DEFAULT_LOAD = "small"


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


@contextmanager
def isolated_cache() -> Iterator[Path]:
    """Point Copier at a cache folder of its own, then remove it and restore the variable."""
    with tempfile.TemporaryDirectory(prefix="celian-copier-cache-") as folder:
        previous = os.environ.get("COPIER_CACHE_DIR")
        os.environ["COPIER_CACHE_DIR"] = folder
        try:
            yield Path(folder)
        finally:
            if previous is None:
                os.environ.pop("COPIER_CACHE_DIR", None)
            else:
                os.environ["COPIER_CACHE_DIR"] = previous


@contextmanager
def copier_context(celian_root: Path) -> Iterator[None]:
    """Settings without trust, a cache of its own and the Git context, for one call to Copier."""
    with isolated_settings(), isolated_cache(), copier_git_environment(celian_root):
        yield


def render(source: Path, destination: Path, sha: str, data: Mapping[str, Any]) -> None:
    """Render the commit `sha` of the clone `source` into `destination`, which must not exist yet."""
    with copier_context(source):
        try:
            run_copy(
                CELIAN_URL,
                destination,
                data=dict(data),
                vcs_ref=sha,
                defaults=True,
                overwrite=False,
                quiet=True,
                unsafe=False,
            )
        except Exception as exc:  # noqa: BLE001 - Copier's own errors end as one line, code 2
            raise RenderFailed(one_line(exc)) from exc


def update_project(project: Path, source: Path, sha: str, data: Mapping[str, Any]) -> None:
    """Update `project` to the commit `sha` of the clone `source`, conflicts left inline.

    The arguments of contracts/cli-update.md (spec 003, T018). Copier reads N
    from `_src_path` and `_commit` of the project, which the CLI has checked.
    It returns normally when a conflict is left (ADR-002, condition 9).
    """
    with copier_context(source):
        try:
            run_update(
                project,
                data=dict(data),
                vcs_ref=sha,
                defaults=True,
                overwrite=True,
                quiet=True,
                conflict="inline",
                unsafe=False,
            )
        except Exception as exc:  # noqa: BLE001 - Copier's own errors end as one line, code 2
            raise RenderFailed(one_line(exc)) from exc


def one_line(exc: Exception) -> str:
    """The name and the message of an exception of Copier, on one line, without a stack trace."""
    detail = " ".join(str(exc).split())[:MESSAGE_LIMIT]
    return f"{type(exc).__name__}: {detail}"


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
        # Absent from a spec written before the field existed: small, the layer as it was.
        data["load"] = spec.get("load", DEFAULT_LOAD)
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
