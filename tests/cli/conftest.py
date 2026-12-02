"""Isolation of the Git and Copier environment for the tests that render (spec 002, step 7).

Not automatic: a test module asks for it with
`pytestmark = pytest.mark.usefixtures("isolated_environment")`. It does the
same as the trial fixture of tests/blueprint/trial/conftest.py: no Git, Copier
or user setting of the machine reaches a rendering. Copier runs Git through
plumbum, which copies the environment when it is imported, so that copy is
cleaned too (inside a Git hook it would hold GIT_DIR).
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest


@pytest.fixture
def isolated_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Yield the host settings file of the test, which holds no `trust` list."""
    from plumbum import local

    settings = tmp_path / "host-copier-settings.yml"
    settings.write_text("defaults: {}\n", encoding="utf-8")
    wanted = {
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "trial",
        "GIT_AUTHOR_EMAIL": "trial@example.invalid",
        "GIT_COMMITTER_NAME": "trial",
        "GIT_COMMITTER_EMAIL": "trial@example.invalid",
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
