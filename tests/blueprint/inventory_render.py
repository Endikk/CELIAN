"""The inventory read as a render (spec 002, step 8; FR-012, FR-013; D5 and D8 of 2026-12-02).

`inventory_support` checks the inventory against the golden repo. This module
answers what a render holds: which golden files a given spec renders (layer,
`when_targets`, `only_profile`), under which path (`rendered_as`), which files
only a render has (`rendered_only`), and which of them the project owns, so
that `_skip_if_exists` of copier.yml can be compared with the inventory.

A file of owner `celian` is never rendered.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import pathspec
from inventory_support import TARGETS, classify, patterns_of, path_layer

RENDERED_ONLY_KEYS = {"path", "layer", "owner", "why", "required"}
RENDERED_ONLY_OWNERS = ("project", "blueprint")


def rendered_only_of(inventory: dict[str, Any]) -> list[dict[str, Any]]:
    entries = inventory.get("rendered_only")
    return entries if isinstance(entries, list) else []


def renders(pattern: dict[str, Any], targets: Iterable[str], profile: str | None) -> bool:
    """Whether the files of `pattern` are in a render of these targets and this profile (D8)."""
    named = set(targets)
    layer = pattern.get("layer")
    if layer in TARGETS and layer not in named:
        return False
    if not set(pattern.get("when_targets", [])) <= named:
        return False
    only = pattern.get("only_profile")
    return only is None or ("local" in named and profile == only)


def rendered_path(path: str, pattern: dict[str, Any]) -> str:
    return str(pattern.get("rendered_as", path))


def rendered_map(files: Iterable[str], inventory: dict[str, Any]) -> dict[str, str]:
    """Every path of a complete render, with its owner: the golden files and the rendered-only files."""
    patterns = patterns_of(inventory)
    result: dict[str, str] = {}
    for path, index in classify(files, inventory).items():
        if index is None or patterns[index].get("owner") == "celian":
            continue
        result[rendered_path(path, patterns[index])] = str(patterns[index]["owner"])
    for entry in rendered_only_of(inventory):
        result[str(entry["path"])] = str(entry["owner"])
    return result


def expected_render(
    files: Iterable[str], inventory: dict[str, Any], targets: Iterable[str], profile: str | None
) -> dict[str, str]:
    """Rendered path to golden path, for the golden files that a render of these targets holds."""
    patterns = patterns_of(inventory)
    named = list(targets)
    return {
        rendered_path(path, patterns[index]): path
        for path, index in classify(files, inventory).items()
        if index is not None
        and patterns[index].get("owner") != "celian"
        and renders(patterns[index], named, profile)
    }


def rendered_only_problems(files: Iterable[str], inventory: dict[str, Any]) -> list[str]:
    files = list(files)
    problems: list[str] = []
    seen: set[str] = set()
    patterns = patterns_of(inventory)
    # A golden file that moves (`rendered_as`) frees its path: the README is replaced by a short one.
    golden_paths = {
        path
        for path, index in classify(files, inventory).items()
        if index is not None and "rendered_as" not in patterns[index] and patterns[index].get("owner") != "celian"
    }
    for index, entry in enumerate(rendered_only_of(inventory)):
        where = f"rendered_only {index}"
        if not isinstance(entry, dict):
            problems.append(f"{where}: must be a mapping")
            continue
        where = f"{where} ({entry.get('path', '?')})"
        extra = set(entry) - RENDERED_ONLY_KEYS
        if extra:
            problems.append(f"{where}: unknown keys {sorted(extra)}")
        path = entry.get("path")
        if not (isinstance(path, str) and path and not path.startswith("/")):
            problems.append(f"{where}: path must be a relative path")
            continue
        if path in seen:
            problems.append(f"{where}: listed twice")
        seen.add(path)
        if path in golden_paths:
            problems.append(f"{where}: the golden repo already holds {path}")
        if entry.get("owner") not in RENDERED_ONLY_OWNERS:
            problems.append(f"{where}: owner must be one of {RENDERED_ONLY_OWNERS}")
        if entry.get("layer") != path_layer(path):
            problems.append(f"{where}: the path gives layer {path_layer(path)}, the entry says {entry.get('layer')}")
        if not (isinstance(entry.get("why"), str) and entry["why"].strip()):
            problems.append(f"{where}: why must say in a sentence why the file is ranked so")
        if not isinstance(entry.get("required"), bool):
            problems.append(f"{where}: required must be true or false")
    return problems


def project_paths(inventory: dict[str, Any]) -> list[str]:
    """The paths of the patterns that the project owns, then those of the rendered-only files it owns."""
    found: list[str] = []
    for pattern in patterns_of(inventory):
        if pattern.get("owner") == "project":
            found.extend(str(path) for path in pattern["paths"])
    found.extend(str(entry["path"]) for entry in rendered_only_of(inventory) if entry.get("owner") == "project")
    return list(dict.fromkeys(found))


def skip_patterns(inventory: dict[str, Any]) -> list[str]:
    """`_skip_if_exists`: the project paths, a root file anchored by a leading slash."""
    return [f"/{path}" if "/" not in path else path for path in project_paths(inventory)]


def skipped_paths(paths: Iterable[str], patterns: Iterable[str]) -> set[str]:
    """The paths that Copier would skip, with the pattern syntax it uses (gitignore, pathspec)."""
    try:
        spec = pathspec.PathSpec.from_lines("gitignore", list(patterns))
    except KeyError:
        spec = pathspec.PathSpec.from_lines("gitwildmatch", list(patterns))
    return {path for path in paths if spec.match_file(path)}


__all__ = [
    "expected_render",
    "project_paths",
    "rendered_map",
    "rendered_only_of",
    "rendered_only_problems",
    "rendered_path",
    "renders",
    "skip_patterns",
    "skipped_paths",
]
