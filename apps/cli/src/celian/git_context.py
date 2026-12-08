"""The Git context of every call to Copier (spec 003, T016; FR-011; D26, RS-05; ADR-020, line 61).

`.copier-answers.yml` keeps `_src_path` and `_commit`, and `celian update`
reads them back (contracts/cli-update.md). `_src_path` is the public address
of CELIAN, never a path of the machine, and Copier never reaches it: for the
length of the call, Git rewrites that address to the clone that carries the
CLI and allows the `file` protocol only. A `git clone` of the address then
reads the clone, and any other transport fails before it connects.

Copier runs Git through plumbum, whose environment is a copy of the process
environment made when plumbum is imported (R2, Q1): a change of `os.environ`
after that does not reach it. The context therefore works on `plumbum.local.env`:
it removes every `GIT_*` variable it holds (GIT_DIR and its neighbours set by a
running hook, GIT_CONFIG_* pairs set by a caller), then sets its own. dunamai,
which Copier asks for the version of a commit during an update, runs Git with
`os.environ` instead: GIT_DIR, GIT_WORK_TREE and GIT_INDEX_FILE leave it too,
by their names, and come back afterwards.

Git settings, from https://git-scm.com/docs/git-config (page of Git 2.56.1,
read on 2026-12-03):

- `url.<base>.insteadOf`: "Any URL that starts with this value will be
  rewritten to start, instead, with <base>", and "any protocol restrictions
  will be applied to the rewritten URL";
- `protocol.allow=never` with `protocol.file.allow=always`: `file` is "any
  local file-based path (including file:// URLs, or local paths)";
- `core.abbrev=no`: "no abbreviation is made". The page of `git describe`,
  which gives `_commit`, does not name the setting: that it prints the full
  SHA under it is measured, and tests/cli/test_generate_answers.py holds it on
  the Git of the CI;
- `gc.auto=0` and `maintenance.auto=false`, as ADR-020 asks for a local clone;
- `GIT_CONFIG_COUNT` pairs "override values in configuration files";
  `GIT_CONFIG_GLOBAL` and `GIT_CONFIG_NOSYSTEM` keep the files of the machine out.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from plumbum import local

CELIAN_URL = "https://github.com/Endikk/CELIAN.git"


def git_settings(celian_root: Path) -> tuple[tuple[str, str], ...]:
    """The Git settings of a call, as (key, value) pairs."""
    return (
        (f"url.{celian_root.resolve()}.insteadOf", CELIAN_URL),
        ("protocol.allow", "never"),
        ("protocol.file.allow", "always"),
        ("core.abbrev", "no"),
        ("gc.auto", "0"),
        ("maintenance.auto", "false"),
    )


def git_variables(celian_root: Path) -> dict[str, str]:
    """The environment that the Git of Copier receives, on top of the one without `GIT_*`."""
    settings = git_settings(celian_root)
    variables = {
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_COUNT": str(len(settings)),
    }
    for index, (key, value) in enumerate(settings):
        variables[f"GIT_CONFIG_KEY_{index}"] = key
        variables[f"GIT_CONFIG_VALUE_{index}"] = value
    return variables


@contextmanager
def copier_git_environment(celian_root: Path) -> Iterator[None]:
    """Give the Git of Copier the settings of the CLI, and nothing of the machine, then restore."""
    with local.env():
        for name in [key for key in local.env.keys() if key.startswith("GIT_")]:
            del local.env[name]
        local.env.update(git_variables(celian_root))
        with _no_redirection_in_the_process():
            yield


@contextmanager
def _no_redirection_in_the_process() -> Iterator[None]:
    git_dir = os.environ.pop("GIT_DIR", None)
    work_tree = os.environ.pop("GIT_WORK_TREE", None)
    index_file = os.environ.pop("GIT_INDEX_FILE", None)
    try:
        yield
    finally:
        if git_dir is not None:
            os.environ["GIT_DIR"] = git_dir
        if work_tree is not None:
            os.environ["GIT_WORK_TREE"] = work_tree
        if index_file is not None:
            os.environ["GIT_INDEX_FILE"] = index_file
