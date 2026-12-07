"""`celian doctor` looks on the PATH that `check` uses (spec 004, S37-6; RS-07, point 2f).

`check` finds each tool once on a cleaned PATH: absolute folders that exist,
outside the project (`toolrun.clean_path`). `doctor` keeps the same cleaning,
without the project it does not know, so that it never says a tool is there
when `check` would then refuse it (`missing_tool`). An empty, `.` or relative
entry of the PATH names the current folder, or a folder under it: a tool found
only there is missing.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from celian import cli

ONE_TOOL = """\
tools:
  - name: alpha
    steps: [generate]
    install: https://alpha.example.invalid/install
    read_on: 2026-12-05
"""
MISSING_ALPHA = "missing: alpha: https://alpha.example.invalid/install"


def _stub(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "alpha"
    path.write_text('#!/bin/sh\n: > "$0.ran"\n', encoding="utf-8")
    path.chmod(0o755)


def _doctor(capsys: pytest.CaptureFixture[str], prerequisites: Path) -> tuple[int, str]:
    code = cli.main(["doctor", "--prerequisites", str(prerequisites)])
    return code, capsys.readouterr().err


@pytest.fixture
def one_tool(tmp_path: Path) -> Path:
    path = tmp_path / "prerequisites.yaml"
    path.write_text(ONE_TOOL, encoding="utf-8")
    return path


@pytest.mark.parametrize("entry", ["", ".", "tools", "./tools"])
def test_a_tool_found_only_by_an_entry_that_is_not_absolute_is_missing(
    entry: str,
    one_tool: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    session = tmp_path / "session"
    _stub(session / entry if entry else session)
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.chdir(session)
    monkeypatch.setenv("PATH", f"{entry}{os.pathsep}{empty}")

    code, err = _doctor(capsys, one_tool)

    assert code == 2
    assert err.splitlines() == [MISSING_ALPHA]


def test_a_tool_on_an_absolute_entry_is_found_after_a_relative_one(
    one_tool: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    session = tmp_path / "session"
    session.mkdir()
    tools = tmp_path / "tools"
    _stub(tools)
    monkeypatch.chdir(session)
    monkeypatch.setenv("PATH", f"{os.pathsep}missing{os.pathsep}{tools}")

    code, err = _doctor(capsys, one_tool)

    assert code == 0, err
