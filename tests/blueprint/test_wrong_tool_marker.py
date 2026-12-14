"""A control that finds a tool of the machine missing, or at another version, says so in one line (trial T022, E43-2).

At the first real trial, Homebrew had put Kustomize 5.8.3 on the machine and
S09 refused it: the project pins the 5.4.2 of tests/tools/install.sh. `celian
check` blamed the blueprint (code 3), when the machine was at fault. Now S09
and S38, the two controls that hold a tool to a version, write one line
`wrong tool: <tool>: expected <version>, found <what>` before they stop, for
a missing tool as for a wrong version. tests/run-static.sh writes the control
before it; `celian check` reads the line and answers code 2, reason
`wrong_tool` (tests/cli/test_check_wrong_tool.py).

The controls of the golden repo run here with stand-ins for the tools, on a
PATH that holds them and the few commands of the system the scripts need
before their check of the tools.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GOLDEN = REPO / "golden" / "saas-b2b"
S09 = GOLDEN / "tests" / "static" / "s09-kustomize-versions.sh"
S38 = GOLDEN / "tests" / "static" / "s38-secret-detection.sh"
INSTALL = GOLDEN / "tests" / "tools" / "install.sh"
SYSTEM = ("dirname", "sed", "head", "tr")
MARKER = re.compile(r"^wrong tool: (?P<tool>[a-z0-9][a-z0-9._-]*): (?P<text>.+)$", re.MULTILINE)


def _constant(path: Path, name: str) -> str:
    found = re.search(rf'^(?:readonly )?{name}="([^"]+)"$', path.read_text("utf-8"), re.MULTILINE)
    assert found is not None, f"no {name} in {path}"
    return found[1]


FLUX_KUSTOMIZE = _constant(S09, "FLUX_KUSTOMIZE")
STAND_IN = _constant(S09, "CONFIG_SYNC_STAND_IN")
BETTERLEAKS = _constant(INSTALL, "BETTERLEAKS_VERSION")


def _kubectl(embedded: str) -> str:
    return f'#!/bin/sh\n[ "$1" = version ] && printf "Client Version: v1\\nKustomize Version: {embedded}\\n"\nexit 0\n'


def _printer(text: str) -> str:
    return f'#!/bin/sh\nprintf "%s\\n" "{text}"\nexit 0\n'


def _run(script: Path, tmp_path: Path, fakes: dict[str, str]) -> subprocess.CompletedProcess[str]:
    folder = tmp_path / "bin"
    folder.mkdir()
    for name in SYSTEM:
        found = shutil.which(name)
        assert found is not None, name
        (folder / name).symlink_to(found)
    for name, body in fakes.items():
        (folder / name).write_text(body, encoding="utf-8")
        (folder / name).chmod(0o755)
    env = {"PATH": str(folder), "HOME": str(tmp_path), "LC_ALL": "C"}
    bash = shutil.which("bash") or "/bin/bash"
    return subprocess.run(
        [bash, str(script)], cwd=GOLDEN, env=env, capture_output=True, text=True, check=False
    )


def _markers(done: subprocess.CompletedProcess[str]) -> dict[str, str]:
    return {match["tool"]: match["text"] for match in MARKER.finditer(done.stdout + done.stderr)}


S09_CASES = [
    pytest.param({"kubectl": _kubectl(FLUX_KUSTOMIZE)}, "kustomize", (STAND_IN,), id="kustomize-missing"),
    pytest.param(
        {"kubectl": _kubectl(FLUX_KUSTOMIZE), "kustomize": _printer("v5.8.3")},
        "kustomize",
        (STAND_IN, "v5.8.3"),
        id="kustomize-other-version",
    ),
    pytest.param({"kustomize": _printer(STAND_IN)}, "kubectl", (FLUX_KUSTOMIZE,), id="kubectl-missing"),
    pytest.param(
        {"kubectl": _kubectl("v5.9.0"), "kustomize": _printer(STAND_IN)},
        "kubectl",
        (FLUX_KUSTOMIZE, "v5.9.0"),
        id="kubectl-other-kustomize",
    ),
]


@pytest.mark.parametrize(("fakes", "tool", "named"), S09_CASES)
def test_s09_names_the_tool_and_the_version_it_expects(
    fakes: dict[str, str], tool: str, named: tuple[str, ...], tmp_path: Path
) -> None:
    done = _run(S09, tmp_path, fakes)

    assert done.returncode != 0
    markers = _markers(done)
    assert tool in markers, done.stderr
    assert all(text in markers[tool] for text in named), markers[tool]


@pytest.mark.parametrize(
    ("fakes", "named"),
    [
        pytest.param({}, (BETTERLEAKS,), id="missing"),
        pytest.param({"betterleaks": _printer("2.0.0")}, (BETTERLEAKS, "2.0.0"), id="other-version"),
    ],
)
def test_s38_names_betterleaks_and_the_version_it_expects(
    fakes: dict[str, str], named: tuple[str, ...], tmp_path: Path
) -> None:
    done = _run(S38, tmp_path, fakes)

    assert done.returncode != 0
    markers = _markers(done)
    assert "betterleaks" in markers, done.stderr
    assert all(text in markers["betterleaks"] for text in named), markers["betterleaks"]


def test_the_blueprint_writes_the_same_lines_as_the_golden_repo() -> None:
    """The lines come from the blueprint: the golden repo is its render (ADR-020)."""
    for name in (S09.name, S38.name):
        source = REPO / "blueprints" / "saas-b2b" / "tests" / "static" / f"{name}.jinja"
        assert source.read_text("utf-8").count("wrong tool: ") >= 2, name


# The other controls looked for their tools with their own message, without the
# line, so `celian check` blamed the blueprint for a conftest or a tofu missing
# on the machine (E43-6). Every control now looks for a tool through need_tool,
# of tests/tools/need-tool.sh, which writes the line.
BLUEPRINT = REPO / "blueprints" / "saas-b2b"
NEED_TOOL = GOLDEN / "tests" / "tools" / "need-tool.sh"
CONTROL_DIRS = frozenset({"static", "unit", "preflight"})
# A presence test whose failure stops the control: "if ! command -v x" or
# "command -v x ... || ...". "if command -v sha256sum" picks a command and
# stops nothing.
OWN_LOOKUP = re.compile(r"^\s*(?:if\s+!\s+command\s+-v\b|command\s+-v\b.*\|\|)")
# `|| exit 1`: without it, a control in `set -uo pipefail` goes on when the
# helper is missing, and need_tool then answers 127 (S59-6).
SOURCES_NEED_TOOL = re.compile(r"^\.\s+tests/tools/need-tool\.sh \|\| exit 1\s*$", re.MULTILINE)


def _controls() -> list[Path]:
    """The scripts of the blueprint that `task check` and `task test` run, the helpers of their lib/ left out."""
    return sorted(
        path
        for path in BLUEPRINT.rglob("*")
        if path.is_file()
        and ".sh" in path.name
        and path.parent.name in CONTROL_DIRS
        and path.parent.parent.name == "tests"
    )


def test_the_controls_are_found() -> None:
    assert len(_controls()) > 30


def test_every_control_looks_for_its_tools_through_need_tool() -> None:
    found = [
        f"{path.relative_to(BLUEPRINT)}:{number}: {line.strip()}"
        for path in _controls()
        for number, line in enumerate(path.read_text("utf-8").splitlines(), start=1)
        if OWN_LOOKUP.search(line)
    ]

    assert not found, "write need_tool <tool> <why> instead:\n" + "\n".join(found)


def test_a_control_that_calls_need_tool_sources_it() -> None:
    missing = [
        str(path.relative_to(BLUEPRINT))
        for path in _controls()
        if "need_tool " in path.read_text("utf-8") and not SOURCES_NEED_TOOL.search(path.read_text("utf-8"))
    ]

    assert not missing, missing


def _need_tool(tmp_path: Path, tool: str) -> subprocess.CompletedProcess[str]:
    folder = tmp_path / "bin"
    folder.mkdir()
    (folder / "present").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    (folder / "present").chmod(0o755)
    bash = shutil.which("bash") or "/bin/bash"
    return subprocess.run(
        [bash, "-c", f'. tests/tools/need-tool.sh; need_tool {tool} "S99 reads the files with it."; echo after'],
        cwd=GOLDEN,
        env={"PATH": str(folder), "HOME": str(tmp_path), "LC_ALL": "C"},
        capture_output=True,
        text=True,
        check=False,
    )


def test_need_tool_writes_the_line_and_stops_for_a_missing_tool(tmp_path: Path) -> None:
    assert NEED_TOOL.is_file(), "the golden repo has no tests/tools/need-tool.sh"

    done = _need_tool(tmp_path, "conftest")

    assert done.returncode == 1
    assert "after" not in done.stdout
    assert set(_markers(done)) == {"conftest"}, done.stderr
    assert "S99 reads the files with it." in _markers(done)["conftest"]


def test_need_tool_lets_a_present_tool_pass_without_a_word(tmp_path: Path) -> None:
    assert NEED_TOOL.is_file(), "the golden repo has no tests/tools/need-tool.sh"

    done = _need_tool(tmp_path, "present")

    assert done.returncode == 0, done.stderr
    assert done.stdout == "after\n"
    assert done.stderr == ""
