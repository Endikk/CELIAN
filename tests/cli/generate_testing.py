"""Builders shared by the `celian generate` tests (spec 002, T055 to T057, T109).

The blueprint of these tests is a copy of the Copier fixture of T009
(tests/blueprint/trial/fixture), turned into a Git repository inside tmp_path.
It stands for the repository of CELIAN: `source` and `celian_root` of a
request both point at it, the way the CLI points them at the real repository.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from celian.generate import GenerateRequest
from celian_catalog_testing import REAL_CATALOG

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "tests" / "blueprint" / "trial" / "fixture"
GOLDEN_SPEC = REPO / "schema" / "examples" / "valid" / "golden.yaml"
SCHEMA = REPO / "schema" / "spec.schema.json"
MINI = "blueprints/mini"


@dataclass(frozen=True)
class Blueprint:
    path: Path
    sha: str


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)
    return done.stdout.strip()


def make_blueprint(
    tmp_path: Path,
    name: str = "blueprint",
    extra_config: str = "",
    extra_files: Mapping[str, str] | None = None,
) -> Blueprint:
    """Copy the fixture to a new repository, add lines to copier.yml and files."""
    path = tmp_path / name
    shutil.copytree(FIXTURE, path)
    if extra_config:
        with (path / "copier.yml").open("a", encoding="utf-8") as handle:
            handle.write(extra_config)
    for relative, text in (extra_files or {}).items():
        target = path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    git(path, "init", "-q", "-b", "main")
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "template")
    return Blueprint(path, git(path, "rev-parse", "HEAD"))


def request(
    blueprint: Blueprint,
    destination: Path,
    spec: Path = GOLDEN_SPEC,
    **overrides: object,
) -> GenerateRequest:
    fields: dict[str, object] = {
        "spec": spec,
        "destination": destination,
        "blueprint_ref": blueprint.sha,
        "source": blueprint.path,
        "celian_root": blueprint.path,
        "schema": SCHEMA,
        "catalog": REAL_CATALOG,
    }
    fields.update(overrides)
    return GenerateRequest(**fields)  # type: ignore[arg-type]


def tree(root: Path) -> dict[str, bytes]:
    """Every file under root (Git metadata excluded) with its bytes."""
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and ".git" not in path.relative_to(root).parts
    }
