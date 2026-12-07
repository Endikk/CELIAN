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
from celian.answer_file import FOLDER_NAME
from celian.copier_config import read_config, special_entries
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
    """No code to run and nothing that escapes the scan in the commit `sha` of `source`.

    `copier.yml` is read as a YAML tree (celian.copier_config). The files of the
    folder that Copier renders are listed with `git ls-tree -r -z`: a link or a
    submodule is refused, because Copier replaces a link by the content it
    points to (`preserve_symlinks` is False by default).
    """
    config = _copier_config(source, sha)
    if isinstance(config, str):
        return [f"{config} ({CONDITION_SOURCE})"]
    name, text = config
    read = read_config(text)
    found = [f"{name} {problem} ({CONDITION_NO_CODE})" for problem in read.problems]
    found.extend(_template_refusals(source, sha, read.subdirectory))
    return found


def _copier_config(source: Path, sha: str) -> tuple[str, str] | str:
    for name in COPIER_FILES:
        try:
            return name, run_git(source, "show", f"{sha}:{name}")
        except GitFailed:
            continue
    return f"commit {sha} of {source} holds no copier.yml"


def _template_refusals(source: Path, sha: str, folder: str) -> list[str]:
    try:
        listing = run_git(source, "ls-tree", "-r", "-z", sha, "--", *COPIER_FILES, folder)
    except GitFailed as exc:
        return [f"{exc} ({CONDITION_SOURCE})"]
    special = special_entries(listing)
    refusals = [
        f"{path} is a {kind}: a blueprint holds none, its content would escape the scan ({CONDITION_NO_CODE})"
        for kind, path in special
    ]
    skipped = {path for _, path in special}
    names = (record.partition("\t")[2] for record in listing.split("\0"))
    for name in sorted(one for one in names if one.endswith(TEMPLATE_SUFFIX) and one not in skipped):
        text = run_git(source, "show", f"{sha}:{name}")
        refusals.extend(
            f"{name} names {match.group(2)}: a blueprint runs no code ({CONDITION_NO_CODE})"
            for match in KEY.finditer(text)
        )
    return refusals


def destination_refusals(destination: Path) -> list[str]:
    # `celian answers --pending` keeps this folder empty beside the answers
    # file: the next answer of an interview would land in the project (S40-1).
    if FOLDER_NAME in (destination.name, destination.resolve().name):
        return [f"destination {destination} is the folder of the answers of the interview"]
    if destination.exists() and not destination.is_dir():
        return [f"destination {destination} is not a directory"]
    if destination.is_dir() and any(destination.iterdir()):
        return [f"destination {destination} is not empty"]
    if not destination.parent.is_dir():
        return [f"the folder of the destination does not exist: {destination.parent}"]
    return []
