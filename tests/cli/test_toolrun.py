"""The launcher of the closed table of commands (spec 004, T012; RS-07, verdict of [SECU], points 1 and 2).

The table itself is held by the static test of test_no_cloud_no_secret.py.
Here: the ceilings of each entry, the paths of the agent, the PATH, the
sockets of the signing agents that the `commit` entry alone receives (spec
004, T014), and what a run leaves behind (a private log, a short and cleaned
tail). The tools are fakes written by the test.
"""

from __future__ import annotations

import inspect
import os
from pathlib import Path

import pytest
from celian import gitrun, toolrun
from check_testing import write_fake

# Verdict of [SECU] of 2026-12-05, point 2e, in seconds.
VERDICT_TIMEOUTS = {
    "hooks": 900,
    "hooks-agent": 900,
    "commit": 900,
    "static": 1200,
    "test": 1800,
    "up": 2400,
    "hooks-install": 120,
}
CREDENTIAL = "hunter2"
SIGNING = {
    "SSH_AUTH_SOCK": "/nonexistent/agent.sock",
    "GPG_AGENT_INFO": "/nonexistent/S.gpg-agent:0:1",
}
PROXY_LINE = (
    f"proxy http://alice:{CREDENTIAL}@proxy.example.invalid:3128 "
    "\\033[31mred\\033[0m \\033]0;title\\007 bell\\007 end"
)


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A working folder, and a PATH that holds the fakes alone."""
    project = tmp_path / "project"
    project.mkdir()
    fakes = tmp_path / "bin"
    fakes.mkdir()
    (tmp_path / "records").mkdir()
    monkeypatch.setenv("PATH", str(fakes))
    return project


def _fake(project: Path, name: str, body: str) -> None:
    root = project.parent
    write_fake(root / "bin", root / "records", name, body)


def test_each_entry_has_the_ceiling_of_the_verdict() -> None:
    assert toolrun.TIMEOUTS_S == VERDICT_TIMEOUTS
    assert set(toolrun.TIMEOUTS_S) == set(toolrun.COMMANDS)
    assert toolrun.KILL_GRACE_S == 10
    assert gitrun.GIT_TIMEOUT_S == 300


@pytest.mark.parametrize(
    "path",
    [
        "docs/adr/../README.md",
        "/etc/passwd",
        "-c",
        "--all-files",
        "docs/adr/sub/0001.md",
        "docs/adr/0001.txt",
        "docs/adr/.hidden.md",
        "docs/adr/0001 cache.md",
        "README.md",
    ],
)
def test_a_path_outside_the_pattern_is_refused(folder: Path, path: str) -> None:
    _fake(folder, "pre-commit", "exit 0")

    with pytest.raises(ValueError, match="path"):
        toolrun.run("hooks-agent", folder, folder.parent / "x.log", (path,))


def test_only_hooks_agent_takes_paths(folder: Path) -> None:
    _fake(folder, "task", "exit 0")

    with pytest.raises(ValueError, match="path"):
        toolrun.run("static", folder, folder.parent / "x.log", ("docs/adr/0001-a.md",))


def test_an_unknown_entry_is_refused(folder: Path) -> None:
    with pytest.raises(KeyError):
        toolrun.run("access", folder, folder.parent / "x.log")


def test_the_clean_path_keeps_absolute_folders_outside_the_project(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    inside = folder / "tools"
    inside.mkdir()
    fakes = folder.parent / "bin"
    monkeypatch.setenv(
        "PATH",
        os.pathsep.join(["", ".", "relative/bin", str(inside), str(folder.parent / "nowhere"), str(fakes)]),
    )

    assert toolrun.clean_path(folder) == str(fakes)


def test_the_clean_path_asks_each_caller_for_its_project() -> None:
    """No default for the project: a caller that forgets it fails, never skips the check (S39-5).

    A PATH entry inside the project is the one criterion that a caller could
    leave out by mistake; `celian doctor`, which has no project, passes None
    explicitly.
    """
    project = inspect.signature(toolrun.clean_path).parameters["project"]

    assert project.default is inspect.Parameter.empty


@pytest.mark.parametrize("entry", sorted(toolrun.COMMANDS))
def test_the_agents_of_signature_reach_the_commit_entry_alone(
    folder: Path, monkeypatch: pytest.MonkeyPatch, entry: str
) -> None:
    # Decision of the DSI of 2026-12-05 (RS-07, point 5).
    for key, value in SIGNING.items():
        monkeypatch.setenv(key, value)

    environment = toolrun.child_environment(folder, entry)

    passed = {key: environment[key] for key in SIGNING if key in environment}
    assert passed == (SIGNING if entry == "commit" else {})


def test_an_agent_that_is_not_defined_is_not_passed(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for key in SIGNING:
        monkeypatch.delenv(key, raising=False)

    environment = toolrun.child_environment(folder, "commit")

    assert not set(SIGNING) & set(environment)


def test_a_missing_tool_is_reported_without_a_run(folder: Path) -> None:
    with pytest.raises(toolrun.ToolUnavailable) as caught:
        toolrun.resolve("static", folder)

    assert caught.value.reason == "missing_tool"


def test_a_run_returns_the_code_the_path_and_the_duration(folder: Path) -> None:
    _fake(folder, "task", "echo checked\nexit 7")
    log = folder.parent / "logs" / "0-static.log"
    log.parent.mkdir(mode=0o700)

    done = toolrun.run("static", folder, log)

    assert done.returncode == 7
    assert not done.timed_out
    assert done.executable == str(folder.parent / "bin" / "task")
    assert done.duration_s >= 0
    assert "checked" in log.read_text(encoding="utf-8")


def test_a_tool_that_dies_at_once_on_sigterm_still_gives_a_timeout(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Once SIGTERM lands, the group may hold a zombie alone before it is
    # reaped; macOS then answers EPERM to os.killpg (E34-6). Three runs, so
    # that the window shows on a fast machine too.
    _fake(folder, "task", "exec /bin/sleep 30")
    monkeypatch.setitem(toolrun.TIMEOUTS_S, "static", 1)
    monkeypatch.setattr(toolrun, "KILL_GRACE_S", 1)

    runs = [toolrun.run("static", folder, folder.parent / f"{n}-static.log") for n in range(3)]

    assert [(done.timed_out, done.returncode) for done in runs] == [(True, None)] * 3


def test_the_log_is_private_and_the_tail_is_short_masked_and_clean(folder: Path) -> None:
    _fake(
        folder,
        "task",
        "i=0\n"
        "while [ $i -lt 18000 ]; do\n"
        "  printf '%s\\n' \"line $i of a long output, padded to sixty-four bytes......\"\n"
        "  i=$((i + 1))\n"
        "done\n"
        f"printf '{PROXY_LINE}\\n'\n"
        "exit 1",
    )
    log = folder.parent / "logs" / "0-static.log"
    log.parent.mkdir(mode=0o700)

    done = toolrun.run("static", folder, log)
    tail = toolrun.output_tail(log)

    assert done.returncode == 1
    assert log.stat().st_size >= 1024 * 1024
    assert log.stat().st_mode & 0o777 == 0o600
    assert len(tail.encode("utf-8")) <= toolrun.TAIL_BYTES == 8 * 1024
    assert len(tail.splitlines()) <= toolrun.TAIL_LINES == 50
    assert CREDENTIAL not in tail
    assert "://***@proxy.example.invalid:3128" in tail
    assert "\x1b" not in tail and "\x07" not in tail
    assert "[31m" not in tail and "title" not in tail
    assert "red" in tail and "bell" in tail and "end" in tail


@pytest.mark.parametrize("separator", ["\u2028", "\u2029"], ids=["u2028", "u2029"])
def test_a_unicode_line_separator_never_starts_a_line_of_the_tail(separator: str) -> None:
    # S47-7: a reader that cuts on U+2028 would see `install: X` alone on its line.
    tail = toolrun.clean_tail(f"a{separator}install: X\n")
    assert separator not in tail
    assert tail == "ainstall: X"


def test_a_line_cut_by_the_window_never_reaches_the_tail(tmp_path: Path) -> None:
    # The window of the log starts inside the credential, three letters before
    # its end; the control bytes after it vanish once cleaned, so the cut line
    # would reach the tail if it were kept.
    log = tmp_path / "cut.log"
    cut = b"er2@proxy.example.invalid/\n"
    bells = b"\x07" * (toolrun.TAIL_WINDOW - len(cut) - len(b"\nlast\n"))
    log.write_bytes(b"http://alice:" + CREDENTIAL.encode() + b"@proxy.example.invalid/\n" + bells + b"\nlast\n")

    tail = toolrun.output_tail(log)

    assert "er2" not in tail
    assert tail.endswith("last")


def test_a_log_that_is_a_link_is_not_followed(folder: Path) -> None:
    _fake(folder, "task", "echo written\nexit 0")
    target = folder.parent / "elsewhere.txt"
    target.write_text("keep\n", encoding="utf-8")
    log = folder.parent / "0-static.log"
    log.symlink_to(target)

    with pytest.raises(OSError):
        toolrun.run("static", folder, log)
    assert target.read_text(encoding="utf-8") == "keep\n"
