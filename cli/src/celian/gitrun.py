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
    environment = {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", "")}
    try:
        done = subprocess.run(
            ["git", *args],
            cwd=repo,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        raise GitFailed(f"git cannot run: {exc}") from exc
    if done.returncode != 0:
        detail = " ".join(done.stderr.split()) or f"exit code {done.returncode}"
        raise GitFailed(f"git {args[0]}: {detail}")
    return done.stdout.rstrip("\n")
