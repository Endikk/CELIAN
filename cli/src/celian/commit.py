"""`celian commit`: the first commit of a generated project, once `check` passed on its tree (spec 004, T015; FR-014; RS-07, RS-08).

Order. Nothing runs before the project is a render with its recorded tree,
`.git/` holds nothing that would run a command (the controls of `check`), and
no `check` or `commit` holds the lock of the project. Then Git is read: the
repository has no commit yet, and no `core.hooksPath` of the machine would
keep the hooks of the project from running. Then the snapshot of the tree, the
one `check` takes: the last check must have passed on that very tree, and the
zone of the agent must still hold, ignored files included. Only then the two
entries of the closed table of toolrun.py: `hooks-install`
(`pre-commit install --overwrite`), the controls of `.git/` once more, then
`commit`, a constant message, with the hooks of the project and never
`--no-verify`. The `commit` entry alone receives the sockets of the signing
agents.

Codes: 0 the commit is made; 2 the environment (not a render, another run in
progress, a `core.hooksPath` of the machine, a missing tool, a run that fails
or reaches its ceiling); 3 a person must act (no pass for the current tree, a
commit already there, `.git/` or the zone changed).
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from celian import project_check, project_tree, toolrun
from celian.exitcodes import EXIT_ENVIRONMENT, EXIT_HUMAN, EXIT_OK
from celian.gitrun import GitFailed, git_says_yes, run_git

ENTRIES = ("hooks-install", "commit")
MESSAGE = toolrun.COMMANDS["commit"][-1]
CHECK_HINT = "run celian check, then celian commit once it passes"
HOOKS_PATH_SET = (
    "core.hooksPath is set in the Git config of the machine: "
    "the hooks of the project would not run"
)
AFTER_INSTALL = "found after pre-commit install, nothing is committed"


@dataclass(frozen=True)
class Committed:
    """The exit code, the lines of the standard output and those of the error output."""

    code: int
    out: tuple[str, ...] = ()
    err: tuple[str, ...] = ()


def commit_project(project: Path) -> Committed:
    root = project.resolve()
    refusal = project_check.not_a_project(root)
    if refusal:
        return _environment([refusal])
    problems = project_tree.repository_problems(root)
    if problems:
        return _refused(_problem_lines(problems))
    try:
        lock = project_check.take_lock(root)
    except BlockingIOError:
        return _environment(["another celian check or commit runs here"])
    try:
        return _locked(root)
    finally:
        os.close(lock)


def _locked(root: Path) -> Committed:
    try:
        checked = _git_refusal(root) or _passed_attempt(root)
    except GitFailed as exc:
        return _environment([str(exc)])
    if isinstance(checked, Committed):
        return checked
    attempt = checked
    try:
        logs = project_tree.private_folder(root / project_tree.STATE / project_tree.LOGS)
        for entry in ENTRIES:
            toolrun.resolve(entry, root)
    except (toolrun.ToolUnavailable, OSError) as exc:
        return _environment([str(exc)])
    return _install_then_commit(root, logs, attempt)


def _git_refusal(root: Path) -> Committed | None:
    top = Path(run_git(root, "rev-parse", "--show-toplevel")).resolve()
    if top != root:
        return _environment([f"{root} is not the root of its repository, {top} is"])
    if git_says_yes(root, "rev-parse", "--verify", "--quiet", "HEAD"):
        return _refused(["the repository already has a commit: celian commit makes the first one"])
    # A local core.hooksPath is refused with `.git/config`; this one comes from the machine.
    if git_says_yes(root, "config", "--get", "core.hooksPath"):
        return _environment([HOOKS_PATH_SET])
    return None


def _passed_attempt(root: Path) -> Committed | int:
    """The number of the pass that passed on the current tree, or the refusal."""
    base = project_tree.read_base_tree(root)
    if base is None:
        return _environment(["the tree of the render is not recorded: generate the project again"])
    current = project_tree.snapshot(root)
    last = project_check.read_last_check(root)
    why = _why_not_passed(last, current)
    if why:
        return _refused([f"{why}: {CHECK_HINT}"])
    found = project_tree.zone(root, base, current, project_tree.read_left(root))
    changed = [*found.outside, *found.left_by_checks]
    if changed:
        return _refused(f"changed outside the zone of the agent: {path}" for path in changed)
    return int(last["attempt"])


def _why_not_passed(last: dict[str, Any], tree: str) -> str | None:
    if not last:
        return "no readable check is recorded"
    status = last.get("status")
    if status != "pass":
        known = isinstance(status, str) and status in project_check.CODES
        return f"the last check did not pass ({status if known else 'unreadable'})"
    if last.get("tree") != tree:
        return "the tree changed since the last check passed"
    attempt = last.get("attempt")
    if type(attempt) is not int or not 0 <= attempt <= project_check.MAX_CORRECTIONS:
        return "the last check carries no readable attempt"
    return None


def _install_then_commit(root: Path, logs: Path, attempt: int) -> Committed:
    failed = _run(root, "hooks-install", logs / f"{attempt}-hooks-install.log")
    if failed:
        return failed
    problems = project_tree.repository_problems(root)
    if problems:
        return _refused([*_problem_lines(problems), AFTER_INSTALL])
    failed = _run(root, "commit", logs / f"{attempt}-commit.log")
    if failed:
        return failed
    try:
        sha = run_git(root, "rev-parse", "HEAD")
    except GitFailed as exc:
        return _environment([str(exc)])
    return Committed(EXIT_OK, out=(f"committed: {sha} {MESSAGE}",))


def _run(root: Path, entry: str, log: Path) -> Committed | None:
    try:
        done = toolrun.run(entry, root, log)
    except (toolrun.ToolUnavailable, OSError) as exc:
        return _environment([f"{entry}: {exc}"])
    if done.returncode == 0 and not done.timed_out:
        return None
    shown = log.relative_to(root)
    if done.timed_out:
        head = f"{entry}: timeout after {toolrun.TIMEOUTS_S[entry]} s, log {shown}"
    else:
        head = f"{entry}: failed with code {done.returncode}, log {shown}"
    tail = [f"{entry}: {line}" for line in toolrun.output_tail(log).splitlines()]
    return Committed(EXIT_ENVIRONMENT, err=(f"environment: {head}", *tail))


def _problem_lines(problems: Iterable[project_tree.Problem]) -> list[str]:
    return [f"{one.file}: {one.detail}" for one in problems]


def _environment(lines: Iterable[str]) -> Committed:
    return Committed(EXIT_ENVIRONMENT, err=tuple(f"environment: {line}" for line in lines))


def _refused(lines: Iterable[str]) -> Committed:
    return Committed(EXIT_HUMAN, err=tuple(f"refused: {line}" for line in lines))
