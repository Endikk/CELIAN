"""The closed table of the commands the CLI runs besides Git (spec 004, T013; RS-07, verdict of [SECU] of 2026-12-05).

A caller names an entry of COMMANDS, never an argv. The only variable part is
the list of paths of `hooks-agent`, each one held to AGENT_PATH. No shell: the
argv is a list, the executable is found once on a cleaned PATH and started by
its absolute path, in the folder of the project, with an environment built from
an allow list; `commit` alone adds the sockets of the signing agents. Each entry
has its ceiling; past it, the whole process group is
stopped, SIGTERM then SIGKILL. The output goes to a log readable by its owner
alone; what reaches the agent is a short tail, cleaned of control sequences,
with the credentials of URLs masked.
"""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

# The table of the verdict, point 1. A change here changes the static test of
# test_no_cloud_no_secret.py in the same diff, and [SECU] reads it (T020).
COMMANDS: dict[str, tuple[str, ...]] = {
    "hooks": ("pre-commit", "run", "--all-files", "--show-diff-on-failure"),
    "hooks-agent": ("pre-commit", "run", "--show-diff-on-failure", "--files"),
    "static": ("task", "-x", "check"),
    "test": ("task", "-x", "test"),
    "up": ("task", "-x", "up"),
    "hooks-install": ("pre-commit", "install", "--overwrite"),
    "commit": (
        "git",
        "commit",
        "-q",
        "-m",
        "chore: generate the project from the CELIAN blueprint",
    ),
}
# Ceilings in seconds (verdict, point 2e), revised by [QA] at step 36.
TIMEOUTS_S: dict[str, int] = {
    "hooks": 900,
    "hooks-agent": 900,
    "commit": 900,
    "static": 1200,
    "test": 1800,
    "up": 2400,
    "hooks-install": 120,
}
KILL_GRACE_S = 10
PATH_TAKER = "hooks-agent"
# The one entry that receives SSH_AUTH_SOCK and GPG_AGENT_INFO (decision of
# the DSI of 2026-12-05, RS-07, point 5): no other entry sees them.
SIGNING_ENTRY = "commit"
# A file of the agent: a direct child of docs/adr/, in Markdown (verdict, point 1).
AGENT_PATH = re.compile(r"^docs/adr/[0-9A-Za-z][0-9A-Za-z._-]*\.md$")
LOG_MODE = 0o600
TAIL_LINES = 50
TAIL_BYTES = 8 * 1024
# How much of the end of a log is read to build the tail.
TAIL_WINDOW = 64 * 1024
POLL_S = 0.1

_OSC = re.compile(r"\x1b\][^\x07\x1b\n]*(?:\x07|\x1b\\)?")
_CSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
_ESCAPE = re.compile(r"\x1b[@-_]?")
# U+2028 and U+2029 cut a line for some readers (S47-7).
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u2028\u2029]")
_USERINFO = re.compile(r"://[^/?#\s]*@")


class ToolUnavailable(Exception):
    """The executable of an entry cannot run: `reason` is `missing_tool` or `tool_in_project`."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


@dataclass(frozen=True)
class ToolRun:
    """What a run of an entry gave. `returncode` is None when the ceiling was reached."""

    entry: str
    executable: str
    returncode: int | None
    duration_s: float
    timed_out: bool


def _inside(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def clean_path(project: Path | None) -> str:
    """The PATH of the process, kept to absolute folders that exist, outside the project.

    Without a project, as for `celian doctor` (S37-6), the last criterion
    does not apply. No default (S39-5): each caller names its project, or
    passes None, so that none drops the last criterion by forgetting it.
    """
    root = project.resolve() if project is not None else None
    kept: list[str] = []
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        if not entry or not os.path.isabs(entry) or not os.path.isdir(entry):
            continue
        if root is not None and _inside(Path(entry).resolve(), root):
            continue
        if entry in kept:
            continue
        kept.append(entry)
    return os.pathsep.join(kept)


def resolve(entry: str, project: Path) -> str:
    """The absolute path of the executable of `entry`, found once on the cleaned PATH."""
    name = COMMANDS[entry][0]
    found = shutil.which(name, path=clean_path(project))
    if found is None:
        raise ToolUnavailable(
            "missing_tool", f"{name} is not on the PATH: `celian doctor` gives its install link"
        )
    if _inside(Path(found).resolve(), project.resolve()):
        raise ToolUnavailable("tool_in_project", f"{name} resolves inside the project: {found}")
    return found


def _signing_agents(entry: str) -> dict[str, str | None]:
    """The sockets of the SSH and GPG agents, for the entry that commits alone."""
    if entry != SIGNING_ENTRY:
        return {}
    return {
        "SSH_AUTH_SOCK": os.environ.get("SSH_AUTH_SOCK"),
        "GPG_AGENT_INFO": os.environ.get("GPG_AGENT_INFO"),
    }


def child_environment(project: Path, entry: str) -> dict[str, str]:
    """The environment of a tool: the allow list of the verdict (point 2d), built from nothing.

    The `commit` entry also gets the sockets of the signing agents, when they
    are defined, so that a machine that signs its commits can sign this one.
    """
    inherited = {
        "HOME": os.environ.get("HOME"),
        "USER": os.environ.get("USER"),
        "LOGNAME": os.environ.get("LOGNAME"),
        "TMPDIR": os.environ.get("TMPDIR"),
        "LANG": os.environ.get("LANG"),
        "LC_ALL": os.environ.get("LC_ALL"),
        "LC_CTYPE": os.environ.get("LC_CTYPE"),
        "DOCKER_HOST": os.environ.get("DOCKER_HOST"),
        "DOCKER_CONTEXT": os.environ.get("DOCKER_CONTEXT"),
        "DOCKER_CONFIG": os.environ.get("DOCKER_CONFIG"),
        "HTTP_PROXY": os.environ.get("HTTP_PROXY"),
        "HTTPS_PROXY": os.environ.get("HTTPS_PROXY"),
        "NO_PROXY": os.environ.get("NO_PROXY"),
        "http_proxy": os.environ.get("http_proxy"),
        "https_proxy": os.environ.get("https_proxy"),
        "no_proxy": os.environ.get("no_proxy"),
        "XDG_CACHE_HOME": os.environ.get("XDG_CACHE_HOME"),
        "PRE_COMMIT_HOME": os.environ.get("PRE_COMMIT_HOME"),
        **_signing_agents(entry),
    }
    kept = {key: value for key, value in inherited.items() if value is not None}
    return {**kept, "PATH": clean_path(project), "GIT_TERMINAL_PROMPT": "0", "NO_COLOR": "1"}


def _check_paths(entry: str, paths: Sequence[str]) -> None:
    if paths and entry != PATH_TAKER:
        raise ValueError(f"{entry} takes no path")
    for path in paths:
        if not AGENT_PATH.fullmatch(path):
            raise ValueError(f"path refused, not a file of the agent: {path!r}")


def run(entry: str, project: Path, log: Path, paths: Sequence[str] = ()) -> ToolRun:
    """Run the entry in the project, its output in `log` (0600, never followed if it is a link)."""
    timeout = TIMEOUTS_S[entry]
    _check_paths(entry, paths)
    executable = resolve(entry, project)
    descriptor = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, LOG_MODE)
    try:
        os.fchmod(descriptor, LOG_MODE)
        started = time.monotonic()
        child = subprocess.Popen(
            [executable, *COMMANDS[entry][1:], *paths],
            cwd=project.resolve(),
            env=child_environment(project, entry),
            stdin=subprocess.DEVNULL,
            stdout=descriptor,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        returncode, timed_out = _wait(child, timeout)
    finally:
        os.close(descriptor)
    return ToolRun(entry, executable, returncode, time.monotonic() - started, timed_out)


def _wait(child: subprocess.Popen[bytes], timeout: int) -> tuple[int | None, bool]:
    try:
        return child.wait(timeout=timeout), False
    except subprocess.TimeoutExpired:
        _stop_group(child)
        return None, True
    except BaseException:
        # Ctrl-C reaches the group of the CLI, not the new session of the child.
        _stop_group(child)
        raise


def _stop_group(child: subprocess.Popen[bytes]) -> None:
    """SIGTERM to the group of the child, SIGKILL once the grace is over (verdict, point 2e)."""
    group = child.pid
    _signal_group(group, signal.SIGTERM)
    deadline = time.monotonic() + KILL_GRACE_S
    while time.monotonic() < deadline:
        child.poll()
        if not _group_alive(group):
            break
        time.sleep(POLL_S)
    _signal_group(group, signal.SIGKILL)
    child.wait()


# macOS answers EPERM to os.killpg on a group left with zombies alone, before
# they are reaped (seen on the machine, E34-6). Such a group runs nothing more;
# a process of another user in it could not be signalled anyway.
_GROUP_GONE = (ProcessLookupError, PermissionError)


def _signal_group(group: int, number: int) -> None:
    try:
        os.killpg(group, number)
    except _GROUP_GONE:
        pass


def _group_alive(group: int) -> bool:
    try:
        os.killpg(group, 0)
    except _GROUP_GONE:
        return False
    return True


def output_tail(log: Path, without: re.Pattern[str] | None = None) -> str:
    """The cleaned end of a log; a line cut by the window of the read is left out.

    So is each line in which WITHOUT is found, before the cleaning, so that a
    long one cannot leave its end behind (S43-1).
    """
    with log.open("rb") as handle:
        size = handle.seek(0, os.SEEK_END)
        start = max(0, size - TAIL_WINDOW)
        handle.seek(start)
        data = handle.read()
    if start > 0:
        cut = data.find(b"\n")
        data = data[cut + 1 :] if cut >= 0 else b""
    text = data.decode("utf-8", errors="replace")
    if without is not None:
        text = "\n".join(line for line in text.split("\n") if without.search(line) is None)
    return clean_tail(text)


def clean_tail(text: str) -> str:
    """Control sequences out, URL credentials masked, then 50 lines and 8 KiB at most."""
    for pattern in (_OSC, _CSI, _ESCAPE, _CONTROL):
        text = pattern.sub("", text)
    text = _USERINFO.sub("://***@", text)
    lines = text.rstrip("\n").split("\n")[-TAIL_LINES:]
    while len(lines) > 1 and len("\n".join(lines).encode("utf-8")) > TAIL_BYTES:
        lines = lines[1:]
    tail = "\n".join(lines)
    encoded = tail.encode("utf-8")
    if len(encoded) > TAIL_BYTES:
        return encoded[-TAIL_BYTES:].decode("utf-8", errors="ignore")
    return tail
