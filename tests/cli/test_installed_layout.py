"""The CLI once installed, outside the repository (spec 002, E1-15; contracts/cli.md).

In the repository, the defaults computed from `__file__` find `schema/` and
`catalog/`. Installed in a venv, the package sits in `<venv>/lib/.../celian` and
has no `schema/` above it. The job `cli` of the CI hit this: the catalog entry
schema was looked up in the venv. The entry schema now comes from the directory
of the `--schema` given, so an installed CLI needs no file of the repository
beyond what the user names.
"""

from __future__ import annotations

import importlib
import shutil
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest
from celian_catalog_testing import REAL_CATALOG

REPO = Path(__file__).resolve().parents[2]
SCHEMA_DIR = REPO / "schema"
GOLDEN = SCHEMA_DIR / "examples" / "valid" / "golden.yaml"
ENTRY_SCHEMA = "catalog-entry.schema.json"


@pytest.fixture
def installed_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """Import a copy of the package from a venv-like folder with no `schema/` above it."""
    site = tmp_path / "venv" / "lib"
    shutil.copytree(
        REPO / "apps" / "cli" / "src" / "celian",
        site / "celian",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    for name in [name for name in sys.modules if name == "celian" or name.startswith("celian.")]:
        monkeypatch.delitem(sys.modules, name)
    monkeypatch.syspath_prepend(str(site))
    importlib.invalidate_caches()
    module = importlib.import_module("celian.cli")
    assert Path(str(module.__file__)).is_relative_to(site)
    return module


def _schema_dir(tmp_path: Path, *names: str) -> Path:
    folder = tmp_path / "schemas"
    folder.mkdir()
    for name in names:
        shutil.copy(SCHEMA_DIR / name, folder / name)
    return folder


def _validate(cli: ModuleType, schema: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    main: Callable[[list[str]], int] = cli.main
    code = main(
        ["validate", "--schema", str(schema), "--catalog", str(REAL_CATALOG), str(GOLDEN)]
    )
    return code, capsys.readouterr().err


def test_the_entry_schema_is_read_next_to_the_schema_given(
    installed_cli: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = _schema_dir(tmp_path, "spec.schema.json", ENTRY_SCHEMA)

    code, err = _validate(installed_cli, folder / "spec.schema.json", capsys)

    assert code == 0, err
    assert "environment:" not in err


def test_a_missing_entry_schema_is_named_with_its_place_next_to_the_schema(
    installed_cli: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = _schema_dir(tmp_path, "spec.schema.json")

    code, err = _validate(installed_cli, folder / "spec.schema.json", capsys)

    assert code == 2
    assert f"catalog entry schema unavailable: schema not readable: {folder / ENTRY_SCHEMA}" in err
