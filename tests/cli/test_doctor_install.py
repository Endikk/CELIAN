"""`celian doctor` gives one install command, the script of the project (trial T022, E43-1).

At the first real trial, doctor listed four missing tools with their official
pages, and the agent of the skill start improvised `brew install`: Homebrew
put Kustomize 5.8.3, and S09 of the project refused it, since it wants the
5.4.2 that tests/tools/install.sh pins. Now, for each missing tool that this
script installs, doctor writes no link but one line `install:` at the end: the
script of the golden repo of the clone of CELIAN, the folder of the tools,
then the tools. The script pins each version and checks each SHA-256.
apps/plugin/data/prerequisites.yaml marks those tools `pinned: true`.

The folder is CELIAN_TOOLS_DIR, which the launcher of the plugin sets to
`${CLAUDE_PLUGIN_DATA}/tools` and puts first on the PATH of the CLI. Without
a valid folder, or with a script whose path would cut the line, there is no
line `install:` and each tool keeps its link (S43-2, S43-4): the skill start
runs that line as it is. Valid means absolute, with no character of category
any category of C (Cc, Cf, Cs, Co, Cn) and no U+2028 or U+2029; letters beyond
ASCII pass. The launcher refuses Cc, U+2028 and U+2029 in CLAUDE_PLUGIN_DATA
(E44-4, S59-3).
doctor still starts no process: test_doctor.py proves it.
"""

from __future__ import annotations

import re
import shlex
import unicodedata
from pathlib import Path
from typing import Any

import pytest
import yaml
from celian import cli, tool_install

REPO = Path(__file__).resolve().parents[2]
PREREQUISITES = REPO / "apps" / "plugin" / "data" / "prerequisites.yaml"
GOLDEN_SCRIPT = REPO / "golden" / "saas-b2b" / "tests" / "tools" / "install.sh"
# What tests/tools/install.sh installs on Linux and macOS, amd64 and arm64.
# kind and kubectl install on Linux amd64 only, for the CI; cosign is for the
# job that verifies a signature, and doctor does not look for it.
SCRIPT_TOOLS = ("betterleaks", "task", "conftest", "kubeconform", "kustomize", "tofu", "trivy")
PINNED_NOTE = "the install line below, at the version the project pins"
TOOLS = """\
tools:
  - name: alpha
    steps: [generate]
    install: https://alpha.example.invalid/install
    read_on: 2026-12-05
  - name: kustomize
    steps: [check]
    install: https://kustomize.example.invalid/install
    read_on: 2026-12-05
    pinned: true
  - name: conftest
    steps: [check]
    install: https://conftest.example.invalid/install
    read_on: 2026-12-05
    pinned: true
"""


@pytest.fixture
def empty_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "bin"
    folder.mkdir()
    monkeypatch.setenv("PATH", str(folder))
    return folder


@pytest.fixture
def three_tools(tmp_path: Path) -> Path:
    path = tmp_path / "prerequisites.yaml"
    path.write_text(TOOLS, encoding="utf-8")
    return path


def _doctor(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, list[str]]:
    code = cli.main(["doctor", *args])
    return code, capsys.readouterr().err.splitlines()


def _real_tools() -> list[dict[str, Any]]:
    tools: list[dict[str, Any]] = yaml.safe_load(PREREQUISITES.read_text("utf-8"))["tools"]
    return tools


def test_the_tools_the_script_installs_get_one_install_line_and_no_link(
    empty_path: Path,
    three_tools: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    folder = tmp_path / "data" / "tools"
    monkeypatch.setenv("CELIAN_TOOLS_DIR", str(folder))

    code, err = _doctor(capsys, "--prerequisites", str(three_tools))

    command = f"bash {shlex.quote(str(GOLDEN_SCRIPT))} {shlex.quote(str(folder))} kustomize conftest"
    assert code == 2
    assert err == [
        "missing: alpha: https://alpha.example.invalid/install",
        f"missing: kustomize: {PINNED_NOTE}",
        f"missing: conftest: {PINNED_NOTE}",
        f"install: {command}",
    ]


def test_without_a_folder_of_the_tools_there_is_no_install_line_and_each_tool_keeps_its_link(
    empty_path: Path,
    three_tools: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # S43-4: a line with a placeholder, which the skill start runs as it is.
    monkeypatch.delenv("CELIAN_TOOLS_DIR", raising=False)

    code, err = _doctor(capsys, "--prerequisites", str(three_tools))

    assert code == 2
    assert err == [
        "missing: alpha: https://alpha.example.invalid/install",
        "missing: kustomize: https://kustomize.example.invalid/install",
        "missing: conftest: https://conftest.example.invalid/install",
    ]


# Values that would cut the line `install:` or hide part of it, each refused by
# the launcher too (tests/ci/plugin-bin-test.sh, S43-2 and S43-4): category Cc,
# and the separators that str.splitlines also takes for a line break.
CUTTING = {
    "newline": "\n",
    "carriage-return": "\r",
    "tab": "\t",
    "escape": "\x1b",
    "delete": "\x7f",
    "next-line": "\x85",
    "line-separator": "\u2028",
    "paragraph-separator": "\u2029",
}
# Format characters, category Cf: they cut no line but can hide part of one
# on screen, as answer_form.py refuses them in an answer (S39-1). The CLI
# refuses them since E44-4; the launcher, in Bash 3.2, does not.
HIDING = {
    "soft-hyphen": "\u00ad",
    "zero-width-space": "\u200b",
    "right-to-left-override": "\u202e",
    "left-to-right-isolate": "\u2066",
    "byte-order-mark": "\ufeff",
}
# The other categories of C (S59-3): a byte that is not UTF-8 reaches Python
# as a lone surrogate (Cs), a private use glyph can hide part of a line (Co),
# and an unassigned code point (Cn) may be Cf in a newer Unicode.
OTHER = {"surrogate": "\udcff", "private-use": "\ue000", "unassigned": "\u0378"}
REFUSED = {**CUTTING, **HIDING, **OTHER}


def test_the_hiding_characters_are_of_category_cf() -> None:
    assert {name: unicodedata.category(char) for name, char in HIDING.items()} == dict.fromkeys(HIDING, "Cf")


def test_the_other_characters_are_of_categories_cs_co_and_cn() -> None:
    assert [unicodedata.category(char) for char in OTHER.values()] == ["Cs", "Co", "Cn"]


@pytest.mark.parametrize(
    "value",
    ["relative/tools", "", *(f"/data/to{char}ols" for char in REFUSED.values())],
    ids=["relative", "empty", *REFUSED],
)
def test_a_folder_that_is_not_a_printable_absolute_path_gives_no_install_line(
    value: str,
    empty_path: Path,
    three_tools: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("CELIAN_TOOLS_DIR", value)

    code, err = _doctor(capsys, "--prerequisites", str(three_tools))

    assert code == 2
    assert not [line for line in err if line.startswith("install:")], err
    assert "<dir>" not in "\n".join(err)
    assert len(err) == 3, err


def test_a_folder_with_letters_beyond_ascii_gets_the_install_line(
    empty_path: Path,
    three_tools: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    folder = tmp_path / "Développement" / "tools"
    monkeypatch.setenv("CELIAN_TOOLS_DIR", str(folder))

    _, err = _doctor(capsys, "--prerequisites", str(three_tools))

    assert err[-1] == f"install: bash {shlex.quote(str(GOLDEN_SCRIPT))} {shlex.quote(str(folder))} kustomize conftest"


@pytest.mark.parametrize("char", REFUSED.values(), ids=list(REFUSED))
def test_a_script_whose_path_would_cut_the_line_gives_no_command(
    char: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # S43-2: a parent folder of the project named with a line break.
    root = tmp_path / f"par{char}ent" / "project"
    script = root / tool_install.SCRIPT
    try:
        script.parent.mkdir(parents=True)
    except OSError as error:
        # APFS refuses a name that is not valid UTF-8 or holds an unassigned
        # code point (Errno 92): such a path cannot reach the CLI there.
        pytest.skip(f"the file system refuses the name: {error.strerror}")
    script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    monkeypatch.setenv("CELIAN_TOOLS_DIR", str(tmp_path / "tools"))

    assert tool_install.install_command(root, ["kustomize"]) is None


def test_a_script_under_letters_beyond_ascii_gets_its_command(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "Développement" / "project"
    script = root / tool_install.SCRIPT
    script.parent.mkdir(parents=True)
    script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    folder = tmp_path / "tools"
    monkeypatch.setenv("CELIAN_TOOLS_DIR", str(folder))

    command = tool_install.install_command(root, ["kustomize"])

    assert command == f"bash {shlex.quote(str(script))} {shlex.quote(str(folder))} kustomize"


def test_the_list_of_celian_gives_every_tool_of_the_script_in_one_line(
    empty_path: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "tools"
    monkeypatch.setenv("CELIAN_TOOLS_DIR", str(folder))
    order = [tool["name"] for tool in _real_tools() if tool["name"] in SCRIPT_TOOLS]

    code, err = _doctor(capsys)

    assert code == 2
    assert sorted(order) == sorted(SCRIPT_TOOLS)
    assert err[-1] == f"install: bash {shlex.quote(str(GOLDEN_SCRIPT))} {shlex.quote(str(folder))} {' '.join(order)}"
    links = [line for line in err if line.startswith("missing: ") and "https://" in line]
    assert {line.split(": ")[1] for line in links}.isdisjoint(SCRIPT_TOOLS)


def test_the_script_of_the_golden_repo_accepts_each_tool_of_the_line() -> None:
    text = GOLDEN_SCRIPT.read_text(encoding="utf-8")
    accepted = re.search(r"^    ([a-z| ]+)\) ;;$", text, re.MULTILINE)

    assert accepted is not None, "no case list of tool names in tests/tools/install.sh"
    names = {name.strip() for name in accepted[1].split("|")}
    assert set(SCRIPT_TOOLS) <= names


def test_the_list_of_celian_marks_pinned_exactly_the_tools_of_the_script() -> None:
    pinned = {tool["name"] for tool in _real_tools() if tool.get("pinned") is True}

    assert pinned == set(SCRIPT_TOOLS)
    assert all(tool.get("pinned", False) in (True, False) for tool in _real_tools())
