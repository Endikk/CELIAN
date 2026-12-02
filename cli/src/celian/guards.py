"""The guards of `celian generate` (spec 002, T055, T058; FR-010, FR-011; ADR-002, conditions 1, 3 and 6).

Every guard returns the lines that refuse, each naming its condition, or
nothing. They run before any rendering and write nothing. What they read of
the blueprint is the content of the commit that will be rendered, not the
working tree: Copier renders the commit, so a guard that read the working tree
could be satisfied by files that are never rendered.

Conditions 5 and 7 (no trust, isolated settings) are kept by `copier_run`.
"""

from __future__ import annotations

import re
from pathlib import Path

from celian import environment
from celian.gitrun import GitFailed, run_git

FULL_SHA = re.compile(r"[0-9a-fA-F]{40}")
CONDITION_ENVIRONMENT = "ADR-002, condition 1"
CONDITION_PYTHON = "ADR-003, condition 2"
CONDITION_SOURCE = "ADR-002, condition 3"
CONDITION_NO_CODE = "ADR-002, condition 6"

COPIER_FILES = ("copier.yml", "copier.yaml")
EXECUTABLE_KEYS = "_tasks|_migrations|_jinja_extensions"
KEY_PATTERN = rf"(^|[^A-Za-z0-9_])({EXECUTABLE_KEYS})([^A-Za-z0-9_]|$)"
KEY = re.compile(KEY_PATTERN, re.MULTILINE)
SUBDIRECTORY = re.compile(r"^_subdirectory\s*:\s*[\"']?([^\"'#\s]+)", re.MULTILINE)
TEMPLATE_SUFFIX_KEY = re.compile(r"^_templates_suffix\s*:", re.MULTILINE)
INCLUDE_TAG = re.compile(r"!include\b")
TEMPLATE_SUFFIX = ".jinja"


def environment_refusals() -> list[str]:
    """Python, Copier and Jinja2 at or above their floors."""
    return [
        f"{problem} ({CONDITION_PYTHON if problem.startswith('Python ') else CONDITION_ENVIRONMENT})"
        for problem in environment.problems()
    ]


def ref_refusals(ref: str) -> list[str]:
    if FULL_SHA.fullmatch(ref):
        return []
    return [
        f"--blueprint-ref {ref!r} is not a full commit SHA of 40 hexadecimal characters: "
        f"a tag, a branch or an abbreviated SHA is refused ({CONDITION_SOURCE})"
    ]


def source_refusals(source: Path, celian_root: Path) -> list[str]:
    if source.resolve() == celian_root.resolve():
        return []
    return [
        f"{source} is not the blueprint of the CELIAN repository ({celian_root}): "
        f"only that blueprint is rendered ({CONDITION_SOURCE})"
    ]


def execution_refusals(source: Path, sha: str) -> list[str]:
    """No `_tasks`, `_migrations` or `_jinja_extensions` in the commit `sha` of `source`."""
    found: list[str] = []
    config = _copier_config(source, sha)
    if isinstance(config, str):
        return [f"{config} ({CONDITION_SOURCE})"]
    name, text = config
    found.extend(_config_refusals(name, text))
    found.extend(_template_refusals(source, sha, text))
    return found


def _copier_config(source: Path, sha: str) -> tuple[str, str] | str:
    for name in COPIER_FILES:
        try:
            return name, run_git(source, "show", f"{sha}:{name}")
        except GitFailed:
            continue
    return f"commit {sha} of {source} holds no copier.yml"


def _config_refusals(name: str, text: str) -> list[str]:
    found = [
        f"{name} sets {match.group(2)}: a blueprint runs no code ({CONDITION_NO_CODE})"
        for match in KEY.finditer(text)
    ]
    if TEMPLATE_SUFFIX_KEY.search(text):
        found.append(
            f"{name} sets _templates_suffix: the suffix is {TEMPLATE_SUFFIX}, "
            f"so that every template is scanned ({CONDITION_NO_CODE})"
        )
    if INCLUDE_TAG.search(text):
        found.append(
            f"{name} uses !include: the included file would escape the scan ({CONDITION_NO_CODE})"
        )
    return found


def _template_refusals(source: Path, sha: str, config: str) -> list[str]:
    found = SUBDIRECTORY.search(config)
    folder = found.group(1).strip("/") if found else "."
    try:
        names = run_git(source, "ls-tree", "-r", "--name-only", sha, "--", folder).splitlines()
    except GitFailed as exc:
        return [f"{exc} ({CONDITION_SOURCE})"]
    refusals: list[str] = []
    for name in sorted(one for one in names if one.endswith(TEMPLATE_SUFFIX)):
        text = run_git(source, "show", f"{sha}:{name}")
        refusals.extend(
            f"{name} names {match.group(2)}: a blueprint runs no code ({CONDITION_NO_CODE})"
            for match in KEY.finditer(text)
        )
    return refusals


def destination_refusals(destination: Path) -> list[str]:
    if destination.exists() and not destination.is_dir():
        return [f"destination {destination} is not a directory"]
    if destination.is_dir() and any(destination.iterdir()):
        return [f"destination {destination} is not empty"]
    if not destination.parent.is_dir():
        return [f"the folder of the destination does not exist: {destination.parent}"]
    return []
