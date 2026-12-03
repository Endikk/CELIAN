"""The one process the CLI starts: Git (spec 002, T057, T060; FR-018).

Git runs with a reduced environment: PATH and HOME only. A variable such as
GIT_DIR, set by a Git hook that runs the CLI, would otherwise send the command
to the wrong repository. No shell, no network: the commands used here read or
create a local repository.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path


class GitFailed(Exception):
    """A Git command exited with an error: the message is its error output."""


def run_git(repo: Path, *args: str) -> str:
    """Run `git <args>` in `repo` and return its output without the final newline."""
    done = _run(repo, args)
    if done.returncode != 0:
        raise GitFailed(_failure(args, done))
    return done.stdout.rstrip("\n")


def git_says_yes(repo: Path, *args: str) -> bool:
    """Run a Git command that answers by its exit code: 0 is yes, 1 is no, any other a failure.

    `git merge-base --is-ancestor` answers that way (spec 003, T018).
    """
    done = _run(repo, args)
    if done.returncode in (0, 1):
        return done.returncode == 0
    raise GitFailed(_failure(args, done))


def _run(repo: Path, args: tuple[str, ...]) -> subprocess.CompletedProcess[str]:
    environment = {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", "")}
    try:
        return subprocess.run(
            ["git", *args],
            cwd=repo,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        raise GitFailed(f"git cannot run: {exc}") from exc


def _failure(args: tuple[str, ...], done: subprocess.CompletedProcess[str]) -> str:
    detail = " ".join(done.stderr.split()) or f"exit code {done.returncode}"
    return f"git {args[0]}: {detail}"
