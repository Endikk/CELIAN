"""`celian doctor`: the tools of the full path, checked before the interview (spec 004, T004; FR-002; US-001; RS-03).

The tools are simulated by a PATH that holds only the stubs a test writes:
nothing of the machine is found. A stub leaves a mark when something runs it,
and `doctor` must leave none: it looks for an executable on the PATH and starts
no process (contracts/cli-plugin.md, `celian doctor`).
"""

from __future__ import annotations

import datetime
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml
from celian import cli
from test_doctor_install import PINNED_NOTE, SCRIPT_TOOLS

REPO = Path(__file__).resolve().parents[2]
PREREQUISITES = REPO / "apps" / "plugin" / "data" / "prerequisites.yaml"
README = REPO / "README.md"
README_SECTION = "## Prérequis"
README_ROW = re.compile(r"^\| `(?P<name>[^`]+)` \| (?P<steps>[^|]+) \| <(?P<install>[^>]+)> \|$")
# The steps of the full path (RS-03): generate, the hooks and the checks of the
# rendered project, its start on the PC, the first commit and the push.
FULL_PATH = frozenset({"generate", "hooks", "check", "test", "up", "commit", "push"})
TWO_TOOLS = """\
tools:
  - name: alpha
    steps: [generate]
    install: https://alpha.example.invalid/install
    read_on: 2026-12-05
  - name: beta
    steps: [up]
    install: https://beta.example.invalid/install
    read_on: 2026-12-05
"""
MISSING_ALPHA = "missing: alpha: https://alpha.example.invalid/install"
MISSING_BETA = "missing: beta: https://beta.example.invalid/install"


@pytest.fixture
def stub_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty folder that is the whole PATH of the test."""
    folder = tmp_path / "bin"
    folder.mkdir()
    monkeypatch.setenv("PATH", str(folder))
    return folder


@pytest.fixture
def two_tools(tmp_path: Path) -> Path:
    path = tmp_path / "prerequisites.yaml"
    path.write_text(TWO_TOOLS, encoding="utf-8")
    return path


def _stub(folder: Path, name: str, *, executable: bool = True) -> Path:
    path = folder / name
    path.write_text('#!/bin/sh\n: > "$0.ran"\n', encoding="utf-8")
    path.chmod(0o755 if executable else 0o644)
    return path


def _doctor(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, list[str], list[str]]:
    code = cli.main(["doctor", *args])
    captured = capsys.readouterr()
    return code, captured.out.splitlines(), captured.err.splitlines()


def _real_tools() -> list[dict[str, Any]]:
    data = yaml.safe_load(PREREQUISITES.read_text(encoding="utf-8"))
    tools: list[dict[str, Any]] = data["tools"]
    return tools


def _readme_rows() -> list[tuple[str, tuple[str, ...], str]]:
    lines = README.read_text(encoding="utf-8").splitlines()
    assert README_SECTION in lines, f"README.md has no {README_SECTION!r} section"
    start = lines.index(README_SECTION) + 1
    rows = []
    for line in lines[start:]:
        if line.startswith("## "):
            break
        match = README_ROW.match(line)
        if match:
            steps = tuple(re.findall(r"`([^`]+)`", match["steps"]))
            rows.append((match["name"], steps, match["install"]))
    return rows


def test_a_missing_tool_exits_2_and_names_its_install_link(
    stub_path: Path, two_tools: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _stub(stub_path, "alpha")

    code, _, err = _doctor(capsys, "--prerequisites", str(two_tools))

    assert code == 2
    assert err == [MISSING_BETA]


def test_each_missing_tool_has_its_line_in_the_order_of_the_file(
    stub_path: Path, two_tools: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, err = _doctor(capsys, "--prerequisites", str(two_tools))

    assert code == 2
    assert err == [MISSING_ALPHA, MISSING_BETA]


def test_every_tool_present_exits_0(
    stub_path: Path, two_tools: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _stub(stub_path, "alpha")
    _stub(stub_path, "beta")

    code, out, err = _doctor(capsys, "--prerequisites", str(two_tools))

    assert code == 0
    assert err == []
    assert len(out) == 1
    assert out[0].startswith("ok: ")


def test_a_file_that_is_not_executable_does_not_count(
    stub_path: Path, two_tools: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _stub(stub_path, "alpha", executable=False)
    _stub(stub_path, "beta")

    code, _, err = _doctor(capsys, "--prerequisites", str(two_tools))

    assert code == 2
    assert err == [MISSING_ALPHA]


def test_doctor_starts_no_process(
    stub_path: Path,
    two_tools: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    stubs = [_stub(stub_path, "alpha"), _stub(stub_path, "beta")]

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError(f"doctor started a process: {args!r}")

    monkeypatch.setattr(subprocess, "Popen", refuse)
    monkeypatch.setattr(subprocess, "run", refuse)

    code, _, _ = _doctor(capsys, "--prerequisites", str(two_tools))

    assert code == 0
    assert [stub.name for stub in stubs if Path(f"{stub}.ran").exists()] == []


@pytest.mark.parametrize(
    "name", ["../alpha", "/bin/sh", "sub/alpha", ""], ids=["parent", "absolute", "relative", "empty"]
)
def test_a_tool_name_that_is_not_a_plain_name_is_refused(
    stub_path: Path, tmp_path: Path, name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "prerequisites.yaml"
    path.write_text(TWO_TOOLS.replace("name: alpha", f"name: '{name}'"), encoding="utf-8")

    code, _, err = _doctor(capsys, "--prerequisites", str(path))

    assert code == 2
    assert any(line.startswith("error: ") and "/tools/0/name" in line for line in err), err


@pytest.mark.parametrize(
    ("old", "new", "where"),
    [
        ("install: https://alpha.example.invalid/install", "install: http://alpha.example.invalid", "/tools/0/install"),
        ("read_on: 2026-12-05\n  - name: beta", "read_on: soon\n  - name: beta", "/tools/0/read_on"),
        ("steps: [generate]", "steps: []", "/tools/0/steps"),
        ("name: beta", "name: alpha", "/tools/1/name"),
        # The link is printed on the terminal: no space, no control sequence.
        ("https://alpha.example.invalid/install", '"https://alpha.example.invalid/a b"', "/tools/0/install"),
        ("https://alpha.example.invalid/install", '"https://alpha.example.invalid/\\x1b[31m"', "/tools/0/install"),
    ],
    ids=["http-link", "no-date", "no-step", "duplicate-name", "space-in-link", "escape-in-link"],
)
def test_an_entry_without_a_https_link_a_date_or_a_step_is_refused(
    stub_path: Path,
    tmp_path: Path,
    old: str,
    new: str,
    where: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "prerequisites.yaml"
    assert old in TWO_TOOLS
    path.write_text(TWO_TOOLS.replace(old, new), encoding="utf-8")

    code, _, err = _doctor(capsys, "--prerequisites", str(path))

    assert code == 2
    assert any(line.startswith("error: ") and where in line for line in err), err


def test_an_unreadable_list_exits_2(
    stub_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, err = _doctor(capsys, "--prerequisites", str(tmp_path / "absent.yaml"))

    assert code == 2
    assert err
    assert all(line.startswith("error: ") for line in err)


def test_the_list_of_celian_passes_when_every_tool_is_on_the_path(
    stub_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for tool in _real_tools():
        _stub(stub_path, tool["name"])

    code, _, err = _doctor(capsys)

    assert code == 0
    assert err == []


def test_each_tool_of_the_list_of_celian_is_named_when_it_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    tools = _real_tools()
    # The folder of the tools that the launcher names (E43-1); without it, no install line (S43-4).
    monkeypatch.setenv("CELIAN_TOOLS_DIR", str(tmp_path / "tools"))
    for missing in tools:
        folder = tmp_path / f"without-{missing['name']}"
        folder.mkdir()
        for tool in tools:
            if tool is not missing:
                _stub(folder, tool["name"])
        monkeypatch.setenv("PATH", str(folder))

        code, _, err = _doctor(capsys)

        assert code == 2
        if missing["name"] in SCRIPT_TOOLS:
            # No link: the install line of the script (E43-1, test_doctor_install.py).
            assert err[0] == f"missing: {missing['name']}: {PINNED_NOTE}"
            assert len(err) == 2 and err[1].startswith("install: bash "), err
        else:
            assert err == [f"missing: {missing['name']}: {missing['install']}"]


def test_the_list_of_celian_covers_the_full_path_with_dated_official_links() -> None:
    tools = _real_tools()
    today = datetime.date.today()

    assert {step for tool in tools for step in tool["steps"]} == FULL_PATH
    for tool in tools:
        assert tool["install"].startswith("https://"), tool
        assert isinstance(tool["read_on"], datetime.date), tool
        assert tool["read_on"] <= today, tool


def test_the_readme_lists_the_same_tools_as_the_list_of_celian() -> None:
    expected = [
        (tool["name"], tuple(tool["steps"]), tool["install"]) for tool in _real_tools()
    ]

    assert _readme_rows() == expected
