"""`scripts/golden/render.sh` and `compare.sh` (spec 002, T092; FR-015).

The scripts run on a small copy of the repository, with a stub in place of the
Python that runs the CLI (`CELIAN_PYTHON`): the stub copies a prepared render
to the destination. What is tested is the work of the scripts around the CLI:
which files they compare, how they name a difference, when they replace the
golden repo, and when they refuse. The CLI itself is tested elsewhere, and the
real render by test_golden_equals_render.py and by the `golden-render` job.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = ("render.sh", "compare.sh")
NOT_KEPT = (".copier-answers.yml", "celian.lock.yaml")


@dataclass(frozen=True)
class Sandbox:
    root: Path
    built: Path
    env: dict[str, str]

    def golden(self) -> Path:
        return self.root / "golden" / "saas-b2b"

    def run(self, script: str, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(self.root / "scripts" / "golden" / script), *args],
            cwd=self.root,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )


def _write(root: Path, name: str, text: str, executable: bool = False) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if executable:
        path.chmod(path.stat().st_mode | stat.S_IXUSR)


def _git(root: Path, env: dict[str, str], *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, env=env, check=True, capture_output=True)


def _fill(root: Path) -> None:
    _write(root, "a.txt", "same\n")
    _write(root, "dir/b.txt", "same too\n")
    _write(root, "run.sh", "#!/bin/sh\n", executable=True)


@pytest.fixture
def sandbox(tmp_path: Path) -> Sandbox:
    root = tmp_path / "celian"
    for name in SCRIPTS:
        target = root / "scripts" / "golden" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / "scripts" / "golden" / name, target)
    _write(root, "schema/examples/valid/golden.yaml", "spec\n")
    _write(root, "copier.yml", "questions\n")
    _write(root, "blueprints/saas-b2b/file.txt", "template\n")
    built = tmp_path / "prepared-render"
    _fill(built)
    _write(built, ".git/HEAD", "ref: refs/heads/main\n")
    _write(built, ".copier-answers.yml", "_commit: x\n")
    _write(built, "celian.lock.yaml", "blueprint_sha: x\n")
    _fill(root / "golden" / "saas-b2b")
    stub = tmp_path / "fake-python"
    _write(stub.parent, stub.name, '#!/usr/bin/env bash\n[ "${FAKE_FAIL:-}" ] && exit 3\ncp -R "$FAKE_RENDER" "$5"\n', executable=True)
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path),
        "CELIAN_PYTHON": str(stub),
        "FAKE_RENDER": str(built),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
    }
    _git(root, env, "init", "-q")
    _git(root, env, "add", "-A")
    _git(root, env, "commit", "-q", "-m", "snapshot")
    return Sandbox(root=root, built=built, env=env)


def _names(root: Path) -> set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


def test_the_scripts_hold_no_heredoc() -> None:
    for name in SCRIPTS:
        assert "<<" not in (REPO / "scripts" / "golden" / name).read_text(encoding="utf-8"), name


def test_compare_passes_when_the_render_equals_the_golden(sandbox: Sandbox) -> None:
    done = sandbox.run("compare.sh")
    assert done.returncode == 0, done.stderr
    assert "equals" in done.stdout


def test_compare_names_each_file_that_differs(sandbox: Sandbox) -> None:
    golden = sandbox.golden()
    _write(golden, "a.txt", "changed in the golden\n")
    (golden / "dir" / "b.txt").unlink()
    _write(golden, "only-in-golden.txt", "x\n")
    (golden / "run.sh").chmod(0o644)
    done = sandbox.run("compare.sh")
    assert done.returncode == 1
    assert "differs: a.txt" in done.stderr
    assert "only in the render: dir/b.txt" in done.stderr
    assert "missing from the render: only-in-golden.txt" in done.stderr
    assert "mode differs: run.sh" in done.stderr
    assert "4 file(s)" in done.stderr


def test_compare_does_not_compare_the_files_that_depend_on_the_commit(sandbox: Sandbox) -> None:
    _write(sandbox.golden(), "celian.lock.yaml", "blueprint_sha: another\n")
    assert sandbox.run("compare.sh").returncode == 0


def test_compare_leaves_the_golden_repo_alone(sandbox: Sandbox) -> None:
    _write(sandbox.golden(), "a.txt", "changed\n")
    before = _names(sandbox.golden())
    sandbox.run("compare.sh")
    assert _names(sandbox.golden()) == before
    assert (sandbox.golden() / "a.txt").read_text(encoding="utf-8") == "changed\n"


def test_render_replaces_the_golden_repo_and_keeps_none_of_the_three_entries(sandbox: Sandbox) -> None:
    _write(sandbox.golden(), "stale.txt", "not in the render\n")
    done = sandbox.run("render.sh")
    assert done.returncode == 0, done.stderr
    assert _names(sandbox.golden()) == {"a.txt", "dir/b.txt", "run.sh"}
    assert not (sandbox.golden() / ".git").exists()
    assert os.access(sandbox.golden() / "run.sh", os.X_OK)
    assert sandbox.run("compare.sh").returncode == 0


def test_render_into_a_directory_leaves_the_golden_repo_alone(sandbox: Sandbox, tmp_path: Path) -> None:
    _write(sandbox.golden(), "stale.txt", "kept\n")
    target = tmp_path / "elsewhere"
    done = sandbox.run("render.sh", str(target))
    assert done.returncode == 0, done.stderr
    assert (target / "a.txt").is_file()
    assert (sandbox.golden() / "stale.txt").is_file()


def test_render_keeps_the_golden_repo_when_the_cli_fails(sandbox: Sandbox) -> None:
    env = {**sandbox.env, "FAKE_FAIL": "1"}
    done = subprocess.run(
        ["bash", str(sandbox.root / "scripts" / "golden" / "render.sh")],
        cwd=sandbox.root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 1
    assert "celian generate failed" in done.stderr
    assert _names(sandbox.golden()) == {"a.txt", "dir/b.txt", "run.sh"}


def test_render_refuses_a_blueprint_that_differs_from_head(sandbox: Sandbox) -> None:
    _write(sandbox.root, "blueprints/saas-b2b/file.txt", "edited, not committed\n")
    done = sandbox.run("render.sh")
    assert done.returncode == 1
    assert "differ from HEAD" in done.stderr
    assert "blueprints/saas-b2b/file.txt" in done.stderr
    assert (sandbox.golden() / "a.txt").is_file()
