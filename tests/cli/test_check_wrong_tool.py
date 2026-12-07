"""A check that fails on a tool of the machine is the environment, code 2 (trial T022, E43-2).

At the first real trial, `celian check` answered code 3, reason `blueprint`,
when S09 refused the Kustomize 5.8.3 that Homebrew had put on the machine: the
project pins 5.4.2. The contract says 2 for the environment and 3 when a
person must act on the blueprint. A control of the render that finds a tool
missing, or at another version, now writes one line `wrong tool: <tool>:
expected <version>, found <what>` (S09 and S38, tests/blueprint/
test_wrong_tool_marker.py). A blueprint entry that fails with such a line is
code 2, reason `wrong_tool`; its output gives those lines and, for the tools
that tests/tools/install.sh of the project installs, the one command that
puts the pinned versions in the folder of the tools (E43-1).
"""

from __future__ import annotations

import shlex
from pathlib import Path

import pytest
from celian import project_check
from check_testing import (
    RENDER,
    Bench,
    bench,  # noqa: F401 (fixture)
)

INSTALL_SCRIPT = "tests/tools/install.sh"
WRONG = "wrong tool: kustomize: expected v5.4.2, found v5.8.3"
PREFIX = "[S09 | FR-006, FR-012; ADR-010, condition 2; research RS-14]"


def _task(output: str, code: int) -> str:
    """A task fake whose `task -x check` prints OUTPUT and exits CODE."""
    return f'if [ "$2" = check ]; then\n{output}\nexit {code}\nfi\nexit 0'


def _failing_static(*lines: str) -> str:
    printed = "\n".join(f"echo '{line}'" for line in ("FAIL  S09  tests/static/s09.sh", *lines))
    return _task(printed, 1)


@pytest.fixture
def script_bench(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> Bench:
    """A bench whose render holds tests/tools/install.sh, as every render does."""
    monkeypatch.setitem(RENDER, INSTALL_SCRIPT, "#!/bin/sh\nexit 0\n")
    found: Bench = request.getfixturevalue("bench")
    return found


def _static(outcome: project_check.Outcome) -> dict[str, object]:
    return next(one for one in outcome.report["checks"] if one["name"] == "static")


def test_a_static_failure_on_a_wrong_tool_is_code_2_and_names_it(
    script_bench: Bench, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "tools"
    monkeypatch.setenv("CELIAN_TOOLS_DIR", str(folder))
    script_bench.fake("task", _failing_static(f"{PREFIX} {WRONG}: tests/tools/install.sh <dir> kustomize."))

    outcome = project_check.check_project(script_bench.project)

    assert (outcome.code, outcome.report["status"], outcome.report["reason"]) == (2, "env", "wrong_tool")
    static = _static(outcome)
    assert static["status"] == "fail"
    tail = str(static["output_tail"])
    assert WRONG in tail
    script = shlex.quote(str(script_bench.project.resolve() / INSTALL_SCRIPT))
    assert f"install: bash {script} {shlex.quote(str(folder))} kustomize" in tail.splitlines()
    after = [one["status"] for one in outcome.report["checks"] if one["name"] in {"test", "up"}]
    assert after == ["skipped", "skipped"]


def test_a_tool_the_script_does_not_install_gets_no_install_line(script_bench: Bench) -> None:
    script_bench.fake("task", _failing_static("wrong tool: zz-tool: expected 1.0, found none on the PATH."))

    outcome = project_check.check_project(script_bench.project)

    assert (outcome.code, outcome.report["reason"]) == (2, "wrong_tool")
    tail = str(_static(outcome)["output_tail"])
    assert "wrong tool: zz-tool: expected 1.0" in tail
    assert "install:" not in tail


def test_a_failure_without_the_line_stays_on_the_blueprint(script_bench: Bench) -> None:
    script_bench.fake("task", _failing_static("[S09 | FR-006] the two Kustomize render differently"))

    outcome = project_check.check_project(script_bench.project)

    assert (outcome.code, outcome.report["reason"]) == (3, "blueprint")


def test_the_line_in_a_check_that_passes_changes_nothing(script_bench: Bench) -> None:
    script_bench.fake("task", _task(f"echo '{WRONG}'", 0))

    outcome = project_check.check_project(script_bench.project)

    assert outcome.code == 0, outcome.report
