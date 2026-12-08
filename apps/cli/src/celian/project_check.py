"""`celian check`: the checks of a generated project and the loop of corrections (spec 004, T013; FR-009 to FR-012; D32; RS-07).

Order of a pass. Nothing runs before the project is a render (`.git/`,
`celian.lock.yaml`, the tree recorded by `generate`), `.git/` holds nothing
that would run a command, and no other `check` holds the lock. Then the
snapshot of the tree and the zone of the agent: a change outside it stops the
pass with code 3; `.DS_Store` and `Thumbs.db` never count. Then `adr-check`,
in the same process, before any tool: its failure skips the checks of the
blueprint. Then the entries of the closed table: `hooks-agent` on the
files of the agent when there are some, `hooks`, `static`, `test`, and `up`
when the render has `local/`. `celian update` records a new tree and sets the
count back to zero.

Codes: 0 every check passes; 1 only a file of the agent fails, the agent may
correct it; 2 the environment (a missing tool, the preflight of `up`, a
ceiling reached); 3 a person must act (`outside_zone`, `blueprint`, `limit`).

A blueprint entry, or `hooks-agent` (S43-7), that fails with a line
"wrong tool: <tool>: ..." in its log, for a tool of
apps/plugin/data/prerequisites.yaml, failed on the machine: a
control of the render found a tool missing, or at another version than the
project pins (S09, S38 and the hook of Betterleaks). That is code 2, reason
`wrong_tool`, not `blueprint` (trial T022, E43-2). The output of the project
can write such a line too, so it only classifies and names the tool, and no
text of it reaches the report (decision of the DSI on S43-1 and S43-3): the
entry gives the names of the list in `wrong_tools`, and in `install` the
command that tool_install.py builds from those marked `pinned` and the
script tests/tools/install.sh of the project (E43-1), or null.
`output_tail` is the usual end of the output, without the lines
"wrong tool:".

A pass is numbered: 0 the first one, then one more each time the tree changes,
three corrections at most. A new pass on the same tree keeps its number, so a
tool installed after a code 2 costs no correction. The number, the last result
and its tree live in `.git/celian/`, with the logs.
"""

from __future__ import annotations

import contextlib
import fcntl
import io
import json
import os
import re
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from celian import doctor, project_tree, tool_install, toolrun
from celian.exitcodes import EXIT_ENVIRONMENT, EXIT_HUMAN, EXIT_OK, EXIT_REFUSED
from celian.gitrun import GitFailed, run_git
from celian.project_tree import Left, Problem, Zone

MAX_CORRECTIONS = 3
LOCK_FILE = "celian.lock.yaml"
LAST_CHECK = "last-check.json"
LOCK = "lock"
ADR_COMMAND = "adr-check"
# The line local/scripts/steps.sh of the render prints once the preflight
# step of `task up` has passed; without it, `up` stopped on the machine.
PREFLIGHT_DONE = b"Step preflight:"
BLUEPRINT_ENTRIES = frozenset({"hooks", "static", "test", "up"})
CODES = {"pass": EXIT_OK, "fix": EXIT_REFUSED, "env": EXIT_ENVIRONMENT, "human": EXIT_HUMAN}
TIMEOUT_HINT = (
    "the containers and the local cluster may still run: `task down` removes them"
)
# The line a control of the render writes when a tool of the machine is
# missing or at another version (E43-2); tests/run-static.sh puts the control
# before it, so it is searched for anywhere in a line.
WRONG_TOOL = re.compile(r"wrong tool: ([a-z0-9][a-z0-9._-]*): \S")
WRONG_TOOL_REASON = "wrong_tool"


@dataclass(frozen=True)
class Outcome:
    """The exit code and the report of `data-model.md` (attempt, status, reason, checks)."""

    code: int
    report: dict[str, Any]


@dataclass
class _Pass:
    """What a pass gathers while its entries run.

    `tree` is the tree the pass checks, `now` and `ignored_now` the state of the
    folder after the last entry.
    """

    root: Path
    attempt: int
    tree: str
    left: Left
    now: str
    ignored_now: frozenset[str]
    checks: list[dict[str, Any]] = field(default_factory=list)
    stop: tuple[str, str] | None = None
    agent_failed: bool = False


def check_project(project: Path) -> Outcome:
    root = project.resolve()
    refusal = not_a_project(root)
    if refusal:
        return _finish("env", "not_a_project", 0, [_note("project", refusal)])
    problems = project_tree.repository_problems(root)
    if problems:
        return _finish("human", "outside_zone", 0, [_repository_entry(problems)])
    try:
        lock = take_lock(root)
    except BlockingIOError:
        return _finish("env", "busy", 0, [_note("lock", "another celian check or commit runs here")])
    try:
        return _checked(root)
    finally:
        os.close(lock)


def not_a_project(root: Path) -> str | None:
    """Why `root` is not the root of a render with its recorded tree; None when it is."""
    if not (root / ".git").is_dir() or not (root / LOCK_FILE).is_file():
        return f"{root} is not the root of a project rendered by celian generate"
    if project_tree.read_base_tree(root) is None:
        return "the tree of the render is not recorded: generate the project again"
    return None


def take_lock(root: Path) -> int:
    """The lock of a project, held by one `check` or one `commit` at a time.

    Raises BlockingIOError when another run holds it.
    """
    path = root / project_tree.STATE / LOCK
    descriptor = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, project_tree.PRIVATE_FILE)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(descriptor)
        raise
    return descriptor


def _checked(root: Path) -> Outcome:
    base = project_tree.read_base_tree(root)
    try:
        top = Path(run_git(root, "rev-parse", "--show-toplevel")).resolve()
        if top != root or base is None:
            return _finish("env", "not_a_project", 0, [_note("project", f"the root is {top}")])
        current = project_tree.snapshot(root)
        left = project_tree.read_left(root)
        found = project_tree.zone(root, base, current, left)
        ignored_now = frozenset(project_tree.outside_index(root))
    except GitFailed as exc:
        return _finish("env", "git", 0, [_note("git", str(exc))])
    attempt = _attempt_for(root, current)
    shown = min(attempt, MAX_CORRECTIONS)
    if found.outside:
        return _finish("human", "outside_zone", shown, [_zone_entry(found.outside)])
    if found.left_by_checks:
        return _finish("human", "blueprint", shown, [_zone_entry(found.left_by_checks)])
    if attempt > MAX_CORRECTIONS:
        return _finish("human", "limit", MAX_CORRECTIONS, [])
    plan = _plan(root, found)
    missing = _missing(root, plan)
    if missing:
        return _finish("env", missing[0][1], attempt, [entry for entry, _ in missing])
    return _run_pass(_Pass(root, attempt, current, left, current, ignored_now), plan)


def _plan(root: Path, found: Zone) -> list[tuple[str, tuple[str, ...]]]:
    plan = [("hooks-agent", found.agent_files)] if found.agent_files else []
    plan.extend([("hooks", ()), ("static", ()), ("test", ())])
    if (root / "local").is_dir():
        plan.append(("up", ()))
    return plan


def _missing(
    root: Path, plan: Sequence[tuple[str, tuple[str, ...]]]
) -> list[tuple[dict[str, Any], str]]:
    found = []
    for entry, _ in plan:
        try:
            toolrun.resolve(entry, root)
        except toolrun.ToolUnavailable as exc:
            status = "missing" if exc.reason == "missing_tool" else "error"
            found.append((_entry(entry, status, output_tail=str(exc)), exc.reason))
    return found


def _run_pass(state: _Pass, plan: Sequence[tuple[str, tuple[str, ...]]]) -> Outcome:
    root = state.root
    _write_attempts(root, state.attempt)
    logs = project_tree.private_folder(root / project_tree.STATE / project_tree.LOGS)
    # adr-check first: a badly linked ADR shows in seconds, not after `task up` (E33-16).
    _run_adr_check(state, logs / f"{state.attempt}-{ADR_COMMAND}.log")
    for entry, paths in plan:
        if state.stop or (state.agent_failed and entry in BLUEPRINT_ENTRIES):
            state.checks.append(_entry(entry, "skipped"))
            continue
        _run_entry(state, entry, paths, logs / f"{state.attempt}-{entry}.log")
    status, reason = state.stop or ("fix" if state.agent_failed else "pass", None)
    outcome = _finish(status, reason, state.attempt, state.checks)
    last = {**outcome.report, "tree": state.tree}
    project_tree.write_private(
        root / project_tree.STATE / LAST_CHECK, json.dumps(last, indent=2) + "\n"
    )
    project_tree.write_left(root, state.left)
    return outcome


def _run_entry(state: _Pass, entry: str, paths: tuple[str, ...], log: Path) -> None:
    root = state.root
    try:
        done = toolrun.run(entry, root, log, paths)
        after = project_tree.snapshot(root)
        ignored_after = frozenset(project_tree.outside_index(root))
        diffs = project_tree.changes(root, state.now, after) if after != state.now else {}
    except (toolrun.ToolUnavailable, GitFailed, OSError) as exc:
        state.checks.append(_entry(entry, "error", output_tail=str(exc)))
        state.stop = ("env", "launch")
        return
    new_ignored = sorted(ignored_after - state.ignored_now)
    if diffs or new_ignored:
        state.left = Left(after, tuple(sorted({*state.left.ignored, *new_ignored})))
    state.now, state.ignored_now = after, ignored_after
    strays = [
        path for path, (status, mode) in sorted(diffs.items())
        if not project_tree.is_agent_change(path, status, mode)
    ]
    wrong = _wrong_tools(log) if done.returncode not in (0, None) else ()
    verdict = _judge(state, entry, done, log, [*strays, *new_ignored], bool(wrong))
    if state.stop != ("env", WRONG_TOOL_REASON):
        wrong = ()
    tail = toolrun.output_tail(log, without=WRONG_TOOL)
    if done.timed_out:
        tail = f"{tail}\ntimeout after {toolrun.TIMEOUTS_S[entry]} s: {TIMEOUT_HINT}"
    state.checks.append(
        _entry(
            entry,
            verdict,
            duration_s=done.duration_s,
            output_tail=tail,
            files=sorted({*paths, *diffs, *new_ignored}),
            executable=done.executable,
            log=str(log.relative_to(root)),
            wrong_tools=wrong,
            install=_install_command(root, wrong),
        )
    )


def _judge(
    state: _Pass,
    entry: str,
    done: toolrun.ToolRun,
    log: Path,
    strays: list[str],
    wrong_tool: bool = False,
) -> str:
    if done.timed_out:
        state.stop = ("env", "timeout")
        return "timeout"
    if done.returncode == 0 and not strays:
        return "pass"
    if wrong_tool and not strays and (entry in BLUEPRINT_ENTRIES or entry == "hooks-agent"):
        state.stop = ("env", WRONG_TOOL_REASON)
        return "fail"
    if entry == "hooks-agent" and not strays:
        state.agent_failed = True
    elif entry == "up" and not strays and PREFLIGHT_DONE not in log.read_bytes():
        state.stop = ("env", "preflight")
    else:
        state.stop = ("human", "blueprint")
    return "fail"


def _wrong_tools(log: Path) -> tuple[str, ...]:
    """The tools of the list of doctor that the "wrong tool:" lines of the log name, once each.

    Only the name leaves the log, checked against the list (S43-1).
    """
    known = {tool.name for tool in _prerequisites()}
    found: list[str] = []
    with log.open("rb") as handle:
        for raw in handle:
            match = WRONG_TOOL.search(raw.decode("utf-8", errors="replace"))
            if match is not None and match.group(1) in known and match.group(1) not in found:
                found.append(match.group(1))
    return tuple(found)


def _install_command(root: Path, wrong: Sequence[str]) -> str | None:
    """The command of tool_install.py for the wrong tools that the script installs; None for none."""
    if not wrong:
        return None
    pinned = {tool.name for tool in _prerequisites() if tool.pinned}
    return tool_install.install_command(root, [tool for tool in wrong if tool in pinned])


def _prerequisites() -> tuple[doctor.Tool, ...]:
    """The tools of the list of doctor; none when it cannot be read."""
    tools, findings = doctor.load_prerequisites(doctor.DEFAULT_PREREQUISITES, "prerequisites.yaml")
    return () if findings else tools


def adr_check_code(root: Path) -> tuple[int, str]:
    """Run `celian adr-check` on `root` in this process: its exit code and its output."""
    # Imported here: cli imports this module.
    from celian import cli

    captured = io.StringIO()
    try:
        with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
            code = cli.main([ADR_COMMAND, str(root)])
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else EXIT_ENVIRONMENT
    return code, captured.getvalue()


def _run_adr_check(state: _Pass, log: Path) -> None:
    started = time.monotonic()
    code, output = adr_check_code(state.root)
    duration = time.monotonic() - started
    project_tree.write_private(log, output)
    if code == EXIT_REFUSED:
        state.agent_failed = True
    elif code != EXIT_OK:
        state.stop = ("env", "adr_check")
    state.checks.append(
        _entry(
            ADR_COMMAND,
            "pass" if code == EXIT_OK else "fail",
            duration_s=duration,
            output_tail=toolrun.clean_tail(output),
            log=str(log.relative_to(state.root)),
        )
    )


def read_last_check(root: Path) -> dict[str, Any]:
    """The last result of a pass that ran the checks, with its tree; empty when unreadable."""
    return _read_json(root / project_tree.STATE / LAST_CHECK)


def _attempt_for(root: Path, tree: str) -> int:
    last = read_last_check(root)
    if last.get("tree") == tree and isinstance(last.get("attempt"), int):
        return int(last["attempt"])
    return _read_count(root / project_tree.STATE / project_tree.ATTEMPTS)


def _write_attempts(root: Path, attempt: int) -> None:
    path = root / project_tree.STATE / project_tree.ATTEMPTS
    count = max(_read_count(path), attempt + 1)
    project_tree.write_private(path, f"{count}\n")


def _read_count(path: Path) -> int:
    if path.is_symlink() or not path.is_file():
        return 0
    text = path.read_text(encoding="utf-8").strip()
    return int(text) if text.isdecimal() else 0


def _read_json(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _entry(
    name: str,
    status: str,
    *,
    duration_s: float = 0.0,
    output_tail: str = "",
    files: Sequence[str] = (),
    executable: str | None = None,
    log: str | None = None,
    wrong_tools: Sequence[str] = (),
    install: str | None = None,
) -> dict[str, Any]:
    return {
        "name": name,
        "status": status,
        "duration_s": round(float(duration_s), 3),
        "output_tail": output_tail,
        "files": list(files),
        "executable": executable,
        "log": log,
        "wrong_tools": list(wrong_tools),
        "install": install,
    }


def _note(name: str, message: str) -> dict[str, Any]:
    return _entry(name, "error", output_tail=message)


def _zone_entry(paths: Sequence[str]) -> dict[str, Any]:
    lines = "\n".join(f"changed: {path}" for path in paths)
    return _entry("zone", "fail", output_tail=lines, files=paths)


def _repository_entry(problems: Sequence[Problem]) -> dict[str, Any]:
    lines = "\n".join(f"{one.file}: {one.detail}" for one in problems)
    files = sorted({one.file for one in problems})
    return _entry("repository", "fail", output_tail=lines, files=files)


def _finish(
    status: str, reason: str | None, attempt: int, checks: Sequence[dict[str, Any]]
) -> Outcome:
    report = {"attempt": attempt, "status": status, "reason": reason, "checks": list(checks)}
    return Outcome(CODES[status], report)


def render_text(report: dict[str, Any]) -> tuple[list[str], list[str]]:
    """The lines of the standard output and those of the error output, without --json."""
    out, err = [], []
    for one in report["checks"]:
        line = f"check {one['name']}: {one['status']}, {one['duration_s']:.3f} s"
        out.append(f"{line}, log {one['log']}" if one["log"] and one["status"] != "pass" else line)
        if one["status"] not in {"pass", "skipped"} and one["output_tail"]:
            # "| " marks a line of the output, cut at "\n" alone, never at U+2028:
            # it cannot pass for a line of the CLI below (S44-1).
            err.extend(f"{one['name']}: | {text}" for text in one["output_tail"].split("\n"))
        if one["wrong_tools"]:
            err.append(f"{one['name']}: wrong tools: {', '.join(one['wrong_tools'])}")
        if one["install"]:
            err.append(f"{one['name']}: install: {one['install']}")
    reason = f" ({report['reason']})" if report["reason"] else ""
    out.append(f"result: {report['status']}{reason}, attempt {report['attempt']} of {MAX_CORRECTIONS}")
    return out, err
