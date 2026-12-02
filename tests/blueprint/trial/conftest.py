"""Fixtures of the Copier trials of spec 002, step 2 (T009, T010).

Every trial builds its template as a Git repository inside tmp_path from the
files of `fixture/`, then renders it the way the CLI will: `run_copy` with a
full SHA as `vcs_ref`, every answer given as data, no prompt, no trust
(ADR-002, conditions 3, 5 and 7).
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from copier import run_copy
from plumbum import local
from trial_support import BASE_DATA, FIXTURE, TemplateRepo, init_repo


@pytest.fixture(autouse=True)
def isolated_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """No Git, Copier or user setting of the machine reaches a trial.

    Yields the settings file, which holds no `trust` list (ADR-002, condition 7).

    Copier runs Git through plumbum, which copies the environment when it is
    imported. When pytest runs inside a Git hook, that copy holds GIT_DIR and
    points every Git call of Copier at the repository being committed, so
    plumbum's copy is cleaned and set as well as os.environ.
    """
    settings = tmp_path / "copier-settings.yml"
    settings.write_text("defaults: {}\n", encoding="utf-8")
    wanted = {
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "trial",
        "GIT_AUTHOR_EMAIL": "trial@example.invalid",
        "GIT_COMMITTER_NAME": "trial",
        "GIT_COMMITTER_EMAIL": "trial@example.invalid",
        # After a commit, Git packs loose objects in the background once there
        # are more than a hundred. A local clone made at that moment fails with
        # "failed to copy file ... No such file or directory" (seen with 700
        # files, git 2.54.0 on macOS). Switching automatic maintenance off keeps
        # the trials stable.
        "GIT_CONFIG_COUNT": "2",
        "GIT_CONFIG_KEY_0": "gc.auto",
        "GIT_CONFIG_VALUE_0": "0",
        "GIT_CONFIG_KEY_1": "maintenance.auto",
        "GIT_CONFIG_VALUE_1": "false",
        "COPIER_SETTINGS_PATH": str(settings),
    }
    saved_plumbum = dict(local.env.items())
    for name in [key for key in os.environ if key.startswith("GIT_")]:
        monkeypatch.delenv(name)
    for name in [key for key in saved_plumbum if key.startswith("GIT_")]:
        local.env.pop(name, None)
    for name, value in wanted.items():
        monkeypatch.setenv(name, value)
        local.env[name] = value
    try:
        yield settings
    finally:
        local.env.clear()
        local.env.update(saved_plumbum)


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
