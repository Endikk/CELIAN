"""Checks of the hygiene of the blueprint templates (spec 002, T064; FR-009, FR-010; RS-02; ADR-002, condition 6; S23).

Pure functions over a blueprint folder and the text of `copier.yml`, so that
the test module can run each one on the real blueprint and on a small broken
tree, to prove that it fails when it should.

Rules:

- a `.jinja` file holds at least one variable (`{{`) or one condition (`{%`);
- the suffix never sits inside a condition of a file name, and a folder never
  carries it;
- neither `copier.yml` nor a `.jinja` file names `_tasks`, `_migrations` or
  `_jinja_extensions`, nor sets `_templates_suffix` or uses `!include`;
- no `.jinja` file holds an image digest (RS-02, S23).
"""

from __future__ import annotations

import re
from pathlib import Path

SUFFIX = ".jinja"
SYNTAX = re.compile(r"\{\{|\{%")
EXECUTABLE = re.compile(r"(^|[^A-Za-z0-9_])(_tasks|_migrations|_jinja_extensions)([^A-Za-z0-9_]|$)", re.MULTILINE)
SUFFIX_KEY = re.compile(r"^_templates_suffix\s*:", re.MULTILINE)
INCLUDE = re.compile(r"!include\b")
DIGEST = re.compile(r"@sha256:[0-9a-f]{64}")


def template_files(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob(f"*{SUFFIX}") if path.is_file())


def _text(path: Path) -> str:
    return path.read_bytes().decode("utf-8", errors="replace")


def syntax_problems(root: Path) -> list[str]:
    return [
        f"{path.relative_to(root)}: a {SUFFIX} file holds no variable and no condition"
        for path in template_files(root)
        if not SYNTAX.search(_text(path))
    ]


def name_problems(root: Path) -> list[str]:
    problems: list[str] = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        for part in relative.parts:
            if path.is_dir() and part.endswith(SUFFIX):
                problems.append(f"{relative}: a folder never carries {SUFFIX}")
            body = part[: -len(SUFFIX)] if part.endswith(SUFFIX) else part
            if "{%" in body and SUFFIX in body:
                problems.append(f"{relative}: {SUFFIX} sits inside a condition of a name")
    return list(dict.fromkeys(problems))


def execution_problems(config: str, root: Path) -> list[str]:
    problems = [f"copier.yml names {match.group(2)}" for match in EXECUTABLE.finditer(config)]
    if SUFFIX_KEY.search(config):
        problems.append("copier.yml sets _templates_suffix")
    if INCLUDE.search(config):
        problems.append("copier.yml uses !include")
    for path in template_files(root):
        problems.extend(
            f"{path.relative_to(root)} names {match.group(2)}" for match in EXECUTABLE.finditer(_text(path))
        )
    return problems


def digest_problems(root: Path) -> list[str]:
    return [
        f"{path.relative_to(root)}: a {SUFFIX} file holds an image digest"
        for path in template_files(root)
        if DIGEST.search(_text(path))
    ]


def all_problems(config: str, root: Path) -> list[str]:
    return [
        *syntax_problems(root),
        *name_problems(root),
        *execution_problems(config, root),
        *digest_problems(root),
    ]
