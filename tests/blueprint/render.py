"""Render a spec with `celian.generate` into a temporary folder (spec 002, T063).

`celian generate` renders a commit, not the working tree (Copier clones the
source at `vcs_ref`). The blueprint tests must see the files that are being
written, committed or not, so the helper copies `copier.yml` and
`blueprints/saas-b2b/` of the working tree into a new Git repository, commits
them there, and gives that repository to `generate` as both `source` and
`celian_root`, the way the CLI points both at the repository of CELIAN.

A render is slow (about 7 seconds for 700 files, ADR-020), so one spec is
rendered once per test process. The folders are removed when the process ends.
The caller asks for the `isolated_environment` fixture of conftest.py.
"""

from __future__ import annotations

import atexit
import contextlib
import io
import shutil
import subprocess
import tempfile
from pathlib import Path

from celian.generate import GenerateRequest, generate

REPO = Path(__file__).resolve().parents[2]
SCHEMA = REPO / "schema" / "spec.schema.json"
CATALOG = REPO / "catalog"
EXAMPLES = REPO / "schema" / "examples" / "valid"
BLUEPRINT = "blueprints/saas-b2b"
SOURCES = ("copier.yml", BLUEPRINT)

_CACHE: dict[Path, Path] = {}
_FOLDERS: list[Path] = []


class RenderRefused(AssertionError):
    """`generate` did not render: its messages are in the text."""


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)
    return done.stdout.strip()


def _scratch() -> Path:
    folder = Path(tempfile.mkdtemp(prefix="celian-render-"))
    _FOLDERS.append(folder)
    return folder


def _cleanup() -> None:
    for folder in _FOLDERS:
        shutil.rmtree(folder, ignore_errors=True)


atexit.register(_cleanup)


def snapshot_of(project: Path) -> Path:
    """The repository that `render` made next to `project` and rendered from."""
    return project.parent / "celian"


def snapshot_repository(folder: Path) -> tuple[Path, str]:
    """Copy what the working tree holds of the blueprint to a Git repository, and commit it."""
    repo = folder / "celian"
    repo.mkdir()
    for name in SOURCES:
        source = REPO / name
        if source.is_dir():
            shutil.copytree(source, repo / name, symlinks=True)
        elif source.is_file():
            shutil.copy2(source, repo / name)
    (repo / "README.md").write_text("snapshot of the blueprint\n", encoding="utf-8")
    _git(repo, "init", "-q", "-b", "main")
    # -f: the blueprint tracks files that its own .gitignore would hide (a policy
    # fixture named *.auto.tfvars). A commit of the real repository holds them.
    _git(repo, "add", "-A", "-f")
    _git(repo, "commit", "-q", "-m", "snapshot")
    return repo, _git(repo, "rev-parse", "HEAD")


def render(spec: Path, destination: Path) -> Path:
    """Render `spec` into `destination`, which must not exist, and return it."""
    repo, sha = snapshot_repository(destination.parent)
    request = GenerateRequest(
        spec=spec,
        destination=destination,
        blueprint_ref=sha,
        source=repo,
        celian_root=repo,
        schema=SCHEMA,
        catalog=CATALOG,
    )
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = generate(request)
    if code != 0:
        raise RenderRefused(f"generate exited with {code} for {spec.name}:\n{err.getvalue()}")
    return destination


def rendered(spec: Path) -> Path:
    """The render of `spec`, made once per process."""
    if spec not in _CACHE:
        _CACHE[spec] = render(spec, _scratch() / "project")
    return _CACHE[spec]


def tree(root: Path) -> dict[str, bytes]:
    """Every file under `root`, Git metadata excluded, with its bytes."""
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and ".git" not in path.relative_to(root).parts
    }
