"""Fixtures of the Copier trials of spec 002, step 2 (T009, T010).

Every trial builds its template as a Git repository inside tmp_path from the
files of `fixture/`, then renders it the way the CLI will: `run_copy` with a
full SHA as `vcs_ref`, every answer given as data, no prompt, no trust
(ADR-002, conditions 3, 5 and 7).
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from copier import run_copy
from trial_support import BASE_DATA, FIXTURE, TemplateRepo, init_repo


@pytest.fixture(autouse=True)
def isolated_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """No Git, Copier or user setting of the machine reaches a trial.

    Returns the settings file, which holds no `trust` list (ADR-002, condition 7).
    """
    for name in [key for key in os.environ if key.startswith("GIT_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "trial")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "trial@example.invalid")
    settings = tmp_path / "copier-settings.yml"
    settings.write_text("defaults: {}\n", encoding="utf-8")
    monkeypatch.setenv("COPIER_SETTINGS_PATH", str(settings))
    return settings


@pytest.fixture
def make_template(tmp_path: Path) -> Callable[..., TemplateRepo]:
    """Copy `fixture/` to a new repository, optionally adding lines to copier.yml."""
    count = 0

    def make(extra_config: str = "") -> TemplateRepo:
        nonlocal count
        count += 1
        path = tmp_path / f"template-{count}"
        shutil.copytree(FIXTURE, path)
        if extra_config:
            with (path / "copier.yml").open("a", encoding="utf-8") as handle:
                handle.write(extra_config)
        return TemplateRepo(path=path, sha=init_repo(path))

    return make


@pytest.fixture
def template(make_template: Callable[..., TemplateRepo]) -> TemplateRepo:
    return make_template()


@pytest.fixture
def render() -> Callable[..., Path]:
    """Render a template into `dst` the way the CLI will, and return `dst`."""

    def do(
        repo: TemplateRepo,
        dst: Path,
        *,
        sha: str | None = None,
        data: dict[str, Any] | None = None,
        overwrite: bool = False,
    ) -> Path:
        run_copy(
            str(repo.path),
            dst,
            data=BASE_DATA if data is None else data,
            vcs_ref=sha or repo.sha,
            defaults=True,
            overwrite=overwrite,
            quiet=True,
        )
        return dst

    return do
